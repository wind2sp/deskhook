package com.ninerow.deskhook

import android.app.Activity
import android.app.PendingIntent
import android.content.Intent
import android.content.pm.PackageInstaller
import android.net.Uri
import android.os.Bundle
import android.provider.Settings
import android.widget.Toast
import okhttp3.Request

/**
 * 폰 앱 자동 업데이트. PC 프로그램은 자기 버전과 같은 APK를 품고 있다(GET /app.apk).
 * PC에 연결되면 그 PC가 가진 APK 버전(GET / 의 "apk")을 보고, 더 새것이면 알림 → 누르면 PC에서 받아 설치 화면을 띄운다.
 * 안드로이드는 직접 설치한 앱을 묻지 않고 바꾸지 못하므로, 설치 확인은 사용자가 한 번 누른다.
 */
object AppUpdate {
    @Volatile
    var available: String? = null
        private set
    @Volatile
    private var fromPc: String? = null

    fun newer(a: String, b: String): Boolean {
        val x = a.split('.').map { it.toIntOrNull() ?: 0 }
        val y = b.split('.').map { it.toIntOrNull() ?: 0 }
        for (i in 0 until maxOf(x.size, y.size)) {
            val d = x.getOrElse(i) { 0 } - y.getOrElse(i) { 0 }
            if (d != 0) return d > 0
        }
        return false
    }

    /** PC 연결 직후(io 스레드). */
    fun check(pc: PcInfo) {
        val apk = Net.getJson(pc.baseUrl() + "/").body?.optString("apk").orEmpty()
        android.util.Log.i("Deskhook", "update check ${pc.name}: pc has $apk, this is ${BuildConfig.VERSION_NAME}")
        if (apk.isEmpty() || !newer(apk, BuildConfig.VERSION_NAME)) return
        if (available != null && !newer(apk, available!!)) return
        available = apk
        fromPc = pc.id
        Notify.appUpdate(Hub.app, apk, pc.name)
        Hub.changed()
    }

    /** 받을 PC: 알려 준 PC가 연결돼 있으면 그것, 아니면 연결된 아무 PC. */
    fun sourcePc(): PcInfo? {
        val online = Store.pcs().filter { Hub.isOnline(it.id) }
        return online.firstOrNull { it.id == fromPc } ?: online.firstOrNull()
    }
}

/** 알림이나 앱 화면의 「업데이트」에서 열린다. 받기 → 설치 확인 화면. */
class UpdateActivity : Activity() {
    companion object {
        const val ACTION_STATUS = "com.ninerow.deskhook.UPDATE_STATUS"
    }

    @Suppress("DEPRECATION")
    private var progress: android.app.ProgressDialog? = null

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        Hub.init(this)
        if (intent?.action == ACTION_STATUS) {
            onStatus(intent)
            return
        }
        start()
    }

    override fun onNewIntent(intent: Intent) {
        super.onNewIntent(intent)
        if (intent.action == ACTION_STATUS) onStatus(intent)
    }

    private fun toast(id: Int, vararg a: Any) = Toast.makeText(this, getString(id, *a), Toast.LENGTH_LONG).show()

    private fun start() {
        if (!packageManager.canRequestPackageInstalls()) {
            // 처음 한 번: '이 출처의 앱 설치 허용'
            toast(R.string.update_allow_install)
            try {
                startActivity(Intent(Settings.ACTION_MANAGE_UNKNOWN_APP_SOURCES, Uri.parse("package:$packageName")))
            } catch (_: Exception) {}
            finish()
            return
        }
        val pc = AppUpdate.sourcePc()
        if (pc == null) {
            toast(R.string.no_pc_online)
            finish()
            return
        }
        @Suppress("DEPRECATION")
        progress = android.app.ProgressDialog(this).apply {
            setMessage(getString(R.string.update_downloading, pc.name))
            setCancelable(false)
            show()
        }
        Hub.io.execute {
            val ok = try {
                install(pc)
                true
            } catch (e: Exception) {
                android.util.Log.w("Deskhook", "update failed", e)
                false
            }
            runOnUiThread {
                try { progress?.dismiss() } catch (_: Exception) {}
                if (!ok) {
                    toast(R.string.update_failed)
                    finish()
                }
            }
        }
    }

    private fun install(pc: PcInfo) {
        val pi = packageManager.packageInstaller
        val params = PackageInstaller.SessionParams(PackageInstaller.SessionParams.MODE_FULL_INSTALL)
            .apply { setAppPackageName(packageName) }
        val id = pi.createSession(params)
        pi.openSession(id).use { s ->
            Net.bulk.newCall(Request.Builder().url(pc.baseUrl() + "/app.apk").get().build()).execute().use { r ->
                if (!r.isSuccessful) throw IllegalStateException("HTTP ${r.code}")
                val body = r.body ?: throw IllegalStateException("no body")
                s.openWrite("Deskhook.apk", 0, body.contentLength()).use { out ->
                    body.byteStream().copyTo(out)
                    s.fsync(out)
                }
            }
            val back = Intent(this, UpdateActivity::class.java).setAction(ACTION_STATUS)
            val flags = PendingIntent.FLAG_CANCEL_CURRENT or PendingIntent.FLAG_MUTABLE
            // 안드로이드 14+: 설치 결과로 이 화면을 다시 여는 것을 만든 쪽(이 앱)이 허락해야 한다(BAL)
            val opts = if (android.os.Build.VERSION.SDK_INT >= 34) android.app.ActivityOptions.makeBasic()
                .setPendingIntentCreatorBackgroundActivityStartMode(
                    android.app.ActivityOptions.MODE_BACKGROUND_ACTIVITY_START_ALLOWED).toBundle() else null
            s.commit(PendingIntent.getActivity(this, 7, back, flags, opts).intentSender)
        }
    }

    private fun onStatus(i: Intent) {
        when (i.getIntExtra(PackageInstaller.EXTRA_STATUS, PackageInstaller.STATUS_FAILURE)) {
            PackageInstaller.STATUS_PENDING_USER_ACTION -> {
                @Suppress("DEPRECATION")
                val confirm = i.getParcelableExtra<Intent>(Intent.EXTRA_INTENT)
                if (confirm != null) startActivity(confirm.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK))
            }
            PackageInstaller.STATUS_SUCCESS -> Unit   // 새 앱이 뜨며 이 프로세스는 끝난다
            else -> toast(R.string.update_failed)
        }
        finish()
    }
}
