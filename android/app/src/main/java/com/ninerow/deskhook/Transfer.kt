package com.ninerow.deskhook

import android.content.ContentValues
import android.content.Context
import android.net.Uri
import android.os.Environment
import android.provider.MediaStore
import android.provider.OpenableColumns
import android.webkit.MimeTypeMap
import okhttp3.HttpUrl.Companion.toHttpUrl
import okhttp3.MediaType
import okhttp3.MediaType.Companion.toMediaType
import okhttp3.Request
import okhttp3.RequestBody
import okio.BufferedSink
import okio.source
import org.json.JSONObject
import java.util.UUID

/** 파일 주고받기: PC → 폰(file_offer 내려받기), 폰 → PC(POST /upload). */
object Transfer {

    /** 파일 이름에서 쓸 수 없는 글자를 걷어낸다. */
    fun safeName(name: String?): String {
        var n = (name ?: "").replace('\\', '/').substringAfterLast('/').replace("\u0000", "").trim()
        for (ch in "<>:\"/\\|?*") n = n.replace(ch, '_')
        n = n.trim('.', ' ')
        return n.take(180).ifEmpty { "file" }
    }

    private fun mimeOf(name: String): String {
        val ext = name.substringAfterLast('.', "").lowercase()
        return MimeTypeMap.getSingleton().getMimeTypeFromExtension(ext) ?: "application/octet-stream"
    }

    /** 받은 파일이 들어갈 폴더: Download/<앱 이름> */
    fun folder(ctx: Context): String = Environment.DIRECTORY_DOWNLOADS + "/" + safeName(ctx.getString(R.string.app_name))

    // ================================================================ PC → 폰
    /** file_offer{id,name,size}를 받아 GET /files/<fid>로 내려받아 MediaStore 다운로드 폴더에 저장. */
    fun download(ctx: Context, pc: PcInfo, offer: JSONObject) {
        val fid = offer.optString("id")
        val name = safeName(offer.optString("name"))
        if (fid.isEmpty()) return
        val resolver = ctx.contentResolver
        var uri: Uri? = null
        var got = 0L
        val ok = try {
            val url = (pc.baseUrl() + "/files/").toHttpUrl().newBuilder()
                .addPathSegment(fid).addQueryParameter("token", pc.token).build()
            Net.bulk.newCall(Request.Builder().url(url).get().build()).execute().use { r ->
                if (!r.isSuccessful) throw java.io.IOException("http ${r.code}")
                val values = ContentValues().apply {
                    put(MediaStore.Downloads.DISPLAY_NAME, name)
                    put(MediaStore.Downloads.MIME_TYPE, mimeOf(name))
                    put(MediaStore.Downloads.RELATIVE_PATH, folder(ctx))
                    put(MediaStore.Downloads.IS_PENDING, 1)
                }
                uri = resolver.insert(MediaStore.Downloads.EXTERNAL_CONTENT_URI, values)
                    ?: throw java.io.IOException("insert")
                resolver.openOutputStream(uri!!)!!.use { out ->
                    r.body!!.byteStream().use { inp ->
                        val buf = ByteArray(256 * 1024)
                        while (true) {
                            val n = inp.read(buf)
                            if (n < 0) break
                            out.write(buf, 0, n)
                            got += n
                        }
                    }
                }
                resolver.update(uri!!, ContentValues().apply { put(MediaStore.Downloads.IS_PENDING, 0) }, null, null)
            }
            true
        } catch (e: Exception) {
            uri?.let { try { resolver.delete(it, null, null) } catch (_: Exception) {} }
            false
        }
        if (ok) {
            Hub.recordFile(
                JSONObject().put("id", fid).put("name", name).put("size", got)
                    .put("dir", "to_phone").put("pc", pc.id).put("time", System.currentTimeMillis())
            )
        }
        Notify.fileReceived(ctx, name, pc.name, if (ok) uri else null, ok)
    }

    // ================================================================ 폰 → PC
    class Item(val uri: Uri, val name: String, val size: Long)

    /** 공유받은 uri의 이름·크기. */
    fun describe(ctx: Context, uri: Uri): Item {
        var name: String? = null
        var size = -1L
        try {
            ctx.contentResolver.query(uri, arrayOf(OpenableColumns.DISPLAY_NAME, OpenableColumns.SIZE), null, null, null)
                ?.use { c ->
                    if (c.moveToFirst()) {
                        val ni = c.getColumnIndex(OpenableColumns.DISPLAY_NAME)
                        val si = c.getColumnIndex(OpenableColumns.SIZE)
                        if (ni >= 0) name = c.getString(ni)
                        if (si >= 0 && !c.isNull(si)) size = c.getLong(si)
                    }
                }
        } catch (e: Exception) {
            // 이름을 못 얻으면 아래 기본값
        }
        return Item(uri, safeName(name ?: uri.lastPathSegment), size)
    }

    /** 파일 바이트를 흘려 보내는 본문(메모리에 통째로 올리지 않음). */
    private class StreamBody(val ctx: Context, val item: Item, val onBytes: (Long) -> Unit) : RequestBody() {
        override fun contentType(): MediaType = "application/octet-stream".toMediaType()
        override fun contentLength(): Long = item.size
        override fun writeTo(sink: BufferedSink) {
            val inp = ctx.contentResolver.openInputStream(item.uri) ?: throw java.io.IOException("open")
            inp.source().use { src ->
                var total = 0L
                val buf = okio.Buffer()
                while (true) {
                    val n = src.read(buf, 256 * 1024)
                    if (n < 0) break
                    sink.write(buf, n)
                    total += n
                    onBytes(total)
                }
            }
        }
    }

    /** POST /upload?token=&name=&id= 로 PC 하나에 보낸다. 성공하면 파일 기록을 남긴다. */
    fun upload(ctx: Context, pc: PcInfo, item: Item, onBytes: (Long) -> Unit = {}): Boolean {
        val fid = UUID.randomUUID().toString().replace("-", "").take(16)
        return try {
            val url = (pc.baseUrl() + "/upload").toHttpUrl().newBuilder()
                .addQueryParameter("token", pc.token)
                .addQueryParameter("name", item.name)
                .addQueryParameter("id", fid)
                .build()
            val ok = Net.bulk.newCall(Request.Builder().url(url).post(StreamBody(ctx, item, onBytes)).build())
                .execute().use { r ->
                    if (r.code == 401) Store.markNeedsPair(pc.id)
                    r.isSuccessful
                }
            if (ok) {
                Hub.recordFile(
                    JSONObject().put("id", fid).put("name", item.name).put("size", item.size)
                        .put("dir", "to_pc").put("pc", pc.id).put("time", System.currentTimeMillis())
                )
            }
            ok
        } catch (e: Exception) {
            android.util.Log.w("Deskhook", "upload failed: ${item.name}", e)
            false
        }
    }
}
