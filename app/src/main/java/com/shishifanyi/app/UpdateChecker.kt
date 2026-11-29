package com.shishifanyi.app

import android.content.Context
import android.util.Log
import org.json.JSONObject
import java.net.HttpURLConnection
import java.net.URL

/**
 * 检查更新：查 GitHub Releases 的 latest（正式版），与本地 versionName 比对。
 *
 * 几个刻意的取舍：
 * - **只接收正式版**。`/releases/latest` 本身排除 prerelease，这里再显式判断一次
 *   `prerelease` 字段——万一某个测试版被手工标成 latest，也不能推给用户。
 * - **不自动下载**。APK 37MB，静默下载再引导安装既费流量又要 REQUEST_INSTALL_PACKAGES 权限，
 *   所以发现新版只给一个「在浏览器打开下载页」的按钮，下载与安装交给系统。
 * - **不做后台轮询**。只在用户点「检查更新」时联网，避免无谓的唤醒与请求。
 * - 请求带 User-Agent：GitHub API 对无 UA 的请求会直接 403。
 */
object UpdateChecker {
    private const val TAG = "Update"

    private const val API_LATEST =
        "https://api.github.com/repos/wAngdEfAo/live-translate/releases/latest"
    private const val RELEASES_PAGE =
        "https://github.com/wAngdEfAo/live-translate/releases"

    /** 查到的版本信息。只会是正式版（[prerelease] 恒为 false，保留字段用于显式判断）。 */
    data class Latest(
        val tag: String,
        val version: String,
        val pageUrl: String,
        val apkUrl: String?,
        val apkBytes: Long,
        val prerelease: Boolean = false
    ) {
        /** 优先直达 APK，拿不到资产才退回发布页。 */
        val downloadUrl: String get() = apkUrl?.takeIf { it.isNotBlank() } ?: pageUrl
    }

    /** 错误码：最新发布只有测试版（/releases/latest 几乎不可能返回，留作防御）。 */
    const val ERR_PRERELEASE = "prerelease"

    /** 下载页（查不到具体资产时的兜底）。 */
    fun releasesPage(): String = RELEASES_PAGE

    /** 本地版本名，例如 "5.8.0"。走 PackageManager，不依赖 BuildConfig（AGP 8 默认不生成）。 */
    fun currentVersion(ctx: Context): String = try {
        ctx.packageManager.getPackageInfo(ctx.packageName, 0).versionName ?: "0"
    } catch (t: Throwable) {
        Log.w(TAG, "读取版本失败: " + t.message)
        "0"
    }

    /**
     * 比较版本：按 . 分段转数字逐段比，缺失段补 0，非数字段视为 0。
     * 返回 true 表示 [latest] 比 [current] 新。
     */
    fun isNewer(latest: String, current: String): Boolean {
        val a = parts(latest)
        val b = parts(current)
        val n = maxOf(a.size, b.size)
        for (i in 0 until n) {
            val x = a.getOrElse(i) { 0 }
            val y = b.getOrElse(i) { 0 }
            if (x != y) return x > y
        }
        return false
    }

    private fun parts(v: String): List<Int> = v.trim()
        .removePrefix("v")
        .removePrefix("V")
        .split('.', '-', '_', '+')
        .map { seg -> seg.takeWhile { it.isDigit() }.toIntOrNull() ?: 0 }

    /**
     * 联网查询。回调在**后台线程**触发，调用方自行切回主线程。
     * @param cb (最新版本信息, 错误文案)；二者互斥。
     */
    fun fetch(cb: (Latest?, String?) -> Unit) {
        Thread {
            var conn: HttpURLConnection? = null
            try {
                conn = (URL(API_LATEST).openConnection() as HttpURLConnection).apply {
                    requestMethod = "GET"
                    connectTimeout = 8000
                    readTimeout = 12000
                    setRequestProperty("Accept", "application/vnd.github+json")
                    setRequestProperty("User-Agent", "live-translate-android")
                }
                val code = conn.responseCode
                if (code != 200) {
                    cb(null, "HTTP $code")
                    return@Thread
                }
                val text = conn.inputStream.bufferedReader().use { it.readText() }
                val o = JSONObject(text)
                // 显式挡一道：即使某个测试版被标成 latest，也不拿来推给用户
                if (o.optBoolean("prerelease", false)) {
                    Log.w(TAG, "最新发布是 prerelease，忽略")
                    cb(null, ERR_PRERELEASE)
                    return@Thread
                }
                val tag = o.optString("tag_name", "")
                val page = o.optString("html_url", RELEASES_PAGE)

                var apkUrl: String? = null
                var apkBytes = 0L
                val assets = o.optJSONArray("assets")
                if (assets != null) {
                    for (i in 0 until assets.length()) {
                        val a = assets.optJSONObject(i) ?: continue
                        val name = a.optString("name", "")
                        if (name.endsWith("-release.apk")) {
                            apkUrl = a.optString("browser_download_url", "") ?: ""
                            apkBytes = a.optLong("size", 0L)
                            break
                        }
                    }
                }
                val version = tag.removePrefix("v").removePrefix("V")
                cb(Latest(tag, version, page.ifBlank { RELEASES_PAGE }, apkUrl, apkBytes,
                    prerelease = false), null)
            } catch (t: Throwable) {
                Log.w(TAG, "检查更新失败: " + t.message)
                cb(null, t.message ?: t.javaClass.simpleName)
            } finally {
                try {
                    conn?.disconnect()
                } catch (t: Throwable) {
                    // 忽略
                }
            }
        }.start()
    }

    // ---------- 上次检查时间（持久化：重启后仍显示「3 小时前」） ----------

    fun lastCheckAt(): Long = Prefs.updateLastAt

    fun markChecked() {
        Prefs.updateLastAt = System.currentTimeMillis()
    }

    /** 给界面用的相对时间文案。 */
    fun sinceText(ctx: Context): String {
        val last = lastCheckAt()
        if (last <= 0L) return if (L.isEn(ctx)) "never checked" else "还没检查过"
        val min = (System.currentTimeMillis() - last) / 60_000L
        val en = L.isEn(ctx)
        return when {
            min < 1 -> if (en) "just now" else "刚刚"
            min < 60 -> if (en) "$min min ago" else "$min 分钟前"
            else -> {
                val h = min / 60
                if (en) "$h h ago" else "$h 小时前"
            }
        }
    }
}
