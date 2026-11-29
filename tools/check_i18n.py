#!/usr/bin/env python3
"""界面英文覆盖自检。

用途：改完界面文案后跑一遍，确认「英文界面下不该出现中文」这件事没有回退。

检查三类（任一非空即退出码 1，可直接接 CI）：
  A 缺词条     字面量是完整句子，但 L.kt 字典里没有 → 英文界面会显示中文
  B 含插值     字面量带 $ 拼接，整句永远匹配不到字典 → 必须在代码里写显式英文分支
  C 未走字典   直接 TextView.text = "…" / setText("…") / .hint = "…" 等，
               绕过了 text()/smallBtn()/toast()/barButton() 的翻译出口

用法：
    python tools/check_i18n.py            # 从仓库根目录跑
    python tools/check_i18n.py --verbose  # 连「已包」的也逐条列出
    python tools/check_i18n.py --selftest # 注入探针文件，验证本脚本确实能抓到问题

退出码：0 = 干净；1 = 有遗漏；2 = 自检失败（脚本自身失效）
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
    # Notification / Notification.Builder 的各种文案入口
    re.compile(r"\.setTitle\(\s*" + LIT),
    re.compile(r"\.setContentTitle\(\s*" + LIT),
    re.compile(r"\.setContentText\(\s*" + LIT),
    re.compile(r"\.setSubText\(\s*" + LIT),
    re.compile(r"\.setSummaryText\(\s*" + LIT),
    re.compile(r"\.setContentInfo\(\s*" + LIT),
    re.compile(r"\.setLabel\(\s*" + LIT),
    re.compile(r"\.setTicker\(\s*" + LIT),
    re.compile(r"\.setDescription\(\s*" + LIT),
    re.compile(r"NotificationChannel\([^,]+,\s*" + LIT),
    # Toast.makeText(ctx, "...", ...)：第一个参数是 Context，可能是表达式
    # （AppCore.context() ?: c、getApplicationContext()…），所以不能用 [^)]*?
    # 那种写法遇到首参里的 ) 就停，这类调用会完全隐形。用有界任意字符（不含分号）。
    re.compile(r"\.makeText\([^;]{0,200}?" + LIT, re.S),
    # 已经包了 L.tr 的写法也纳入匹配，只为让统计里的「已包」数字有意义
    re.compile(r"\.text\s*=\s*L\.tr\([^,]+,\s*" + LIT),
    re.compile(r"\.setText\(\s*L\.tr\([^,]+,\s*" + LIT),
    re.compile(r"\.hint\s*=\s*L\.tr\([^,]+,\s*" + LIT),
    re.compile(r"\.makeText\([^;]{0,200}?L\.tr\([^;]{0,200}?" + LIT, re.S),
]

ESCAPES = {'"': '"', "\\": "\\", "n": "\n", "t": "\t", "r": "\r", "0": "\0",
           "$": "$", "u": "u"}  # \u 单独处理


def unescape(s: str) -> str:
    """Kotlin 字符串字面量 → 运行时文本。含 \\uXXXX 与常见单字符转义。"""
    out = []
    i = 0
    while i < len(s):
        c = s[i]
        if c != "\\" or i + 1 >= len(s):
            out.append(c)
            i += 1
            continue
        nxt = s[i + 1]
        if nxt == "u" and i + 5 < len(s) and re.fullmatch(r"[0-9A-Fa-f]{4}", s[i + 2:i + 6]):
            out.append(chr(int(s[i + 2:i + 6], 16)))
            i += 6
            continue
        out.append(ESCAPES.get(nxt, nxt))
        i += 2
    return "".join(out)


def dict_keys() -> set[str]:
    """L.kt 的全部键。允许跨行条目（键行以 to 结尾、值在下一行）。"""
    text = (SRC / "L.kt").read_text(encoding="utf-8")
    keys = set()
    for m in re.finditer(r'^\s+"((?:[^"\\]|\\.)*)"\s+to\s*"', text, re.M):
        keys.add(unescape(m.group(1)))
    for m in re.finditer(r'^\s+"((?:[^"\\]|\\.)*)"\s+to\s*$', text, re.M):
        keys.add(unescape(m.group(1)))
    return keys


def kotlin_files() -> list[pathlib.Path]:
    """扫全部 .kt：新增文件自动纳入，不用维护清单（L.kt 是字典本身，跳过）。"""
    return [p for p in sorted(SRC.glob("*.kt")) if p.name != "L.kt"]


def scan(keys: set[str], verbose: bool) -> tuple[int, list, list, list, list]:
    missing, interpolated, direct, wrapped = [], [], [], []

    for path in kotlin_files():
        name = path.name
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

        # C：直接赋值。取**整段匹配**的上下文判断是否已包 L.tr / L.isEn / if (en)：
# 多行调用（如 Toast.makeText(\n ctx,\n "…"\n)）必须把整段都算进来
        for pat in DIRECT_PATTERNS:
            for m in pat.finditer(src):
                lit = unescape(m.group(1))
                if not CJK.search(lit):
                    continue
                start_line = src[: m.start()].count("\n") + 1
                end_line = src[: m.end()].count("\n") + 1
                lo = max(0, start_line - 2)
                hi = min(len(lines), end_line + 1)
                ctx = "\n".join(lines[lo:hi])
                covered = ("L.tr(" in ctx or "L.isEn(" in ctx
                           or "if (en)" in ctx or "if (enUi" in ctx)
                if covered:
                    wrapped.append((name, start_line, lit))
                elif "$" in lit:
                    interpolated.append((name, start_line, "直接赋值", lit))
                else:
                    direct.append((name, start_line, "直接赋值", lit))

    # 同一处可能被多条正则命中（已包/未包两条都匹配），按 (文件, 行, 文本) 去重
    def dedup(rows):
        seen, out = set(), []
        for r in rows:
            key = (r[0], r[1], r[-1])
            if key in seen:
                continue
            seen.add(key)
            out.append(r)
        return out

    return (1 if (missing or interpolated or direct) else 0,
            dedup(missing), dedup(interpolated), dedup(direct), dedup(wrapped))


def report(rc_scan, missing, interpolated, direct, wrapped, verbose: bool) -> int:
    print(f"字典词条: {len(dict_keys())}")
    print(f"扫描文件: {len(kotlin_files())} 个 .kt")
    print(f"A 缺词条: {len(missing)}")
    print(f"B 含插值（需显式英文分支）: {len(interpolated)}")
    print(f"C 未走字典: {len(direct)}")
    print(f"已包 L.tr/L.isEn: {len(wrapped)}")

    for title, rows in (("A 缺词条", missing), ("B 含插值", interpolated), ("C 未走字典", direct)):
        if not rows:
            continue
        print(f"\n== {title} ==")
        for f, ln, where, lit in rows:
            print(f"  {f}:{ln}  [{where}]  {lit}")

    if verbose and wrapped:
        print("\n== 已包（仅参考） ==")
        for f, ln, lit in wrapped:
            print(f"  {f}:{ln}  {lit}")

    return rc_scan


PROBE = '''package com.shishifanyi.app

// 自检探针：故意写三处该被抓住的用法
object ZzProbe {
    fun a(v: android.widget.TextView) {
        v.text = "注入的直接赋值中文"
        v.hint = "注入的提示中文"
    }
}
'''

PROBE_DICT_PROBE = '''package com.shishifanyi.app

object ZzProbe {
    fun b(w: android.widget.TextView, s: String) {
        w.text = "注入的直接赋值中文"
        w.hint = "注入 $s 条插值中文"
    }

    fun t(c: android.content.Context) {
        android.widget.Toast.makeText(
            c,
            "注入的 makeText 中文",
            android.widget.Toast.LENGTH_SHORT
        ).show()
    }
}
'''

# M3 探针：makeText 首参是「含括号的表达式」，正则若用 [^)]*? 会完全漏掉
PROBE_EXPR_CTX = '''package com.shishifanyi.app

object ZzProbe {
    fun m(c: android.content.Context) {
        android.widget.Toast.makeText(
            AppCore.context() ?: c,
            "注入的表达式首参中文",
            android.widget.Toast.LENGTH_SHORT
        ).show()
    }
}
'''


def selftest() -> int:
    """注入探针文件，确认 A/B/C 三类都能被抓到；抓不到说明脚本失效。"""
    probe = SRC / "ZzProbe.kt"
    try:
        probe.write_text(PROBE_DICT_PROBE, encoding="utf-8")
        keys = dict_keys()
        rc, missing, interp, direct, _ = scan(keys, False)
        # 期望：直接赋值 2 条（.text + Toast.makeText），插值 1 条（.hint）
        ok = rc == 1 and len(direct) >= 2 and len(interp) >= 1
        has_maketext = any("makeText" in r[-1] for r in direct)
        ok = ok and has_maketext
        print(f"[selftest] 探针含直接赋值/makeText/插值 → rc={rc} direct={len(direct)} "
              f"interp={len(interp)} makeText={has_maketext} => {'OK' if ok else 'FAILED'}")
        if not ok:
            for row in direct:
                print("   ", row)
            return 2

        probe.write_text(PROBE, encoding="utf-8")
        rc, missing, interp, direct, _ = scan(keys, False)
        ok2 = rc == 1 and len(direct) >= 2
        print(f"[selftest] 探针含两条直接赋值 → rc={rc} direct={len(direct)} "
              f"=> {'OK' if ok2 else 'FAILED'}")
        if not ok2:
            return 2

        # M3：makeText 首参是含括号的表达式（[^)]*? 的正则会漏）
        probe.write_text(PROBE_EXPR_CTX, encoding="utf-8")
        rc, missing, interp, direct, _ = scan(keys, False)
        ok3 = rc == 1 and any("表达式首参" in r[-1] for r in direct)
        print(f"[selftest] makeText 首参为表达式 → rc={rc} direct={len(direct)} "
              f"=> {'OK' if ok3 else 'FAILED'}")
        return 0 if ok3 else 2
    finally:
        try:
            probe.unlink()
        except FileNotFoundError:
            pass


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--verbose", action="store_true")
    ap.add_argument("--selftest", action="store_true")
    args = ap.parse_args()

    if args.selftest:
        return selftest()

    rc, missing, interp, direct, wrapped = scan(dict_keys(), args.verbose)
    return report(rc, missing, interp, direct, wrapped, args.verbose)


if __name__ == "__main__":
    sys.exit(main())