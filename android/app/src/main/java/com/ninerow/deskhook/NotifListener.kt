package com.ninerow.deskhook

import android.app.Notification
import android.app.Person
import android.content.ComponentName
import android.content.Context
import android.provider.Settings
import android.provider.Telephony
import android.service.notification.NotificationListenerService
import android.service.notification.StatusBarNotification
import org.json.JSONArray
import org.json.JSONObject

/**
 * 폰에 오는 알림을 모든 PC에 보낸다(notif / notif_removed).
 * 빼는 것: 이 앱 자신의 알림, 계속 떠 있는 알림(음악·내비·진행 중 작업), 묶음 요약, 설정의 muted_pkgs, 내용 없는 알림.
 */
class NotifListener : NotificationListenerService() {

    companion object {
        @Volatile
        private var instance: NotifListener? = null

        private val PHONE_RE = Regex("^[+0-9][0-9 ()\\-]{2,}$")
        private const val TEXT_MAX = 4000

        fun connected(): Boolean = instance != null

        /** 지금 떠 있는 알림 목록(스냅숏용). 알림 접근이 없으면 빈 목록. */
        fun currentList(): JSONArray {
            val out = JSONArray()
            val svc = instance ?: return out
            try {
                svc.activeNotifications?.sortedBy { it.postTime }?.forEach { sbn ->
                    svc.toJson(sbn)?.let { out.put(it) }
                }
            } catch (e: Exception) {
                // 서비스가 막 끊긴 경우 등
            }
            return out
        }

        /** PC에서 닫은 알림을 폰에서도 지움(설정 dismiss_on_phone). */
        fun dismiss(key: String) {
            try {
                instance?.cancelNotification(key)
            } catch (e: Exception) {
                // 이미 없어진 알림
            }
        }

        /** 설정에서 알림 접근을 허용했는지. */
        fun permitted(ctx: Context): Boolean {
            val flat = Settings.Secure.getString(ctx.contentResolver, "enabled_notification_listeners") ?: return false
            val me = ComponentName(ctx, NotifListener::class.java)
            return flat.split(':').any { ComponentName.unflattenFromString(it) == me }
        }
    }

    override fun onListenerConnected() {
        Hub.init(applicationContext)
        instance = this
    }

    override fun onListenerDisconnected() {
        if (instance === this) instance = null
    }

    override fun onDestroy() {
        if (instance === this) instance = null
        super.onDestroy()
    }

    override fun onNotificationPosted(sbn: StatusBarNotification) {
        Hub.init(applicationContext)
        toJson(sbn)?.let { Hub.notifPosted(it) }
    }

    override fun onNotificationRemoved(sbn: StatusBarNotification) {
        if (sbn.packageName == packageName) return
        Hub.init(applicationContext)
        Hub.notifRemoved(sbn.key)
    }

    private fun skip(sbn: StatusBarNotification): Boolean {
        if (sbn.packageName == packageName) return true
        val n = sbn.notification
        if (sbn.isOngoing || n.flags and Notification.FLAG_FOREGROUND_SERVICE != 0) return true
        if (n.flags and Notification.FLAG_GROUP_SUMMARY != 0) return true
        return sbn.packageName in Store.mutedPkgs()
    }

    /** 알림 하나를 규약의 notif 필드로 바꾼다. 보내지 않을 알림이면 null. */
    fun toJson(sbn: StatusBarNotification): JSONObject? {
        if (skip(sbn)) return null
        val ex = sbn.notification.extras ?: return null
        val title = (ex.getCharSequence(Notification.EXTRA_TITLE_BIG) ?: ex.getCharSequence(Notification.EXTRA_TITLE))
            ?.toString()?.trim().orEmpty()
        var text = (ex.getCharSequence(Notification.EXTRA_BIG_TEXT) ?: ex.getCharSequence(Notification.EXTRA_TEXT))
            ?.toString()?.trim().orEmpty()
        if (text.isEmpty()) {
            ex.getCharSequenceArray(Notification.EXTRA_TEXT_LINES)?.let { lines ->
                text = lines.joinToString("\n") { it.toString() }.trim()
            }
        }
        if (title.isEmpty() && text.isEmpty()) return null
        if (text.length > TEXT_MAX) text = text.take(TEXT_MAX) + "…"

        val o = JSONObject()
            .put("key", sbn.key)
            .put("app", appLabel(sbn.packageName))
            .put("pkg", sbn.packageName)
            .put("title", title)
            .put("text", text)
            .put("time", sbn.postTime)
        smsFrom(sbn, title)?.let { o.put("sms_from", it) }
        return o
    }

    private val labels = HashMap<String, String>()

    private fun appLabel(pkg: String): String = synchronized(labels) {
        labels.getOrPut(pkg) {
            try {
                packageManager.getApplicationLabel(packageManager.getApplicationInfo(pkg, 0)).toString()
            } catch (e: Exception) {
                pkg
            }
        }
    }

    /** 기본 문자 앱의 알림이면 보낸 사람 번호를 찾아본다. 못 찾으면 null(필드를 빼고 보냄). */
    private fun smsFrom(sbn: StatusBarNotification, title: String): String? {
        val smsPkg = try { Telephony.Sms.getDefaultSmsPackage(this) } catch (e: Exception) { null }
        if (smsPkg == null || sbn.packageName != smsPkg) return null
        try {
            @Suppress("DEPRECATION")
            val people = sbn.notification.extras.getParcelableArrayList<Person>(Notification.EXTRA_PEOPLE_LIST)
            people?.forEach { p ->
                val uri = p.uri ?: return@forEach
                if (uri.startsWith("tel:")) return decodeTel(uri.removePrefix("tel:"))
            }
        } catch (e: Exception) {
            // 형식이 다른 알림
        }
        return if (PHONE_RE.matches(title)) title else null
    }

    private fun decodeTel(s: String): String = try { java.net.URLDecoder.decode(s, "UTF-8") } catch (e: Exception) { s }
}
