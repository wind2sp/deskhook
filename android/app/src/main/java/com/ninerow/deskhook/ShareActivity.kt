package com.ninerow.deskhook

import android.app.Activity
import android.app.AlertDialog
import android.content.Intent
import android.net.Uri
import android.os.Build
import android.os.Bundle
import android.widget.Toast

/**
 * 공유하기 받기.
 * 글자(text 종류)만 왔으면 → 모든 PC의 클립보드로.
 * 파일·사진이면 → 받을 곳 고르기: 지금 쓰는 PC(기본) / PC 하나씩 / 모든 PC → POST /upload.
 * 보내는 동안 이 화면을 열어 두어(진행 상자) 공유받은 파일 읽기 권한이 유지되게 한다.
 */
class ShareActivity : Activity() {

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        Hub.init(this)
        BridgeService.startIfPaired(this)

        val uris = streams(intent)
        if (uris.isEmpty()) {
            val text = intent.getCharSequenceExtra(Intent.EXTRA_TEXT)?.toString().orEmpty()
            if (text.isEmpty()) {
                toast(getString(R.string.share_nothing))
            } else {
                toast(clipResultText(this, Hub.sendClipFromPhone(text)))
            }
            finish()
            return
        }
        if (Store.pcs().isEmpty()) {
            toast(getString(R.string.no_pc_paired))
            finish()
            return
        }
        chooseTarget(uris)
    }

    private fun toast(s: String) = Toast.makeText(this, s, Toast.LENGTH_SHORT).show()

    @Suppress("DEPRECATION")
    private fun streams(i: Intent): List<Uri> {
        val out = ArrayList<Uri>()
        when (i.action) {
            Intent.ACTION_SEND -> {
                val u: Uri? = if (Build.VERSION.SDK_INT >= 33) i.getParcelableExtra(Intent.EXTRA_STREAM, Uri::class.java)
                else i.getParcelableExtra(Intent.EXTRA_STREAM)
                u?.let { out.add(it) }
            }
            Intent.ACTION_SEND_MULTIPLE -> {
                val l: List<Uri>? = if (Build.VERSION.SDK_INT >= 33) i.getParcelableArrayListExtra(Intent.EXTRA_STREAM, Uri::class.java)
                else i.getParcelableArrayListExtra(Intent.EXTRA_STREAM)
                l?.let { out.addAll(it) }
            }
        }
        if (out.isEmpty()) i.clipData?.let { c -> for (k in 0 until c.itemCount) c.getItemAt(k).uri?.let { out.add(it) } }
        return out
    }

    /** 받을 곳 하나 = 이름 + 보낼 PC들. */
    private class Target(val label: String, val pcs: List<PcInfo>)

    private fun chooseTarget(uris: List<Uri>) {
        val all = Store.pcs().filter { !it.needsPair }
        val online = all.filter { Hub.isOnline(it.id) }
        val active = Store.pc(Hub.activePc)
        val targets = ArrayList<Target>()
        // 지금 쓰는 PC가 정해지지 않았으면 연결된 모든 PC로
        targets.add(
            if (active != null) Target(getString(R.string.target_active_named, active.name), listOf(active))
            else Target(getString(R.string.target_active_none), online.ifEmpty { all })
        )
        for (pc in all) {
            val state = if (Hub.isOnline(pc.id)) "" else " " + getString(R.string.target_offline_suffix)
            targets.add(Target(pc.name + state, listOf(pc)))
        }
        if (all.size > 1) targets.add(Target(getString(R.string.target_all), all))

        AlertDialog.Builder(this)
            .setTitle(resources.getQuantityString(R.plurals.share_title, uris.size, uris.size))
            .setSingleChoiceItems(targets.map { it.label }.toTypedArray(), 0, null)
            .setPositiveButton(R.string.send) { d, _ ->
                val pos = (d as AlertDialog).listView.checkedItemPosition.coerceAtLeast(0)
                send(uris, targets[pos])
            }
            .setNegativeButton(R.string.cancel) { _, _ -> finish() }
            .setOnCancelListener { finish() }
            .show()
    }

    private fun send(uris: List<Uri>, target: Target) {
        if (target.pcs.isEmpty()) {
            toast(getString(R.string.no_pc_online))
            finish()
            return
        }
        @Suppress("DEPRECATION")
        val progress = android.app.ProgressDialog(this).apply {
            setMessage(getString(R.string.sending))
            setCancelable(false)
            show()
        }
        val items = uris.map { Transfer.describe(this, it) }
        Hub.io.execute {
            var ok = 0
            val total = items.size * target.pcs.size
            var n = 0
            for (pc in target.pcs) for (item in items) {
                n++
                runOnUiThread { progress.setMessage(getString(R.string.sending_n, n, total, item.name)) }
                if (Transfer.upload(this, pc, item)) ok++
            }
            runOnUiThread {
                try { progress.dismiss() } catch (_: Exception) {}
                val label = if (target.pcs.size == 1) target.pcs[0].name else getString(R.string.target_all)
                Notify.filesSent(this, ok, total, label)
                toast(
                    if (ok == total) getString(R.string.files_sent, total, label)
                    else getString(R.string.files_sent_partial, ok, total, label)
                )
                finish()
            }
        }
    }
}
