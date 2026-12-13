package com.ninerow.deskhook

import org.json.JSONObject

/** 6자리 코드로 PC와 짝짓기(POST /pair), IP로 PC 확인(GET /). */
object Pairing {
    sealed class Result {
        data class Ok(val pc: PcInfo) : Result()
        object WrongCode : Result()
        data class Locked(val waitSec: Int) : Result()
        object Unreachable : Result()
        data class Failed(val code: Int) : Result()
    }

    /** "192.168.0.10" 또는 "192.168.0.10:47800" → (host, port). 형식이 틀리면 null. */
    fun parseAddress(s: String): Pair<String, Int>? {
        val t = s.trim().removePrefix("http://").trimEnd('/')
        if (t.isEmpty()) return null
        val host: String
        val port: Int
        val i = t.lastIndexOf(':')
        if (i > 0 && t.count { it == ':' } == 1) {
            host = t.substring(0, i)
            port = t.substring(i + 1).toIntOrNull() ?: return null
        } else {
            host = t
            port = PORT
        }
        if (port !in 1..65535) return null
        if (!host.matches(Regex("^[A-Za-z0-9.\\-:]+$"))) return null
        return host to port
    }

    /** IP로 넣은 PC가 우리 PC인지 확인. */
    fun probe(host: String, port: Int): Discovery.Found? {
        val probe = PcInfo("", "", host, port, "")
        val r = Net.getJson(probe.baseUrl() + "/")
        val b = r.body ?: return null
        if (r.code != 200 || b.optInt("pb") != 1) return null
        return Discovery.Found(b.optString("id").ifEmpty { host }, b.optString("name").ifEmpty { host }, host, port)
    }

    fun pair(found: Discovery.Found, code: String): Result {
        val base = PcInfo("", "", found.host, found.port, "").baseUrl()
        val body = JSONObject()
            .put("code", code.trim())
            .put("name", Hub.phoneName())
            .put("phone_id", Store.phoneId)
            .put("group", Store.ensureGroup())
        val r = Net.postJson("$base/pair", body)
        return when (r.code) {
            200 -> {
                val b = r.body ?: return Result.Failed(200)
                val token = b.optString("token")
                if (token.isEmpty()) return Result.Failed(200)
                val id = b.optString("pc_id").ifEmpty { found.id }
                val pc = PcInfo(id, b.optString("pc_name").ifEmpty { found.name }, found.host, found.port, token,
                    lastSeen = System.currentTimeMillis())
                Hub.addPc(pc)
                Result.Ok(pc)
            }
            403 -> Result.WrongCode
            429 -> Result.Locked(r.body?.optInt("wait", 60) ?: 60)
            -1 -> Result.Unreachable
            else -> Result.Failed(r.code)
        }
    }
}
