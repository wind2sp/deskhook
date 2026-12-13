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
    private var done = false

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        Hub.init(this)
    }

    override fun onWindowFocusChanged(hasFocus: Boolean) {
        super.onWindowFocusChanged(hasFocus)
        if (!hasFocus || done) return
        done = true
        Toast.makeText(this, sendClipboard(), Toast.LENGTH_SHORT).show()
        finish()
        @Suppress("DEPRECATION")
        overridePendingTransition(0, 0)
    }

    private fun sendClipboard(): String {
        val cm = getSystemService(ClipboardManager::class.java)
        val clip = try { cm?.primaryClip } catch (e: Exception) { null }
        if (clip == null || clip.itemCount == 0) return getString(R.string.clip_empty)
        // 비밀번호 관리자 등이 '민감'으로 표시한 내용은 보내지 않는다
        if (clip.description?.extras?.getBoolean("android.content.extra.IS_SENSITIVE", false) == true) {
            return getString(R.string.clip_sensitive)
        }
        val text = clip.getItemAt(0).coerceToText(this)?.toString().orEmpty()
        return clipResultText(this, Hub.sendClipFromPhone(text))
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
    }
)
