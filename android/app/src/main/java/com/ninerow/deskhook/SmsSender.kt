package com.ninerow.deskhook

import android.Manifest
import android.app.Activity
import android.app.PendingIntent
import android.content.BroadcastReceiver
import android.content.Context
import android.content.Intent
import android.content.IntentFilter
import android.content.pm.PackageManager
import android.os.Build
import android.telephony.SmsManager
import org.json.JSONObject
import java.util.concurrent.ConcurrentHashMap
import java.util.concurrent.CountDownLatch
import java.util.concurrent.Executors
import java.util.concurrent.TimeUnit
import java.util.concurrent.atomic.AtomicInteger

/**
 * PC가 보낸 문자 요청(sms_send)을 한 줄로 세워 하나씩 보낸다.
 * 여러 PC가 거의 동시에 보내도 빠뜨리거나 겹치지 않는다.
 * 결과는 발송 PendingIntent의 결과 코드로 판단해 sms_log(queued → sent/failed)로 모든 PC에 알린다.
 */
object SmsSender {
    private const val ACTION_SENT = "com.ninerow.deskhook.SMS_SENT"
    private const val EXTRA_ID = "id"
    private const val WAIT_SEC = 90L

    private lateinit var app: Context
    private val queue = Executors.newSingleThreadExecutor()
    private val req = AtomicInteger(1)

    /** 보내는 중인 문자 하나의 조각별 결과 모음. */
    private class Pending(parts: Int) {
        val latch = CountDownLatch(parts)
        @Volatile
        var failCode: Int = 0
    }

    private val pending = ConcurrentHashMap<String, Pending>()

    private val receiver = object : BroadcastReceiver() {
        override fun onReceive(context: Context, intent: Intent) {
            val p = pending[intent.getStringExtra(EXTRA_ID) ?: return] ?: return
            if (resultCode != Activity.RESULT_OK && p.failCode == 0) p.failCode = resultCode
            p.latch.countDown()
        }
    }

    @Synchronized
    fun init(ctx: Context) {
        if (::app.isInitialized) return
        app = ctx.applicationContext
        val f = IntentFilter(ACTION_SENT)
        // 플래그 인자는 API 26부터 있다. 33 미만에서는 이 값이 무시되고, 33+에서는 밖에서 못 보내게 막는다.
        app.registerReceiver(receiver, f, Context.RECEIVER_NOT_EXPORTED)
    }

    fun enqueue(entry: JSONObject) {
        queue.execute { send(JSONObject(entry.toString())) }
    }

    private fun finish(entry: JSONObject, ok: Boolean, err: String? = null) {
        entry.put("state", if (ok) "sent" else "failed")
        if (err != null) entry.put("err", err) else entry.remove("err")
        Hub.smsUpdate(entry)
    }

    private fun send(entry: JSONObject) {
        val id = entry.optString("id")
        val to = entry.optString("to")
        val body = entry.optString("body")
        if (to.isEmpty() || body.isEmpty()) return finish(entry, false, "empty")
        if (app.checkSelfPermission(Manifest.permission.SEND_SMS) != PackageManager.PERMISSION_GRANTED) {
            return finish(entry, false, "no_permission")
        }
        val sm: SmsManager = try {
            if (Build.VERSION.SDK_INT >= 31) app.getSystemService(SmsManager::class.java)
            else @Suppress("DEPRECATION") SmsManager.getDefault()
        } catch (e: Exception) {
            null
        } ?: return finish(entry, false, "no_sms")

        val parts = try { sm.divideMessage(body) } catch (e: Exception) { arrayListOf(body) }
        val p = Pending(parts.size)
        pending[id] = p
        try {
            val intents = ArrayList<PendingIntent>()
            for (i in parts.indices) {
                val it = Intent(ACTION_SENT).setPackage(app.packageName).putExtra(EXTRA_ID, id).putExtra("part", i)
                intents.add(
                    PendingIntent.getBroadcast(
                        app, req.getAndIncrement(), it,
                        PendingIntent.FLAG_IMMUTABLE or PendingIntent.FLAG_ONE_SHOT
                    )
                )
            }
            if (parts.size == 1) {
                sm.sendTextMessage(to, null, parts[0], intents[0], null)
            } else {
                sm.sendMultipartTextMessage(to, null, parts, intents, null)
            }
            val done = p.latch.await(WAIT_SEC, TimeUnit.SECONDS)
            when {
                !done -> finish(entry, false, "timeout")
                p.failCode != 0 -> finish(entry, false, errName(p.failCode))
                else -> finish(entry, true)
            }
        } catch (e: Exception) {
            finish(entry, false, e.javaClass.simpleName)
        } finally {
            pending.remove(id)
        }
    }

    private fun errName(code: Int): String = when (code) {
        SmsManager.RESULT_ERROR_GENERIC_FAILURE -> "generic_failure"
        SmsManager.RESULT_ERROR_NO_SERVICE -> "no_service"
        SmsManager.RESULT_ERROR_NULL_PDU -> "null_pdu"
        SmsManager.RESULT_ERROR_RADIO_OFF -> "radio_off"
        else -> "error_$code"
    }
}
