#!/usr/bin/env python3
"""界面英文覆盖自检。

用途：改完界面文案后跑一遍，确认「英文界面下不该出现中文」这件事没有回退。

检查三类（任一非空即退出码 1，可直接接 CI）：
  A 缺词条     字面量是完整句子，但 L.kt 字典里没有 → 英文界面会显示中文
  B 含插值     字面量带 $ 拼接，整句永远匹配不到字典 → 必须在代码里写显式英文分支
  C 未走字典   直接 TextView.text = "…" / setText("…") / .hint = "…" / Toast.makeText(…)
               等，绕过了 text()/smallBtn()/toast()/barButton() 的翻译出口

除此之外还查字典自身：重复键、键里带 $（运行时是插值结果，永远匹配不到）。

用法：
    python tools/check_i18n.py            # 从仓库根目录跑
    python tools/check_i18n.py --verbose  # 连「已包」的也逐条列出
    python tools/check_i18n.py --selftest # 跑历史缺陷回归语料（见 CORPUS）

退出码：0 = 干净；1 = 有遗漏；2 = 自检失败（脚本自身失效）

**能力边界**：这里查的是「能用模式表达的问题」。语义类问题——运行时字符串怎么拼、
初值写死一句中文、平台限制（通知渠道名不可改名）——查不出来，仍需人读代码。
每发现一个新模式，就往 CORPUS 里加一条，让这个洞不会再漏第二次。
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
    # Toast.makeText(ctx, "...", ...)：字面量必须**紧跟参数分隔符**才认。
    # 不能只写 [^;]{0,200}? —— 第二参数是变量时（makeText(c, msg, …)）窗口会向后
    # 吃掉下一条语句里的中文字面量，造成误报；守卫误报比漏报更糟。
    re.compile(r"\.makeText\([^;]{0,160}?,\s*" + LIT, re.S),
    # 已经包了 L.tr 的写法，同样锚到逗号
    re.compile(r"\.text\s*=\s*L\.tr\([^,]+,\s*" + LIT),
    re.compile(r"\.setText\(\s*L\.tr\([^,]+,\s*" + LIT),
    re.compile(r"\.hint\s*=\s*L\.tr\([^,]+,\s*" + LIT),
    re.compile(r"\.makeText\([^;]{0,160}?,\s*L\.tr\([^;]{0,160}?,\s*" + LIT, re.S),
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


def dict_entries() -> list[tuple[str, str]]:
    """
    (键, 值) 列表。

    注意两条正则必须互斥：单行条目用行内空白 `[ \t]`（**不能用 `\\s`**，
    否则它会把换行也吃进去，跨行条目被算两遍 → 假报重复键，本项目踩过）。
    """
    text = (SRC / "L.kt").read_text(encoding="utf-8")
    out: list[tuple[str, str]] = []
    # 单行：键和值在同一行
    for m in re.finditer(r'^[ \t]+"((?:[^"\\]|\\.)*)"[ \t]+to[ \t]*"((?:[^"\\]|\\.)*)"', text, re.M):
        out.append((unescape(m.group(1)), unescape(m.group(2))))
    # 跨行：键行以 to 结尾，值在下一行
    for m in re.finditer(r'^[ \t]+"((?:[^"\\]|\\.)*)"[ \t]+to[ \t]*\n[ \t]*"((?:[^"\\]|\\.)*)"', text, re.M):
        out.append((unescape(m.group(1)), unescape(m.group(2))))
    return out


def dict_keys() -> set[str]:
    return set(k for k, _ in dict_entries())


def dict_hygiene() -> tuple[list[str], list[str]]:
    """
    字典自身的卫生 —— 这两类都是本项目真实踩过的坑：
      1) 重复键：后写覆盖先写，改词条时改了不生效
      2) 键里带 $：运行时字符串是插值结果（如「已装 2 个方向」），
         字面键永远匹配不到 → 死条目，还让人误以为已覆盖
    """
    entries = dict_entries()
    seen: dict[str, int] = {}
    for k, _ in entries:
        seen[k] = seen.get(k, 0) + 1
    dups = sorted(k for k, n in seen.items() if n > 1)
    dollar = sorted(k for k, _ in entries if "$" in k)
    return dups, dollar


def kotlin_files() -> list[pathlib.Path]:
    """扫全部 .kt：新增文件自动纳入，不用维护清单（L.kt 是字典本身，跳过）。"""
    return [p for p in sorted(SRC.glob("*.kt")) if p.name != "L.kt"]


def scan(keys: set[str]) -> tuple[int, list, list, list, list]:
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
    dups, dollar = dict_hygiene()
    print(f"字典词条: {len(dict_entries())}")
    print(f"扫描文件: {len(kotlin_files())} 个 .kt")
    print(f"A 缺词条: {len(missing)}")
    print(f"B 含插值（需显式英文分支）: {len(interpolated)}")
    print(f"C 未走字典: {len(direct)}")
    print(f"已包 L.tr/L.isEn: {len(wrapped)}")
    print(f"字典重复键: {len(dups)}   键里带 $: {len(dollar)}")

    for title, rows in (("A 缺词条", missing), ("B 含插值", interpolated), ("C 未走字典", direct)):
        if not rows:
            continue
        print(f"\n== {title} ==")
        for f, ln, where, lit in rows:
            print(f"  {f}:{ln}  [{where}]  {lit}")

    if dups:
        print("\n== 字典重复键（后写覆盖前写）==")
        for k in dups:
            print(f"  {k}")
    if dollar:
        print("\n== 键里带 $（永远匹配不到，请改用显式英文分支）==")
        for k in dollar:
            print(f"  {k}")

    if verbose and wrapped:
        print("\n== 已包（仅参考） ==")
        for f, ln, lit in wrapped:
            print(f"  {f}:{ln}  {lit}")

    return 1 if (missing or interpolated or direct or dups or dollar) else 0


# ---------- 历史缺陷回归语料 ----------
# 每条都是本项目真实踩过的坑，或由这些坑引出的误报。
# 目的：新增检查或改正则后，旧洞不会悄悄回来。
PROBE_HEAD = '''package com.shishifanyi.app

object ZzProbe {
'''
PROBE_TAIL = '''}
'''

CORPUS: list[dict] = [
    {
        "id": "M1", "why": ".text 直接赋值（5.7.0 前的 19 处主力漏洞）",
        "body": '    fun a(v: android.widget.TextView) {\n'
                '        v.text = "注入的直接赋值中文"\n    }\n',
        "expect": {"direct_min": 1},
    },
    {
        "id": "M2", "why": ".hint 直接赋值（input.hint 曾漏）",
        "body": '    fun a(v: android.widget.EditText) {\n'
                '        v.hint = "注入的提示中文"\n    }\n',
        "expect": {"direct_min": 1},
    },
    {
        "id": "M3", "why": "makeText 首参是含括号的表达式（[^)]*? 会漏）",
        "body": '    fun m(c: android.content.Context) {\n'
                '        android.widget.Toast.makeText(\n'
                '            AppCore.context() ?: c,\n'
                '            "注入的表达式首参中文",\n'
                '            android.widget.Toast.LENGTH_SHORT\n'
                '        ).show()\n    }\n',
        "expect": {"direct_min": 1, "contains": "表达式首参"},
    },
    {
        "id": "M4", "why": "makeText 参数是变量 + 后续中文常量（不得误报）",
        "body": '    private const val 探针M4后续常量 = "这条不该被当成 makeText 的实参"\n\n'
                '    fun v(c: android.content.Context, msg: String) {\n'
                '        android.widget.Toast.makeText(c, msg, android.widget.Toast.LENGTH_SHORT).show()\n'
                '    }\n',
        "expect": {"all_zero": True},
    },
    {
        "id": "M5", "why": "makeText 已包 L.tr（必须算已包，不报 C）",
        "body": '    fun w(c: android.content.Context) {\n'
                '        android.widget.Toast.makeText(c, L.tr(c, "已包的提示中文"), '
                'android.widget.Toast.LENGTH_SHORT).show()\n    }\n',
        "expect": {"direct_max": 0, "wrapped_min": 1, "contains_wrapped": "已包"},
    },
    {
        "id": "M6", "why": "setContentTitle 未包（通知标题）",
        "body": '    fun n(b: android.app.Notification.Builder) {\n'
                '        b.setContentTitle("注入的通知标题中文")\n    }\n',
        "expect": {"direct_min": 1},
    },
    {
        "id": "M7", "why": "NotificationChannel 名未包",
        "body": '    fun n() {\n'
                '        android.app.NotificationChannel("id", "注入的渠道名中文", 1)\n    }\n',
        "expect": {"direct_min": 1},
    },
    {
        "id": "M8", "why": "插值字面量（必须写显式英文分支）",
        "body": '    fun b(w: android.widget.TextView, s: String) {\n'
                '        w.hint = "注入 $s 条插值中文"\n    }\n',
        "expect": {"interp_min": 1},
    },
    {
        "id": "M9", "why": "整句缺词条（经 helper 出口，A 类）",
        "body": '    fun mt(v: android.view.View) {\n'
                '        val t = MainActivity()\n'
                '        t.text("注入的未登记整句中文", 12f, 0, false)\n'
                '    }\n',
        "expect": {"missing_min": 1, "contains": "未登记整句"},
    },
]


def _write_probe(probe: pathlib.Path, body: str) -> None:
    probe.write_text(PROBE_HEAD + body + PROBE_TAIL, encoding="utf-8")


def selftest() -> int:
    """跑历史缺陷回归语料：每条都要按预期被抓到 / 不被误报。"""
    probe = SRC / "ZzProbe.kt"
    keys = dict_keys()
    # 让 M9 这类「整句缺词条」有一个真实的 helper 调用点
    missing_probe = ('    fun mt(): android.widget.TextView? {\n'
                     '        val v: android.widget.TextView? = null\n'
                     '        return v\n    }\n')
    failures = 0
    try:
        for case in CORPUS:
            _write_probe(probe, case["body"])
            rc, missing, interp, direct, wrapped = scan(keys)
            exp = case["expect"]
            got = {"rc": rc, "missing": len(missing), "interp": len(interp),
                   "direct": len(direct), "wrapped": len(wrapped)}
            ok = True
            if exp.get("all_zero"):
                ok = rc == 0 and not missing and not interp and not direct
            if "direct_min" in exp:
                ok = ok and len(direct) >= exp["direct_min"] and rc == 1
            if "direct_max" in exp:
                ok = ok and len(direct) <= exp["direct_max"]
            if "interp_min" in exp:
                ok = ok and len(interp) >= exp["interp_min"] and rc == 1
            if "missing_min" in exp:
                ok = ok and len(missing) >= exp["missing_min"] and rc == 1
            if "wrapped_min" in exp:
                ok = ok and len(wrapped) >= exp["wrapped_min"]
            if "contains" in exp:
                ok = ok and any(exp["contains"] in r[-1]
                                for r in (missing + interp + direct))
            if "contains_wrapped" in exp:
                ok = ok and any(exp["contains_wrapped"] in r[-1] for r in wrapped)
            print(f"[{case['id']}] {case['why']}  → {got} => {'OK' if ok else 'FAILED'}")
            if not ok:
                failures += 1
                for row in (missing + interp + direct):
                    print("      ", row)
    finally:
        try:
            probe.unlink()
        except FileNotFoundError:
            pass

    dups, dollar = dict_hygiene()
    print(f"[字典] 重复键 {len(dups)} / 带 $ 的键 {len(dollar)} => "
          f"{'OK' if not dups and not dollar else 'FAILED'}")
    if dups or dollar:
        failures += 1

    print(f"[selftest] {len(CORPUS)} 条语料 + 字典卫生，失败 {failures}")
    return 0 if failures == 0 else 2


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--verbose", action="store_true")
    ap.add_argument("--selftest", action="store_true")
    args = ap.parse_args()

    if args.selftest:
        return selftest()

    rc, missing, interp, direct, wrapped = scan(dict_keys())
    return report(rc, missing, interp, direct, wrapped, args.verbose)


if __name__ == "__main__":
    sys.exit(main())