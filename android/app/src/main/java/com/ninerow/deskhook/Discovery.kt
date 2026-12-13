package com.ninerow.deskhook

import android.content.Context
import android.net.wifi.WifiManager
import org.json.JSONObject
import java.net.DatagramPacket
import java.net.DatagramSocket
import java.net.Inet4Address
import java.net.InetAddress
import java.net.NetworkInterface
import java.net.SocketTimeoutException

/**
 * PC 찾기: UDP 브로드캐스트 "PB?"를 255.255.255.255:47801과 각 서브넷 브로드캐스트 주소로 보내고
 * 2초 동안 {"pb":1,"name","port","id"} 회신을 모은다.
 */
object Discovery {
    data class Found(val id: String, val name: String, val host: String, val port: Int)

    fun scan(ctx: Context, waitMs: Long = 2000): List<Found> {
        val found = LinkedHashMap<String, Found>()
        val wm = ctx.applicationContext.getSystemService(WifiManager::class.java)
        val lock = try {
            wm?.createMulticastLock("pb-discovery")?.apply { setReferenceCounted(false); acquire() }
        } catch (e: Exception) {
            null
        }
        try {
            DatagramSocket(null).use { s ->
                s.reuseAddress = true
                Net.wifi?.let { try { it.bindSocket(s) } catch (_: Exception) {} }
                s.bind(null)
                s.broadcast = true
                val data = "PB?".toByteArray()
                for (addr in targets()) {
                    try {
                        s.send(DatagramPacket(data, data.size, addr, UDP_PORT))
                    } catch (_: Exception) {
                        // 그 주소로는 보낼 수 없음(다른 망)
                    }
                }
                val buf = ByteArray(2048)
                val end = System.currentTimeMillis() + waitMs
                while (true) {
                    val left = end - System.currentTimeMillis()
                    if (left <= 0) break
                    s.soTimeout = left.toInt().coerceAtLeast(1)
                    val p = DatagramPacket(buf, buf.size)
                    try {
                        s.receive(p)
                    } catch (e: SocketTimeoutException) {
                        break
                    }
                    parse(String(p.data, 0, p.length, Charsets.UTF_8), p.address)?.let { found[it.id] = it }
                }
            }
        } catch (e: Exception) {
            // 소켓을 열 수 없음(비행기 모드 등) → 지금까지 찾은 것만
        } finally {
            try { lock?.release() } catch (_: Exception) {}
        }
        return found.values.toList()
    }

    /** 회신 한 개 해석. 우리 PC가 아니면 null. */
    fun parse(text: String, from: InetAddress): Found? = try {
        val o = JSONObject(text)
        if (o.optInt("pb") != 1) null
        else {
            val host = from.hostAddress ?: ""
            val id = o.optString("id").ifEmpty { host }
            Found(id, o.optString("name").ifEmpty { host }, host, o.optInt("port", PORT))
        }
    } catch (e: Exception) {
        null
    }

    private fun targets(): List<InetAddress> {
        val out = LinkedHashSet<InetAddress>()
        out.add(InetAddress.getByName("255.255.255.255"))
        try {
            for (ni in NetworkInterface.getNetworkInterfaces()) {
                if (!ni.isUp || ni.isLoopback) continue
                for (ia in ni.interfaceAddresses) {
                    if (ia.address is Inet4Address) ia.broadcast?.let { out.add(it) }
                }
            }
        } catch (e: Exception) {
            // 목록을 못 얻으면 255.255.255.255만
        }
        return out.toList()
    }
}
