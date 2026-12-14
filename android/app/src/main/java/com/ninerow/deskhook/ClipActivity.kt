package com.ninerow.deskhook

import android.app.Activity
import android.content.ClipboardManager
import android.os.Bundle
import android.widget.Toast

/**
 * 투명 화면. 안드로이드 10+는 뒤에서 클립보드를 읽지 못하므로,
 * 고정 알림의 「PC로 클립보드」가 이 화면을 잠깐 띄워 초점을 얻은 순간 한 번 읽고 보낸 뒤 닫는다.
 */
class ClipActivity : Activity() {
    companion object {
        /** PC에서 온 글을 폰 클립보드에 넣기(알림을 눌렀을 때). */
        const val ACTION_SET = "com.ninerow.deskhook.SET_CLIP"
        /** PC에서 온 사진의 content uri(있으면 글 대신 사진을 넣는다). */
        const val EXTRA_IMAGE = "image"
    }

    private var done = false

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        Hub.init(this)
    }

    override fun onWindowFocusChanged(hasFocus: Boolean) {
        super.onWindowFocusChanged(hasFocus)
        if (!hasFocus || done) return
        done = true
        val msg = if (intent?.action == ACTION_SET) setFromPc() else sendClipboard()
        Toast.makeText(this, msg, Toast.LENGTH_SHORT).show()
        finish()
        @Suppress("DEPRECATION")
        overridePendingTransition(0, 0)
    }

    override fun onNewIntent(intent: android.content.Intent) {
        super.onNewIntent(intent)
        setIntent(intent)
        done = false
    }

    private fun setFromPc(): String {
        intent?.getStringExtra(EXTRA_IMAGE)?.let { u ->
            Notify.cancelClip(this)
            return if (Hub.putImageClip(this, android.net.Uri.parse(u))) getString(R.string.clip_set_done)
            else getString(R.string.clip_empty)
        }
        val text = Store.clip()?.optString("text").orEmpty()
        Notify.cancelClip(this)
        if (text.isEmpty()) return getString(R.string.clip_empty)
        return try {
            getSystemService(ClipboardManager::class.java)
                ?.setPrimaryClip(android.content.ClipData.newPlainText(getString(R.string.app_name), text))
            getString(R.string.clip_set_done)
        } catch (e: Exception) {
            getString(R.string.clip_empty)
        }
    }

    private fun sendClipboard(): String {
        val cm = getSystemService(ClipboardManager::class.java)
        val clip = try { cm?.primaryClip } catch (e: Exception) { null }
        if (clip == null || clip.itemCount == 0) return getString(R.string.clip_empty)
        // 비밀번호 관리자 등이 '민감'으로 표시한 내용은 보내지 않는다
        if (clip.description?.extras?.getBoolean("android.content.extra.IS_SENSITIVE", false) == true) {
            return getString(R.string.clip_sensitive)
        }
        val item = clip.getItemAt(0)
        val uri = item.uri
        if (uri != null && item.text.isNullOrEmpty() && isImage(clip.description, uri)) {
            if (Hub.isFromPc(uri)) return getString(R.string.clip_same)
            return sendImage(uri)
        }
        val text = item.coerceToText(this)?.toString().orEmpty()
        return clipResultText(this, Hub.sendClipFromPhone(text))
    }

    private fun isImage(d: android.content.ClipDescription?, uri: android.net.Uri): Boolean =
        d?.hasMimeType("image/*") == true ||
            (try { contentResolver.getType(uri) } catch (e: Exception) { null }).orEmpty().startsWith("image/")

    /** 클립보드 사진을 앱 폴더에 복사해 두고(이 화면이 닫히면 읽기 권한이 없어질 수 있어서) 보낸다. */
    private fun sendImage(uri: android.net.Uri): String {
        val info = Transfer.describe(this, uri)
        if (info.size > Hub.CLIP_IMAGE_MAX) return clipResultText(this, Hub.ClipResult.IMAGE_TOO_BIG)
        val mime = (try { contentResolver.getType(uri) } catch (e: Exception) { null }).orEmpty()
        var name = info.name
        if (!name.contains('.')) {
            val ext = android.webkit.MimeTypeMap.getSingleton().getExtensionFromMimeType(mime) ?: "png"
            name = "$name.$ext"
        }
        val dir = java.io.File(cacheDir, "clipout").apply { mkdirs() }
        val f = java.io.File(dir, Transfer.safeName(name))
        return try {
            var total = 0L
            contentResolver.openInputStream(uri)!!.use { inp ->
                f.outputStream().use { out ->
                    val buf = ByteArray(256 * 1024)
                    while (true) {
                        val n = inp.read(buf)
                        if (n < 0) break
                        total += n
                        if (total > Hub.CLIP_IMAGE_MAX) throw java.io.IOException("too big")
                        out.write(buf, 0, n)
                    }
                }
            }
            clipResultText(this, Hub.sendClipImage(f))
        } catch (e: Exception) {
            f.delete()
            clipResultText(this, if (e.message == "too big") Hub.ClipResult.IMAGE_TOO_BIG else Hub.ClipResult.IMAGE_FAILED)
        }
    }
}

/** 클립보드 보내기 결과를 사람이 읽을 말로. */
fun clipResultText(ctx: android.content.Context, r: Hub.ClipResult): String = ctx.getString(
    when (r) {
        Hub.ClipResult.SENT -> R.string.clip_sent
        Hub.ClipResult.NO_PC -> R.string.no_pc_online
        Hub.ClipResult.SAME -> R.string.clip_same
        Hub.ClipResult.TOO_LONG -> R.string.clip_too_long
        Hub.ClipResult.EMPTY -> R.string.clip_empty
        Hub.ClipResult.OFF -> R.string.clip_off
        Hub.ClipResult.IMAGE_SENDING -> R.string.clip_image_sending
        Hub.ClipResult.IMAGE_TOO_BIG -> R.string.clip_image_too_big
        Hub.ClipResult.IMAGE_FAILED -> R.string.clip_image_failed
    }
)
