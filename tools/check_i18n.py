#!/usr/bin/env python3
"""界面英文覆盖自检。

用途：改完界面文案后跑一遍，确认「英文界面下不该出现中文」这件事没有回退。

检查三类：
  A 缺词条     字面量是完整句子，但 L.kt 字典里没有 → 英文界面会显示中文
  B 含插值     字面量带 $ 拼接，整句永远匹配不到字典 → 必须在代码里写显式英文分支
  C 未走字典   直接 TextView.text = "…" / setText("…") / .hint = "…" 等，
               绕过了 text()/smallBtn()/toast()/barButton() 的翻译出口

用法：
    python tools/check_i18n.py            # 从仓库根目录跑
    python tools/check_i18n.py --verbose  # 连 C 类也逐条列出

退出码：发现 A 类或 C 类时返回 1（可直接放进 CI）。
"""
from __future__ import annotations

import argparse
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
SRC = ROOT / "app" / "src" / "main" / "java" / "com" / "shishifanyi" / "app"

CJK = re.compile(r"[\u4e00-\u9fff]")
# 一个 Java/Kotlin 字符串字面量（不跨越换行，处理 \" 与 \\）
LIT = r'"((?:[^"\\\r\n]|\\.)*)"'

# 会经过 L.tr 的出口：第一个字符串参数会被翻译
TRANSLATED_CALLS = [
    "text", "smallBtn", "toast", "toggleRow", "barButton",
    "collapsibleSection", "stepCard", "sectionRow", "kv", "card",
]

# 直接赋值/直接传给系统控件的地方：这些不会经过 L.tr
DIRECT_PATTERNS = [
    re.compile(r"\.text\s*=\s*" + LIT),
    re.compile(r"\.setText\(\s*" + LIT),
    re.compile(r"\.hint\s*=\s*" + LIT),
    re.compile(r"\.setHint\(\s*" + LIT),
    re.compile(r"\.setContentTitle\(\s*" + LIT),
    re.compile(r"\.setContentText\(\s*" + LIT),
    re.compile(r"\.setTicker\(\s*" + LIT),
    re.compile(r"NotificationChannel\([^,]+,\s*" + LIT),
    re.compile(r"\.setDescription\(\s*" + LIT),
    # 已经包了 L.tr 的写法也纳入匹配，只为让统计里的「已包」数字有意义
    re.compile(r"\.text\s*=\s*L\.tr\([^,]+,\s*" + LIT),
    re.compile(r"\.setText\(\s*L\.tr\([^,]+,\s*" + LIT),
    re.compile(r"\.hint\s*=\s*L\.tr\([^,]+,\s*" + LIT),
]

# 按行分类用：这一行是不是在给某个会显示给用户的控件赋值
ASSIGN_LINE = re.compile(
    r"\.(?:text|hint)\s*[+]?=|\.set(?:Text|Hint|ContentText|ContentTitle|Ticker|Description)\("
    r"|NotificationChannel\(")

KOTLIN_FILES = ["MainActivity.kt", "AboutActivity.kt", "OverlayService.kt",
                "OcrService.kt", "EngineDownloader.kt", "EnginePack.kt",
                "AppCore.kt", "LanguagePack.kt", "ThemeMode.kt"]


def unescape(s: str) -> str:
    return (s.replace('\\"', '"').replace("\\n", "\n").replace("\\t", "\t")
             .replace("\\\\", "\\"))


def dict_keys() -> set[str]:
    """L.kt 的全部键。允许跨行条目（键行以 to 结尾、值在下一行）。"""
    text = (SRC / "L.kt").read_text(encoding="utf-8")
    keys = set()
    for m in re.finditer(r'^\s+"((?:[^"\\]|\\.)*)"\s+to\s*"', text, re.M):
        keys.add(unescape(m.group(1)))
    for m in re.finditer(r'^\s+"((?:[^"\\]|\\.)*)"\s+to\s*$', text, re.M):
        keys.add(unescape(m.group(1)))
    return keys


def scan(keys: set[str], verbose: bool) -> int:
    missing, interpolated, direct, wrapped = [], [], [], []

    for name in KOTLIN_FILES:
        path = SRC / name
        if not path.exists():
            continue
        src = path.read_text(encoding="utf-8")
        lines = src.split("\n")

        # A / B：经过 L.tr 的出口
        for helper in TRANSLATED_CALLS:
            for m in re.finditer(helper + r"\(\s*" + LIT, src):
                lit = unescape(m.group(1))
                if not CJK.search(lit):
                    continue
                line_no = src[: m.start()].count("\n") + 1
                if "$" in lit:
                    interpolated.append((name, line_no, helper, lit))
                elif lit not in keys:
                    missing.append((name, line_no, helper, lit))

        # C：直接赋值。用字面量模式匹配（能抓到 `.text =` 后换行的跨行赋值），
# 再取该处上下文判断是否已经包了 L.tr / L.isEn / if (en)
        for pat in DIRECT_PATTERNS:
            for m in pat.finditer(src):
                lit = unescape(m.group(1))
                if not CJK.search(lit):
                    continue
                line_no = src[: m.start()].count("\n") + 1
                # 上下文：本行 + 前后各一行，跨行赋值也能覆盖
                lo = max(0, line_no - 2)
                hi = min(len(lines), line_no + 1)
                ctx = "\n".join(lines[lo:hi])
                covered = ("L.tr(" in ctx or "L.isEn(" in ctx or "if (en)" in ctx
                           or "if (enUi" in ctx)
                if covered:
                    wrapped.append((name, line_no, lit))
                elif "$" in lit:
                    interpolated.append((name, line_no, "直接赋值", lit))
                else:
                    direct.append((name, line_no, "直接赋值", lit))

    print(f"字典词条: {len(dict_keys())}")
    print(f"经出口但缺词条的整句 (A): {len(missing)}")
    print(f"含插值、需显式英文分支 (B): {len(interpolated)}")
    print(f"直接赋值且未走字典 (C): {len(direct)}")
    print(f"直接赋值但已包 L.tr/L.isEn: {len(wrapped)}")

    for title, rows in (("A 缺词条", missing), ("B 含插值", interpolated), ("C 未走字典", direct)):
        if not rows:
            continue
        print(f"\n== {title} ==")
        for f, ln, where, lit in rows:
            print(f"  {f}:{ln}  [{where}]  {lit}")

    if verbose and wrapped:
        print("\n== 已包（仅参考）==")
        for f, ln, lit in wrapped:
            print(f"  {f}:{ln}  {lit}")

    return 1 if (missing or direct) else 0


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--verbose", action="store_true")
    args = ap.parse_args()
    return scan(dict_keys(), args.verbose)


if __name__ == "__main__":
    sys.exit(main())