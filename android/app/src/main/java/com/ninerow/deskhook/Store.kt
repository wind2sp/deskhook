package com.ninerow.deskhook

import android.content.Context
import org.json.JSONArray
import org.json.JSONObject
import java.io.File
import java.util.UUID

/** 짝지은 PC 하나. */
data class PcInfo(
    val id: String,
    val name: String,
    val host: String,
    val port: Int,
    val token: String,
    val lastSeen: Long = 0,
    /** 토큰이 거절됨(401) → 다시 짝짓기 필요. */
    val needsPair: Boolean = false,
) {
    fun toJson(): JSONObject = JSONObject()
        .put("id", id).put("name", name).put("host", host).put("port", port)
        .put("token", token).put("last_seen", lastSeen).put("needs_pair", needsPair)

    fun baseUrl(): String = "http://${hostForUrl()}:$port"
    fun wsUrl(): String = "ws://${hostForUrl()}:$port/ws?token=" + java.net.URLEncoder.encode(token, "UTF-8")
    private fun hostForUrl() = if (host.contains(':')) "[$host]" else host

    companion object {
        fun from(o: JSONObject) = PcInfo(
            id = o.optString("id"),
            name = o.optString("name"),
            host = o.optString("host"),
            port = o.optInt("port", PORT),
            token = o.optString("token"),
            lastSeen = o.optLong("last_seen", 0),
            needsPair = o.optBoolean("needs_pair", false),
        )
    }
}

/**
 * 폰이 원본으로 들고 있는 무리 상태(MULTI_PC.md 4장)를 파일 하나(files/state.json)에 저장한다.
 * 설정(버전 포함), PC 목록·토큰, 문자 기록(200건·설정 일수), 파일 기록(100건), 마지막 클립보드.
 * 모든 읽기·쓰기는 이 객체의 잠금 안에서 한다.
 */
object Store {
    private lateinit var file: File
    private var loaded = false

    var phoneId: String = ""
        private set
    var group: String = ""
        private set
    private var seq: Long = 0
    /** 파일에 적어 둔 순번 상한. 순번은 1000개씩 미리 잡아 두어 메시지마다 저장하지 않는다. */
    private var seqReserved: Long = 0
    private val pcs = LinkedHashMap<String, PcInfo>()
    private var settings: JSONObject = Proto.defaultSettings()
    private var settingsVer: Int = 0
    private var smsLog = JSONArray()
    private var fileLog = JSONArray()
    private var clip: JSONObject? = null

    @Synchronized
    fun init(ctx: Context) {
        if (loaded) return
        file = File(ctx.applicationContext.filesDir, "state.json")
        try {
            if (file.exists()) {
                val o = JSONObject(file.readText())
                phoneId = o.optString("phone_id")
                group = o.optString("group")
                seq = o.optLong("seq", 0)
                seqReserved = seq
                o.optJSONArray("pcs")?.let { a ->
                    for (i in 0 until a.length()) a.optJSONObject(i)?.let { pc ->
                        val p = PcInfo.from(pc)
                        if (p.id.isNotEmpty()) pcs[p.id] = p
                    }
                }
                settings = Proto.mergeSettings(Proto.defaultSettings(), o.optJSONObject("settings"))
                settingsVer = o.optInt("settings_ver", 0)
                smsLog = o.optJSONArray("sms_log") ?: JSONArray()
                fileLog = o.optJSONArray("file_log") ?: JSONArray()
                clip = o.optJSONObject("clip")
            }
        } catch (e: Exception) {
            // 깨진 파일은 처음부터 다시 시작(PC 목록은 다시 짝지어야 함)
        }
        if (phoneId.isEmpty()) phoneId = "ph" + UUID.randomUUID().toString().replace("-", "").take(10)
        if (seq < 1) seq = System.currentTimeMillis() / 1000 // 다시 깔아도 예전 id와 겹치지 않게
        seqReserved = seq + 1000
        loaded = true
        save()
    }

    private fun save() {
        val o = JSONObject()
            .put("phone_id", phoneId).put("group", group).put("seq", seqReserved)
            .put("pcs", JSONArray().apply { pcs.values.forEach { put(it.toJson()) } })
            .put("settings", settings).put("settings_ver", settingsVer)
            .put("sms_log", smsLog).put("file_log", fileLog)
            .put("clip", clip ?: JSONObject.NULL)
        val tmp = File(file.parentFile, file.name + ".tmp")
        try {
            tmp.writeText(o.toString())
            if (!tmp.renameTo(file)) {
                file.delete()
                tmp.renameTo(file)
            }
        } catch (e: Exception) {
            // 저장 실패는 다음 변경 때 다시 시도
        }
    }

    // ---------------------------------------------------------------- 순번·무리
    @Synchronized
    fun nextSeq(): Long {
        seq += 1
        if (seq >= seqReserved) {
            seqReserved = seq + 1000
            save()
        }
        return seq
    }

    /** 처음 짝지을 때 무리 id를 만든다. */
    @Synchronized
    fun ensureGroup(): String {
        if (group.isEmpty()) {
            group = "g" + UUID.randomUUID().toString().replace("-", "").take(12)
            save()
        }
        return group
    }

    // ---------------------------------------------------------------- PC 목록
    @Synchronized
    fun pcs(): List<PcInfo> = pcs.values.toList()

    @Synchronized
    fun pc(id: String): PcInfo? = pcs[id]

    @Synchronized
    fun hasPcs(): Boolean = pcs.isNotEmpty()

    @Synchronized
    fun putPc(p: PcInfo) {
        pcs[p.id] = p
        save()
    }

    @Synchronized
    fun removePc(id: String): PcInfo? {
        val p = pcs.remove(id)
        save()
        return p
    }

    @Synchronized
    fun touchPc(id: String, now: Long) {
        pcs[id]?.let { pcs[id] = it.copy(lastSeen = now, needsPair = false); save() }
    }

    @Synchronized
    fun markNeedsPair(id: String) {
        pcs[id]?.let { pcs[id] = it.copy(needsPair = true); save() }
    }

    // ---------------------------------------------------------------- 설정
    @Synchronized
    fun settings(): JSONObject = JSONObject(settings.toString())

    @Synchronized
    fun settingsVer(): Int = settingsVer

    /** settings_set을 반영하고 새 버전을 돌려준다. */
    @Synchronized
    fun applySettings(patch: JSONObject?): Pair<JSONObject, Int> {
        settings = Proto.mergeSettings(settings, patch)
        settingsVer += 1
        smsLog = Proto.trimLog(smsLog, SMS_LOG_MAX, smsMaxAge(), System.currentTimeMillis())
        save()
        return settings() to settingsVer
    }

    fun mutedPkgs(): Set<String> {
        val a = settings().optJSONArray("muted_pkgs") ?: return emptySet()
        return (0 until a.length()).map { a.optString(it) }.toSet()
    }

    private fun smsMaxAge(): Long = settings.optInt("sms_log_days", 30).toLong() * DAY_MS

    // ---------------------------------------------------------------- 기록
    @Synchronized
    fun smsLog(): JSONArray = JSONArray(smsLog.toString())

    @Synchronized
    fun hasSms(id: String): Boolean = (0 until smsLog.length()).any { smsLog.optJSONObject(it)?.optString("id") == id }

    @Synchronized
    fun putSms(entry: JSONObject) {
        smsLog = Proto.upsertLog(smsLog, entry, SMS_LOG_MAX, smsMaxAge(), System.currentTimeMillis())
        save()
    }

    @Synchronized
    fun fileLog(): JSONArray = JSONArray(fileLog.toString())

    @Synchronized
    fun putFile(entry: JSONObject) {
        fileLog = Proto.upsertLog(fileLog, entry, FILE_LOG_MAX, null, System.currentTimeMillis())
        save()
    }

    // ---------------------------------------------------------------- 클립보드
    @Synchronized
    fun clip(): JSONObject? = clip?.let { JSONObject(it.toString()) }

    @Synchronized
    fun setClip(id: String, text: String, origin: String) {
        clip = JSONObject().put("id", id).put("text", text).put("origin", origin)
        save()
    }
}
