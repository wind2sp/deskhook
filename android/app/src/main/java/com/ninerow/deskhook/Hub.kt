package com.ninerow.deskhook

import android.content.ClipData
import android.content.ClipboardManager
import android.content.Context
import android.os.Build
import android.os.Handler
import android.os.Looper
import android.provider.Settings
import org.json.JSONArray
import org.json.JSONObject
import java.util.concurrent.ConcurrentHashMap
import java.util.concurrent.CopyOnWriteArrayList
import java.util.concurrent.ExecutorService
import java.util.concurrent.Executors
import java.util.concurrent.ScheduledExecutorService
import java.util.concurrent.TimeUnit

/**
 * 폰 = 무리의 중심(허브). 짝지은 모든 PC에 동시에 연결하고(PcLink 하나씩),
 * 연결되면 스냅숏을 보내고, PC에서 온 것을 다른 PC에 전달하고, 지금 쓰는 PC를 정한다.
 * 상태의 원본은 Store에 있다.
 */
object Hub : PcLink.Events {
    lateinit var app: Context
        private set
    private var inited = false

    /** 오래 걸리는 일(파일·HTTP)용. */
    val io: ExecutorService = Executors.newCachedThreadPool()
    /** 재연결·지금 쓰는 PC 다시 계산용. */
    val timer: ScheduledExecutorService = Executors.newSingleThreadScheduledExecutor()

    private val links = ConcurrentHashMap<String, PcLink>()
    private val dedupe = ClipDedupe()
    private val picker = ActivePicker()
    private val activeLock = Any()
    private val main = Handler(Looper.getMainLooper())
    private val listeners = CopyOnWriteArrayList<() -> Unit>()

    @Volatile
    var activePc: String = ""
        private set
    @Volatile
    var running = false
        private set

    @Synchronized
    fun init(ctx: Context) {
        if (inited) return
        app = ctx.applicationContext
        Store.init(app)
        Net.watchWifi(app)
        Net.onWifiChanged = { kickAll() }
        Store.clip()?.let { dedupe.restore(it.optString("id"), it.optString("text")) }
        SmsSender.init(app)
        failInterruptedSms()
        Inbox.watch(app)
        timer.scheduleWithFixedDelay({ recomputeActive() }, 5, 5, TimeUnit.SECONDS)
        timer.scheduleWithFixedDelay({ io.execute { refindMovedPcs() } }, 60, 60, TimeUnit.SECONDS)
        inited = true
    }

    /** 앱이 꺼지며 보내지 못한 채 남은 'queued' 문자는 실패로 바꾼다. */
    private fun failInterruptedSms() {
        val log = Store.smsLog()
        for (i in 0 until log.length()) {
            val e = log.optJSONObject(i) ?: continue
            if (e.optString("state") == "queued") Store.putSms(e.put("state", "failed").put("err", "interrupted"))
        }
    }

    /**
     * 연결 안 된 PC가 있으면 1분마다 UDP로 다시 찾아, IP가 바뀐 PC(공유기 DHCP)는 새 주소로 고쳐 다시 붙는다.
     */
    private fun refindMovedPcs() {
        if (!running) return
        val offline = Store.pcs().filter { !it.needsPair && !isOnline(it.id) }
        if (offline.isEmpty()) return
        val found = Discovery.scan(app).associateBy { it.id }
        for (pc in offline) {
            val f = found[pc.id] ?: continue
            if (f.host != pc.host || f.port != pc.port) {
                Store.putPc(pc.copy(host = f.host, port = f.port))
                links[pc.id]?.kick()
                changed()
            }
        }
    }

    // ================================================================ 연결 관리
    fun start() {
        running = true
        for (pc in Store.pcs()) if (!pc.needsPair) linkFor(pc.id).start()
        changed()
    }

    fun stop() {
        running = false
        links.values.forEach { it.stop() }
        changed()
    }

    private fun linkFor(id: String): PcLink = links.getOrPut(id) { PcLink(id, timer, this) }

    fun kickAll() = links.values.forEach { it.kick() }

    /**
     * 앱 화면을 열었을 때: 끊긴 PC가 있으면 1분 차례를 기다리지 않고 바로 다시 붙어 보고, 주소가 바뀌었으면 찾아 고친다.
     * 서비스가 막 다시 켜지는 중일 수 있어 잠깐 뒤에 한다.
     */
    fun refindNow() {
        if (Store.pcs().none { !it.needsPair && !isOnline(it.id) }) return
        timer.schedule({
            kickAll()
            io.execute { refindMovedPcs() }
        }, 500, TimeUnit.MILLISECONDS)
    }

    /** 문자·연락처 권한을 막 받았을 때 연결된 PC 모두에 기록을 다시 보낸다. */
    fun resendInbox() {
        for (l in links.values) if (l.online) io.execute { Inbox.sendAll(l) { stamp(it) } }
    }

    fun isOnline(id: String): Boolean = links[id]?.online == true

    fun onlineIds(): Set<String> = links.filterValues { it.online }.keys.toSet()

    /** 새로 짝지었거나 다시 짝지은 PC. */
    fun addPc(pc: PcInfo) {
        Store.putPc(pc.copy(needsPair = false))
        links.remove(pc.id)?.stop()
        if (running) linkFor(pc.id).start()
        broadcastPeers()
        changed()
    }

    /** PC를 무리에서 뺀다. 연결돼 있으면 그 PC에 unpaired를 보내 토큰을 지우게 한다. */
    fun removePc(id: String) {
        val l = links.remove(id)
        if (l != null) {
            l.send(stamp(Proto.msg("unpaired")))
            l.stop()
        }
        Store.removePc(id)
        picker.remove(id)
        broadcastPeers()
        recomputeActive()
        changed()
    }

    // ================================================================ 보내기
    /** 폰이 만든 메시지에 from·seq를 붙인다. */
    private fun stamp(m: JSONObject, seq: Long = Store.nextSeq()): JSONObject =
        m.put("from", Store.phoneId).put("seq", seq)

    /** 연결된 모든 PC에 보낸다(except는 빼고). 보낸 PC 수를 돌려준다. */
    fun broadcast(m: JSONObject, except: String? = null): Int {
        if (!m.has("seq")) stamp(m)
        var n = 0
        for ((id, l) in links) if (id != except && l.send(m)) n++
        return n
    }

    private fun peers(): JSONArray {
        val a = JSONArray()
        for (pc in Store.pcs()) a.put(
            JSONObject().put("id", pc.id).put("name", pc.name)
                .put("online", isOnline(pc.id)).put("last_seen", pc.lastSeen)
        )
        return a
    }

    private fun broadcastPeers(except: String? = null) {
        broadcast(Proto.msg("peers", "peers" to peers()), except)
    }

    private fun snapshot(): JSONObject {
        val s = Store.settings()
        val ver = Store.settingsVer()
        val files = Store.fileLog()
        return Proto.msg(
            "snapshot",
            "notifs" to NotifListener.currentList(),
            "clip" to (Store.clip() ?: JSONObject.NULL),
            "sms_log" to Store.smsLog(),
            "settings" to s,
            "ver" to ver,
            "peers" to peers(),
            "active_pc" to activePc,
            "files_log" to files,
            "file_log" to files,   // PC 쪽 state.py가 읽는 이름
        )
    }

    private fun hello(): JSONObject =
        Proto.msg("hello", "name" to phoneName(), "model" to Build.MODEL, "app_version" to BuildConfig.VERSION_NAME)

    fun phoneName(): String = Settings.Global.getString(app.contentResolver, "device_name") ?: Build.MODEL

    // ================================================================ PC 연결 알림
    override fun onOpen(link: PcLink) {
        Store.touchPc(link.pcId, System.currentTimeMillis())
        link.send(stamp(hello()))
        link.send(stamp(snapshot()))
        io.execute { Inbox.sendAll(link) { stamp(it) } }
        Store.pc(link.pcId)?.let { pc -> io.execute { AppUpdate.check(pc) } }
        broadcastPeers(except = link.pcId)
        changed()
    }

    override fun onClosed(link: PcLink) {
        if (Store.pc(link.pcId) != null) Store.touchPc(link.pcId, System.currentTimeMillis())
        picker.remove(link.pcId)
        broadcastPeers()
        recomputeActive()
        changed()
    }

    override fun onUnauthorized(link: PcLink) {
        changed()
    }

    override fun onMessage(link: PcLink, msg: JSONObject) {
        val pcId = link.pcId
        when (msg.optString("t")) {
            "ping" -> link.send(stamp(Proto.msg("pong")))
            "pong" -> Unit
            "clip" -> onPcClip(pcId, msg)
            "notif_dismiss" -> onNotifDismiss(msg.optString("key"))
            "sms_send" -> onSmsSend(pcId, msg)
            "file_offer" -> Store.pc(pcId)?.let { pc ->
                io.execute { if (msg.optBoolean("clip")) Transfer.downloadClip(app, pc, msg) else Transfer.download(app, pc, msg) }
            }
            "settings_set" -> {
                val (s, ver) = Store.applySettings(msg.optJSONObject("settings"))
                broadcast(Proto.msg("settings", "settings" to s, "ver" to ver))
                changed()
            }
            "presence" -> {
                picker.update(pcId, msg.optLong("idle_ms", 0), msg.optBoolean("locked", false), System.currentTimeMillis())
                recomputeActive()
            }
            "unpair_pc" -> {
                val id = msg.optString("id")
                if (id.isNotEmpty() && Store.pc(id) != null) removePc(id)
            }
        }
    }

    // ================================================================ 클립보드
    enum class ClipResult { SENT, NO_PC, SAME, TOO_LONG, EMPTY, OFF, IMAGE_SENDING, IMAGE_TOO_BIG, IMAGE_FAILED }

    /** 클립보드 사진 한 장의 최대 크기. */
    const val CLIP_IMAGE_MAX = 30L * 1024 * 1024

    /** 마지막으로 PC에서 받아 폰 클립보드에 넣은 사진(타일로 다시 PC에 되돌려 보내지 않게). */
    @Volatile
    private var lastPcImage = ""

    fun isFromPc(uri: android.net.Uri?): Boolean = uri != null && uri.toString() == lastPcImage

    /**
     * 폰에서 복사한 사진(앱 폴더에 복사해 둔 파일 f)을 지금 쓰는 PC로 — 정해지지 않았으면 연결된 모든 PC로.
     * PC는 받은 사진을 자기 클립보드에 넣는다(POST /upload?clip=1). 다 보내면 f를 지운다.
     */
    fun sendClipImage(f: java.io.File): ClipResult {
        if (!Store.settings().optBoolean("clip_share", true)) { f.delete(); return ClipResult.OFF }
        val online = onlineIds()
        if (online.isEmpty()) { f.delete(); return ClipResult.NO_PC }
        val active = Store.pc(activePc)?.takeIf { it.id in online }
        val targets = if (active != null) listOf(active) else online.mapNotNull { Store.pc(it) }
        io.execute {
            val item = Transfer.Item(android.net.Uri.fromFile(f), f.name, f.length())
            var ok = 0
            for (pc in targets) if (Transfer.upload(app, pc, item, clip = true)) ok++
            f.delete()
            main.post {
                android.widget.Toast.makeText(app,
                    if (ok > 0) R.string.clip_image_sent else R.string.clip_image_failed,
                    android.widget.Toast.LENGTH_SHORT).show()
            }
        }
        return ClipResult.IMAGE_SENDING
    }

    /** PC에서 복사한 사진(files/clip/ 안의 파일)을 폰 클립보드에. 뒤에 있어도 쓰기는 된다. */
    fun setPhoneClipImage(f: java.io.File, pcName: String) {
        val uri = ClipProvider.uriFor(app, f)
        main.post {
            val st = android.app.ActivityManager.RunningAppProcessInfo()
            android.app.ActivityManager.getMyMemoryState(st)
            val front = st.importance <= android.app.ActivityManager.RunningAppProcessInfo.IMPORTANCE_FOREGROUND
            putImageClip(app, uri)
            if (!front) Notify.pcClipImage(app, pcName, uri)
        }
    }

    fun putImageClip(ctx: Context, uri: android.net.Uri): Boolean = try {
        val clip = ClipData(app.getString(R.string.app_name), arrayOf(ClipProvider.mimeOf(uri.lastPathSegment ?: "")),
            ClipData.Item(uri))
        ctx.getSystemService(ClipboardManager::class.java)?.setPrimaryClip(clip)
        lastPcImage = uri.toString()
        true
    } catch (e: Exception) {
        android.util.Log.w("Deskhook", "image clip failed", e)
        false
    }

    /** 폰에서 복사한 글자(ClipActivity·공유하기)를 모든 PC에. */
    fun sendClipFromPhone(text: String): ClipResult {
        if (text.isEmpty()) return ClipResult.EMPTY
        if (Proto.utf8Len(text) > CLIP_MAX) return ClipResult.TOO_LONG
        if (!Store.settings().optBoolean("clip_share", true)) return ClipResult.OFF
        if (onlineIds().isEmpty()) return ClipResult.NO_PC
        if (!dedupe.acceptLocal(text)) return ClipResult.SAME
        val seq = Store.nextSeq()
        val id = "${Store.phoneId}-$seq"
        dedupe.remember(id)
        Store.setClip(id, text, Store.phoneId)
        broadcast(stamp(Proto.msg("clip", "id" to id, "text" to text, "origin" to Store.phoneId), seq))
        changed()
        return ClipResult.SENT
    }

    /** PC에서 복사함 → 폰 클립보드에 넣고 다른 PC에 전달(origin = 그 PC). */
    private fun onPcClip(pcId: String, m: JSONObject) {
        val text = m.optString("text")
        val id = m.optString("id").ifEmpty { "$pcId-${System.nanoTime()}" }
        val origin = m.optString("origin").ifEmpty { pcId }
        if (!Store.settings().optBoolean("clip_share", true)) {
            dedupe.remember(id)
            return
        }
        if (!dedupe.acceptIncoming(id, text)) return
        Store.setClip(id, text, origin)
        setPhoneClipboard(text, Store.pc(origin)?.name ?: Store.pc(pcId)?.name ?: "PC")
        broadcast(Proto.msg("clip", "id" to id, "text" to text, "origin" to origin), except = origin)
        changed()
    }

    /**
     * 폰 클립보드에 쓰기. 안드로이드 10+는 뒤에 있는 앱의 쓰기를 오류 없이 무시한다(가상 폰에서 확인).
     * 그래서 앱이 앞에 있으면 바로 쓰고, 아니면 알림을 띄워 누르면 넣게 한다(Notify.pcClip).
     */
    private fun setPhoneClipboard(text: String, pcName: String) {
        main.post {
            val st = android.app.ActivityManager.RunningAppProcessInfo()
            android.app.ActivityManager.getMyMemoryState(st)
            val front = st.importance <= android.app.ActivityManager.RunningAppProcessInfo.IMPORTANCE_FOREGROUND
            try {
                val cm = app.getSystemService(ClipboardManager::class.java)
                cm?.setPrimaryClip(ClipData.newPlainText(app.getString(R.string.app_name), text))
            } catch (e: Exception) {
                android.util.Log.w("Deskhook", "setPrimaryClip failed", e)
            }
            if (!front) Notify.pcClip(app, text, pcName)
        }
    }

    // ================================================================ 알림
    fun notifPosted(n: JSONObject) {
        if (onlineIds().isEmpty()) return     // 연결되면 스냅숏에 들어간다
        val m = JSONObject(n.toString()).put("t", "notif")
        broadcast(m)
    }

    fun notifRemoved(key: String) {
        if (onlineIds().isEmpty()) return
        broadcast(Proto.msg("notif_removed", "key" to key))
    }

    private fun onNotifDismiss(key: String) {
        if (key.isEmpty()) return
        broadcast(Proto.msg("notif_removed", "key" to key))
        if (Store.settings().optBoolean("dismiss_on_phone", false)) NotifListener.dismiss(key)
    }

    // ================================================================ 문자
    private fun onSmsSend(pcId: String, m: JSONObject) {
        val id = m.optString("id").ifEmpty { "$pcId-${System.nanoTime()}" }
        if (Store.hasSms(id)) return   // 다시 붙으며 또 온 같은 요청
        val entry = JSONObject()
            .put("id", id).put("to", m.optString("to").trim()).put("body", m.optString("body"))
            .put("time", System.currentTimeMillis()).put("state", "queued").put("by", pcId)
        smsUpdate(entry)
        SmsSender.enqueue(entry)
    }

    /** 문자 기록 갱신 → 저장 + 모든 PC에. SmsSender도 부른다. */
    fun smsUpdate(entry: JSONObject) {
        Store.putSms(entry)
        broadcast(Proto.msg("sms_log", "entry" to entry))
        changed()
    }

    // ================================================================ 파일 기록
    fun recordFile(entry: JSONObject) {
        Store.putFile(entry)
        broadcast(Proto.msg("file_log", "entry" to entry))
        changed()
    }

    // ================================================================ 지금 쓰는 PC
    fun recomputeActive() {
        synchronized(activeLock) {
            val now = picker.pick(System.currentTimeMillis(), onlineIds())
            if (now == activePc) return
            activePc = now
            broadcast(Proto.msg("active_pc", "id" to now))
        }
        changed()
    }

    // ================================================================ 화면에 알리기
    fun addListener(l: () -> Unit) = listeners.add(l)
    fun removeListener(l: () -> Unit) = listeners.remove(l)

    fun changed() {
        main.post {
            listeners.forEach { it() }
            BridgeService.refresh(app)
        }
    }
}
