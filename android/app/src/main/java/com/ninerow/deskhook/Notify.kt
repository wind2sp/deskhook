package com.ninerow.deskhook

import android.app.Notification
import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.PendingIntent
import android.content.Context
import android.content.Intent
import android.net.Uri

/** 이 앱이 띄우는 알림(고정 알림·파일 받음·파일 보냄). */
object Notify {
    const val CH_SERVICE = "bridge"
    const val CH_FILES = "files"
    const val CH_CLIP = "pc_clip"
    const val ID_SERVICE = 1
    const val ID_CLIP = 50
    const val ID_UPDATE = 51
    private var nextId = 100

    fun channels(ctx: Context) {
        val nm = ctx.getSystemService(NotificationManager::class.java) ?: return
        nm.deleteNotificationChannel("clip")     // 0.1.1 개발 중 잠깐 쓴 이름
        nm.createNotificationChannel(
            NotificationChannel(CH_SERVICE, ctx.getString(R.string.ch_service), NotificationManager.IMPORTANCE_LOW).apply {
                setShowBadge(false)
            }
        )
        nm.createNotificationChannel(
            NotificationChannel(CH_FILES, ctx.getString(R.string.ch_files), NotificationManager.IMPORTANCE_DEFAULT)
        )
        nm.createNotificationChannel(
            // 소리·진동 없이, 다만 '조용한 알림' 묶음이 아니라 위쪽에 보이게
            NotificationChannel(CH_CLIP, ctx.getString(R.string.ch_clip), NotificationManager.IMPORTANCE_DEFAULT).apply {
                setShowBadge(false)
                setSound(null, null)
                enableVibration(false)
            }
        )
    }

    /** 상단 고정 알림: 연결 상태 + 「PC로 클립보드」 버튼. */
    fun service(ctx: Context): Notification {
        val pcs = Store.pcs()
        val online = Hub.onlineIds().size
        val text = when {
            pcs.isEmpty() -> ctx.getString(R.string.svc_no_pc)
            else -> ctx.getString(R.string.svc_status, online, pcs.size)
        }
        val open = PendingIntent.getActivity(
            ctx, 0, Intent(ctx, MainActivity::class.java).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK),
            PendingIntent.FLAG_IMMUTABLE or PendingIntent.FLAG_UPDATE_CURRENT
        )
        val clip = PendingIntent.getActivity(
            ctx, 1, Intent(ctx, ClipActivity::class.java).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK),
            PendingIntent.FLAG_IMMUTABLE or PendingIntent.FLAG_UPDATE_CURRENT
        )
        return Notification.Builder(ctx, CH_SERVICE)
            .setSmallIcon(R.drawable.ic_stat)
            .setContentTitle(ctx.getString(R.string.app_name))
            .setContentText(text)
            .setContentIntent(open)
            .setOngoing(true)
            .setShowWhen(false)
            .setColor(ctx.getColor(R.color.accent))
            .addAction(Notification.Action.Builder(null, ctx.getString(R.string.action_clip_to_pc), clip).build())
            .build()
    }

    /**
     * PC에서 복사한 글. 안드로이드는 뒤에 있는 앱이 클립보드에 쓰는 것을 조용히 무시하므로,
     * 이 알림을 누르면 ClipActivity가 앞으로 나와 그 순간 폰 클립보드에 넣는다.
     */
    fun pcClip(ctx: Context, text: String, pcName: String) {
        val tap = PendingIntent.getActivity(
            ctx, 2, Intent(ctx, ClipActivity::class.java).setAction(ClipActivity.ACTION_SET)
                .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK),
            PendingIntent.FLAG_IMMUTABLE or PendingIntent.FLAG_UPDATE_CURRENT
        )
        val preview = text.replace('\n', ' ').trim().let { if (it.length > 80) it.take(80) + "…" else it }
        val n = Notification.Builder(ctx, CH_CLIP)
            .setSmallIcon(R.drawable.ic_stat)
            .setColor(ctx.getColor(R.color.accent))
            .setContentTitle(ctx.getString(R.string.clip_from_pc_title, pcName))
            .setContentText(preview)
            .setContentIntent(tap)
            .setAutoCancel(true)
            .setTimeoutAfter(10 * 60_000L)
            .setGroup("pc_clip")              // 고정 알림과 한 묶음으로 접히면 눌러도 펼쳐지기만 한다
            .setOnlyAlertOnce(true)
            .build()
        try {
            ctx.getSystemService(NotificationManager::class.java)?.notify(ID_CLIP, n)
        } catch (e: SecurityException) {
            // 알림 권한이 없음
        }
    }

    /** PC에서 복사한 사진을 폰 클립보드에 넣었음. 누르면 한 번 더 넣는다(다른 것을 복사한 뒤에도). */
    fun pcClipImage(ctx: Context, pcName: String, uri: Uri) {
        val tap = PendingIntent.getActivity(
            ctx, 2, Intent(ctx, ClipActivity::class.java).setAction(ClipActivity.ACTION_SET)
                .putExtra(ClipActivity.EXTRA_IMAGE, uri.toString())
                .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK),
            PendingIntent.FLAG_IMMUTABLE or PendingIntent.FLAG_UPDATE_CURRENT
        )
        val n = Notification.Builder(ctx, CH_CLIP)
            .setSmallIcon(R.drawable.ic_stat)
            .setColor(ctx.getColor(R.color.accent))
            .setContentTitle(ctx.getString(R.string.clip_image_from_pc_title, pcName))
            .setContentText(ctx.getString(R.string.clip_image_from_pc_text))
            .setContentIntent(tap)
            .setAutoCancel(true)
            .setTimeoutAfter(10 * 60_000L)
            .setGroup("pc_clip")
            .setOnlyAlertOnce(true)
            .build()
        try {
            ctx.getSystemService(NotificationManager::class.java)?.notify(ID_CLIP, n)
        } catch (e: SecurityException) {
            // 알림 권한이 없음
        }
    }

    /** 폰 앱 새 버전: 누르면 연결된 PC에서 받아 설치 화면. */
    fun appUpdate(ctx: Context, version: String, pcName: String) {
        val tap = PendingIntent.getActivity(
            ctx, 3, Intent(ctx, UpdateActivity::class.java).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK),
            PendingIntent.FLAG_IMMUTABLE or PendingIntent.FLAG_UPDATE_CURRENT
        )
        val n = Notification.Builder(ctx, CH_FILES)
            .setSmallIcon(R.drawable.ic_stat)
            .setColor(ctx.getColor(R.color.accent))
            .setContentTitle(ctx.getString(R.string.update_title, version))
            .setContentText(ctx.getString(R.string.update_text, pcName))
            .setContentIntent(tap)
            .setAutoCancel(true)
            .setGroup("update")
            .setOnlyAlertOnce(true)
            .build()
        try {
            ctx.getSystemService(NotificationManager::class.java)?.notify(ID_UPDATE, n)
        } catch (e: SecurityException) {
        }
    }

    fun cancelClip(ctx: Context) {
        ctx.getSystemService(NotificationManager::class.java)?.cancel(ID_CLIP)
    }

    private fun post(ctx: Context, n: Notification) {
        try {
            ctx.getSystemService(NotificationManager::class.java)?.notify(nextId++, n)
        } catch (e: SecurityException) {
            // 알림 권한이 없음
        }
    }

    /** PC에서 보낸 파일을 다 받았거나 실패함. 누르면 파일을 연다. */
    fun fileReceived(ctx: Context, name: String, pcName: String, uri: Uri?, ok: Boolean) {
        val b = Notification.Builder(ctx, CH_FILES)
            .setSmallIcon(R.drawable.ic_stat)
            .setColor(ctx.getColor(R.color.accent))
            .setAutoCancel(true)
        if (ok && uri != null) {
            val view = Intent(Intent.ACTION_VIEW).setDataAndType(uri, ctx.contentResolver.getType(uri))
                .addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION or Intent.FLAG_ACTIVITY_NEW_TASK)
            b.setContentTitle(ctx.getString(R.string.file_received_title, pcName))
                .setContentText(name)
                .setContentIntent(PendingIntent.getActivity(ctx, nextId, view, PendingIntent.FLAG_IMMUTABLE))
        } else {
            b.setContentTitle(ctx.getString(R.string.file_receive_failed, pcName)).setContentText(name)
        }
        post(ctx, b.build())
    }

    /** 공유하기로 PC에 보낸 결과. */
    fun filesSent(ctx: Context, okCount: Int, total: Int, target: String) {
        val title = if (okCount == total) ctx.getString(R.string.files_sent, total, target)
        else ctx.getString(R.string.files_sent_partial, okCount, total, target)
        post(
            ctx, Notification.Builder(ctx, CH_FILES)
                .setSmallIcon(R.drawable.ic_stat)
                .setColor(ctx.getColor(R.color.accent))
                .setContentTitle(title)
                .setAutoCancel(true)
                .build()
        )
    }
}
