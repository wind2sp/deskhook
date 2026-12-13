package com.ninerow.deskhook

import okhttp3.Request
import okhttp3.Response
import okhttp3.WebSocket
import okhttp3.WebSocketListener
import org.json.JSONObject
import java.util.concurrent.ScheduledExecutorService
import java.util.concurrent.ScheduledFuture
import java.util.concurrent.TimeUnit

/**
 * PC 하나와의 WebSocket 연결. 끊기면 2초부터 두 배씩 최대 30초 간격으로 다시 붙는다.
 * 토큰이 거절(401)되면 "다시 짝짓기 필요"로 표시하고 멈춘다.
 */
class PcLink(
    val pcId: String,
    private val timer: ScheduledExecutorService,
    private val events: Events,
) {
    interface Events {
        fun onOpen(link: PcLink)
        fun onMessage(link: PcLink, msg: JSONObject)
        fun onClosed(link: PcLink)
        fun onUnauthorized(link: PcLink)
    }

    @Volatile
    var online = false
        private set
    private var ws: WebSocket? = null
    /** 지금 소켓의 세대. 예전 소켓에서 늦게 온 알림은 무시한다. */
    private var gen = 0
    private var backoffMs = 2_000L
    private var retry: ScheduledFuture<*>? = null
    private var stopped = true

    @Synchronized
    fun start() {
        if (!stopped) return
        stopped = false
        backoffMs = 2_000L
        connect()
    }

    fun stop() {
        val old: WebSocket?
        val wasOnline: Boolean
        synchronized(this) {
            stopped = true
            retry?.cancel(false)
            retry = null
            gen++
            old = ws
            ws = null
            wasOnline = online
            online = false
        }
        old?.close(1000, null)
        if (wasOnline) events.onClosed(this)   // 잠금 밖에서 알린다(서로 다른 연결끼리 잠금이 엉키지 않게)
    }

    /** 네트워크가 바뀌었을 때: 끊겨 있으면 기다리지 말고 바로 다시 시도. */
    @Synchronized
    fun kick() {
        if (stopped || online) return
        retry?.cancel(false)
        retry = null
        backoffMs = 2_000L
        connect()
    }

    fun send(msg: JSONObject): Boolean {
        val w = synchronized(this) { if (online) ws else null } ?: return false
        return w.send(msg.toString())
    }

    @Synchronized
    private fun connect() {
        if (stopped) return
        val pc = Store.pc(pcId)
        if (pc == null || pc.needsPair) {
            stopped = true
            return
        }
        val my = ++gen
        val req = try {
            Request.Builder().url(pc.wsUrl()).build()
        } catch (e: Exception) {
            scheduleRetry(my)
            return
        }
        ws = Net.ws.newWebSocket(req, object : WebSocketListener() {
            override fun onOpen(webSocket: WebSocket, response: Response) {
                synchronized(this@PcLink) {
                    if (my != gen) { webSocket.close(1000, null); return }
                    online = true
                    backoffMs = 2_000L
                }
                events.onOpen(this@PcLink)
            }

            override fun onMessage(webSocket: WebSocket, text: String) {
                if (my != gen) return
                Proto.parse(text)?.let { events.onMessage(this@PcLink, it) }
            }

            override fun onClosing(webSocket: WebSocket, code: Int, reason: String) {
                webSocket.close(1000, null)
            }

            override fun onClosed(webSocket: WebSocket, code: Int, reason: String) {
                lost(my, false)
            }

            override fun onFailure(webSocket: WebSocket, t: Throwable, response: Response?) {
                lost(my, response?.code == 401)
            }
        })
    }

    private fun lost(my: Int, unauthorized: Boolean) {
        val wasOnline: Boolean
        synchronized(this) {
            if (my != gen) return
            wasOnline = online
            online = false
            ws = null
            if (unauthorized) {
                stopped = true
            } else {
                scheduleRetry(my)
            }
        }
        if (unauthorized) {
            Store.markNeedsPair(pcId)
            events.onUnauthorized(this)
        }
        if (wasOnline || unauthorized) events.onClosed(this)
    }

    @Synchronized
    private fun scheduleRetry(my: Int) {
        if (stopped) return
        val wait = backoffMs
        backoffMs = (backoffMs * 2).coerceAtMost(30_000L)
        retry?.cancel(false)
        retry = timer.schedule({
            synchronized(this) { if (my == gen && !online) connect() }
        }, wait, TimeUnit.MILLISECONDS)
    }
}
