package com.ninerow.deskhook

import android.app.PendingIntent
import android.content.Context
import android.content.Intent
import android.os.Build
import android.service.quicksettings.TileService

/**
 * 빠른 설정 타일 「PC로 클립보드」. 안드로이드 10+는 뒤에서 클립보드를 읽지 못하므로
 * 폰에서 복사한 글은 사용자가 눌러야 보낼 수 있다. 고정 알림 버튼은 접혀 있어 찾기 어려워서 타일도 둔다.
 * 누르면 투명한 ClipActivity가 잠깐 앞에 나와 읽고 보낸 뒤 닫힌다.
 */
class ClipTile : TileService() {
    companion object {
        private fun prefs(c: Context) = c.getSharedPreferences("tile", Context.MODE_PRIVATE)
        fun added(c: Context) = prefs(c).getBoolean("added", false)
        fun setAdded(c: Context, v: Boolean) = prefs(c).edit().putBoolean("added", v).apply()
    }

    override fun onTileAdded() { super.onTileAdded(); setAdded(this, true) }
    override fun onTileRemoved() { super.onTileRemoved(); setAdded(this, false) }
    override fun onStartListening() {
        super.onStartListening()
        if (!added(this)) setAdded(this, true)
        qsTile?.apply { state = android.service.quicksettings.Tile.STATE_ACTIVE; updateTile() }   // 늘 누를 수 있음
    }

    override fun onClick() {
        super.onClick()
        val i = Intent(this, ClipActivity::class.java).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
        if (Build.VERSION.SDK_INT >= 34) {
            startActivityAndCollapse(PendingIntent.getActivity(this, 9, i,
                PendingIntent.FLAG_IMMUTABLE or PendingIntent.FLAG_UPDATE_CURRENT))
        } else {
            @Suppress("DEPRECATION", "StartActivityAndCollapseDeprecated")
            startActivityAndCollapse(i)
        }
    }
}
