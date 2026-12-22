package com.ninerow.deskhook

import android.Manifest
import android.app.Activity
import android.app.AlertDialog
import android.content.Intent
import android.content.pm.PackageManager
import android.content.res.ColorStateList
import android.graphics.Typeface
import android.graphics.drawable.GradientDrawable
import android.graphics.drawable.RippleDrawable
import android.net.Uri
import android.os.Build
import android.os.Bundle
import android.os.PowerManager
import android.provider.Settings
import android.text.InputFilter
import android.text.InputType
import android.view.Gravity
import android.view.View
import android.view.ViewGroup.LayoutParams.MATCH_PARENT
import android.view.ViewGroup.LayoutParams.WRAP_CONTENT
import android.widget.EditText
import android.widget.FrameLayout
import android.widget.LinearLayout
import android.widget.ScrollView
import android.widget.TextView
import android.widget.Toast
import java.text.DateFormat
import java.util.Date

/**
 * 첫 화면: PC별 연결 상태, PC 찾기·IP로 추가, 6자리 코드 짝짓기, PC 빼기, 권한 바로 가기.
 * 화면은 코드로 짠 평범한 View(차분한 종이색 바탕, 먹색 글자, 강조색 하나, 가는 선).
 */
class MainActivity : Activity() {

    private lateinit var status: TextView
    private lateinit var pcBox: LinearLayout
    private lateinit var foundBox: LinearLayout
    private lateinit var permBox: LinearLayout
    private lateinit var findBtn: TextView
    private var scanning = false
    private var found: List<Discovery.Found>? = null

    private val ink by lazy { getColor(R.color.ink) }
    private val sub by lazy { getColor(R.color.ink_sub) }
    private val accent by lazy { getColor(R.color.accent) }
    private val line by lazy { getColor(R.color.line) }
    private val warn by lazy { getColor(R.color.warn) }

    private val onHub: () -> Unit = { render() }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        Hub.init(this)
        Notify.channels(this)
        setContentView(build())
    }

    override fun onResume() {
        super.onResume()
        Hub.addListener(onHub)
        BridgeService.startIfPaired(this)
        Hub.refindNow()
        render()
    }

    override fun onPause() {
        Hub.removeListener(onHub)
        super.onPause()
    }

    // ================================================================ 화면 짜기
    private lateinit var updateBtn: TextView

    private fun dp(v: Int): Int = (v * resources.displayMetrics.density + 0.5f).toInt()

    private fun text(s: CharSequence, size: Float = 15f, color: Int = ink, bold: Boolean = false): TextView =
        TextView(this).apply {
            text = s
            textSize = size
            setTextColor(color)
            if (bold) typeface = Typeface.create(Typeface.DEFAULT, Typeface.BOLD)
            setLineSpacing(0f, 1.15f)
        }

    /** 가는 테두리 + 강조색 글자 버튼. 누르면 옅은 강조색이 잠깐 깔린다. */
    private fun button(s: CharSequence, onClick: () -> Unit): TextView = text(s, 14f, accent).apply {
        gravity = Gravity.CENTER
        setPadding(dp(14), dp(8), dp(14), dp(8))
        minHeight = dp(40)
        val shape = GradientDrawable().apply {
            cornerRadius = dp(3).toFloat()
            setStroke(dp(1), accent)
            setColor(getColor(R.color.paper))
        }
        val mask = GradientDrawable().apply { cornerRadius = dp(3).toFloat(); setColor(0xFFFFFFFF.toInt()) }
        background = RippleDrawable(ColorStateList.valueOf(getColor(R.color.accent_press)), shape, mask)
        isClickable = true
        isFocusable = true
        setOnClickListener { onClick() }
    }

    private fun divider(): View = View(this).apply {
        setBackgroundColor(line)
        layoutParams = LinearLayout.LayoutParams(MATCH_PARENT, dp(1)).apply { topMargin = dp(18); bottomMargin = dp(14) }
    }

    private fun header(s: CharSequence): TextView = text(s, 13f, sub, bold = true).apply {
        letterSpacing = 0.04f
        setPadding(0, 0, 0, dp(6))
    }

    private fun build(): View {
        val col = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(dp(20), dp(24), dp(20), dp(32))
        }
        col.addView(text(getString(R.string.app_name), 24f, ink, bold = true))
        status = text("", 14f, sub).apply { setPadding(0, dp(4), 0, 0) }
        col.addView(status)
        updateBtn = button("") { startActivity(Intent(this, UpdateActivity::class.java)) }
        col.addView(updateBtn, LinearLayout.LayoutParams(WRAP_CONTENT, WRAP_CONTENT).apply { topMargin = dp(12) })

        col.addView(divider())
        col.addView(header(getString(R.string.sec_pcs)))
        pcBox = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL }
        col.addView(pcBox)

        val row = LinearLayout(this).apply {
            orientation = LinearLayout.HORIZONTAL
            setPadding(0, dp(12), 0, 0)
        }
        findBtn = button(getString(R.string.find_pc)) { scan() }
        row.addView(findBtn)
        row.addView(button(getString(R.string.add_by_ip)) { askIp() }, LinearLayout.LayoutParams(WRAP_CONTENT, WRAP_CONTENT).apply {
            marginStart = dp(10)
        })
        col.addView(row)
        foundBox = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL; setPadding(0, dp(10), 0, 0) }
        col.addView(foundBox)

        col.addView(divider())
        col.addView(header(getString(R.string.sec_perms)))
        permBox = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL }
        col.addView(permBox)

        col.addView(divider())
        col.addView(text(getString(R.string.footer, BuildConfig.VERSION_NAME, Store.phoneId), 12f, sub))
        col.addView(text(getString(R.string.footer_lan_note), 12f, sub).apply { setPadding(0, dp(4), 0, 0) })

        return ScrollView(this).apply {
            setBackgroundColor(getColor(R.color.paper))
            isFillViewport = true
            addView(col, FrameLayout.LayoutParams(MATCH_PARENT, WRAP_CONTENT))
        }
    }

    // ================================================================ 그리기
    private fun render() {
        val pcs = Store.pcs()
        val online = pcs.count { Hub.isOnline(it.id) }
        status.text = if (pcs.isEmpty()) getString(R.string.status_no_pc)
        else getString(R.string.svc_status, online, pcs.size)

        pcBox.removeAllViews()
        if (pcs.isEmpty()) pcBox.addView(text(getString(R.string.pcs_empty), 14f, sub))
        for ((i, pc) in pcs.withIndex()) {
            if (i > 0) pcBox.addView(View(this).apply {
                setBackgroundColor(line)
                layoutParams = LinearLayout.LayoutParams(MATCH_PARENT, dp(1)).apply { topMargin = dp(8); bottomMargin = dp(8) }
            })
            pcBox.addView(pcRow(pc))
        }
        renderFound()
        renderPerms()
        val upd = AppUpdate.available
        updateBtn.visibility = if (upd != null) View.VISIBLE else View.GONE
        if (upd != null) updateBtn.text = getString(R.string.update_button, upd)
    }

    private fun pcRow(pc: PcInfo): View {
        val row = LinearLayout(this).apply { orientation = LinearLayout.HORIZONTAL; gravity = Gravity.CENTER_VERTICAL }
        val left = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL }
        left.addView(text(pc.name, 16f, ink, bold = true))
        val isOn = Hub.isOnline(pc.id)
        val state = when {
            pc.needsPair -> getString(R.string.pc_needs_pair)
            isOn && Hub.activePc == pc.id -> getString(R.string.pc_online) + " · " + getString(R.string.pc_active)
            isOn -> getString(R.string.pc_online)
            pc.lastSeen > 0 -> getString(R.string.pc_offline_since,
                DateFormat.getDateTimeInstance(DateFormat.SHORT, DateFormat.SHORT).format(Date(pc.lastSeen)))
            else -> getString(R.string.pc_offline)
        }
        left.addView(text("${pc.host} · $state", 13f, when {
            pc.needsPair -> warn
            isOn -> accent
            else -> sub
        }))
        row.addView(left, LinearLayout.LayoutParams(0, WRAP_CONTENT, 1f))
        if (pc.needsPair) {
            row.addView(button(getString(R.string.repair)) {
                askCode(Discovery.Found(pc.id, pc.name, pc.host, pc.port))
            })
        }
        row.addView(button(getString(R.string.remove)) { confirmRemove(pc) },
            LinearLayout.LayoutParams(WRAP_CONTENT, WRAP_CONTENT).apply { marginStart = dp(8) })
        return row
    }

    private fun renderFound() {
        foundBox.removeAllViews()
        findBtn.text = getString(if (scanning) R.string.finding else R.string.find_pc)
        val list = found ?: return
        val paired = Store.pcs().map { it.id }.toSet()
        val fresh = list.filter { it.id !in paired }
        if (fresh.isEmpty()) {
            foundBox.addView(text(getString(if (list.isEmpty()) R.string.found_none else R.string.found_all_paired), 14f, sub))
            return
        }
        foundBox.addView(text(getString(R.string.found_pick), 13f, sub).apply { setPadding(0, 0, 0, dp(6)) })
        for (f in fresh) {
            val row = LinearLayout(this).apply {
                orientation = LinearLayout.HORIZONTAL
                gravity = Gravity.CENTER_VERTICAL
                setPadding(0, dp(4), 0, dp(4))
            }
            val left = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL }
            left.addView(text(f.name, 15f, ink))
            left.addView(text(f.host, 13f, sub))
            row.addView(left, LinearLayout.LayoutParams(0, WRAP_CONTENT, 1f))
            row.addView(button(getString(R.string.pair)) { askCode(f) })
            foundBox.addView(row)
        }
    }

    private fun permRow(label: String, ok: Boolean, hint: String, action: String, onClick: () -> Unit): View {
        val row = LinearLayout(this).apply {
            orientation = LinearLayout.HORIZONTAL
            gravity = Gravity.CENTER_VERTICAL
            setPadding(0, dp(6), 0, dp(6))
        }
        val left = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL }
        left.addView(text(label, 15f, ink))
        left.addView(text((if (ok) getString(R.string.perm_on) else getString(R.string.perm_off)) + " · " + hint, 12f,
            if (ok) sub else warn))
        row.addView(left, LinearLayout.LayoutParams(0, WRAP_CONTENT, 1f))
        if (!ok) row.addView(button(action, onClick), LinearLayout.LayoutParams(WRAP_CONTENT, WRAP_CONTENT).apply {
            marginStart = dp(8)
        })
        return row
    }

    private fun renderPerms() {
        permBox.removeAllViews()
        permBox.addView(permRow(getString(R.string.perm_notif_access), NotifListener.permitted(this),
            getString(R.string.perm_notif_access_hint), getString(R.string.open_settings)) {
            val i = if (Build.VERSION.SDK_INT >= 30) Intent(Settings.ACTION_NOTIFICATION_LISTENER_DETAIL_SETTINGS)
                .putExtra(Settings.EXTRA_NOTIFICATION_LISTENER_COMPONENT_NAME,
                    android.content.ComponentName(this, NotifListener::class.java).flattenToString())
            else Intent(Settings.ACTION_NOTIFICATION_LISTENER_SETTINGS)
            open(i, Intent(Settings.ACTION_NOTIFICATION_LISTENER_SETTINGS))
        })
        permBox.addView(permRow(getString(R.string.perm_sms), granted(Manifest.permission.SEND_SMS),
            getString(R.string.perm_sms_hint), getString(R.string.allow)) {
            requestPermissions(arrayOf(Manifest.permission.SEND_SMS), 1)
        })
        permBox.addView(permRow(getString(R.string.perm_read_sms), granted(Manifest.permission.READ_SMS),
            getString(R.string.perm_read_sms_hint), getString(R.string.allow)) {
            requestPermissions(arrayOf(Manifest.permission.READ_SMS), 3)
        })
        permBox.addView(permRow(getString(R.string.perm_contacts), granted(Manifest.permission.READ_CONTACTS),
            getString(R.string.perm_contacts_hint), getString(R.string.allow)) {
            requestPermissions(arrayOf(Manifest.permission.READ_CONTACTS), 4)
        })
        if (Build.VERSION.SDK_INT >= 33) {
            permBox.addView(permRow(getString(R.string.perm_post), granted(Manifest.permission.POST_NOTIFICATIONS),
                getString(R.string.perm_post_hint), getString(R.string.allow)) {
                requestPermissions(arrayOf(Manifest.permission.POST_NOTIFICATIONS), 2)
            })
        }
        val pm = getSystemService(PowerManager::class.java)
        permBox.addView(permRow(getString(R.string.perm_battery), pm?.isIgnoringBatteryOptimizations(packageName) == true,
            getString(R.string.perm_battery_hint), getString(R.string.open_settings)) {
            @Suppress("BatteryLife")
            val i = Intent(Settings.ACTION_REQUEST_IGNORE_BATTERY_OPTIMIZATIONS, Uri.parse("package:$packageName"))
            open(i, Intent(Settings.ACTION_IGNORE_BATTERY_OPTIMIZATION_SETTINGS))
        })
        // 폰에서 복사한 글은 안드로이드가 뒤에서 못 읽게 하므로 사용자가 눌러 보낸다: 빠른 설정 타일
        if (Build.VERSION.SDK_INT >= 33) {
            permBox.addView(permRow(getString(R.string.perm_tile), ClipTile.added(this),
                getString(R.string.perm_tile_hint), getString(R.string.add_tile)) {
                getSystemService(android.app.StatusBarManager::class.java)?.requestAddTileService(
                    android.content.ComponentName(this, ClipTile::class.java), getString(R.string.action_clip_to_pc),
                    android.graphics.drawable.Icon.createWithResource(this, R.drawable.ic_stat), mainExecutor) { r ->
                    if (r == android.app.StatusBarManager.TILE_ADD_REQUEST_RESULT_TILE_ADDED ||
                        r == android.app.StatusBarManager.TILE_ADD_REQUEST_RESULT_TILE_ALREADY_ADDED) ClipTile.setAdded(this, true)
                    renderPerms()
                }
            })
        }
    }

    private fun granted(p: String) = checkSelfPermission(p) == PackageManager.PERMISSION_GRANTED

    private fun open(i: Intent, fallback: Intent) {
        try {
            startActivity(i)
        } catch (e: Exception) {
            try { startActivity(fallback) } catch (_: Exception) {}
        }
    }

    override fun onRequestPermissionsResult(requestCode: Int, permissions: Array<out String>, grantResults: IntArray) {
        super.onRequestPermissionsResult(requestCode, permissions, grantResults)
        if (requestCode == 2) BridgeService.refresh(this)
        if (requestCode == 3 || requestCode == 4) Inbox.permissionChanged(this)
        render()
        // 두 번 거절했거나 '제한된 설정'에 막히면 안드로이드가 창 없이 바로 거절한다 → 앱 정보 화면으로 안내
        val blocked = permissions.indices.any { i ->
            grantResults.getOrNull(i) == PackageManager.PERMISSION_DENIED && !shouldShowRequestPermissionRationale(permissions[i])
        }
        if (blocked) {
            toast(getString(R.string.perm_blocked))
            open(Intent(Settings.ACTION_APPLICATION_DETAILS_SETTINGS, Uri.parse("package:$packageName")),
                Intent(Settings.ACTION_SETTINGS))
        }
    }

    // ================================================================ 동작
    private fun toast(s: String) = Toast.makeText(this, s, Toast.LENGTH_LONG).show()

    private fun scan() {
        if (scanning) return
        scanning = true
        found = null
        render()
        Hub.io.execute {
            val r = Discovery.scan(this)
            runOnUiThread {
                scanning = false
                found = r
                render()
            }
        }
    }

    private fun askIp() {
        val edit = EditText(this).apply {
            hint = getString(R.string.ip_hint)
            inputType = InputType.TYPE_CLASS_TEXT or InputType.TYPE_TEXT_VARIATION_URI
            setSingleLine()
        }
        AlertDialog.Builder(this)
            .setTitle(R.string.add_by_ip)
            .setView(padded(edit))
            .setPositiveButton(R.string.next) { _, _ ->
                val addr = Pairing.parseAddress(edit.text.toString())
                if (addr == null) {
                    toast(getString(R.string.ip_bad))
                    return@setPositiveButton
                }
                Hub.io.execute {
                    val f = Pairing.probe(addr.first, addr.second)
                    runOnUiThread {
                        if (f == null) toast(getString(R.string.ip_unreachable, addr.first)) else askCode(f)
                    }
                }
            }
            .setNegativeButton(R.string.cancel, null)
            .show()
    }

    private fun padded(v: View): View = FrameLayout(this).apply {
        setPadding(dp(20), dp(8), dp(20), 0)
        addView(v)
    }

    private fun askCode(f: Discovery.Found) {
        val edit = EditText(this).apply {
            hint = getString(R.string.code_hint)
            inputType = InputType.TYPE_CLASS_NUMBER
            filters = arrayOf(InputFilter.LengthFilter(6))
            textSize = 22f
            letterSpacing = 0.2f
            setSingleLine()
        }
        AlertDialog.Builder(this)
            .setTitle(getString(R.string.pair_with, f.name))
            .setMessage(R.string.code_msg)
            .setView(padded(edit))
            .setPositiveButton(R.string.pair) { _, _ ->
                val code = edit.text.toString().trim()
                if (!code.matches(Regex("^[0-9]{6}$"))) {
                    toast(getString(R.string.code_bad))
                    return@setPositiveButton
                }
                Hub.io.execute {
                    val r = Pairing.pair(f, code)
                    runOnUiThread { onPaired(r) }
                }
            }
            .setNegativeButton(R.string.cancel, null)
            .show()
    }

    private fun onPaired(r: Pairing.Result) {
        when (r) {
            is Pairing.Result.Ok -> {
                toast(getString(R.string.paired_ok, r.pc.name))
                found = found?.filter { it.id != r.pc.id }
                BridgeService.startIfPaired(this)
            }
            Pairing.Result.WrongCode -> toast(getString(R.string.pair_wrong_code))
            is Pairing.Result.Locked -> toast(getString(R.string.pair_locked, r.waitSec))
            Pairing.Result.Unreachable -> toast(getString(R.string.pair_unreachable))
            is Pairing.Result.Failed -> toast(getString(R.string.pair_failed, r.code))
        }
        render()
    }

    private fun confirmRemove(pc: PcInfo) {
        AlertDialog.Builder(this)
            .setTitle(R.string.remove_title)
            .setMessage(getString(R.string.remove_msg, pc.name))
            .setPositiveButton(R.string.remove) { _, _ ->
                Hub.io.execute {
                    Hub.removePc(pc.id)
                    runOnUiThread {
                        if (!Store.hasPcs()) BridgeService.stop(this)
                        render()
                    }
                }
            }
            .setNegativeButton(R.string.cancel, null)
            .show()
    }
}
