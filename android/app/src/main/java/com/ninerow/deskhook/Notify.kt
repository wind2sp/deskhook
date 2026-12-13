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
    const val ID_SERVICE = 1
    private var nextId = 100

    fun channels(ctx: Context) {
        val nm = ctx.getSystemService(NotificationManager::class.java) ?: return
        nm.createNotificationChannel(
            NotificationChannel(CH_SERVICE, ctx.getString(R.string.ch_service), NotificationManager.IMPORTANCE_LOW).apply {
                setShowBadge(false)
            }
        )
        nm.createNotificationChannel(
            NotificationChannel(CH_FILES, ctx.getString(R.string.ch_files), NotificationManager.IMPORTANCE_DEFAULT)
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
