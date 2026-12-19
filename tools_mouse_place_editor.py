# -*- coding: utf-8 -*-
"""鼠标摆放编辑器（跟「键盘摆放编辑」同一套滑杆，只是对象换成鼠标）

左边棋盘格上是人物立绘 + 鼠标，右边拖滑杆：中心位置 / 旋转 / 大小 / 拉伸 / 斜切 / 微调。
调好点「生成图片」→ 参数写进 assets_lib\\<形象>\\mouse_place.json，pet.py 立刻按它摆那只鼠标。

    .venv\\Scripts\\python.exe tools_mouse_place_editor.py
    .venv\\Scripts\\python.exe tools_mouse_place_editor.py --shot   # 自检截图
"""

import json
import sys
from pathlib import Path

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QImage, QPainter, QPixmap, QColor
from PySide6.QtWidgets import (QApplication, QWidget, QHBoxLayout, QVBoxLayout, QLabel,
                               QSlider, QPushButton, QGroupBox, QGridLayout,
                               QMessageBox, QSizePolicy, QCheckBox, QDoubleSpinBox)

from PIL import Image

ROOT = Path(__file__).resolve().parent
LIB = ROOT / "assets_lib"
DEFAULT_CHAR = "桌宠_03_少女"


def _find_mouse_img():
    """鼠标图：优先「键盘鼠标动作\\mouse_white.png」（跟 pet.py 一致），
    老目录 assets_scene 也认；都没有再在项目里找一圈。找不到返回 None。"""
    cands = [ROOT / "键盘鼠标动作" / "mouse_white.png",
             ROOT / "assets_scene" / "mouse_white.png",
             ROOT / "键盘鼠标动作" / "mouse_desk.png",
             ROOT / "assets_scene" / "mouse_desk.png"]
    for p in cands:
        try:
            if p.exists():
                return p
        except Exception:
            pass
    try:
        for p in ROOT.rglob("mouse_white.png"):
            return p
    except Exception:
        pass
    return None


MOUSE_IMG = _find_mouse_img()          # 可能为 None：界面会写「没找到」
MOUSE_IMG_FOUND = [MOUSE_IMG]          # 运行时真正读到的那个（可能换成形象目录里的）
SCENE = MOUSE_IMG.parent if MOUSE_IMG is not None else (ROOT / "键盘鼠标动作")

DEFAULTS = {
    "center_pct": [30.0, 92.4],   # 她右手手掌底下
    "rotate": -14.0,
    "scale": 0.085,           # 宽度 = 画面宽 × scale
    "scale_x": 1.0,
    "scale_y": 1.0,
    "shear": 0.0,
    "pos": [0.0, 0.0],       # 像素微调（按画面 1406 宽算）
    "layer": "below",        # 默认垫在她手掌底下
}


def char_dir():
    """当前用的是哪个形象：看 config_girl.json 的 character，找不到就用默认"""
    try:
        c = json.loads((ROOT / "config_girl.json").read_text(encoding="utf-8"))
        n = c.get("character") or DEFAULT_CHAR
        d = LIB / str(n)
        if (d / "character.png").exists():
            return d
    except Exception:
        pass
    return LIB / DEFAULT_CHAR


def load_place(d):
    p = d / "mouse_place.json"
    cfg = dict(DEFAULTS)
    try:
        cfg.update(json.loads(p.read_text(encoding="utf-8")))
    except Exception:
        pass
    return cfg


def pil_to_pixmap(im):
    im = im.convert("RGBA")
    qim = QImage(im.tobytes("raw", "RGBA"), im.width, im.height, QImage.Format_RGBA8888)
    return QPixmap.fromImage(qim.copy())


def place_mouse(canvas_wh, mouse_im, cfg):
    """在画布上摆好鼠标，返回一张和画布一样大的 RGBA 图（跟 pet.py 里那套矩阵一致）"""
    W, H = int(canvas_wh[0]), int(canvas_wh[1])
    iw, ih = mouse_im.size
    scale = float(cfg.get("scale", DEFAULTS["scale"]))
    sx = float(cfg.get("scale_x", 1.0))
    sy = float(cfg.get("scale_y", 1.0))
    w = max(2.0, W * scale * sx)
    h = max(2.0, w * (ih / float(iw)) * sy)
    pct = cfg.get("center_pct") or DEFAULTS["center_pct"]
    pos = cfg.get("pos") or [0, 0]
    cx = W * float(pct[0]) / 100.0 + float(pos[0])
    cy = H * float(pct[1]) / 100.0 + float(pos[1])
    rot = float(cfg.get("rotate", 0.0) or 0.0)
    sh = float(cfg.get("shear", 0.0) or 0.0)

    import math
    a = math.radians(rot)
    ca, sa = math.cos(a), math.sin(a)
    # 逆变换：世界坐标 → 图片坐标（Qt：translate→rotate→shear→drawPixmap 的逆）
    #   p = C + R(rot) · S · (u, v)，S = [[1, sh], [0, 1]]
    #   (u, v) = S⁻¹ · R(-rot) · (p - C)
    #   S⁻¹ = [[1, -sh], [0, 1]]，R(-rot) = [[ca, sa], [-sa, ca]]
    m00, m01 = ca - sh * (-sa), sa - sh * ca
    m10, m11 = -sa, ca
    kx = iw / float(w)
    ky = ih / float(h)
    A = m00 * kx
    B = m01 * kx
    Cc = -(m00 * cx + m01 * cy) * kx + iw / 2.0
    D = m10 * ky
    E = m11 * ky
    F = -(m10 * cx + m11 * cy) * ky + ih / 2.0
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    layer = mouse_im.transform((W, H), Image.AFFINE, (A, B, Cc, D, E, F),
                               resample=Image.BICUBIC)
    return layer


class Preview(QWidget):
    """棋盘格 + 人物 + 鼠标"""

    def __init__(self):
        super().__init__()
        self.pm = None
        self.setMinimumSize(700, 520)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)

    def set_pixmap(self, pm):
        self.pm = pm
        self.update()

    def paintEvent(self, e):
        p = QPainter(self)
        p.fillRect(self.rect(), QColor(250, 250, 252))
        s = 16
        for y in range(0, self.height(), s):
            for x in range(0, self.width(), s):
                if ((x // s) + (y // s)) % 2:
                    p.fillRect(x, y, s, s, QColor(236, 236, 242))
        if self.pm is None or self.pm.isNull():
            p.end()
            return
        k = min((self.width() - 24) / float(self.pm.width()),
                (self.height() - 24) / float(self.pm.height()))
        w, h = int(self.pm.width() * k), int(self.pm.height() * k)
        p.setRenderHint(QPainter.SmoothPixmapTransform, True)
        p.drawPixmap((self.width() - w) // 2, (self.height() - h) // 2, w, h, self.pm)
        p.setPen(QColor(150, 150, 160))
        p.drawText(10, self.height() - 8, "%d×%d" % (self.pm.width(), self.pm.height()))
        p.end()


class Win(QWidget):
    # key, 标题, 最小, 最大, 除数（值 = 滑杆值 / 除数）
    SLIDERS = [
        ("_cx", "中心 X（%）", 0, 1000, 10),
        ("_cy", "中心 Y（%）", 0, 1000, 10),
        ("rotate", "旋转（度，0–360，正=顺时针）", 0, 360, 1),
        ("scale", "大小", 10, 2000, 1000),
        ("scale_x", "横向拉伸", 50, 200, 100),
        ("scale_y", "纵向拉伸", 50, 200, 100),
        ("shear", "斜切", -60, 60, 100),
        ("_px", "左右微调（px）", -400, 400, 1),
        ("_py", "上下微调（px）", -400, 400, 1),
    ]
    SPINTYPE = {
        "_cx": (1.0, 1, "%"),
        "_cy": (1.0, 1, "%"),
        "rotate": (1.0, 1, "°"),
        "scale": (100.0, 1, "%"),
        "scale_x": (100.0, 0, "%"),
        "scale_y": (100.0, 0, "%"),
        "shear": (1.0, 2, ""),
        "_px": (1.0, 0, ""),
        "_py": (1.0, 0, ""),
    }

    def __init__(self):
        super().__init__()
        self.dir = char_dir()
        self.setWindowTitle("鼠标摆放 · 跟键盘一样的滑杆")
        self.resize(1280, 820)
        self.cfg = load_place(self.dir)
        self.art = None
        self.mouse = None
        try:
            cp = self.dir / "character.png"
            if cp.exists():
                self.art = Image.open(cp).convert("RGBA")
        except Exception:
            self.art = None
        mp = MOUSE_IMG
        for cand in (MOUSE_IMG, self.dir / "mouse_desk.png", self.dir / "mouse_white.png"):
            try:
                if cand is not None and cand.exists():
                    mp = cand
                    break
            except Exception:
                pass
        try:
            if mp is None:
                raise FileNotFoundError("没有 mouse_white.png")
            self.mouse = Image.open(mp).convert("RGBA")
            MOUSE_IMG_FOUND[0] = mp
        except Exception:
            self.mouse = None
        self.canvas = self.art.size if self.art else (1406, 1677)

        self.sliders = {}
        self.spins = {}
        self.vals = {}
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.setInterval(40)
        self._timer.timeout.connect(self.refresh)

        self.preview = Preview()
        right = QVBoxLayout()

        row = QHBoxLayout()
        self.chk_art = QCheckBox("显示人物立绘")
        self.chk_art.setChecked(True)
        self.chk_art.stateChanged.connect(lambda _v: self.refresh())
        row.addWidget(self.chk_art)
        self.chk_below = QCheckBox("鼠标在人物下面（手压着鼠标）")
        self.chk_below.setChecked(str(self.cfg.get("layer", "below")).lower() != "above")
        self.chk_below.stateChanged.connect(self._on_layer)
        row.addWidget(self.chk_below)
        right.addLayout(row)

        box = QGroupBox("鼠标在画面里的位置")
        grid = QGridLayout(box)
        for i, (key, name, lo, hi, div) in enumerate(self.SLIDERS):
            lab = QLabel(name)
            s = QSlider(Qt.Horizontal)
            s.setRange(lo, hi)
            s.setValue(int(round(self._val_of(key) * div)))
            mult, dec, suffix = self.SPINTYPE.get(key, (1.0, 0, ""))
            sp = QDoubleSpinBox()
            sp.setDecimals(dec)
            sp.setSuffix(suffix)
            sp.setRange(lo * mult / float(div), hi * mult / float(div))
            sp.setSingleStep(mult / float(div))
            sp.setButtonSymbols(QDoubleSpinBox.NoButtons)
            sp.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
            sp.setMinimumWidth(84)
            sp.setKeyboardTracking(False)
            sp.setValue(self._val_of(key) * mult)
            s.valueChanged.connect(self._on_slider)
            sp.valueChanged.connect(lambda val, k=key: self._on_spin(k, val))
            grid.addWidget(lab, i, 0)
            grid.addWidget(s, i, 1)
            grid.addWidget(sp, i, 2)
            self.sliders[key] = s
            self.spins[key] = sp
            self.vals[key] = (sp, div, name)
        right.addWidget(box)

        b_gen = QPushButton("生成图片（写进 mouse_place.json + 预览 PNG）")
        b_gen.setMinimumHeight(40)
        b_gen.clicked.connect(self.do_gen)
        right.addWidget(b_gen)

        b_open = QPushButton("打开输出目录")
        b_open.clicked.connect(lambda: __import__("os").startfile(str(self.dir)))
        right.addWidget(b_open)

        b_reset = QPushButton("恢复默认摆放")
        b_reset.clicked.connect(self.do_reset)
        right.addWidget(b_reset)

        _mp = MOUSE_IMG_FOUND[0]
        tip = QLabel("鼠标图：%s\n参数存到：%s\n存完桌宠会自己按新位置画（不用重启）。"
                     % ((_mp.name if (self.mouse is not None and _mp is not None)
                         else "没找到 mouse_white.png（放在「键盘鼠标动作」目录里）"),
                        (self.dir / "mouse_place.json").name))
        tip.setStyleSheet("color:#666")
        right.addWidget(tip)
        right.addStretch(1)

        lay = QHBoxLayout(self)
        lay.addWidget(self.preview, 1)
        lay.addLayout(right, 0)

        self._on_slider()

    # ---------- 值 ---------- #
    def _val_of(self, key):
        pct = self.cfg.get("center_pct") or DEFAULTS["center_pct"]
        pos = self.cfg.get("pos") or [0, 0]
        if key == "_cx":
            return float(pct[0])
        if key == "_cy":
            return float(pct[1])
        if key == "_px":
            return float(pos[0])
        if key == "_py":
            return float(pos[1])
        return float(self.cfg.get(key, DEFAULTS.get(key, 0.0)) or 0.0)

    def _on_slider(self, *_a):
        pct = list(self.cfg.get("center_pct") or DEFAULTS["center_pct"])
        pos = list(self.cfg.get("pos") or [0, 0])
        for key, s in self.sliders.items():
            _w, div, _name = self.vals[key]
            v = s.value() / float(div)
            if key == "_cx":
                pct[0] = v
            elif key == "_cy":
                pct[1] = v
            elif key == "_px":
                pos[0] = v
            elif key == "_py":
                pos[1] = v
            else:
                self.cfg[key] = v
            mult = self.SPINTYPE.get(key, (1.0, 0, ""))[0]
            sp = self.spins.get(key)
            if sp is not None:
                sp.blockSignals(True)
                sp.setValue(v * mult)
                sp.blockSignals(False)
        self.cfg["center_pct"] = pct
        self.cfg["pos"] = pos
        self._timer.start()

    def _on_spin(self, key, val):
        mult = self.SPINTYPE.get(key, (1.0, 0, ""))[0]
        div = dict((k, d) for k, _n, _lo, _hi, d in self.SLIDERS).get(key, 1)
        raw = float(val) / (mult or 1.0)
        s = self.sliders.get(key)
        if s is not None:
            s.blockSignals(True)
            s.setValue(int(round(raw * div)))
            s.blockSignals(False)
        self._on_slider()

    def _on_layer(self, _v):
        self.cfg["layer"] = "below" if self.chk_below.isChecked() else "above"
        self.refresh()
    # ---------- 画面 ---------- #
    def compose(self):
        """按当前参数把人物和鼠标叠在一起（不给人物就是透明底 + 鼠标）"""
        base = self.art if (self.chk_art.isChecked() and self.art is not None) else None
        size = base.size if base else self.canvas
        out = Image.new("RGBA", size, (0, 0, 0, 0)) if base is None else base.copy()
        if self.mouse is None:
            return out
        lay = place_mouse(size, self.mouse, self.cfg)
        if self.chk_below.isChecked():
            out = Image.alpha_composite(lay, out)
        else:
            out = Image.alpha_composite(out, lay)
        return out

    def refresh(self):
        self.preview.set_pixmap(pil_to_pixmap(self.compose()))

    # ---------- 按钮 ---------- #
    def do_gen(self):
        try:
            self.dir.mkdir(parents=True, exist_ok=True)
            p = self.dir / "mouse_place.json"
            p.write_text(json.dumps(self.cfg, ensure_ascii=False, indent=2), encoding="utf-8")
            img = self.compose()
            img.save(self.dir / "_mouse_place_preview.png")
        except Exception as e:
            QMessageBox.warning(self, "保存失败", str(e))
            return
        QMessageBox.information(
            self, "好了",
            "参数已写进 %s\n预览图：_mouse_place_preview.png\n桌宠会自己按新位置画。" % p.name)

    def do_reset(self):
        self.cfg.update(dict(DEFAULTS))
        self.cfg["center_pct"] = list(DEFAULTS["center_pct"])
        self.cfg["pos"] = list(DEFAULTS["pos"])
        for key, s in self.sliders.items():
            _lab, div, _name = self.vals[key]
            s.blockSignals(True)
            s.setValue(int(round(self._val_of(key) * div)))
            s.blockSignals(False)
        self.chk_below.setChecked(False)
        self._on_slider()


def main():
    app = QApplication(sys.argv)
    w = Win()
    w.show()
    if "--shot" in sys.argv:
        def shot():
            out = Path(__file__).resolve().parent / "_shot_mouse_editor.png"
            w.grab().save(str(out))
            app.quit()
        QTimer.singleShot(1200, shot)
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())


