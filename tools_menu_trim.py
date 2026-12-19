# -*- coding: utf-8 -*-
"""管理员模式：菜单编辑 + 执行删除（本机开发用，只在本项目源码上跑）

- **本机执行不出口令**（2026-12-19 按用户要求去掉），打开即解锁。
- **发行版（exe）里没有这个工具**：冻结后启动会直接退出，菜单入口也不显示。
- 「菜单编辑」页：每行左边 ✕ = 记一条待删，写 编辑删除日志.md，源码不动。
- 「执行删除」页：只有这里点「执行」才真改 pet.py；执行前校验
  ① pet.py 必须在当前项目目录 ② 必须是这个项目的源码（有 FloatLayer/DragMenu 标记）
  ③ 解锁之后源码被改过（sha1 变了）就拒绝（重新打开本工具即可再解锁）。
"""
import hashlib
import hmac
import json
import os
import re
import secrets
import sys
import time
from datetime import datetime
from pathlib import Path

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QFont
from PySide6.QtWidgets import (QApplication, QCheckBox, QDialog, QHBoxLayout,
                               QHeaderView, QLabel, QLineEdit, QMessageBox,
                               QPlainTextEdit, QPushButton, QTabWidget,
                               QToolButton, QTreeWidget, QTreeWidgetItem,
                               QVBoxLayout, QWidget)

HERE = Path(__file__).resolve().parent
PET = HERE / "pet.py"
LOG = HERE / "编辑删除日志.md"
LOCK = HERE / "admin_lock.json"
PINFILE = HERE / "管理员口令.txt"
TOKEN = HERE / ".admin_token.json"
CFGS = (HERE / "config.json", HERE / "config_girl.json")
SETTINGS = HERE / "admin_settings.json"

TAIL = r"\s*(?:#.*)?$"
RE_SUB = re.compile(r"^(\s*)(\w+) = self\._(sub_row|sub_menu)\((\w+),\s*(.+?)\)" + TAIL)
RE_ACT = re.compile(r"^(\s*)(?:(\w+) = )?(\w+)\.addAction\((.+)\)" + TAIL)
RE_CALL = re.compile(r"^(\s*)self\.(_[\w]+)\((\w+)(?:,\s*[^)]*)?\)" + TAIL)
RE_DEF = re.compile(r"^(\s*)def (_?[\w]+)\(self(?:,\s*(\w+))?")

MARKERS = ("class FloatLayer(QWidget):", "class DragMenu(QMenu):")


# ---------------------------------------------------------------- 源码 / 口令
def pet_sha1():
    return hashlib.sha1(PET.read_bytes()).hexdigest() if PET.exists() else ""


def source_ok():
    if PET.resolve() != (HERE / "pet.py").resolve():
        return False, "pet.py 不在这个项目目录里"
    if not PET.exists() or PET.stat().st_size < 500_000:
        return False, "pet.py 不像这个项目的源码（太小 / 缺失）"
    txt = PET.read_text(encoding="utf-8", errors="ignore")[:400_000]
    for mk in MARKERS:
        if mk not in txt:
            return False, "pet.py 里找不到标记：%s" % mk
    return True, ""


def _h(pin, salt):
    return hashlib.pbkdf2_hmac("sha256", pin.encode(), salt.encode(), 120_000).hex()


def ensure_lock():
    """第一次：随机 6 位口令，写 admin_lock.json + 管理员口令.txt"""
    if LOCK.exists():
        return None
    pin = "%06d" % secrets.randbelow(1_000_000)
    salt = secrets.token_hex(8)
    LOCK.write_text(json.dumps({"salt": salt, "hash": _h(pin, salt)}), encoding="utf-8")
    PINFILE.write_text(
        "MOCO 管理员口令：%s\n生成时间：%s\n（要换口令：删掉 admin_lock.json 再打开一次管理员模式）\n"
        % (pin, datetime.now().strftime("%Y-%m-%d %H:%M:%S")), encoding="utf-8")
    return pin


def check_pin(pin):
    if not LOCK.exists():
        return False
    d = json.loads(LOCK.read_text(encoding="utf-8"))
    return hmac.compare_digest(_h(pin, d["salt"]), d["hash"])


def write_token():
    sha = pet_sha1()
    t = int(time.time())
    sig = hmac.new(sha.encode(), ("%s|%d" % (sha, t)).encode(), "sha256").hexdigest()
    TOKEN.write_text(json.dumps({"sha1": sha, "t": t, "sig": sig}), encoding="utf-8")


def token_ok():
    """解锁过 & 源码没被换过"""
    ok, msg = source_ok()
    if not ok:
        return False, msg
    if not TOKEN.exists():
        return False, "还没解锁"
    try:
        d = json.loads(TOKEN.read_text(encoding="utf-8"))
        sha, t = d["sha1"], int(d["t"])
    except Exception:
        return False, "解锁凭证坏了，重新进管理员模式"
    if sha != pet_sha1():
        return False, "解锁之后 pet.py 被改过（或换了文件），重新进管理员模式"
    sig = hmac.new(sha.encode(), ("%s|%d" % (sha, t)).encode(), "sha256").hexdigest()
    if sig != d.get("sig"):
        return False, "解锁凭证校验不过，重新进管理员模式"
    return True, ""


class Gate(QDialog):
    def __init__(self, first_pin=None):
        super().__init__()
        self.setWindowTitle("管理员模式 · 输入口令")
        self.setFixedWidth(470)
        self.setStyleSheet("QWidget{background:#15171b;color:#e9eaee;font-size:14px;}"
                           "QLineEdit{background:#1e222a;border:1px solid #3a4150;"
                           "border-radius:7px;padding:8px;}"
                           "QPushButton{background:#2a2f38;border:1px solid #3a4150;"
                           "border-radius:7px;padding:7px 16px;}")
        v = QVBoxLayout(self)
        msg = ("第一次用：口令是随机生成的，写在这台电脑的项目里 ——「管理员口令.txt」。\n"
               "输入它才能进管理员模式（菜单编辑 / 执行删除）。" if first_pin else
               "管理员模式要口令。口令在项目里的「管理员口令.txt」。")
        if first_pin:
            msg += "\n\n本次口令：%s" % first_pin
        lb = QLabel(msg)
        lb.setWordWrap(True)
        v.addWidget(lb)
        self.ed = QLineEdit()
        self.ed.setEchoMode(QLineEdit.Password)
        self.ed.setPlaceholderText("6 位口令")
        self.ed.returnPressed.connect(self.try_ok)
        v.addWidget(self.ed)
        row = QHBoxLayout()
        row.addStretch(1)
        b_cancel = QPushButton("取消")
        b_cancel.clicked.connect(self.reject)
        b_ok = QPushButton("进入")
        b_ok.clicked.connect(self.try_ok)
        row.addWidget(b_cancel)
        row.addWidget(b_ok)
        v.addLayout(row)
        self.tries = 0
        self.ok = False

    def try_ok(self):
        if check_pin(self.ed.text().strip()):
            self.ok = True
            self.accept()
            return
        self.tries += 1
        if self.tries >= 3:
            QMessageBox.warning(self, "口令不对", "连续 3 次不对，先关掉。口令见「管理员口令.txt」。")
            self.reject()
            return
        self.ed.clear()
        self.ed.setPlaceholderText("不对，再试一次（还剩 %d 次）" % (3 - self.tries))


# ---------------------------------------------------------------- 菜单扫描
def _str_of(s):
    m = re.search(r'TR\(\s*"((?:[^"\\]|\\.)*)"', s) or re.search(r'"((?:[^"\\]|\\.)*)"', s)
    if m:
        return m.group(1)
    m = re.search(r"'([^']*)'", s)
    return m.group(1) if m else ""


def _pretty(t):
    for bad in ("%.1f", "%.0f", "%s", "%d"):
        t = t.replace(bad, "…")
    return t


def _method_range(lines, name):
    for i, L in enumerate(lines):
        m = RE_DEF.match(L)
        if m and m.group(2) == name:
            end = len(lines)
            for j in range(i + 1, len(lines)):
                Lj = lines[j]
                if not Lj.strip():
                    continue
                if len(Lj) - len(Lj.lstrip()) <= len(m.group(1)):
                    end = j
                    break
            return i, end, m.group(3)
    return None


def scan():
    """-> [(父路径, 文案, 行号, 代码原文, kind)]，顺序 = 菜单顺序"""
    lines = PET.read_text(encoding="utf-8").split("\n")
    out = []
    rng = _method_range(lines, "menu")
    if not rng:
        return out
    s, e, _ = rng
    seen = set()

    def walk(a, b, tree, depth=0):
        i = a
        while i < b:
            L = lines[i]
            m = RE_SUB.match(L)
            if m:
                var, parent, kind, rest = m.group(2), m.group(4), m.group(3), m.group(5)
                title = _pretty(_str_of(rest))
                ppath = tree.get(parent, ())
                tree[var] = ppath + (title,)
                out.append((ppath, title, i + 1, L.strip(),
                            "menu" if kind == "sub_menu" else "row"))
                i += 1
                continue
            m = RE_CALL.match(L)
            if m and depth < 5:
                fname, arg = m.group(2), m.group(3)
                if arg in tree and fname not in seen:
                    r = _method_range(lines, fname)
                    if r:
                        seen.add(fname)
                        walk(r[0] + 1, r[1], {r[2]: tree[arg]}, depth + 1)
                i += 1
                continue
            m = RE_ACT.match(L)
            if m:
                var, rest = m.group(3), m.group(4)
                if var in tree and ('"' in rest or "'" in rest):
                    t = _pretty(_str_of(rest))
                    if t:
                        out.append((tree[var], t, i + 1, L.strip(), "item"))
                i += 1
                continue
            i += 1

    walk(s, e, {"m": ()})
    return out


# ---------------------------------------------------------------- 日志
def read_log():
    """-> [{'time','path','line','raw','done'}]"""
    out = []
    if not LOG.exists():
        return out
    cur = None
    for L in LOG.read_text(encoding="utf-8").split("\n"):
        if L.startswith("- "):
            p = [x.strip() for x in L[2:].split(" | ")]
            if len(p) >= 4:
                cur = {"time": p[0], "path": p[1], "line": p[2],
                       "done": p[3] != "待删", "raw": ""}
                out.append(cur)
        elif L.startswith("  `") and cur is not None:
            cur["raw"] = L.strip().strip("`")
    return out


def write_log(entries):
    head = "# 菜单删除日志（✕ 记一条；这里的代码要管理员模式里执行才动）\n\n"
    body = []
    for e in entries:
        body.append("- %s | %s | %s | %s" % (e["time"], e["path"], e["line"],
                                             "已执行" if e["done"] else "待删"))
        body.append("  `%s`" % e["raw"])
    LOG.write_text(head + "\n".join(body) + "\n", encoding="utf-8")


def apply_deletions():
    """按日志原文整行删（只删唯一匹配）。返回 (ok, 报告)"""
    import ast
    report = []
    ok, msg = token_ok()
    if not ok:
        return False, ["拒绝执行：%s" % msg]
    entries = [e for e in read_log() if not e["done"]]
    if not entries:
        return False, ["没有待删的条目"]
    bak = HERE / ("pet.py.bak_admin_" + datetime.now().strftime("%m%d_%H%M%S"))
    bak.write_bytes(PET.read_bytes())
    report.append("已备份：%s" % bak.name)

    L = PET.read_text(encoding="utf-8").split("\n")
    killed = 0
    for e in entries:
        raw = (e["raw"] or "").strip()
        if not raw:
            continue
        hits = [i for i, x in enumerate(L) if x.strip() == raw]
        if len(hits) == 1:
            del L[hits[0]]
            killed += 1
            e["done"] = True
            report.append("删：%s" % raw[:70])
        elif not hits:
            e["done"] = True
            report.append("已不存在（跳过）：%s" % raw[:70])
        else:
            report.append("有 %d 处一样的代码，不敢删：%s" % (len(hits), raw[:60]))
    txt = "\n".join(L)
    try:
        ast.parse(txt)
    except SyntaxError as ex:
        PET.write_bytes(bak.read_bytes())
        return False, report + ["语法不过（%s），已回滚" % ex]
    PET.write_text(txt, encoding="utf-8")
    write_log(read_log())
    TOKEN.unlink(missing_ok=True)      # 源码变了 -> 凭证作废
    report.append("完成：删了 %d 行，语法通过。源码已变，凭证作废（下次重新入口令）。" % killed)
    return True, report


# ---------------------------------------------------------------- 常驻设置
def cfg_read(key, default=False):
    for p in CFGS:
        try:
            if p.exists():
                d = json.loads(p.read_text(encoding="utf-8"))
                if key in d:
                    return d[key]
        except Exception:
            pass
    return default


def cfg_write(key, value):
    n = 0
    for p in CFGS:
        try:
            d = json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}
        except Exception:
            d = {}
        d[key] = value
        p.write_text(json.dumps(d, ensure_ascii=False, indent=2), encoding="utf-8")
        n += 1
    return n


def settings_read():
    try:
        if SETTINGS.exists():
            return json.loads(SETTINGS.read_text(encoding="utf-8"))
    except Exception:
        pass
    return {}


def settings_write(d):
    SETTINGS.write_text(json.dumps(d, ensure_ascii=False, indent=2), encoding="utf-8")


# ---------------------------------------------------------------- 窗口
class Win(QWidget):
    BTN_ON = ("QToolButton{color:#ff8fa3;border:1px solid #5a2b36;border-radius:5px;"
              "padding:1px 5px;font-size:12px;background:#241a1e;}"
              "QToolButton:hover{background:#7a2231;color:#fff;}")
    BTN_OFF = ("QToolButton{color:#8a8f99;border:1px solid #444;border-radius:5px;"
               "padding:1px 5px;font-size:12px;background:#20242b;}")

    def __init__(self):
        super().__init__()
        self.setWindowTitle("管理员模式 · 菜单编辑 / 执行删除")
        self.resize(880, 920)
        self.move(40, 40)
        self.setStyleSheet("""
            QWidget{background:#15171b;color:#e9eaee;font-size:14px;}
            QTabWidget::pane{border:1px solid #2c3038;border-radius:8px;}
            QTabBar::tab{background:#1e222a;padding:7px 18px;border-radius:6px;margin-right:6px;}
            QTabBar::tab:selected{background:#33415c;}
            QTreeWidget{background:#1b1e24;border:1px solid #2c3038;border-radius:8px;}
            QTreeWidget::item{height:30px;}
            QTreeWidget::item:selected{background:#2a3b52;}
            QPushButton{background:#2a2f38;border:1px solid #3a4150;border-radius:7px;padding:6px 14px;}
            QPushButton:hover{background:#39404c;}
            QPlainTextEdit{background:#1b1e24;border:1px solid #2c3038;border-radius:8px;}
        """)
        v = QVBoxLayout(self)
        v.setContentsMargins(12, 12, 12, 12)
        ok, msg = source_ok()
        state = QLabel(("🔒 已解锁　源码：%s" % PET) if ok else ("⛔ " + msg))
        state.setStyleSheet("color:#8fd3a3;" if ok else "color:#ff8fa3;")
        v.addWidget(state)

        self.tabs = QTabWidget()
        v.addWidget(self.tabs, 1)
        self.tabs.addTab(self._build_editor(), "菜单编辑")
        self.tabs.addTab(self._build_exec(), "执行删除")
        self.tabs.addTab(self._build_resident(), "常驻")
        self.reload()

    # ---------- 页1：菜单编辑 ----------
    def _build_editor(self):
        page = QWidget()
        v = QVBoxLayout(page)
        tip = QLabel("点每行左边的「✕ 删除」＝记一条待删（写进 编辑删除日志.md，源码不动）。"
                     "标完切到「执行删除」页点执行。")
        tip.setWordWrap(True)
        tip.setStyleSheet("color:#9fb2c8;")
        v.addWidget(tip)
        bar = QHBoxLayout()
        self.lb = QLabel("待删 0 条")
        self.lb.setStyleSheet("color:#ff8fa3;font-weight:600;")
        bar.addWidget(self.lb)
        bar.addStretch(1)
        for t, fn in (("重新扫描", self.reload), ("打开日志", self.open_log),
                      ("清空标记", self.clear_marks)):
            b = QPushButton(t)
            b.clicked.connect(fn)
            bar.addWidget(b)
        v.addLayout(bar)
        self.tree = QTreeWidget()
        self.tree.setHeaderLabels(["", "菜单项", "行号"])
        self.tree.setIndentation(0)
        self.tree.setRootIsDecorated(False)
        self.tree.setColumnWidth(0, 96)
        self.tree.header().setSectionResizeMode(1, QHeaderView.Stretch)
        self.tree.setColumnWidth(2, 66)
        v.addWidget(self.tree, 1)
        self.marked = set()
        return page

    # ---------- 页2：执行删除 ----------
    def _build_exec(self):
        page = QWidget()
        v = QVBoxLayout(page)
        tip = QLabel("只有这里点「执行」才会改 pet.py。执行前核对：解锁凭证 + 源码是不是这一份"
                     "（解锁后被人改过就拒绝）。删之前自动备份 pet.py.bak_admin_时间。")
        tip.setWordWrap(True)
        tip.setStyleSheet("color:#9fb2c8;")
        v.addWidget(tip)
        self.pending = QLabel("待删 0 条")
        self.pending.setStyleSheet("color:#ffc46b;font-weight:600;")
        v.addWidget(self.pending)
        row = QHBoxLayout()
        b_go = QPushButton("▶ 执行删除（写源码）")
        b_go.setStyleSheet("QPushButton{background:#7a2231;border:1px solid #a13346;"
                           "border-radius:7px;padding:8px 18px;font-weight:600;}"
                           "QPushButton:hover{background:#9c2b3f;}")
        b_go.clicked.connect(self.do_exec)
        b_re = QPushButton("刷新")
        b_re.clicked.connect(self.refresh_exec)
        row.addWidget(b_go)
        row.addWidget(b_re)
        row.addStretch(1)
        v.addLayout(row)
        self.out = QPlainTextEdit()
        self.out.setReadOnly(True)
        v.addWidget(self.out, 1)
        return page

    def refresh_exec(self):
        es = [e for e in read_log() if not e["done"]]
        self.pending.setText("待删 %d 条" % len(es))
        lines = ["%s | %s" % (e["path"], e["line"]) for e in es]
        self.out.setPlainText("\n".join(lines) if lines else "（没有待删条目）")

    def do_exec(self):
        ok, msg = token_ok()
        if not ok:
            QMessageBox.warning(self, "不能执行", msg + "\n重新打开管理员模式入口令。")
            return
        n = len([e for e in read_log() if not e["done"]])
        if n == 0:
            QMessageBox.information(self, "没有待删", "先去「菜单编辑」页标几条。")
            return
        if QMessageBox.question(self, "确认执行",
                                "按日志删 %d 条并改写 pet.py？（会先自动备份）" % n
                                ) != QMessageBox.Yes:
            return
        ok, report = apply_deletions()
        self.out.setPlainText("\n".join(report))
        if ok:
            QMessageBox.information(self, "已执行", "源码已改，语法通过。桌宠重启才生效。")
        else:
            QMessageBox.warning(self, "没执行完", "\n".join(report[-3:]))
        self.reload()
        self.refresh_exec()

    # ---------- 页3：常驻 ----------
    def _build_resident(self):
        page = QWidget()
        v = QVBoxLayout(page)
        tip = QLabel("常驻相关的开关都在这里。改的是 config.json + config_girl.json（两份一起写）。")
        tip.setWordWrap(True)
        tip.setStyleSheet("color:#9fb2c8;")
        v.addWidget(tip)

        self.cb_pin = QCheckBox("① 桌宠右键菜单常驻：钉在桌面上，点别处也不收")
        self.cb_pin.setToolTip("对应配置 menu_pin；开着时桌宠菜单一直挂着，菜单里「✖ 关闭常驻」才收")
        self.cb_pin.setChecked(bool(cfg_read("menu_pin", False)))
        self.cb_pin.toggled.connect(lambda on: self._set_switch("menu_pin", on, "桌宠菜单常驻"))
        v.addWidget(self.cb_pin)

        self.cb_top = QCheckBox("② 管理员窗口常驻：一直压在最前面（置顶）")
        self.cb_top.setChecked(bool(settings_read().get("always_on_top", False)))
        self.cb_top.toggled.connect(self._set_top)
        v.addWidget(self.cb_top)

        self.cb_auto = QCheckBox("③ 随桌宠启动自动打开管理员模式（每次仍要入口令）")
        self.cb_auto.setToolTip("对应配置 admin_autostart；开着重启桌宠会自动拉起这个窗口")
        self.cb_auto.setChecked(bool(cfg_read("admin_autostart", False)))
        self.cb_auto.toggled.connect(lambda on: self._set_switch("admin_autostart", on, "随桌宠自启"))
        v.addWidget(self.cb_auto)

        self.cb_num = QCheckBox("④ 释放副键盘：小键盘键位不绑桌宠（0-9 . / * - + 全还给系统）")
        self.cb_num.setToolTip("对应配置 numpad_release。开着时桌宠不再吞小键盘的键，"
                               "聊天键（小键盘 .）和对口型键（小键盘 0）也一并松开；改完立刻生效")
        self.cb_num.setChecked(bool(cfg_read("numpad_release", False)))
        self.cb_num.toggled.connect(lambda on: self._set_switch("numpad_release", on, "副键盘释放"))
        v.addWidget(self.cb_num)

        self.res_state = QLabel("")
        self.res_state.setStyleSheet("color:#8fd3a3;")
        v.addWidget(self.res_state)

        note = QLabel("说明：菜单常驻不用重启，下次右键就按新设置弹；"
                      "随桌宠自启要重启桌宠才生效。窗口置顶立刻生效，并记在 admin_settings.json。\n"
                      "副键盘释放（④）：写完立刻按新设置走（桌宠读配置本身就是热更），不用重启；"
                      "关掉就恢复「小键盘 . 呼出聊天、0 对口型」。")
        note.setWordWrap(True)
        note.setStyleSheet("color:#7f8794;")
        v.addWidget(note)
        v.addStretch(1)
        if self.cb_top.isChecked():
            self._set_top(True)
        return page

    def _set_switch(self, key, on, label):
        n = cfg_write(key, bool(on))
        self.res_state.setText("%s：%s（已写 %d 份配置）" % (label, "开" if on else "关", n))

    def _set_top(self, on):
        flags = self.windowFlags()
        if on:
            flags |= Qt.WindowStaysOnTopHint
        else:
            flags &= ~Qt.WindowStaysOnTopHint
        self.setWindowFlags(flags)
        self.show()
        d = settings_read()
        d["always_on_top"] = bool(on)
        settings_write(d)
        if hasattr(self, "res_state"):
            self.res_state.setText("窗口常驻（置顶）：%s" % ("开" if on else "关"))

    # ---------- 树 ----------
    def _new(self, parent, bold=False, text=""):
        it = QTreeWidgetItem(self.tree)
        it.setText(1, text)
        if bold:
            it.setFont(1, QFont("Microsoft YaHei UI", 10, QFont.Bold))
        return it

    def reload(self):
        self.tree.clear()
        self.marked = {e["path"] for e in read_log() if not e["done"]}
        for ppath, text, ln, raw, kind in scan():
            full = ppath + (text,)
            pad = "      " * len(ppath)
            if kind in ("menu", "row"):
                it = self._new(None, bold=True, text=pad + "📁 " + text)
            else:
                it = self._new(None, text=pad + "· " + text)
            it.setText(2, str(ln))
            it.setData(0, Qt.UserRole, (full, ln, raw))
            it.setToolTip(1, raw)
            btn = QToolButton()
            btn.setText("✕ 删除")
            btn.setCursor(Qt.PointingHandCursor)
            btn.setStyleSheet(self.BTN_ON)
            btn.clicked.connect(lambda _=False, w=it, b=btn: self.mark(w, b))
            self.tree.setItemWidget(it, 0, btn)
            if " / ".join(full) in self.marked:
                self._paint(it, btn, True)
        self.count()
        try:
            self.refresh_exec()
        except Exception:
            pass

    def _paint(self, it, btn, on):
        f = it.font(1)
        f.setStrikeOut(on)
        it.setFont(1, f)
        it.setForeground(1, Qt.gray if on else Qt.white)
        btn.setText("☑ 待删" if on else "✕ 删除")
        btn.setStyleSheet(self.BTN_OFF if on else self.BTN_ON)

    def mark(self, it, btn):
        data = it.data(0, Qt.UserRole)
        if not data:
            return
        full, ln, raw = data
        if btn.text() == "☑ 待删":
            self.unmark(it, btn)
            return
        now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        head = "" if LOG.exists() else "# 菜单删除日志（✕ 记一条；这里的代码要管理员模式里执行才动）\n\n"
        with LOG.open("a", encoding="utf-8") as f:
            f.write(head + "- %s | %s | pet.py:%d | 待删\n" % (now, " / ".join(full), ln))
            f.write("  `%s`\n" % raw)
        self._paint(it, btn, True)
        self.count()
        self.refresh_exec()

    def unmark(self, it, btn):
        full, ln, raw = it.data(0, Qt.UserRole)
        key = " / ".join(full)
        write_log([e for e in read_log() if not (e["path"] == key and not e["done"])])
        self._paint(it, btn, False)
        self.count()
        self.refresh_exec()

    def count(self):
        self.lb.setText("待删 %d 条" % len([e for e in read_log() if not e["done"]]))

    def clear_marks(self):
        write_log([])
        self.reload()

    def open_log(self):
        try:
            os.startfile(str(LOG))
        except Exception:
            pass


def main():
    # 发行版里没这个工具：冻结之后再打开就是误操作，直接退出
    if getattr(sys, "frozen", False):
        try:
            QMessageBox.critical(None, "不可用", "发行版不含管理员模式（这是本机开发用的工具）。")
        except Exception:
            pass
        return
    app = QApplication(sys.argv)
    if "--reset-pin" in sys.argv:
        for f in (LOCK, TOKEN, PINFILE):
            f.unlink(missing_ok=True)
        print("旧口令文件已清空（本机已不需要口令）")
        return
    if "--shot" in sys.argv:
        w = Win()
        w.show()
        out = HERE / "_grid" / "admin_shot.png"
        out.parent.mkdir(exist_ok=True)

        def grab():
            w.grab().save(str(out))
            print(str(out))
            app.quit()
        QTimer.singleShot(900, grab)
        sys.exit(app.exec())
    # 本机执行：不出口令，直接解锁
    ok, msg = source_ok()
    if not ok:
        QMessageBox.critical(None, "不是这个项目的源码", msg)
        return
    write_token()
    w = Win()
    w.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
