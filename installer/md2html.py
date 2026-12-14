# -*- coding: utf-8 -*-
"""把 USER_GUIDE_zh.md / README.md 转成单个本地 HTML（双击就能看，不依赖任何 Markdown 软件）

用法：
    python md2html.py USER_GUIDE_zh.md USER_GUIDE_zh.html
只覆盖我们这几份文档里实际用到的语法：标题、段落、列表、代码块、引用、分隔线、
行内粗体/斜体/代码/链接、表格（按普通行渲染）。
"""
import html
import re
import sys
from pathlib import Path

CSS = """
:root{color-scheme:light dark}
*{box-sizing:border-box}
body{margin:0 auto;padding:36px 22px 90px;max-width:900px;background:#fbfbfd;color:#20242c;
 font:15.5px/1.85 -apple-system,"Segoe UI","Microsoft YaHei",sans-serif}
h1{font-size:27px;margin:0 0 6px;letter-spacing:.3px}
h2{font-size:21px;margin:38px 0 12px;padding-bottom:8px;border-bottom:1px solid #e6e8ef}
h3{font-size:17.5px;margin:26px 0 10px}
h4{font-size:16px;margin:20px 0 8px}
p{margin:12px 0}
ul,ol{margin:12px 0;padding-left:26px}
li{margin:6px 0}
code{background:#eef0f6;padding:1.5px 6px;border-radius:5px;font:13.5px/1.6 Consolas,monospace;
 color:#b8336a;word-break:break-all}
pre{background:#171a21;color:#d8dee9;padding:16px 18px;border-radius:10px;overflow:auto;
 font:13.5px/1.7 Consolas,monospace}
pre code{background:none;color:inherit;padding:0;font-size:13.5px}
blockquote{margin:14px 0;padding:8px 16px;border-left:3px solid #c8d0e0;background:#f2f4f9;color:#4a5262}
hr{border:0;border-top:1px solid #e6e8ef;margin:30px 0}
b,strong{color:#111}
a{color:#2b6cd4;text-decoration:none}
table{border-collapse:collapse;margin:14px 0;font-size:14px}
th,td{border:1px solid #dfe3ec;padding:7px 11px;text-align:left}
th{background:#f2f4f9}
.top{position:fixed;right:18px;bottom:18px;background:#2b6cd4;color:#fff;border-radius:20px;
 padding:8px 16px;font-size:13px;text-decoration:none;box-shadow:0 4px 14px rgba(0,0,0,.18)}
@media (prefers-color-scheme:dark){
 body{background:#14161b;color:#d7dbe3}
 h1,h2,h3,h4,b,strong{color:#fff}
 h2,hr{border-color:#262a33}
 code{background:#232733;color:#ff9ec4}
 blockquote{background:#1b1f27;border-left-color:#3a4152;color:#a8b1c0}
 th,td{border-color:#2a2f3a}
 th{background:#1d222b}
}
"""

INLINE = [
    (re.compile(r"`([^`]+)`"), lambda m: "<code>%s</code>" % html.escape(m.group(1))),
    (re.compile(r"\*\*([^*]+)\*\*"), lambda m: "<b>%s</b>" % m.group(1)),
    (re.compile(r"(?<!\*)\*([^*\n]+)\*(?!\*)"), lambda m: "<i>%s</i>" % m.group(1)),
    (re.compile(r"\[([^\]]+)\]\(([^)]+)\)"), lambda m: '<a href="%s">%s</a>' % (html.escape(m.group(2)), m.group(1))),
]


def inline(s):
    s = html.escape(s, quote=False)
    for rx, fn in INLINE:
        s = rx.sub(fn, s)
    return s


def convert(md):
    out, i = [], 0
    lines = md.replace("\r\n", "\n").replace("\t", "    ").split("\n")
    n = len(lines)
    while i < n:
        ln = lines[i]
        s = ln.strip()

        if s.startswith("```"):                       # 代码块
            i += 1
            buf = []
            while i < n and not lines[i].strip().startswith("```"):
                buf.append(lines[i])
                i += 1
            i += 1
            out.append("<pre><code>%s</code></pre>" % html.escape("\n".join(buf)))
            continue

        if not s:
            i += 1
            continue

        m = re.match(r"^(#{1,6})\s+(.*)$", s)          # 标题
        if m:
            lv = len(m.group(1))
            out.append("<h%d>%s</h%d>" % (lv, inline(m.group(2)), lv))
            i += 1
            continue

        if re.match(r"^(-{3,}|\*{3,}|_{3,})$", s):      # 分隔线
            out.append("<hr>")
            i += 1
            continue

        if s.startswith(">"):                          # 引用
            buf = []
            while i < n and lines[i].strip().startswith(">"):
                buf.append(lines[i].strip()[1:].strip())
                i += 1
            out.append("<blockquote>%s</blockquote>" % inline(" ".join(buf)))
            continue

        if re.match(r"^[-*+]\s+", s):                   # 无序列表
            out.append("<ul>")
            while i < n and re.match(r"^\s*[-*+]\s+", lines[i]):
                out.append("<li>%s</li>" % inline(re.sub(r"^\s*[-*+]\s+", "", lines[i])))
                i += 1
            out.append("</ul>")
            continue

        if re.match(r"^\d+[.)]\s+", s):                 # 有序列表
            out.append("<ol>")
            while i < n and re.match(r"^\s*\d+[.)]\s+", lines[i]):
                out.append("<li>%s</li>" % inline(re.sub(r"^\s*\d+[.)]\s+", "", lines[i])))
                i += 1
            out.append("</ol>")
            continue

        if s.startswith("|") and s.endswith("|"):       # 表格：简单渲染成表格
            rows = []
            while i < n and lines[i].strip().startswith("|"):
                cells = [c.strip() for c in lines[i].strip().strip("|").split("|")]
                if not all(re.match(r"^:?-{2,}:?$", c) for c in cells if c):
                    rows.append(cells)
                i += 1
            if rows:
                tb = ["<table>"]
                tb.append("<tr>%s</tr>" % "".join("<th>%s</th>" % inline(c) for c in rows[0]))
                for r in rows[1:]:
                    tb.append("<tr>%s</tr>" % "".join("<td>%s</td>" % inline(c) for c in r))
                tb.append("</table>")
                out.append("".join(tb))
            continue

        buf = [s]                                     # 段落（连续非空行合并）
        i += 1
        while i < n and lines[i].strip() and not re.match(r"^\s*(#{1,6}\s|[-*+]\s|\d+[.)]\s|>|\||```|-{3,})", lines[i]):
            buf.append(lines[i].strip())
            i += 1
        out.append("<p>%s</p>" % inline(" ".join(buf)))
    return "\n".join(out)


def main():
    src = Path(sys.argv[1])
    dst = Path(sys.argv[2])
    md = src.read_text(encoding="utf-8")
    title = src.stem
    for ln in md.split("\n"):
        if ln.startswith("# "):
            title = ln[2:].strip()
            break
    page = ("<!doctype html>\n<html lang=\"zh-CN\"><head><meta charset=\"utf-8\">"
            "<meta name=\"viewport\" content=\"width=device-width,initial-scale=1\">"
            "<title>%s</title><style>%s</style></head><body>\n%s\n"
            "<a class=\"top\" href=\"#\">回到顶部</a>\n</body></html>\n"
            % (html.escape(title), CSS, convert(md)))
    dst.write_text(page, encoding="utf-8")
    print("%s -> %s  %.1f KB" % (src.name, dst.name, dst.stat().st_size / 1024))


if __name__ == "__main__":
    main()
