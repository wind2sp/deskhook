package com.ninerow.deskhook

import android.Manifest
import android.content.Context
import android.content.pm.PackageManager
import android.database.ContentObserver
import android.net.Uri
import android.os.Handler
import android.os.Looper
import android.provider.ContactsContract
import android.provider.Telephony
import org.json.JSONArray
import org.json.JSONObject

/**
 * 폰 문자함(SMS)과 연락처를 읽어 PC에 보낸다. 권한(READ_SMS·READ_CONTACTS)이 있을 때만.
 *
 * - PC가 연결되면 그 PC에 기록 전체(최근 sms_log_days일)와 연락처를 보낸다(sms_history·contacts).
 * - 문자함이 바뀌면(받음·폰에서 보냄·PC에서 보냄) 새로 생긴 것만 모든 PC에 보낸다(sms_new).
 * 폰에 저장하는 것은 없다. PC도 메모리에만 둔다.
 */
object Inbox {
    private const val MAX_ITEMS = 3000
    private const val CHUNK = 400
    private const val DAY_MS = 86_400_000L

    @Volatile
    private var lastId = -1L
    private var observer: ContentObserver? = null
    private val main = Handler(Looper.getMainLooper())
    private val flush = Runnable { Hub.io.execute { pushNew() } }

    fun canSms(ctx: Context) = ctx.checkSelfPermission(Manifest.permission.READ_SMS) == PackageManager.PERMISSION_GRANTED
    fun canContacts(ctx: Context) =
        ctx.checkSelfPermission(Manifest.permission.READ_CONTACTS) == PackageManager.PERMISSION_GRANTED

    /** 권한이 생기면(또는 앱 시작 때) 문자함 지켜보기 시작. */
    @Synchronized
    fun watch(ctx: Context) {
        if (observer != null || !canSms(ctx)) return
        lastId = maxId(ctx)
        val o = object : ContentObserver(main) {
            override fun onChange(selfChange: Boolean) {
                main.removeCallbacks(flush)
                main.postDelayed(flush, 1500)      // 여러 번 바뀌어도 한 번에
            }
        }
        ctx.contentResolver.registerContentObserver(Telephony.Sms.CONTENT_URI, true, o)
        observer = o
    }

    private fun maxId(ctx: Context): Long = try {
        ctx.contentResolver.query(Telephony.Sms.CONTENT_URI, arrayOf(Telephony.Sms._ID), null, null,
            "${Telephony.Sms._ID} DESC LIMIT 1")?.use { c -> if (c.moveToFirst()) c.getLong(0) else 0L } ?: 0L
    } catch (e: Exception) {
        0L
    }

    /** _id > afterId 이고 최근 days일 안인 받은·보낸 문자, 오래된 것부터. */
    fun read(ctx: Context, afterId: Long = 0, days: Int = Store.settings().optInt("sms_log_days", 30)): List<JSONObject> {
        if (!canSms(ctx)) return emptyList()
        val since = System.currentTimeMillis() - days.coerceIn(1, 365) * DAY_MS
        val out = ArrayList<JSONObject>()
        try {
            ctx.contentResolver.query(
                Telephony.Sms.CONTENT_URI,
                arrayOf(Telephony.Sms._ID, Telephony.Sms.ADDRESS, Telephony.Sms.BODY, Telephony.Sms.DATE, Telephony.Sms.TYPE),
                "${Telephony.Sms._ID} > ? AND ${Telephony.Sms.DATE} >= ? AND ${Telephony.Sms.TYPE} IN (1, 2)",
                arrayOf(afterId.toString(), since.toString()),
                "${Telephony.Sms.DATE} DESC LIMIT $MAX_ITEMS",
            )?.use { c ->
                while (c.moveToNext()) {
                    val addr = c.getString(1) ?: continue
                    out.add(JSONObject()
                        .put("id", "s" + c.getLong(0))
                        .put("addr", addr)
                        .put("body", c.getString(2) ?: "")
                        .put("time", c.getLong(3))
                        .put("dir", if (c.getInt(4) == Telephony.Sms.MESSAGE_TYPE_SENT) "out" else "in"))
                }
            }
        } catch (e: Exception) {
            android.util.Log.w("Deskhook", "sms read failed", e)
        }
        out.reverse()
        return out
    }

    /**
     * around(알림 시각) 전 2분 안에 받은 문자 중 가장 최근 것의 (보낸 번호, 본문). from이 있으면 그 번호(숫자만 비교)로 좁힌다.
     * 안드로이드가 인증번호 알림 내용을 가렸을 때 문자함에서 본문을 찾는 데 쓴다. 없으면 null.
     */
    fun incoming(ctx: Context, around: Long, from: String?): Pair<String, String>? {
        if (!canSms(ctx)) return null
        val want = from?.filter { it.isDigit() }?.takeLast(8).orEmpty()
        try {
            ctx.contentResolver.query(
                Telephony.Sms.CONTENT_URI,
                arrayOf(Telephony.Sms.ADDRESS, Telephony.Sms.BODY),
                "${Telephony.Sms.TYPE} = 1 AND ${Telephony.Sms.DATE} >= ? AND ${Telephony.Sms.DATE} <= ?",
                arrayOf((around - 120_000).toString(), (around + 5_000).toString()),  // 알림보다 먼저 받은 것(시계 오차 5초)
                "${Telephony.Sms.DATE} DESC LIMIT 20",
            )?.use { c ->
                while (c.moveToNext()) {
                    val raw = c.getString(0).orEmpty()
                    if (want.isNotEmpty() && !raw.filter { it.isDigit() }.endsWith(want)) continue
                    val body = c.getString(1)?.trim().orEmpty()
                    if (body.isNotEmpty()) return raw to body
                }
            }
        } catch (e: Exception) {
            android.util.Log.w("Deskhook", "sms lookup failed", e)
        }
        return null
    }

    /** 이름이 있는 연락처의 전화번호: [{n: 이름, p: [번호…]}] */
    fun contacts(ctx: Context): JSONArray {
        val byName = LinkedHashMap<String, MutableSet<String>>()
        if (!canContacts(ctx)) return JSONArray()
        try {
            ctx.contentResolver.query(
                ContactsContract.CommonDataKinds.Phone.CONTENT_URI,
                arrayOf(ContactsContract.CommonDataKinds.Phone.DISPLAY_NAME, ContactsContract.CommonDataKinds.Phone.NUMBER),
                null, null, ContactsContract.CommonDataKinds.Phone.DISPLAY_NAME + " ASC",
            )?.use { c ->
                while (c.moveToNext()) {
                    val name = c.getString(0)?.trim().orEmpty()
                    val num = c.getString(1)?.trim().orEmpty()
                    if (name.isNotEmpty() && num.isNotEmpty()) byName.getOrPut(name) { LinkedHashSet() }.add(num)
                }
            }
        } catch (e: Exception) {
            android.util.Log.w("Deskhook", "contacts read failed", e)
        }
        val a = JSONArray()
        for ((n, p) in byName) a.put(JSONObject().put("n", n).put("p", JSONArray(p.toList())))
        return a
    }

    /** PC 하나가 연결됐을 때: 기록 전체(나눠서)와 연락처. */
    fun sendAll(link: PcLink, stamp: (JSONObject) -> JSONObject) {
        val ctx = Hub.app
        if (canContacts(ctx)) link.send(stamp(Proto.msg("contacts", "items" to contacts(ctx))))
        if (!canSms(ctx)) return
        val items = read(ctx)
        if (items.isEmpty()) {
            link.send(stamp(Proto.msg("sms_history", "items" to JSONArray(), "first" to true, "last" to true)))
            return
        }
        val parts = items.chunked(CHUNK)
        parts.forEachIndexed { i, part ->
            link.send(stamp(Proto.msg("sms_history", "items" to JSONArray(part), "first" to (i == 0),
                "last" to (i == parts.size - 1))))
        }
    }

    private fun pushNew() {
        val ctx = Hub.app
        val items = read(ctx, afterId = lastId)
        if (items.isEmpty()) return
        lastId = items.maxOf { it.optString("id").removePrefix("s").toLongOrNull() ?: 0L }.coerceAtLeast(lastId)
        Hub.broadcast(Proto.msg("sms_new", "items" to JSONArray(items)))
    }

    /** 권한을 막 받았을 때: 이미 연결된 PC에도 한 번 보낸다. */
    fun permissionChanged(ctx: Context) {
        watch(ctx)
        Hub.resendInbox()
    }
}
