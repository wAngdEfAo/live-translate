package com.shishifanyi.app

import android.content.Context
import java.util.Locale

/**
 * 界面语言（中文 / English / 跟随系统）。
 *
 * 做法刻意选「运行时字典 + 在 UI helper 层翻译」而不是把 300 多条字面量搬进
 * `strings.xml`：界面全是代码搭的，`text()` / `smallBtn()` / `toggleRow()` / `toast()`
 * 这几处是唯一出口，在那里翻一次，上百个调用点一行都不用改。
 * 字典里没有的条目自动回退中文，不会出现空字符串或崩溃。
 */
object L {
    const val AUTO = "auto"
    const val ZH = "zh"
    const val EN = "en"

    /** 当前是否用英文界面。 */
    fun isEn(ctx: Context?): Boolean {
        val c = ctx ?: AppCore.context() ?: return false
        return when (Prefs.uiLang) {
            EN -> true
            ZH -> false
            else -> {
                val lang = c.resources.configuration.locales[0]?.language ?: "zh"
                lang != "zh"
            }
        }
    }

    /** 整句翻译；命中字典且当前是英文界面才替换，否则原样返回。 */
    fun tr(ctx: Context?, s: String): String {
        if (s.isEmpty()) return s
        if (!isEn(ctx)) return s
        return EN_DICT[s] ?: s
    }

    /**
     * 语言名。英文界面用 Locale 自带的英文名，避免再维护一张 59 行的对照表；
     * 中文界面沿用 [Languages] 里的中文名。
     */
    fun langName(ctx: Context?, code: String): String {
        if (!isEn(ctx)) return Languages.name(code)
        return try {
            val loc = if (code == "zh") Locale.SIMPLIFIED_CHINESE else Locale.forLanguageTag(code)
            val n = loc.getDisplayLanguage(Locale.ENGLISH)
            if (n.isNullOrBlank()) Languages.name(code)
            else n.replaceFirstChar { it.uppercase(Locale.ENGLISH) }
        } catch (t: Throwable) {
            Languages.name(code)
        }
    }

    // ---------- 字典 ----------
    // 只收「会显示给用户的完整句子/标签」；日志、拼接片段不进字典（回退中文即可）。

    private val EN_DICT: Map<String, String> = mapOf(
        // 标题与导航
        "实时翻译" to "Live Translate",
        "翻译与语言" to "Translation & languages",
        "权限与辅助" to "Permissions & helpers",
        "外观、存储与反馈" to "Appearance, storage & feedback",
        "关于" to "About",
        "显示悬浮窗" to "Show overlay",
        "关闭悬浮窗" to "Hide overlay",
        "开始翻译" to "Start translating",
        "开始翻译 · 目标语言 · 语言包 · 高精度模型" to "Start · target language · packs · high-accuracy model",
        "无障碍 · 悬浮窗 · 一键开启 · OCR 兜底" to "Accessibility · overlay · one-tap · OCR fallback",
        "主题 · 占用 · 导出语言包 · 反馈" to "Theme · storage · export · feedback",
        "版本 · 签名 · 许可 · 链接" to "Version · signature · licence · links",
        "屏幕上的外文，就地变成中文或英文  ·  " to "Foreign text on screen, replaced in place  ·  ",
        "提示：译文只在内存里保留最近 3 条，不写入磁盘、不上传。" to
            "Translations are kept in memory only (last 3), never written to disk or uploaded.",
        "展开 ▾" to "Expand ▾",
        "收起 ▴" to "Collapse ▴",
        "收起" to "Collapse",

        // 权限三步
        "1. 无障碍权限" to "1. Accessibility permission",
        "2. 悬浮窗权限" to "2. Overlay permission",
        "3. 离线语言包" to "3. Offline language packs",
        "3. 一键开启无障碍" to "3. One-tap accessibility",
        "用来读取屏幕上的文字" to "Used to read text on screen",
        "译文需要一个悬浮小窗来显示" to "Translations are drawn in a floating overlay",
        "去开启" to "Enable",
        "开启无障碍" to "Enable accessibility",
        "已开启无障碍" to "Accessibility enabled",
        "已关闭无障碍" to "Accessibility disabled",
        "无障碍已关闭" to "Accessibility is off",
        "在电脑 cmd 里执行一次下面这行授权，之后本页就能直接开关无障碍，" to
            "Run this once in a terminal on your computer, then this page can toggle accessibility itself,",
        "不用再进系统设置，也不会动到别的无障碍服务。" to
            "no system-settings trips, and other accessibility services are untouched.",
        "尚未授权，请先复制上面的命令在电脑 cmd 里执行一次" to
            "Not authorised yet — copy the command above and run it once in a terminal",
        "没有授权时点「开启无障碍」会提示去授权；也可以继续用第 1 张卡片手动开。" to
            "Without it, “Enable accessibility” only opens the permission screen; you can still enable it from the first card.",
        "复制命令" to "Copy command",
        "已复制，粘到 cmd 里执行" to "Copied — paste into a terminal",
        "写入未生效，请在系统设置里手动开启" to "Write had no effect; enable it manually in system settings",
        "写入未生效，请在系统设置里手动关闭" to "Write had no effect; disable it manually in system settings",

        // 语言包
        "翻译成：" to "Translate to:",
        "中文" to "Chinese",
        "英文" to "English",
        "下载" to "Download",
        "导入 zip" to "Import zip",
        "导出" to "Export",
        "删除" to "Delete",
        "当前文本" to "Current text",
        "单语言模型约 35MB；非英语语言翻中文要经英语中转，需下两个模型（约 70MB）。" to
            "One language model is ~35 MB; non-English → Chinese pivots through English, so two models are needed (~70 MB).",
        "换机或重装前先导出，之后在第 3 步用「导入 zip」还原，免下载。" to
            "Export before switching phones or reinstalling, then use “Import zip” in step 3 to restore without downloading.",
        "导出语言包为 zip" to "Export language packs as zip",
        "语言包已导出" to "Language packs exported",
        "\u2039 返回" to "\u2039 Back",
        "实时翻译 · 屏幕上的外文就地换成中文或英文" to "Live Translate · foreign text on screen, replaced in place with Chinese or English",
        "无法打开文件选择器" to "Cannot open the file picker",
        "无法打开保存界面" to "Cannot open the save dialog",
        "更新" to "Updates",
        "下载安装包" to "Download APK",
        "打开下载页" to "Open download page",
        "版本 · 更新 · 签名 · 许可 · 链接" to "Version · update · signature · licence · links",
        "自动" to "Auto",
        "自动检测" to "Auto-detect",
        "使用中 " to "in use ",
        "自带" to "built-in",
        "上" to "top",
        "下" to "bottom",
        "上↓" to "top↓",
        "下↑" to "bottom↑",
        "暂停" to "Pause",
        "开始" to "Start",
        "实时翻译 · 高精度模型包" to "Live Translate · high-accuracy model pack",
        "英→中 / 中→英，约 294MB" to "en→zh / zh→en, ~294 MB",
        "已开启" to "On",
        "未开启" to "Off",
        "有权限" to "Granted",
        "无权限" to "Not granted",
        "已就绪" to "Ready",
        "未下载" to "Not downloaded",
        "下载中" to "Downloading",
        "已暂停" to "Paused",
        "检查中…" to "Checking…",
        "检查中" to "Checking",
        "翻译中…" to "Translating…",
        "翻译中" to "Translating",
        "该语言组合不需要模型" to "This pair needs no model",
        "英语是枢纽语言，没有独立模型可删" to "English is the pivot language; it has no standalone model to delete",
        "没有可删除的模型" to "No model to delete",
        "删除失败（英语模型不可删）" to "Delete failed (the English pivot model can't be removed)",

        // 读取方式与开关
        "OCR 兜底（读不到文字时截屏识别）" to "OCR fallback (scan the screen when text can't be read)",
        "精准模式（每次截图识别，更准但更费电）" to
            "Accurate mode (scan on every change; more precise, more battery)",
        "读不到屏幕文字：请打开「OCR 兜底」并授权截屏（微信/网页类界面需要）" to
            "No on-screen text found: enable “OCR fallback” and grant screen capture (needed for WeChat and in-app browsers)",
        "这一屏没有可识别的文字（可能是禁止截屏的界面）" to
            "No readable text on this screen (it may be a secure window)",
        "已授权。点「显示悬浮窗」后开始截屏识别" to
            "Authorised. Tap “Show overlay” to start screen OCR.",
        "已授权。还需要悬浮窗权限，OCR 才会真正开始工作" to
            "Authorised. Overlay permission is still required before OCR can run.",
        "OCR 授权已失效，把「OCR 兜底」关掉再打开即可重新授权" to
            "Screen-capture permission expired — turn “OCR fallback” off and on to grant it again",
        "无法请求截屏权限：" to "Cannot request screen capture: ",

        // 高精度引擎
        "高精度引擎（可选）" to "High-accuracy engine (optional)",
        "OPUS-MT int8 英⇄中，长句更通顺，但慢；模型 294MB 需单独下载。" to
            "OPUS-MT int8 for English ⇄ Chinese: smoother on long sentences but slower; the 294 MB pack is downloaded separately.",
        "引擎：" to "Engine:",
        "标准" to "Standard",
        "高精度" to "High-accuracy",
        "下载模型包" to "Download model pack",
        "高级（自测 / 下载选项）" to "Advanced (self-test / download options)",
        "仅长句用高精度（短文案仍走 ML Kit）" to
            "Use high-accuracy only for long sentences (short strings stay on ML Kit)",
        "仅 Wi-Fi 下载模型（语言包与高精度模型都算）" to
            "Wi-Fi only for model downloads (language packs and the high-accuracy pack)",
        "填入基准句" to "Fill benchmark sentence",
        "精翻这段" to "Translate this",
        "输入一句原文，试试高精度引擎" to "Type a sentence to try the high-accuracy engine",
        "未安装模型包（英→中约 146MB，中→英约 146MB）" to
            "No model pack installed (~146 MB per direction)",
        "已安装：" to "Installed: ",
        "模型包已导出" to "Model pack exported",
        "还没有可导出的模型包" to "No model pack to export",
        "正在打包…" to "Packing…",
        "正在打包模型…" to "Packing the model…",
        "正在导入…" to "Importing…",
        "正在导入模型包，请稍候…" to "Importing the model pack, please wait…",
        "校验中" to "Verifying",
        "校验并导入中…（约 294MB，需要一会儿）" to
            "Verifying and importing… (~294 MB, this takes a while)",
        "已有完整模型包，正在校验并导入…" to "Full pack already downloaded — verifying and importing…",
        "正在下载中，请稍候" to "Downloading, please wait",
        "下载完成，正在导入…" to "Download complete, importing…",
        "准备下载…" to "Preparing download…",
        "开始下载" to "Starting download",
        "开始下载（仅 Wi-Fi）" to "Starting download (Wi-Fi only)",
        "下载已取消" to "Download cancelled",
        "检查下载状态…" to "Checking download…",
        "没有可用的下载地址，长按按钮可复制地址自行下载" to
            "No download URL available; long-press the button to copy the URL and fetch it yourself",
        "没有可用的下载地址" to "No download URL available",
        "下载地址已复制，可用浏览器下载后点「导入 zip」" to
            "URL copied — fetch it in a browser, then tap “Import zip”",
        "当前不是 Wi-Fi，已开启「仅 Wi-Fi 下载」；请连 Wi-Fi 或先关掉该开关" to
            "Not on Wi-Fi while “Wi-Fi only” is on. Connect to Wi-Fi or turn that off.",
        "已停止：当前不是 Wi-Fi（已开启「仅 Wi-Fi 下载」）。已下载的部分会被丢弃，回到 Wi-Fi 请重新点下载。" to
            "Stopped: not on Wi-Fi (“Wi-Fi only” is on). Partial data is discarded — tap download again on Wi-Fi.",
        "等待网络（已限制仅 Wi-Fi，切到 Wi-Fi 会继续）" to
            "Waiting for network (Wi-Fi only; resumes on Wi-Fi)",
        "等待重试" to "Waiting to retry",
        "传输中断" to "Transfer interrupted",
        "无法续传" to "Cannot resume",
        "文件已存在" to "File already exists",
        "存储空间不足" to "Not enough storage",
        "服务器返回异常" to "Server error",
        "重定向过多" to "Too many redirects",
        "网络错误" to "Network error",
        "未知错误" to "Unknown error",
        "下载的文件不见了，请重新下载" to "The downloaded file is gone; please download again",
        "校验失败（sha256 不匹配），文件已删除，请重新下载" to
            "Verification failed (sha256 mismatch); the file was deleted, please download again",
        "（已开启「仅 Wi-Fi 下载」，请连 Wi-Fi 或先关掉该开关）" to
            " (“Wi-Fi only” is on: connect to Wi-Fi or turn it off)",
        "已切到高精度（仅英⇄中，长句优先）" to
            "Switched to high-accuracy (English ⇄ Chinese, long sentences first)",
        "已切回标准引擎" to "Switched back to the standard engine",

        // 存储 / 反馈 / 主题
        "存储" to "Storage",
        "应用数据 " to "App data ",
        "安装包 " to "APK ",
        "离线模型 " to "Offline models ",
        "缓存 " to "Cache ",
        "计算中…" to "Calculating…",
        "存储不可用" to "Storage unavailable",
        "反馈" to "Feedback",
        "反馈与链接" to "Feedback & links",
        "GitHub 仓库" to "GitHub repository",
        "邮件反馈" to "Email feedback",
        "复制诊断信息" to "Copy diagnostics",
        "诊断信息已复制" to "Diagnostics copied",
        "主题" to "Theme",
        "主题：" to "Theme:",
        "浅色" to "Light",
        "深色" to "Dark",
        "跟随系统" to "Follow system",
        "界面语言" to "Language",
        "界面语言：" to "Language:",
        "覆盖层控制条固定深色：它浮在任意内容（含白底网页）之上，浅色会看不清。" to
            "The overlay bar stays dark: it floats above arbitrary content (including white pages), where a light bar would be hard to read.",

        // 关于页
        "应用" to "App",
        "名称" to "Name",
        "版本" to "Version",
        "包名" to "Package",
        "运行环境" to "Runtime",
        "机型" to "Device",
        "签名证书（SHA-256）" to "Signing certificate (SHA-256)",
        "只有指纹与旧版本一致，新包才能直接覆盖安装；不一致说明签名换了，需要卸载重装。" to
            "Only a matching fingerprint allows an in-place upgrade; a mismatch means the signing key changed and you must uninstall first.",
        "翻译引擎" to "Translation engines",
        "默认引擎" to "Default engine",
        "Google ML Kit（离线，59 种语言，以英语为枢纽）" to
            "Google ML Kit (offline, 59 languages, English as pivot)",
        "ML Kit 翻译" to "ML Kit translation",
        "语言识别" to "Language ID",
        "高精度模型" to "High-accuracy model",
        "许可" to "Licence",
        "高精度模型为 Helsinki-NLP 的 OPUS-MT，许可 CC-BY 4.0，分发需保留署名。" to
            "The high-accuracy model is Helsinki-NLP's OPUS-MT, licensed CC-BY 4.0; keep the attribution when redistributing.",
        "APK 内打包的 Google ML Kit 组件受 Google 自身条款约束；" to
            "The bundled Google ML Kit components are governed by Google's own terms;",
        "本软件的代码编写与发布均由 AI 完成。" to "The code and releases of this software are produced by AI.",
        "没有可用的浏览器，可直接访问 github.com/wAngdEfAo/live-translate/issues" to
            "No browser available; visit github.com/wAngdEfAo/live-translate/issues",
        "没有邮件客户端，可手动发到 qzwtml@outlook.com" to
            "No email app; write to qzwtml@outlook.com",
        "读不到签名信息" to "Could not read signing info",
        "复制失败" to "Copy failed",
        "打不开关于页：" to "Cannot open About: ",

        // 覆盖层控制条
        "刷新" to "Refresh",
        "历史" to "History",
        "覆盖翻译" to "Overlay translation",
        "覆盖翻译运行中" to "Overlay translation running",
        "翻译已暂停" to "Translation paused",
        "控制条已复位" to "Control bar reset",
        "截屏识别" to "Screen OCR",
        "截屏识别待命" to "Screen OCR idle",
        "上方" to "Top",
        "下方" to "Bottom",
        "只保留一个语言对" to "Only one language pair",
        "英译英" to "English → English",
        "点此回到设置" to "Tap to open settings",
        "点此重新开启无障碍取词" to "Tap to re-enable text capture",

        // 自测与提示
        "先输入一句原文" to "Type a sentence first",
        "等这次结果出来再点（每次都是真解码）" to
            "Wait for this result before tapping again (every run is a real decode)",
        "已清空该方向的延迟样本" to "Cleared the latency samples for this direction",
        "内存压力静默期，约 " to "Memory-pressure cool-down, about ",
        "秒后再测" to " s before measuring",
        "「自动检测」不需要下载，请在列表里选一个具体语言" to
            "Auto-detect needs no download — pick a specific language in the list",
        "请先选具体语言，「自动检测」不能用来下载" to
            "Pick a specific language first; auto-detect can't be downloaded",
        "翻译目标已切换到" to "Target language switched to ",
        "已切换：" to "Switched: ",
    )
}
