package com.ninerow.deskhook

import org.json.JSONArray
import org.json.JSONObject
import java.security.MessageDigest

/*
 * 통신 규약(docs/PROTOCOL.md)에 맞춘 순수 로직 모음.
 * 안드로이드 API를 쓰지 않아 JVM 단위 시험에서 그대로 돌릴 수 있다.
 */

const val PORT = 47800
const val UDP_PORT = 47801
/** 이 길이(UTF-8 바이트)를 넘는 클립보드 글자는 보내지 않는다. */
const val CLIP_MAX = 1024 * 1024
/** 모든 PC가 이 시간보다 오래 쉬고 있으면 active_pc = ""(모든 PC). */
const val IDLE_LIMIT_MS = 120_000L
const val SMS_LOG_MAX = 200
const val FILE_LOG_MAX = 100
const val DAY_MS = 24L * 60 * 60 * 1000

object Proto {
    /** 무리 설정 기본값. */
    fun defaultSettings(): JSONObject = JSONObject()
        .put("clip_share", true)
        .put("toast", true)
        .put("dismiss_on_phone", false)
        .put("show_sensitive", false)
        .put("muted_pkgs", JSONArray())
        .put("sms_log_days", 30)

    /** 메시지 한 개를 만든다. msg("clip", "id" to "a", "text" to "b") */
    fun msg(t: String, vararg fields: Pair<String, Any?>): JSONObject {
        val o = JSONObject().put("t", t)
        for ((k, v) in fields) o.put(k, v ?: JSONObject.NULL)
        return o
    }

    /** 받은 글을 JSON 객체로. 깨졌거나 객체가 아니거나 t가 없으면 null. */
    fun parse(text: String): JSONObject? = try {
        val o = JSONObject(text)
        if (o.optString("t").isEmpty()) null else o
    } catch (e: Exception) {
        null
    }

    /**
     * settings_set 반영: 지금 설정에 바뀐 키만 덮어쓴다(마지막에 쓴 쪽이 이김).
     * 알고 있는 키는 형식을 확인하고, 형식이 틀린 값은 버린다. 모르는 키는 앞으로를 위해 그대로 둔다.
     */
    fun mergeSettings(cur: JSONObject, patch: JSONObject?): JSONObject {
        val out = JSONObject(cur.toString())
        if (patch == null) return out
        val it = patch.keys()
        while (it.hasNext()) {
            val k = it.next()
            val v = patch.opt(k)
            when (k) {
                "clip_share", "toast", "dismiss_on_phone", "show_sensitive" -> if (v is Boolean) out.put(k, v)
                "muted_pkgs" -> if (v is JSONArray) {
                    val clean = JSONArray()
                    val seen = HashSet<String>()
                    for (i in 0 until v.length()) {
                        val s = v.optString(i, "").trim()
                        if (s.isNotEmpty() && seen.add(s)) clean.put(s)
                    }
                    out.put(k, clean)
                }
                "sms_log_days" -> if (v is Number) out.put(k, v.toInt().coerceIn(1, 3650))
                else -> if (v != null && v != JSONObject.NULL) out.put(k, v)
            }
        }
        return out
    }

    /**
     * 기록(문자·파일) 목록에 항목을 넣거나 같은 id를 갈아끼운다.
     * maxAgeMs가 있으면 time이 그보다 오래된 항목을 지우고, 마지막 max개만 남긴다.
     */
    fun upsertLog(list: JSONArray, entry: JSONObject, max: Int, maxAgeMs: Long?, now: Long): JSONArray {
        val id = entry.optString("id")
        val items = ArrayList<JSONObject>()
        for (i in 0 until list.length()) {
            val e = list.optJSONObject(i) ?: continue
            if (e.optString("id") == id) continue
            items.add(e)
        }
        items.add(entry)
        val kept = if (maxAgeMs != null) items.filter { now - it.optLong("time", now) <= maxAgeMs } else items
        val out = JSONArray()
        for (e in kept.takeLast(max)) out.put(e)
        return out
    }

    /** 오래된 기록만 정리(설정의 보관 일수가 줄었을 때 등). */
    fun trimLog(list: JSONArray, max: Int, maxAgeMs: Long?, now: Long): JSONArray {
        val items = ArrayList<JSONObject>()
        for (i in 0 until list.length()) list.optJSONObject(i)?.let { items.add(it) }
        val kept = if (maxAgeMs != null) items.filter { now - it.optLong("time", now) <= maxAgeMs } else items
        val out = JSONArray()
        for (e in kept.takeLast(max)) out.put(e)
        return out
    }

    fun utf8Len(s: String): Int = s.toByteArray(Charsets.UTF_8).size
}

/** 내용 해시(SHA-1 hex). PC 쪽 state.text_hash와 같은 값. */
fun textHash(s: String): String {
    val d = MessageDigest.getInstance("SHA-1").digest(s.toByteArray(Charsets.UTF_8))
    val sb = StringBuilder(d.size * 2)
    for (b in d) sb.append(String.format("%02x", b))
    return sb.toString()
}

/**
 * 클립보드 되돌기 막기(PROTOCOL.md "클립보드 되돌기 막기").
 * 마지막으로 본 id 50개와 마지막 내용 해시를 기억해 같은 것은 버린다.
 */
class ClipDedupe(private val cap: Int = 50) {
    private val seen = ArrayDeque<String>()
    var lastHash: String = ""
        private set

    @Synchronized
    fun hasSeen(id: String): Boolean = id in seen

    @Synchronized
    fun remember(id: String) {
        if (id.isEmpty() || id in seen) return
        seen.addLast(id)
        while (seen.size > cap) seen.removeFirst()
    }

    /** PC에서 온 clip을 받아들일지. id를 처음 보고 내용이 직전과 다를 때만 true. id는 늘 기억한다. */
    @Synchronized
    fun acceptIncoming(id: String?, text: String): Boolean {
        if (text.isEmpty() || Proto.utf8Len(text) > CLIP_MAX) return false
        if (!id.isNullOrEmpty()) {
            if (id in seen) return false
            remember(id)
        }
        val h = textHash(text)
        if (h == lastHash) return false
        lastHash = h
        return true
    }

    /** 폰에서 새로 보낼 글자인지. 비었거나 너무 길거나 직전과 같으면 false. */
    @Synchronized
    fun acceptLocal(text: String): Boolean {
        if (text.isEmpty() || Proto.utf8Len(text) > CLIP_MAX) return false
        val h = textHash(text)
        if (h == lastHash) return false
        lastHash = h
        return true
    }

    /** 저장해 둔 마지막 클립보드로 시작할 때. */
    @Synchronized
    fun restore(id: String?, text: String?) {
        if (!id.isNullOrEmpty()) remember(id)
        if (!text.isNullOrEmpty()) lastHash = textHash(text)
    }
}

/**
 * "지금 쓰는 PC" 고르기(PROTOCOL.md).
 * presence가 온 PC 중 잠기지 않았고 쉰 시간이 가장 짧은 PC. 그 값이 120초를 넘으면 ""(모두).
 * 쉰 시간은 presence를 받은 뒤 흐른 시간만큼 늘어난 것으로 본다.
 */
class ActivePicker(private val limitMs: Long = IDLE_LIMIT_MS) {
    private data class P(val idleMs: Long, val locked: Boolean, val at: Long)

    private val map = HashMap<String, P>()

    @Synchronized
    fun update(pcId: String, idleMs: Long, locked: Boolean, now: Long) {
        map[pcId] = P(idleMs.coerceAtLeast(0), locked, now)
    }

    @Synchronized
    fun remove(pcId: String) {
        map.remove(pcId)
    }

    @Synchronized
    fun pick(now: Long, online: Set<String>): String {
        var best: String? = null
        var bestIdle = Long.MAX_VALUE
        for ((id, p) in map) {
            if (id !in online || p.locked) continue
            val idle = p.idleMs + (now - p.at).coerceAtLeast(0)
            if (idle < bestIdle) {
                bestIdle = idle
                best = id
            }
        }
        return if (best == null || bestIdle > limitMs) "" else best
    }
}
