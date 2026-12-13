package com.ninerow.deskhook

import android.app.NotificationManager
import android.app.Service
import android.content.BroadcastReceiver
import android.content.Context
import android.content.Intent
import android.content.pm.ServiceInfo
import android.os.IBinder

/**
 * 앞에 떠 있는 서비스(connectedDevice). 살아 있는 동안 Hub가 모든 PC와 연결을 유지한다.
 * 상단 고정 알림에 연결 상태와 「PC로 클립보드」 버튼을 보여 준다.
 */
class BridgeService : Service() {

    companion object {
        @Volatile
        var running = false
            private set

        /** 짝지은 PC가 있으면 서비스를 띄운다. */
        fun startIfPaired(ctx: Context) {
            Store.init(ctx)
            if (!Store.hasPcs()) return
            try {
                ctx.startForegroundService(Intent(ctx, BridgeService::class.java))
            } catch (e: Exception) {
                // 뒤에서 앞 서비스를 띄울 수 없는 때(안드로이드 12+ 제한) — 앱을 열면 다시 시도
            }
        }

        fun stop(ctx: Context) {
            ctx.stopService(Intent(ctx, BridgeService::class.java))
        }

        /** 고정 알림 내용 새로 고침. */
        fun refresh(ctx: Context) {
            if (!running) return
            try {
                ctx.getSystemService(NotificationManager::class.java)?.notify(Notify.ID_SERVICE, Notify.service(ctx))
            } catch (e: Exception) {
                // 알림 권한 없음
            }
        }
    }

    override fun onBind(intent: Intent?): IBinder? = null

    override fun onCreate() {
        super.onCreate()
        Hub.init(this)
        Notify.channels(this)
        startForeground(Notify.ID_SERVICE, Notify.service(this), ServiceInfo.FOREGROUND_SERVICE_TYPE_CONNECTED_DEVICE)
        running = true
        Hub.start()
    }

    override fun onStartCommand(intent: Intent?, flags: Int, startId: Int): Int {
        if (!Store.hasPcs()) {
            stopSelf()
            return START_NOT_STICKY
        }
        Hub.start()   // 새로 짝지은 PC도 연결
        return START_STICKY
    }

    override fun onDestroy() {
        running = false
        Hub.stop()
        super.onDestroy()
    }
}

/** 폰을 켜거나 앱을 새로 깔면 짝지은 PC가 있을 때 서비스를 띄운다. */
class BootReceiver : BroadcastReceiver() {
    override fun onReceive(context: Context, intent: Intent) {
        when (intent.action) {
            Intent.ACTION_BOOT_COMPLETED, Intent.ACTION_MY_PACKAGE_REPLACED ->
                BridgeService.startIfPaired(context)
        }
    }
}
