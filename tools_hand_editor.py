"""左手 / 右手「编辑模式」：范围选取 + 手掌截取 + 透明度 + 移动范围（滑杆调，写 loose_layers.json）

用户要求（2026-12-19）：把左手的编辑模式放进菜单——包括
  ① 左手手臂的范围选取（从立绘里切哪一块）
  ② 移动后某些位置的透明度（挪走以后这块的 alpha，含移动距离阈值）
  ③ 手掌的截取（手掌单独切一块，圆角/羽化/可隐藏）
  ④ 移动的范围（横向/纵向能挪到哪儿，超出就被夹住）
参数直接写进 `assets_lib\\<形象>\\loose_layers.json` 的 arm_l / hand_l（arm_r / hand_r 同理），
桌宠读同一份文件，所以存完立刻生效（不用重启）。

自检：.venv\\Scripts\\python.exe tools_hand_editor.py --shot
"""
import json
import math
import sys
from pathlib import Path

from PySide6.QtCore import Qt, QTimer, QRectF
from PySide6.QtGui import QImage, QPainter, QPixmap, QColor, QPen
from PySide6.QtWidgets import (QApplication, QWidget, QHBoxLayout, QVBoxLayout, QLabel,
                               QSlider, QPushButton, QGroupBox, QGridLayout, QCheckBox,
                               QDoubleSpinBox, QComboBox, QSizePolicy)

from PIL import Image, ImageChops

import tools_arm_editor as A          # 复用 char_dir / make_mask / module_box / paste_layer 那套

ROOT = Path(__file__).resolve().parent
LIB = ROOT / "assets_lib"

# 一只手 = 手臂 + 手掌 两块（画面右=左手，画面左=右手，跟 loose_layers.json 一致）
SIDES = {"left": ("arm_l", "hand_l"), "right": ("arm_r", "hand_r")}
MOD_NAME = {"arm_l": "左手臂（画面右）", "hand_l": "左手掌（画面右）",
            "arm_r": "右手臂（画面左）", "hand_r": "右手掌（画面左）"}

DEFAULT_RNG = [-30.0, 30.0, -30.0, 30.0]     # xmin, xmax, ymin, ymax（画面百分比）


def char_dir():
    return A.char_dir()


def loose_path(d):
    return d / "loose_layers.json"


def load_loose(d):
    p = loose_path(d)
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except Exception:
        return {}


def mod_state(loose, key):
    st = dict(loose.get(key) or {})
    st.setdefault("rect", list(A.MOD_DEFAULT[key]["rect"]))
    st.setdefault("vis", True)
    st.setdefault("ox", 0.0)
    st.setdefault("oy", 0.0)
    st.setdefault("sx", 1.0)
    st.setdefault("sy", 1.0)
    st.setdefault("rot", 0.0)
    st.setdefault("shear", 0.0)
    st.setdefault("feather", 0.0)
    st.setdefault("rad", float(A.MOD_DEFAULT[key].get("rad", 0.0)))
    st.setdefault("alpha", 100.0)          # 静止时的不透明度（%）
    st.setdefault("alpha_move", 100.0)     # 挪开以后的透明度（%）
    st.setdefault("move_thr", 0.6)         # 挪出这么多（画面 %）就算「移动后」
    st.setdefault("rng", list(DEFAULT_RNG))
    return st


def _alpha_of(st):
    ox = float(st.get("ox", 0.0) or 0.0)
    oy = float(st.get("oy", 0.0) or 0.0)
    thr = float(st.get("move_thr", 0.6) or 0.0)
    moved = (abs(ox) + abs(oy)) >= max(0.0, thr)
    a = float(st.get("alpha_move", 100.0) if moved else st.get("alpha", 100.0))
    return max(0.0, min(100.0, a)) / 100.0


def clamp_move(st):
    """把 ox / oy 夹进 rng 给的范围里"""
    r = st.get("rng") or DEFAULT_RNG
    try:
        xmin, xmax, ymin, ymax = (float(r[0]), float(r[1]), float(r[2]), float(r[3]))
    except Exception:
        xmin, xmax, ymin, ymax = DEFAULT_RNG
    st["ox"] = max(xmin, min(xmax, float(st.get("ox", 0.0) or 0.0)))
    st["oy"] = max(ymin, min(ymax, float(st.get("oy", 0.0) or 0.0)))
    return st


def compose(art, states, keys):
    """只摆这几块模块（其余原样不动）：先按遮罩把原位扣掉，再按 位移/拉伸/旋转/斜切/透明度 放回去"""
    if art is None:
        return Image.new("RGBA", (1406, 1677), (0, 0, 0, 0))
    W, H = art.size
    base = art.copy()
    todo = []
    for key in keys:
        st = states[key]
        if not st.get("vis", True):
            continue
        rect = st.get("rect") or A.MOD_DEFAULT[key]["rect"]
        x0, y0, w, h = A.module_box(rect, (W, H))
        box = (int(x0), int(y0), int(x0 + w), int(y0 + h))
        if box[2] - box[0] < 4 or box[3] - box[1] < 4:
            continue
        src = art.crop(box)
        mask = A.make_mask(src.size, st)
        piece = src.copy()
        piece.putalpha(ImageChops.multiply(src.split()[3].convert("L"), mask))
        reg = base.crop(box)
        inv = mask.point(lambda v: 255 - v)
        reg.putalpha(ImageChops.multiply(reg.split()[3].convert("L"), inv))
        base.paste(reg, box)
        todo.append((key, piece, box, st))
    for key, piece, box, st in todo:
        x0, y0, w, h = A.module_box(st.get("rect") or A.MOD_DEFAULT[key]["rect"], (W, H))
        ox = float(st.get("ox", 0.0) or 0.0) / 100.0 * W
        oy = float(st.get("oy", 0.0) or 0.0) / 100.0 * H
        sx = max(0.05, float(st.get("sx", 1.0) or 1.0))
        sy = max(0.05, float(st.get("sy", 1.0) or 1.0))
        cx, cy = x0 + w / 2.0 + ox, y0 + h / 2.0 + oy
        tw = max(2, int(round(piece.size[0] * sx)))
        th = max(2, int(round(piece.size[1] * sy)))
        if (tw, th) != piece.size:
            piece = piece.resize((tw, th), Image.BICUBIC)
        layer = A._rotate_shear(piece, float(st.get("rot", 0.0) or 0.0),
                                float(st.get("shear", 0.0) or 0.0))
        al = _alpha_of(st)
        if al < 0.999:
            la = layer.split()[3].point(lambda v, a=al: int(v * a))
            layer.putalpha(la)
        A.paste_layer(base, layer, cx - layer.size[0] / 2.0, cy - layer.size[1] / 2.0)
    return base


class Preview(QWidget):
    """棋盘格上画「立绘 + 这两块模块」，框出可取范围；按住能直接拖模块（受移动范围限制）"""

    def __init__(self, win):
        super().__init__()
        self.win = win
        self.pm = None
        self.fit = 1.0
        self.off = (0, 0)
        self.drag = None
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.setMinimumSize(420, 480)

    def set_image(self, im):
        self.pm = A.pil_to_pixmap(im)
        self.update()

    def _scale(self):
        if self.win.art is None or self.pm is None:
            return 1.0, 0, 0
        aw, ah = self.win.art.size
        w, h = self.width() - 24, self.height() - 24
        f = min(w / float(aw), h / float(ah))
        ox = (self.width() - aw * f) / 2.0
        oy = (self.height() - ah * f) / 2.0
        return f, ox, oy

    def paintEvent(self, e):
        p = QPainter(self)
        p.fillRect(self.rect(), QColor("#1b1d22"))
        # 棋盘格
        c = 16
        for y in range(0, self.height(), c):
            for x in range(0, self.width(), c):
                if ((x // c) + (y // c)) % 2 == 0:
                    p.fillRect(x, y, c, c, QColor("#2a2d34"))
        if self.pm is None or self.win.art is None:
            p.setPen(QColor("#8b93a3"))
            p.drawText(self.rect(), Qt.AlignCenter, "没有立绘")
            return
        f, ox, oy = self._scale()
        self.fit, self.off = f, (ox, oy)
        aw, ah = self.win.art.size
        p.setRenderHint(QPainter.SmoothPixmapTransform, True)
        p.drawPixmap(QRectF(ox, oy, aw * f, ah * f), self.pm, QRectF(self.pm.rect()))
        # 两块模块的框 + 移动范围的虚框
        for key in self.win.keys_of_side():
            st = self.win.st[key]
            x0, y0, w, h = A.module_box(st.get("rect") or A.MOD_DEFAULT[key]["rect"], (aw, ah))
            dx = float(st.get("ox", 0) or 0) / 100.0 * aw
            dy = float(st.get("oy", 0) or 0) / 100.0 * ah
            r = QRectF(ox + (x0 + dx) * f, oy + (y0 + dy) * f, w * f, h * f)
            sel = (key == self.win.cur_mod())
            p.setPen(QPen(QColor("#ff6b81" if sel else "#5ac8fa"), 2,
                          Qt.SolidLine if sel else Qt.DashLine))
            p.drawRect(r)
            p.setPen(QColor("#ff6b81" if sel else "#5ac8fa"))
            p.drawText(r.adjusted(3, 2, 0, 0), Qt.AlignLeft | Qt.AlignTop,
                       "%s  不透明度 %d%%" % (MOD_NAME.get(key, key), int(_alpha_of(st) * 100)))
        st = self.win.st[self.win.cur_mod()]
        rng = st.get("rng") or DEFAULT_RNG
        x0, y0, w, h = A.module_box(st.get("rect") or [0, 0, 10, 10], (aw, ah))
        r = QRectF(ox + (x0 + float(rng[0]) / 100.0 * aw) * f,
                   oy + (y0 + float(rng[2]) / 100.0 * ah) * f,
                   (w + (float(rng[1]) - float(rng[0])) / 100.0 * aw) * f,
                   (h + (float(rng[3]) - float(rng[2])) / 100.0 * ah) * f)
        p.setPen(QPen(QColor(120, 220, 160, 180), 1, Qt.DotLine))
        p.drawRect(r)
        p.setPen(QColor(120, 220, 160, 200))
        p.drawText(r.adjusted(3, 0, 0, -2), Qt.AlignLeft | Qt.AlignBottom, "移动范围")

    # ---------- 拖 ---------- #
    def _hit(self, pos):
        if self.win.art is None:
            return None
        aw, ah = self.win.art.size
        f, ox, oy = self.fit, self.off[0], self.off[1]
        for key in self.win.keys_of_side():
            st = self.win.st[key]
            x0, y0, w, h = A.module_box(st.get("rect") or A.MOD_DEFAULT[key]["rect"], (aw, ah))
            dx = float(st.get("ox", 0) or 0) / 100.0 * aw
            dy = float(st.get("oy", 0) or 0) / 100.0 * ah
            r = QRectF(ox + (x0 + dx) * f, oy + (y0 + dy) * f, w * f, h * f)
            if r.contains(pos.x(), pos.y()):
                return key
        return None

    def mousePressEvent(self, e):
        k = self._hit(e.position())
        if k:
            self.win.set_mod(k)
            st = self.win.st[k]
            self.drag = (k, e.position().x(), e.position().y(),
                         float(st.get("ox", 0) or 0), float(st.get("oy", 0) or 0))
            self.setCursor(Qt.ClosedHandCursor)

    def mouseMoveEvent(self, e):
        if not self.drag or self.win.art is None:
            return
        k, sx, sy, ox0, oy0 = self.drag
        aw, ah = self.win.art.size
        f = max(1e-6, self.fit)
        st = self.win.st[k]
        st["ox"] = ox0 + (e.position().x() - sx) / f / float(aw) * 100.0
        st["oy"] = oy0 + (e.position().y() - sy) / f / float(ah) * 100.0
        clamp_move(st)
        self.win.pull_sliders()
        self.win.refresh()

    def mouseReleaseEvent(self, e):
        self.drag = None
        self.setCursor(Qt.ArrowCursor)


class Win(QWidget):
    # (键, 名字, 最小, 最大, 除数)
    SLIDERS = [
        ("ox", "横向偏移（%）", -4000, 4000, 100),
        ("oy", "纵向偏移（%）", -4000, 4000, 100),
        ("sx", "横向拉伸", 30, 300, 100),
        ("sy", "纵向拉伸", 30, 300, 100),
        ("rot", "旋转（度，正=顺时针）", -180, 180, 1),
        ("shear", "斜切", -100, 100, 100),
        ("feather", "羽化（边缘虚化）", 0, 45, 1),
        ("rad", "圆角 / 椭圆遮罩（手掌截取用）", 0, 50, 100),
        ("alpha", "静止时不透明度（%）", 0, 100, 1),
        ("alpha_move", "移动后不透明度（%）", 0, 100, 1),
        ("move_thr", "算「移动后」的门槛（画面 %）", 0, 20, 10),
    ]
    RECTS = [("x", "左（%）"), ("y", "上（%）"), ("w", "宽（%）"), ("h", "高（%）")]
    RNGS = [("xmin", "横向最小"), ("xmax", "横向最大"), ("ymin", "纵向最小"), ("ymax", "纵向最大")]

    def __init__(self, side="left"):
        super().__init__()
        self.side = side if side in SIDES else "left"
        self.dir = char_dir()
        self.setWindowTitle("%s编辑 · 范围选取 / 手掌截取 / 透明度 / 移动范围" %
                            ("左手" if self.side == "left" else "右手"))
        self.resize(1360, 880)
        self.art = None
        try:
            cp = self.dir / "character.png"
            if cp.exists():
                self.art = Image.open(cp).convert("RGBA")
        except Exception:
            self.art = None
        self.loose = load_loose(self.dir)
        self.st = {k: mod_state(self.loose, k) for k in A.MODS}
        for k in A.MODS:
            clamp_move(self.st[k])
        self.sliders, self.spins, self.rects, self.rngs = {}, {}, {}, {}

        self.preview = Preview(self)
        right = QVBoxLayout()

        g0 = QGroupBox("正在编辑的块")
        v0 = QVBoxLayout(g0)
        self.cb_mod = QComboBox()
        for k in self.keys_of_side():
            self.cb_mod.addItem(MOD_NAME.get(k, k), k)
        self.cb_mod.currentIndexChanged.connect(lambda _i: self.refresh())
        v0.addWidget(self.cb_mod)
        self.cb_vis = QCheckBox("这块显示（关掉＝从画面里拿掉，底图不挖洞）")
        self.cb_vis.toggled.connect(self.on_vis)
        v0.addWidget(self.cb_vis)
        right.addWidget(g0)

        gr = QGroupBox("① 范围选取（从立绘里切哪一块，都是画面比例）")
        vg = QGridLayout(gr)
        for i, (key, name) in enumerate(self.RECTS):
            lab = QLabel(name)
            s = QSlider(Qt.Horizontal)
            s.setRange(0, 10000)
            sp = QDoubleSpinBox()
            sp.setRange(-100, 200)
            sp.setDecimals(2)
            sp.setSingleStep(0.5)
            sp.setMaximumWidth(96)
            s.valueChanged.connect(lambda _v: self.on_rect())
            sp.valueChanged.connect(lambda _v: self.on_rect())
            vg.addWidget(lab, i, 0)
            vg.addWidget(s, i, 1)
            vg.addWidget(sp, i, 2)
            self.rects[key] = (s, sp)
        right.addWidget(gr)

        gs = QGroupBox("② 位置 / 伸缩 / 旋转")
        vs = QGridLayout(gs)
        for i, (key, name, lo, hi, div) in enumerate(self.SLIDERS):
            lab = QLabel(name)
            s = QSlider(Qt.Horizontal)
            s.setRange(lo, hi)
            sp = QDoubleSpinBox()
            sp.setRange(lo / float(div), hi / float(div))
            sp.setDecimals(2 if div >= 100 else 1)
            sp.setSingleStep(0.1 if div >= 100 else 1)
            sp.setMaximumWidth(96)
            s.valueChanged.connect(lambda _v: self.on_slider())
            sp.valueChanged.connect(lambda _v: self.on_slider())
            vs.addWidget(lab, i, 0)
            vs.addWidget(s, i, 1)
            vs.addWidget(sp, i, 2)
            self.sliders[key] = (s, sp, div)
        right.addWidget(gs)

        gn = QGroupBox("③ 移动范围（超出就被夹住，画面 %）")
        vn = QGridLayout(gn)
        for i, (key, name) in enumerate(self.RNGS):
            lab = QLabel(name)
            s = QSlider(Qt.Horizontal)
            s.setRange(-4000, 4000)
            sp = QDoubleSpinBox()
            sp.setRange(-40, 40)
            sp.setDecimals(1)
            sp.setMaximumWidth(96)
            s.valueChanged.connect(lambda _v: self.on_rng())
            sp.valueChanged.connect(lambda _v: self.on_rng())
            vn.addWidget(lab, i, 0)
            vn.addWidget(s, i, 1)
            vn.addWidget(sp, i, 2)
            self.rngs[key] = (s, sp)
        right.addWidget(gn)

        row = QHBoxLayout()
        b_gen = QPushButton("生成图片（写进 loose_layers.json + 预览 PNG）")
        b_gen.setMinimumHeight(42)
        b_gen.clicked.connect(self.do_save)
        row.addWidget(b_gen)
        right.addLayout(row)
        row2 = QHBoxLayout()
        b_open = QPushButton("打开形象目录")
        b_open.clicked.connect(lambda: __import__("os").startfile(str(self.dir)))
        row2.addWidget(b_open)
        b_res = QPushButton("恢复默认")
        b_res.clicked.connect(self.do_reset)
        row2.addWidget(b_res)
        right.addLayout(row2)

        tip = QLabel("拖画面里的框就是挪这块（手会跟着动，超出「移动范围」就停住）。\n"
                     "「手掌截取」靠 范围选取 + 圆角/椭圆遮罩 + 羽化：把手掌单独切小一点、\n"
                     "边缘糊掉，挪走时就不会露出直边。存完桌宠自己按新参数画，不用重启。")
        tip.setStyleSheet("color:#7f8794")
        tip.setWordWrap(True)
        right.addWidget(tip)
        right.addStretch(1)

        lay = QHBoxLayout(self)
        lay.addWidget(self.preview, 1)
        lay.addLayout(right, 0)
        self.set_mod(self.keys_of_side()[0])
        self.pull_sliders()

    # ---------- 小工具 ---------- #
    def keys_of_side(self):
        return SIDES[self.side]

    def cur_mod(self):
        return self.cb_mod.currentData() or self.keys_of_side()[0]

    def set_mod(self, key):
        i = self.cb_mod.findData(key)
        if i >= 0 and i != self.cb_mod.currentIndex():
            self.cb_mod.setCurrentIndex(i)
        self.pull_sliders()
        self.refresh()

    def pull_sliders(self):
        """把当前状态灌进滑杆（拖动时反过来也行）"""
        st = self.st[self.cur_mod()]
        self.cb_vis.blockSignals(True)
        self.cb_vis.setChecked(bool(st.get("vis", True)))
        self.cb_vis.blockSignals(False)
        rect = st.get("rect") or [0, 0, 10, 10]
        for i, (key, _n) in enumerate(self.RECTS):
            s, sp = self.rects[key]
            v = float(rect[i])
            for wdg, val in ((s, int(round(v * 100))), (sp, v)):
                wdg.blockSignals(True)
                wdg.setValue(val)
                wdg.blockSignals(False)
        for key, (s, sp, div) in self.sliders.items():
            v = float(st.get(key, 0.0) or 0.0)
            if key in ("sx", "sy") and v == 0:
                v = 1.0
            for wdg, val in ((s, int(round(v * div))), (sp, v)):
                wdg.blockSignals(True)
                wdg.setValue(val)
                wdg.blockSignals(False)
        r = st.get("rng") or DEFAULT_RNG
        for i, (key, _n) in enumerate(self.RNGS):
            s, sp = self.rngs[key]
            v = float(r[i])
            for wdg, val in ((s, int(round(v * 100))), (sp, v)):
                wdg.blockSignals(True)
                wdg.setValue(val)
                wdg.blockSignals(False)

    # ---------- 回调 ---------- #
    def on_vis(self, on):
        self.st[self.cur_mod()]["vis"] = bool(on)
        self.refresh()

    def on_rect(self):
        st = self.st[self.cur_mod()]
        rect = list(st.get("rect") or [0, 0, 10, 10])
        for i, (key, _n) in enumerate(self.RECTS):
            rect[i] = float(self.rects[key][1].value())
        rect[2] = max(0.5, rect[2])
        rect[3] = max(0.5, rect[3])
        st["rect"] = rect
        self.refresh()

    def on_slider(self):
        st = self.st[self.cur_mod()]
        for key, (_s, sp, _div) in self.sliders.items():
            st[key] = float(sp.value())
        if st.get("sx", 1) <= 0.01:
            st["sx"] = 0.01
        if st.get("sy", 1) <= 0.01:
            st["sy"] = 0.01
        clamp_move(st)
        self.pull_sliders()
        self.refresh()

    def on_rng(self):
        st = self.st[self.cur_mod()]
        r = []
        for key, _n in self.RNGS:
            r.append(float(self.rngs[key][1].value()))
        if r[1] < r[0]:
            r[0], r[1] = r[1], r[0]
        if r[3] < r[2]:
            r[2], r[3] = r[3], r[2]
        st["rng"] = r
        clamp_move(st)
        self.pull_sliders()
        self.refresh()

    # ---------- 画 ---------- #
    def refresh(self):
        if self.art is None:
            return
        im = compose(self.art, self.st, self.keys_of_side())
        self.preview.set_image(im)

    def do_save(self):
        try:
            loose = load_loose(self.dir)
            for k in self.keys_of_side():
                st = dict(self.st[k])
                for f in ("vis",):
                    st[f] = bool(st.get(f, True))
                for f in ("rect", "rng"):
                    st[f] = [round(float(v), 3) for v in st.get(f) or []]
                for f in ("ox", "oy", "sx", "sy", "rot", "shear", "feather", "rad",
                          "alpha", "alpha_move", "move_thr"):
                    st[f] = round(float(st.get(f, 0.0) or 0.0), 3)
                loose[k] = st
            loose_path(self.dir).write_text(json.dumps(loose, ensure_ascii=False, indent=2),
                                            encoding="utf-8")
            im = compose(self.art, self.st, self.keys_of_side())
            im.save(self.dir / ("_hand_%s_preview.png" % self.side))
            self.win_note = "已存：%s" % loose_path(self.dir).name
        except Exception as e:
            self.win_note = "存失败：%r" % (e,)
        self.refresh()

    def do_reset(self):
        for k in self.keys_of_side():
            st = mod_state({"": {}}, k)
            st.update({"rect": list(A.MOD_DEFAULT[k]["rect"]), "ox": 0.0, "oy": 0.0,
                       "sx": 1.0, "sy": 1.0, "rot": 0.0, "shear": 0.0,
                       "feather": 0.0, "rad": float(A.MOD_DEFAULT[k].get("rad", 0.0)),
                       "alpha": 100.0, "alpha_move": 100.0, "move_thr": 0.6,
                       "rng": list(DEFAULT_RNG), "vis": True})
            self.st[k] = st
        self.pull_sliders()
        self.refresh()


def main():
    side = "left"
    for a in sys.argv[1:]:
        if a in ("--right", "right"):
            side = "right"
        if a in ("--left", "left"):
            side = "left"
    app = QApplication(sys.argv)
    w = Win(side)
    w.show()
    if "--shot" in sys.argv:
        out = ROOT / ("_shot_hand_%s.png" % side)

        def grab():
            w.grab().save(str(out))
            print(str(out))
            app.quit()
        QTimer.singleShot(1200, grab)
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
