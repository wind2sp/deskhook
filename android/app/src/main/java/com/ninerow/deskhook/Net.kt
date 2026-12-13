package com.ninerow.deskhook

import android.content.Context
import android.net.ConnectivityManager
import android.net.Network
import android.net.NetworkCapabilities
import android.net.NetworkRequest
import okhttp3.MediaType.Companion.toMediaType
import okhttp3.OkHttpClient
import okhttp3.Request
import okhttp3.RequestBody.Companion.toRequestBody
import org.json.JSONObject
import java.net.InetAddress
import java.net.Socket
import java.util.concurrent.TimeUnit
import javax.net.SocketFactory

/**
 * 네트워크 공용 도구.
 * Wi-Fi에 인터넷이 없으면 안드로이드가 기본 경로를 모바일 데이터로 돌려 공유기 안 PC에 닿지 못할 수 있다.
 * 그래서 Wi-Fi 망을 따로 기억해 두고, 모든 소켓을 그 망에 묶는다(없으면 기본 망).
 */
object Net {
    @Volatile
    var wifi: Network? = null
        private set
    private var registered = false
    /** Wi-Fi가 새로 잡히면 부를 일(재연결 재촉). */
    @Volatile
    var onWifiChanged: (() -> Unit)? = null

    @Synchronized
    fun watchWifi(ctx: Context) {
        if (registered) return
        val cm = ctx.getSystemService(ConnectivityManager::class.java) ?: return
        val req = NetworkRequest.Builder().addTransportType(NetworkCapabilities.TRANSPORT_WIFI).build()
        try {
            cm.registerNetworkCallback(req, object : ConnectivityManager.NetworkCallback() {
                override fun onAvailable(network: Network) {
                    wifi = network
                    onWifiChanged?.invoke()
                }

                override fun onLost(network: Network) {
                    if (wifi == network) wifi = null
                }
            })
            registered = true
        } catch (e: Exception) {
            // 권한이 없거나 등록 실패 → 기본 망만 쓴다
        }
    }

    /** 지금 Wi-Fi 망에 묶어 소켓을 만드는 공장. */
    private object WifiSocketFactory : SocketFactory() {
        private fun f(): SocketFactory = wifi?.socketFactory ?: getDefault()
        override fun createSocket(): Socket = f().createSocket()
        override fun createSocket(host: String?, port: Int): Socket = f().createSocket(host, port)
        override fun createSocket(host: String?, port: Int, localHost: InetAddress?, localPort: Int): Socket =
            f().createSocket(host, port, localHost, localPort)
        override fun createSocket(host: InetAddress?, port: Int): Socket = f().createSocket(host, port)
        override fun createSocket(address: InetAddress?, port: Int, localAddress: InetAddress?, localPort: Int): Socket =
            f().createSocket(address, port, localAddress, localPort)
    }

    /** 짧은 HTTP 요청용(짝짓기·확인). */
    val http: OkHttpClient by lazy {
        OkHttpClient.Builder()
            .socketFactory(WifiSocketFactory)
            .connectTimeout(5, TimeUnit.SECONDS)
            .readTimeout(15, TimeUnit.SECONDS)
            .writeTimeout(15, TimeUnit.SECONDS)
            .retryOnConnectionFailure(false)
            .build()
    }

    /** 파일 주고받기용(읽기·쓰기 제한 넉넉히). */
    val bulk: OkHttpClient by lazy {
        http.newBuilder()
            .readTimeout(120, TimeUnit.SECONDS)
            .writeTimeout(120, TimeUnit.SECONDS)
            .build()
    }

    /** WebSocket용. 25초마다 ping 프레임을 보내고, 답이 없으면 끊긴 것으로 본다. */
    val ws: OkHttpClient by lazy {
        http.newBuilder()
            .readTimeout(0, TimeUnit.MILLISECONDS)
            .pingInterval(25, TimeUnit.SECONDS)
            .build()
    }

    private val JSON = "application/json; charset=utf-8".toMediaType()

    class HttpResult(val code: Int, val body: JSONObject?)

    /** JSON POST. 연결 실패는 code = -1. */
    fun postJson(url: String, body: JSONObject): HttpResult = try {
        val req = Request.Builder().url(url).post(body.toString().toRequestBody(JSON)).build()
        http.newCall(req).execute().use { r ->
            val text = r.body?.string().orEmpty()
            HttpResult(r.code, try { JSONObject(text) } catch (e: Exception) { null })
        }
    } catch (e: Exception) {
        HttpResult(-1, null)
    }

    fun getJson(url: String): HttpResult = try {
        http.newCall(Request.Builder().url(url).get().build()).execute().use { r ->
            val text = r.body?.string().orEmpty()
            HttpResult(r.code, try { JSONObject(text) } catch (e: Exception) { null })
        }
    } catch (e: Exception) {
        HttpResult(-1, null)
    }
}
