package com.ninerow.deskhook

import org.json.JSONArray
import org.json.JSONObject
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

/** 통신 규약 해석·클립보드 되돌기 막기·지금 쓰는 PC 고르기 시험. */
class ProtoTest {

    // ---------------------------------------------------------------- 메시지 해석
    @Test
    fun parseValidAndInvalid() {
        val m = Proto.parse("""{"t":"clip","id":"pc1-3","text":"안녕"}""")!!
        assertEquals("clip", m.getString("t"))
        assertEquals("안녕", m.getString("text"))
        assertNull(Proto.parse("not json"))
        assertNull(Proto.parse("""{"id":"x"}"""))          // t 없음
        assertNull(Proto.parse("""["t","clip"]"""))         // 객체 아님
    }

    @Test
    fun msgBuildsFields() {
        val m = Proto.msg("active_pc", "id" to "")
        assertEquals("active_pc", m.getString("t"))
        assertEquals("", m.getString("id"))
        assertTrue(Proto.msg("snapshot", "clip" to null).isNull("clip"))
    }

    // ---------------------------------------------------------------- 설정
    @Test
    fun mergeSettingsKeepsTypesAndUnknownKeys() {
        val cur = Proto.defaultSettings()
        val patch = JSONObject()
            .put("toast", false)
            .put("clip_share", "yes")                     // 형식 틀림 → 버림
            .put("muted_pkgs", JSONArray(listOf("a", " a ", "", "b")))
            .put("sms_log_days", 99999)
            .put("future_key", 3)
        val out = Proto.mergeSettings(cur, patch)
        assertFalse(out.getBoolean("toast"))
        assertTrue(out.getBoolean("clip_share"))
        assertEquals(listOf("a", "b"), (0 until out.getJSONArray("muted_pkgs").length()).map { out.getJSONArray("muted_pkgs").getString(it) })
        assertEquals(3650, out.getInt("sms_log_days"))
        assertEquals(3, out.getInt("future_key"))
        // 원본은 그대로
        assertTrue(cur.getBoolean("toast"))
    }

    // ---------------------------------------------------------------- 기록
    @Test
    fun upsertLogReplacesSameIdAndTrims() {
        val now = 1_000_000_000_000L
        var log = JSONArray()
        for (i in 1..205) log = Proto.upsertLog(log, JSONObject().put("id", "s$i").put("time", now).put("state", "queued"), SMS_LOG_MAX, 30 * DAY_MS, now)
        assertEquals(200, log.length())
        assertEquals("s6", log.getJSONObject(0).getString("id"))
        log = Proto.upsertLog(log, JSONObject().put("id", "s100").put("time", now).put("state", "sent"), SMS_LOG_MAX, 30 * DAY_MS, now)
        assertEquals(200, log.length())
        assertEquals("s100", log.getJSONObject(199).getString("id"))
        assertEquals("sent", log.getJSONObject(199).getString("state"))
        // 30일 넘은 기록은 지움
        val old = JSONArray().put(JSONObject().put("id", "old").put("time", now - 31 * DAY_MS))
        val trimmed = Proto.upsertLog(old, JSONObject().put("id", "new").put("time", now), SMS_LOG_MAX, 30 * DAY_MS, now)
        assertEquals(1, trimmed.length())
        assertEquals("new", trimmed.getJSONObject(0).getString("id"))
    }

    // ---------------------------------------------------------------- 클립보드
    @Test
    fun clipDedupeDropsSeenIdAndSameContent() {
        val d = ClipDedupe()
        assertTrue(d.acceptIncoming("pcA-1", "hello"))
        assertFalse(d.acceptIncoming("pcA-1", "hello"))          // 같은 id
        assertFalse(d.acceptIncoming("pcB-7", "hello"))          // 다른 id, 같은 내용
        assertTrue(d.hasSeen("pcB-7"))                           // 그래도 id는 기억
        assertFalse(d.acceptLocal("hello"))                      // 폰에서 받아 넣은 것을 되돌려 보내지 않음
        assertTrue(d.acceptLocal("world"))
        assertTrue(d.acceptIncoming("pcA-2", "hello"))           // 내용이 바뀌었다가 돌아오면 받음
        assertFalse(d.acceptLocal(""))
        assertFalse(d.acceptLocal("x".repeat(CLIP_MAX + 1)))
        assertFalse(d.acceptIncoming("pcA-3", "가".repeat(CLIP_MAX / 3 + 1)))  // UTF-8 바이트로 1MB 넘음
    }

    @Test
    fun clipDedupeRemembersOnly50() {
        val d = ClipDedupe()
        for (i in 0 until 60) d.remember("id$i")
        assertFalse(d.hasSeen("id0"))
        assertTrue(d.hasSeen("id10"))
        assertTrue(d.hasSeen("id59"))
    }

    @Test
    fun textHashIsSha1Utf8() {
        assertEquals("da39a3ee5e6b4b0d3255bfef95601890afd80709", textHash(""))
        assertEquals("aaf4c61ddcc5e8a2dabede0f3b482cd9aea9434d", textHash("hello"))
    }

    // ---------------------------------------------------------------- 지금 쓰는 PC
    @Test
    fun activePickerChoosesLeastIdleUnlockedOnline() {
        val p = ActivePicker()
        val t = 10_000_000L
        p.update("A", 5_000, false, t)
        p.update("B", 1_000, false, t)
        p.update("C", 0, true, t)                 // 잠김 → 제외
        assertEquals("B", p.pick(t, setOf("A", "B", "C")))
        assertEquals("A", p.pick(t, setOf("A", "C")))   // B 끊김
        p.update("A", 0, false, t + 3_000)        // A에서 방금 입력
        assertEquals("A", p.pick(t + 3_000, setOf("A", "B")))
    }

    @Test
    fun activePickerEmptyWhenAllIdleTooLong() {
        val p = ActivePicker()
        val t = 50_000_000L
        p.update("A", 100_000, false, t)
        assertEquals("A", p.pick(t, setOf("A")))
        // 받은 뒤 30초가 더 지나면 130초 → 120초 넘음 → 모두
        assertEquals("", p.pick(t + 30_000, setOf("A")))
        assertEquals("", ActivePicker().pick(t, setOf("A")))
        p.update("B", 0, true, t)
        p.remove("A")
        assertEquals("", p.pick(t, setOf("A", "B")))
    }
}
