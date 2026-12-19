# -*- coding: utf-8 -*-
"""Markdown -> 纯文本：给不想装 Markdown 软件的人看的版本。

用法：
    python installer/md2txt.py <src.md> <dst.txt>

只做「读得顺」这一件事：标题加下划线、去掉 ** __ ` 这些标记、
表格转成等宽列、链接保留文字和地址。
"""
import re
import sys
import unicodedata
from pathlib import Path


def _w(s):
    """显示宽度：中文算 2，其它算 1"""
    return sum(2 if unicodedata.east_asian_width(c) in "WF" else 1 for c in s)


def _pad(s, width):
    return s + " " * max(0, width - _w(s))


def md2txt(text):
    lines = text.splitlines()
    out = []
    i = 0
    in_code = False

    while i < len(lines):
        ln = lines[i]

        # 代码块
        if ln.strip().startswith("```"):
            in_code = not in_code
            if not in_code:
                out.append("")
            i += 1
            continue
        if in_code:
            out.append("    " + ln)
            i += 1
            continue

        # 表格：连续的 | 开头行
        if ln.lstrip().startswith("|") and i + 1 < len(lines) and \
                re.match(r"^\s*\|[\s:|-]+\|\s*$", lines[i + 1]):
            rows = []
            while i < len(lines) and lines[i].lstrip().startswith("|"):
                raw = lines[i].strip().strip("|")
                cells = [c.strip() for c in raw.split("|")]
                if not re.match(r"^[\s:|-]+$", "|".join(cells)):
                    rows.append(cells)
                i += 1
            if rows:
                ncol = max(len(r) for r in rows)
                widths = [0] * ncol
                for r in rows:
                    for k, c in enumerate(r):
                        widths[k] = max(widths[k], _w(_clean(c)))
                for r in rows:
                    cells = [_pad(_clean(c), widths[k]) for k, c in enumerate(r)]
                    out.append("  " + "  ".join(cells).rstrip())
            out.append("")
            continue

        # 标题
        m = re.match(r"^(#{1,6})\s+(.*)$", ln)
        if m:
            level = len(m.group(1))
            title = _clean(m.group(2))
            out.append("")
            if level == 1:
                out.append("=" * min(70, max(20, _w(title))))
                out.append(title)
                out.append("=" * min(70, max(20, _w(title))))
            elif level == 2:
                out.append(title)
                out.append("-" * min(70, max(12, _w(title))))
            else:
                out.append("【" + title + "】")
            out.append("")
            i += 1
            continue

        # 分隔线
        if re.match(r"^\s*([-*_])\1{2,}\s*$", ln):
            out.append("-" * 60)
            i += 1
            continue

        # 引用块
        if ln.lstrip().startswith(">"):
            out.append("  " + _clean(ln.lstrip()[1:].strip()))
            i += 1
            continue

        # 列表：统一成「· 」或「1. 」并加缩进
        m = re.match(r"^(\s*)[-*+]\s+(.*)$", ln)
        if m:
            out.append(m.group(1) + "· " + _clean(m.group(2)))
            i += 1
            continue

        out.append(_clean(ln))
        i += 1

    # 压掉连续空行
    res = []
    for ln in out:
        if ln.strip() == "" and res and res[-1].strip() == "":
            continue
        res.append(ln.rstrip())
    while res and res[0].strip() == "":
        res.pop(0)
    while res and res[-1].strip() == "":
        res.pop()
    return "\n".join(res) + "\n"


def _clean(s):
    s = re.sub(r"!\[[^\]]*\]\([^)]*\)", "", s)                 # 图片
    s = re.sub(r"\[([^\]]+)\]\(([^)]+)\)", r"\1（\2）", s)      # 链接
    s = re.sub(r"\*\*([^*]+)\*\*", r"\1", s)                   # 粗体
    s = re.sub(r"(?<!\*)\*([^*]+)\*(?!\*)", r"\1", s)          # 斜体
    s = re.sub(r"`([^`]+)`", r"\1", s)                         # 行内代码
    s = re.sub(r"~~([^~]+)~~", r"\1", s)
    s = s.replace("&nbsp;", " ").replace("<br>", "\n")
    return s


def main():
    if len(sys.argv) < 3:
        print("用法: python md2txt.py <src.md> <dst.txt>")
        return 1
    src, dst = Path(sys.argv[1]), Path(sys.argv[2])
    txt = md2txt(src.read_text(encoding="utf-8"))
    dst.write_text(txt, encoding="utf-8", newline="\r\n")   # 记事本友好
    print("%s -> %s  %.1f KB" % (src.name, dst.name, dst.stat().st_size / 1024))
    return 0


if __name__ == "__main__":
    sys.exit(main())
