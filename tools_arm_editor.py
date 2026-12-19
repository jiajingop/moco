# -*- coding: utf-8 -*-
"""手臂 / 手指按键位置编辑器（跟「键盘摆放」「鼠标摆放」同一套滑杆）

左边棋盘格上是人物立绘 + 可拖的左右手、左右手臂，右边拖滑杆：
横向/纵向偏移（%）、横向/纵向拉伸、旋转、斜切、虚化、圆角遮罩。

两种姿态：
  1) 静止 —— 鼠标没动的时候双手在哪儿（等于 loose_layers.json 里那套摆放）
  2) 按键 —— 一个键一套：选中某个键，把这只手摆到那颗键上存下来，
     桌宠打字时按这颗键就滑到这套姿势（arm_poses.json 里的 keys）

按键平面的位置也能调（中心/宽高/旋转/斜切），左边那层键帽网格跟着走，
把网格对准立绘里画出来的键盘，逐键摆位才准。

    .venv\\Scripts\\python.exe tools_arm_editor.py
    .venv\\Scripts\\python.exe tools_arm_editor.py --shot   # 自检截图
"""

import json
import math
import sys
from pathlib import Path

from PySide6.QtCore import Qt, QTimer, QPointF
from PySide6.QtGui import QImage, QPainter, QPixmap, QColor, QPen, QFont
from PySide6.QtWidgets import (QApplication, QWidget, QHBoxLayout, QVBoxLayout, QLabel,
                               QSlider, QPushButton, QComboBox, QGroupBox, QGridLayout,
                               QMessageBox, QSizePolicy, QCheckBox, QDoubleSpinBox,
                               QScrollArea, QFrame)

from PIL import Image

ROOT = Path(__file__).resolve().parent
LIB = ROOT / "assets_lib"
DEFAULT_CHAR = "桌宠_03_少女"

MODS = ("arm_l", "arm_r", "hand_l", "hand_r")          # 画的时候手臂在下面
MOD_NAME = {"arm_l": "左手臂（画面右）", "arm_r": "右手臂（画面左）",
            "hand_l": "左手掌（画面右）", "hand_r": "右手掌（画面左）"}
MOD_SHORT = {"arm_l": "左手臂", "arm_r": "右手臂", "hand_l": "左手掌", "hand_r": "右手掌"}
RIG_DEFAULT = {"arm_follow": 0.35, "other_follow": 0.10}
MOD_DEFAULT = {
    # 取图范围 + 默认参数（对应「双手撑在桌面前」这版立绘，编辑器里可再拖）
    "arm_l": {"rect": [28.0, 50.0, 24.0, 26.0], "rad": 0.30},
    "arm_r": {"rect": [7.0, 52.0, 20.0, 24.0], "rad": 0.30},
    "hand_l": {"rect": [33.0, 70.5, 17.0, 18.5], "rad": 0.42},
    "hand_r": {"rect": [12.0, 71.0, 15.0, 18.0], "rad": 0.42},
}
ST_DEFAULT = {"vis": True, "ox": 0.0, "oy": 0.0, "sx": 1.0, "sy": 1.0,
              "rot": 0.0, "shear": 0.0, "feather": 0.0,
              "feather_t": 0.0, "feather_b": 0.0, "feather_l": 0.0, "feather_r": 0.0}
KB_DEFAULT = {"dx": 0.0, "dy": 0.0, "scale": 1.0, "rot": 0.0}
# keys_glow\map.json 里那 74 颗键的真实落点（棋盘格直接对着桌宠画出来的键盘，不用手调）
KB_MAP = None

# --------------------------------------------------------------------------- #
# 键位表：优先用桌宠本体那份（KB_KEY_UV），导不进来就用一份同构的兜底表
# --------------------------------------------------------------------------- #
_KEY_ROWS_FALLBACK = [
    (0.01, 0.17, [("esc", 0, 1)] + [("f%d" % i, i, 1) for i in range(1, 13)]),
    (0.19, 0.34, [(c, i, 1) for i, c in enumerate("`1234567890-=")] + [("backspace", 13, 2)]),
    (0.35, 0.50, [("tab", 0, 1.5)] + [(c, 1.5 + i, 1) for i, c in enumerate("qwertyuiop[]")]
        + [("\\", 13.5, 1.5)]),
    (0.51, 0.66, [("caps", 0, 1.75)] + [(c, 1.75 + i, 1) for i, c in enumerate("asdfghjkl;'")]
        + [("enter", 12.75, 2.25)]),
    (0.67, 0.82, [("lshift", 0, 2.25)] + [(c, 2.25 + i, 1) for i, c in enumerate("zxcvbnm,./")]
        + [("rshift", 12.25, 2.75)]),
    (0.83, 0.99, [("lctrl", 0, 1.25), ("lwin", 1.25, 1.25), ("lalt", 2.5, 1.25),
                  ("space", 3.75, 6.25), ("ralt", 10, 1.25), ("rwin", 11.25, 1.25),
                  ("menu", 12.5, 1.25), ("rctrl", 13.75, 1.25)]),
]


def _fallback_keys():
    t = {}
    for v0, v1, keys in _KEY_ROWS_FALLBACK:
        for name, xu, wu in keys:
            t[name] = ((xu + wu / 2.0) / 15.0, (v0 + v1) / 2.0, wu / 15.0, v1 - v0)
    return t


def key_table():
    """键名 -> (u, v, 宽, 高)；尽量跟桌宠本体一致"""
    try:
        sys.path.insert(0, str(ROOT))
        import pet                      # noqa: F401  （只借 KB_KEY_UV，不开窗口）
        t = getattr(pet, "KB_KEY_UV", None)
        if isinstance(t, dict) and len(t) > 40:
            return dict(t), getattr(pet, "key_touch", None)
    except Exception:
        pass
    return _fallback_keys(), None


KEY_UV, KEY_TOUCH = key_table()
KEY_ORDER = list(KEY_UV.keys())


def char_dir():
    """当前用的形象（看 config_girl.json 的 character）"""
    for name, key in (("config_girl.json", "character"), ("config.json", "character")):
        try:
            c = json.loads((ROOT / name).read_text(encoding="utf-8"))
            n = c.get(key) or DEFAULT_CHAR
            d = LIB / str(n)
            if (d / "character.png").exists():
                return d
        except Exception:
            continue
    return LIB / DEFAULT_CHAR


def clamp(v, lo, hi):
    return max(lo, min(hi, v))


def pil_to_pixmap(im):
    im = im.convert("RGBA")
    qim = QImage(im.tobytes("raw", "RGBA"), im.width, im.height, QImage.Format_RGBA8888)
    return QPixmap.fromImage(qim.copy())


def make_mask(size, st):
    """羽化 + 超椭圆圆角遮罩（跟 pet.py 里 _loose_pix 同一套算法）。
       羽化可以分边设：feather_t/b/l/r（%，按该方向尺寸算），没设就用统一 feather"""
    import numpy as np
    w, h = int(size[0]), int(size[1])
    fe = clamp(float(st.get("feather", 0.0) or 0.0) / 100.0, 0.0, 0.45)
    rad = clamp(float(st.get("rad", 0.0) or 0.0), 0.0, 0.5)
    fes = {}
    for _s, _k in (("t", "feather_t"), ("b", "feather_b"), ("l", "feather_l"), ("r", "feather_r")):
        _v = st.get(_k, None)
        fes[_s] = fe if _v is None else clamp(float(_v) / 100.0, 0.0, 0.5)
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    if rad > 0.004:
        nx = (xx + 0.5) / max(1, w) * 2 - 1
        ny = (yy + 0.5) / max(1, h) * 2 - 1
        k = max(1.2, 2.0 / max(0.05, rad))
        d = (np.abs(nx) ** k + np.abs(ny) ** k) ** (1.0 / k)
        soft = max(0.06, fe * 1.6) if fe > 0.004 else 0.10
        m = np.clip((1.0 - d) / soft, 0.0, 1.0)
        m = m * m * (3.0 - 2.0 * m)
    else:
        m = np.ones((h, w), np.float32)
    if max(fes.values()) > 0.004:
        def _ramp(dist, frac, size):
            if frac <= 0.004:
                return np.ones(dist.shape, np.float32)
            v = np.clip(dist / max(1.0, size * frac), 0.0, 1.0)
            return v * v * (3.0 - 2.0 * v)

        fx = np.minimum(_ramp(xx, fes["l"], w), _ramp(w - 1 - xx, fes["r"], w))
        fy = np.minimum(_ramp(yy, fes["t"], h), _ramp(h - 1 - yy, fes["b"], h))
        m = m * fx * fy
    return Image.fromarray((np.clip(m, 0.0, 1.0) * 255).astype(np.uint8), "L")


def paste_layer(base, layer, x, y):
    """把 layer 叠到 base 的 (x, y)，越界自动裁（不出负坐标）"""
    W, H = base.size
    lw, lh = layer.size
    x, y = int(round(x)), int(round(y))
    sx0, sy0 = max(0, -x), max(0, -y)
    dx0, dy0 = max(0, x), max(0, y)
    cw = min(lw - sx0, W - dx0)
    ch = min(lh - sy0, H - dy0)
    if cw <= 0 or ch <= 0:
        return
    base.alpha_composite(layer.crop((sx0, sy0, sx0 + cw, sy0 + ch)), dest=(dx0, dy0))


def module_box(rect_pct, size):
    W, H = size
    x0 = rect_pct[0] / 100.0 * W
    y0 = rect_pct[1] / 100.0 * H
    w = rect_pct[2] / 100.0 * W
    h = rect_pct[3] / 100.0 * H
    return x0, y0, w, h


def compose(art, states, show_flags):
    """把四个模块按状态摆到立绘上：先把原位抠掉，再按 位移/拉伸/旋转/斜切 放回去"""
    if art is None:
        return Image.new("RGBA", (1406, 1677), (0, 0, 0, 0))
    W, H = art.size
    base = art.copy()
    todo = []
    from PIL import ImageChops
    for key in MODS:
        st = states[key]
        if not show_flags.get(key, True) or not st.get("vis", True):
            continue
        rect = st.get("rect") or MOD_DEFAULT[key]["rect"]
        x0, y0, w, h = module_box(rect, (W, H))
        box = (int(x0), int(y0), int(x0 + w), int(y0 + h))
        src = art.crop(box)
        mask = make_mask(src.size, {**MOD_DEFAULT[key], **st})
        piece = src.copy()
        piece.putalpha(ImageChops.multiply(src.split()[3].convert("L"), mask))
        # 原位先按遮罩扣掉（相当于 DestinationOut），再原样贴回去 → 不挪的时候逐像素等于原图
        reg = base.crop(box)
        inv = mask.point(lambda v: 255 - v)
        reg.putalpha(ImageChops.multiply(reg.split()[3].convert("L"), inv))
        base.paste(reg, box)
        todo.append((key, piece, box, st))
    for key, piece, box, st in todo:
        x0, y0, w, h = module_box(st.get("rect") or MOD_DEFAULT[key]["rect"], (W, H))
        ox = float(st.get("ox", 0.0) or 0.0) / 100.0 * W
        oy = float(st.get("oy", 0.0) or 0.0) / 100.0 * H
        sx = max(0.05, float(st.get("sx", 1.0) or 1.0))
        sy = max(0.05, float(st.get("sy", 1.0) or 1.0))
        rot = float(st.get("rot", 0.0) or 0.0)
        sh = float(st.get("shear", 0.0) or 0.0)
        cx, cy = x0 + w / 2.0 + ox, y0 + h / 2.0 + oy
        tw = max(2, int(round(piece.size[0] * sx)))
        th = max(2, int(round(piece.size[1] * sy)))
        if (tw, th) != piece.size:
            piece = piece.resize((tw, th), Image.BICUBIC)
        layer = _rotate_shear(piece, rot, sh)
        paste_layer(base, layer, cx - layer.size[0] / 2.0, cy - layer.size[1] / 2.0)
    return base


def _mul_alpha(a_l, mask):
    from PIL import ImageChops
    return ImageChops.multiply(a_l.convert("L"), mask)

def _rotate_shear(piece, rot, shear):
    """先斜切再旋转（跟 Qt 的 translate→rotate→shear→draw 一致）"""
    if abs(rot) < 1e-6 and abs(shear) < 1e-6:
        return piece
    w, h = piece.size
    a = math.radians(rot)
    c, s = math.cos(a), math.sin(a)
    m00, m01 = c + shear * s, s - shear * c
    m10, m11 = -s, c
    cw = int(abs(m00) * w + abs(m01) * h) + 4
    ch = int(abs(m10) * w + abs(m11) * h) + 4
    cxo, cyo = cw / 2.0, ch / 2.0
    coeffs = (m00, m01, cxo - (m00 * w / 2.0 + m01 * h / 2.0),
              m10, m11, cyo - (m10 * w / 2.0 + m11 * h / 2.0))
    return piece.transform((cw, ch), Image.AFFINE, coeffs, resample=Image.BICUBIC)


def load_kb_map(dirpath):
    """从 keys_glow\\map.json 里拟合 uv -> 立绘百分比 的仿射变换：
       桌宠画出来的那块键盘长在哪儿，编辑器里的键帽网格就长在哪儿（误差 0.001%）。"""
    global KB_MAP
    KB_MAP = None
    try:
        d = json.loads((Path(dirpath) / "keys_glow" / "map.json").read_text(encoding="utf-8"))
        rows = []
        for name, it in (d.get("keys") or {}).items():
            uv = it.get("uv") or []
            cp = it.get("center_pct") or []
            if len(uv) < 4 or len(cp) < 2:
                continue
            rows.append((str(name), float(uv[0]), float(uv[1]),
                         float(uv[2]), float(uv[3]), float(cp[0]), float(cp[1])))
        if len(rows) < 10:
            return None
        import numpy as np
        A = np.array([[r[1], r[2], 1.0] for r in rows])
        bx = np.array([r[5] for r in rows])
        by = np.array([r[6] for r in rows])
        mx = np.linalg.lstsq(A, bx, rcond=None)[0]
        my = np.linalg.lstsq(A, by, rcond=None)[0]
        KB_MAP = {"rows": rows, "mx": [float(v) for v in mx], "my": [float(v) for v in my]}
        return KB_MAP
    except Exception:
        return None


def kb_base(u, v):
    """键盘 UV -> 立绘百分比（没做微调前的基准位置）"""
    if not KB_MAP:
        return (50.0 + 0.0 * u, 90.0 + 0.0 * v)
    mx, my = KB_MAP["mx"], KB_MAP["my"]
    return (mx[0] * u + mx[1] * v + mx[2], my[0] * u + my[1] * v + my[2])


def kb_point(u, v, kb):
    """再叠上编辑器里那几根微调滑杆（偏移 / 缩放 / 旋转，绕键盘自己中心转）"""
    x, y = kb_base(u, v)
    x0, y0 = kb_base(0.5, 0.5)
    s = float(kb.get("scale", 1.0) or 1.0)
    a = math.radians(float(kb.get("rot", 0.0) or 0.0))
    c, sn = math.cos(a), math.sin(a)
    dxp, dyp = (x - x0) * s, (y - y0) * s
    return (x0 + c * dxp - sn * dyp + float(kb.get("dx", 0.0) or 0.0),
            y0 + sn * dxp + c * dyp + float(kb.get("dy", 0.0) or 0.0))


class Preview(QWidget):
    """棋盘格 + 立绘 + 键帽网格 + 选中的模块框"""

    def __init__(self, win):
        super().__init__()
        self.win = win
        self.pm = None
        self.k = 1.0
        self.off = (0, 0)
        self.drag = None
        self.setMinimumSize(660, 520)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.setMouseTracking(True)

    def set_pixmap(self, pm):
        self.pm = pm
        self.update()

    # 画布坐标 <-> 立绘百分比
    def _to_screen(self, px, py):
        ox, oy = self.off
        return ox + px / 100.0 * self.pm.width() * self.k, oy + py / 100.0 * self.pm.height() * self.k

    def _to_pct(self, sx, sy):
        ox, oy = self.off
        return ((sx - ox) / max(1e-6, self.pm.width() * self.k) * 100.0,
                (sy - oy) / max(1e-6, self.pm.height() * self.k) * 100.0)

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
        self.k = k
        self.off = ((self.width() - w) // 2, (self.height() - h) // 2)
        p.setRenderHint(QPainter.SmoothPixmapTransform, True)
        p.drawPixmap(self.off[0], self.off[1], w, h, self.pm)

        # 键帽网格
        if self.win.chk_keys.isChecked():
            kb = self.win.kb
            f = QFont("Microsoft YaHei", 7)
            p.setFont(f)
            for name in KEY_ORDER:
                u, v, wu, hu = KEY_UV[name]
                x1, y1 = kb_point(u - wu / 2, v - hu / 2, kb)
                x2, y2 = kb_point(u + wu / 2, v + hu / 2, kb)
                sx1, sy1 = self._to_screen(x1, y1)
                sx2, sy2 = self._to_screen(x2, y2)
                sel = (self.win.cur_key == name)
                p.setPen(QPen(QColor(255, 90, 160, 235) if sel else QColor(90, 140, 220, 150),
                              1.6 if sel else 0.8))
                p.setBrush(QColor(255, 120, 180, 70) if sel else QColor(0, 0, 0, 0))
                p.drawRect(int(sx1), int(sy1), int(sx2 - sx1), int(sy2 - sy1))
                if sel:
                    p.drawText(int(sx1) - 1, int(sy1) - 3, name)

        # 四块模块的框：当前编辑的那块是绿的，其它三块淡淡一条，方便看它们配合得怎么样
        W, H = self.pm.width(), self.pm.height()
        for mod in MODS:
            st = self.win.state_of(mod)
            rect = st.get("rect") or MOD_DEFAULT[mod]["rect"]
            oxp = float(st.get("ox", 0) or 0)
            oyp = float(st.get("oy", 0) or 0)
            x1, y1 = self._to_screen(rect[0] + oxp, rect[1] + oyp)
            x2, y2 = self._to_screen(rect[0] + rect[2] + oxp, rect[1] + rect[3] + oyp)
            sel = (mod == self.win.cur_mod)
            if sel:
                p.setPen(QPen(QColor(40, 170, 120, 235), 1.8, Qt.DashLine))
            else:
                p.setPen(QPen(QColor(120, 130, 150, 110), 0.9, Qt.DotLine))
            p.setBrush(Qt.NoBrush)
            p.drawRect(int(x1), int(y1), int(x2 - x1), int(y2 - y1))
            if sel:
                p.setPen(QColor(30, 150, 100))
                p.drawText(int(x1) + 2, int(y1) - 4, MOD_NAME[mod])
        p.setPen(QColor(150, 150, 160))
        p.drawText(10, self.height() - 8, "%d×%d" % (W, H))
        p.end()

    # 拖动：按住选中的模块挪位置
    def mousePressEvent(self, e):
        if self.pm is None:
            return
        mod = self.win.cur_mod
        st = self.win.state_of(mod)
        rect = st.get("rect") or MOD_DEFAULT[mod]["rect"]
        x1, y1 = self._to_screen(rect[0] + st.get("ox", 0), rect[1] + st.get("oy", 0))
        x2, y2 = self._to_screen(rect[0] + rect[2] + st.get("ox", 0),
                                 rect[1] + rect[3] + st.get("oy", 0))
        if x1 - 6 <= e.position().x() <= x2 + 6 and y1 - 6 <= e.position().y() <= y2 + 6:
            self.drag = (e.position().x(), e.position().y(),
                         float(st.get("ox", 0) or 0), float(st.get("oy", 0) or 0))
            self.setCursor(Qt.ClosedHandCursor)

    def mouseMoveEvent(self, e):
        if self.drag is None:
            # 点键帽选中那颗键
            if self.win.chk_keys.isChecked() and (e.buttons() & Qt.LeftButton):
                px, py = self._to_pct(e.position().x(), e.position().y())
                name = self.win.key_at(px, py)
                if name:
                    self.win.pick_key(name)
            return
        dx0, dy0, ox0, oy0 = self.drag
        dx, dy = self._to_pct(e.position().x(), e.position().y())
        dx0p, dy0p = self._to_pct(dx0, dy0)
        self.win.set_module_offsets(ox0 + dx - dx0p, oy0 + dy - dy0p)

    def mouseReleaseEvent(self, e):
        self.drag = None
        self.setCursor(Qt.ArrowCursor)


class Win(QWidget):
    SLIDERS = [
        ("ox", "横向偏移（%）", -3000, 3000, 100),
        ("oy", "纵向偏移（%）", -3000, 3000, 100),
        ("sx", "横向拉伸", 30, 300, 100),
        ("sy", "纵向拉伸", 30, 300, 100),
        ("rot", "旋转（度，正=顺时针）", -180, 180, 1),
        ("shear", "斜切", -60, 60, 100),
        ("feather", "虚化（羽化）", 0, 45, 1),
        ("feather_t", "羽化 上（贴头发的边，%）", 0, 45, 1),
        ("feather_b", "羽化 下（%）", 0, 45, 1),
        ("feather_l", "羽化 左（%）", 0, 45, 1),
        ("feather_r", "羽化 右（%）", 0, 45, 1),
        ("rad", "圆角遮罩（0=方角）", 0, 50, 100),
    ]
    KB_SLIDERS = [
        ("dx", "网格 左右偏移（%）", -400, 400, 10),
        ("dy", "网格 上下偏移（%）", -400, 400, 10),
        ("scale", "网格 缩放", 30, 300, 100),
        ("rot", "网格 旋转（度）", -60, 60, 1),
    ]

    def __init__(self):
        super().__init__()
        self.dir = char_dir()
        self.setWindowTitle("手臂 / 手指按键位置 · 滑杆编辑")
        self.resize(1340, 860)

        self.art = None
        cp = self.dir / "character.png"
        try:
            if cp.exists():
                self.art = Image.open(cp).convert("RGBA")
        except Exception:
            self.art = None
        self.board = None
        try:
            bp = self.dir / "keys_glow" / "keyboard_off.png"
            if bp.exists():
                self.board = Image.open(bp).convert("RGBA")
        except Exception:
            self.board = None

        self.rest = {}      # 静止姿态：四个模块
        self.keys = {}      # 逐键姿势（一个键 = 左手掌/右手掌/左手臂/右手臂 四块）
        self.rig = dict(RIG_DEFAULT)   # 四块配合比例
        self.kb = dict(KB_DEFAULT)
        load_kb_map(self.dir)          # 键帽网格直接对着桌宠画出来的键盘
        self._load()

        self.cur_mod = "hand_r"
        self.cur_key = None
        self.pose_mode = "rest"      # rest / key
        self.typing_hand = "left"
        for cn in ("config_girl.json", "config.json"):
            try:
                c = json.loads((ROOT / cn).read_text(encoding="utf-8"))
                th = str(c.get("typing_hand", "left") or "left").lower()
                if th in ("left", "right", "auto"):
                    self.typing_hand = th
                    break
            except Exception:
                continue
        self.cur_mod = "hand_l" if self.typing_hand == "left" else "hand_r"
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.setInterval(40)
        self._timer.timeout.connect(self.refresh)

        self.preview = Preview(self)
        self.sliders = {}
        self.spins = {}
        self.rect_sliders = {}
        self.rect_spins = {}
        self.kb_sliders = {}
        self.kb_spins = {}

        host = QWidget()
        right = QVBoxLayout(host)

        # 1) 姿态
        box0 = QGroupBox("编辑哪种姿势")
        g0 = QGridLayout(box0)
        g0.addWidget(QLabel("姿势"), 0, 0)
        self.cb_pose = QComboBox()
        self.cb_pose.addItem("静止（鼠标没动时双手的位置）", None)
        for n in KEY_ORDER:
            self.cb_pose.addItem("按键：%s" % n, n)
        self.cb_pose.currentIndexChanged.connect(self._on_pose)
        g0.addWidget(self.cb_pose, 0, 1, 1, 2)
        g0.addWidget(QLabel("正在编辑的模块"), 1, 0)
        self.cb_mod = QComboBox()
        for m in ("hand_r", "hand_l", "arm_r", "arm_l"):
            self.cb_mod.addItem(MOD_NAME[m], m)
        self.cb_mod.currentIndexChanged.connect(self._on_mod)
        _mi = self.cb_mod.findData(self.cur_mod)
        if _mi >= 0:
            self.cb_mod.setCurrentIndex(_mi)
        g0.addWidget(self.cb_mod, 1, 1, 1, 2)
        g0.addWidget(QLabel("这颗键用哪只手"), 2, 0)
        self.cb_which = QComboBox()
        self.cb_which.addItem("自动（按指法表）", None)
        self.cb_which.addItem("右手掌（画面左）", "hand_r")
        self.cb_which.addItem("左手掌（画面右）", "hand_l")
        self.cb_which.currentIndexChanged.connect(self._on_which)
        self.cb_which.setToolTip("这颗键按下去时，动的是哪只手（另一只手按「配合」比例跟着动）")
        self.cb_which.setEnabled(False)
        g0.addWidget(self.cb_which, 2, 1, 1, 2)
        self.chk_vis = QCheckBox("显示这个模块")
        self.chk_vis.setChecked(True)
        self.chk_vis.stateChanged.connect(self._on_vis)
        g0.addWidget(self.chk_vis, 3, 1)
        self.chk_keys = QCheckBox("显示键帽网格（点键帽选键）")
        self.chk_keys.setChecked(True)
        self.chk_keys.stateChanged.connect(lambda _v: self.preview.update())
        g0.addWidget(self.chk_keys, 3, 2)
        self.chk_board = QCheckBox("显示键盘")
        self.chk_board.setChecked(True)
        self.chk_board.stateChanged.connect(lambda _v: self.refresh())
        self.chk_board.setToolTip("把桌宠画出来的那块键盘垫在下面，看到的就是桌宠实际的样子")
        g0.addWidget(self.chk_board, 4, 2)
        self.lbl_done = QLabel("已摆过 0 / %d 个键" % len(KEY_ORDER))
        self.lbl_done.setStyleSheet("color:#888")
        g0.addWidget(self.lbl_done, 5, 0, 1, 3)
        right.addWidget(box0)

        # 2) 模块滑杆
        box = QGroupBox("手 / 手臂在画面里的位置")
        grid = QGridLayout(box)
        for i, (key, name, lo, hi, div) in enumerate(self.SLIDERS):
            lab = QLabel(name)
            s = QSlider(Qt.Horizontal)
            s.setRange(lo, hi)
            sp = QDoubleSpinBox()
            sp.setDecimals(2 if div >= 100 else 0)
            sp.setSuffix("%" if key in ("ox", "oy", "feather", "rad") else "")
            sp.setRange(lo / float(div), hi / float(div))
            sp.setSingleStep(1.0 / div)
            sp.setButtonSymbols(QDoubleSpinBox.NoButtons)
            sp.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
            sp.setMinimumWidth(86)
            sp.setKeyboardTracking(False)
            s.valueChanged.connect(self._on_slider)
            sp.valueChanged.connect(lambda val, k=key: self._on_spin(k, val))
            grid.addWidget(lab, i, 0)
            grid.addWidget(s, i, 1)
            grid.addWidget(sp, i, 2)
            self.sliders[key] = s
            self.spins[key] = sp
        right.addWidget(box)

        # 2a) 四块配合：一个键按下去，四块怎么一起动
        boxc = QGroupBox("四块配合（一个键 = 左手掌 + 右手掌 + 左手臂 + 右手臂）")
        gc = QGridLayout(boxc)
        self.rig_sliders = {}
        self.rig_spins = {}
        for i, (key, name, hi) in enumerate((("arm_follow", "手臂跟着手掌走（%）", 100),
                                             ("other_follow", "另一只手跟着动（%）", 60))):
            s = QSlider(Qt.Horizontal)
            s.setRange(0, hi * 100)
            sp = QDoubleSpinBox()
            sp.setDecimals(0)
            sp.setSuffix("%")
            sp.setRange(0, hi)
            sp.setSingleStep(1)
            sp.setButtonSymbols(QDoubleSpinBox.NoButtons)
            sp.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
            sp.setMinimumWidth(80)
            sp.setKeyboardTracking(False)
            s.valueChanged.connect(self._on_rig)
            sp.valueChanged.connect(lambda val, k=key: self._on_rig_spin(k, val))
            gc.addWidget(QLabel(name), i, 0)
            gc.addWidget(s, i, 1)
            gc.addWidget(sp, i, 2)
            self.rig_sliders[key] = s
            self.rig_spins[key] = sp
        b_rig = QPushButton("按比例把手臂 / 另一只手贴过去（当前这块的位移照抄）")
        b_rig.clicked.connect(self.do_rig_apply)
        gc.addWidget(b_rig, 2, 0, 1, 3)
        gc.addWidget(QLabel("—— 这颗键的四块状态 ——"), 3, 0, 1, 3)
        self.mod_state = {}
        self.mod_btn = {}
        self.mod_clear = {}
        for i, mod in enumerate(("hand_r", "hand_l", "arm_r", "arm_l")):
            lab = QLabel(MOD_SHORT[mod])
            st_lab = QLabel("跟静止一样")
            st_lab.setStyleSheet("color:#777")
            b1 = QPushButton("编辑")
            b1.setFixedWidth(52)
            b1.clicked.connect(lambda _c=False, m=mod: self.edit_mod(m))
            b2 = QPushButton("清")
            b2.setFixedWidth(38)
            b2.setToolTip("这块在这颗键上恢复成静止的样子（其它三块不动）")
            b2.clicked.connect(lambda _c=False, m=mod: self.clear_mod(m))
            gc.addWidget(lab, 4 + i, 0)
            gc.addWidget(st_lab, 4 + i, 1)
            gc.addWidget(b1, 4 + i, 2)
            gc.addWidget(b2, 4 + i, 3)
            self.mod_state[mod] = st_lab
            self.mod_btn[mod] = b1
            self.mod_clear[mod] = b2
        right.addWidget(boxc)

        # 2b) 取图范围：这一块是从立绘里切哪一块（换立绘/想多带一点袖子就调这里）
        boxr = QGroupBox("取图范围（切立绘的哪一块，% 都是画面比例）")
        gridr = QGridLayout(boxr)
        for i, (idx, name) in enumerate(((0, "左上 X（%）"), (1, "左上 Y（%）"),
                                        (2, "宽（%）"), (3, "高（%）"))):
            lab = QLabel(name)
            s = QSlider(Qt.Horizontal)
            s.setRange(0, 1000)
            sp = QDoubleSpinBox()
            sp.setDecimals(1)
            sp.setRange(0.0, 100.0)
            sp.setSingleStep(0.5)
            sp.setSuffix("%")
            sp.setButtonSymbols(QDoubleSpinBox.NoButtons)
            sp.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
            sp.setMinimumWidth(86)
            sp.setKeyboardTracking(False)
            s.valueChanged.connect(self._on_rect_slider)
            sp.valueChanged.connect(lambda val, k=idx: self._on_rect_spin(k, val))
            gridr.addWidget(lab, i, 0)
            gridr.addWidget(s, i, 1)
            gridr.addWidget(sp, i, 2)
            self.rect_sliders[idx] = s
            self.rect_spins[idx] = sp
        right.addWidget(boxr)

        # 3) 按键网格微调
        boxk = QGroupBox("键帽网格微调（默认已经对着桌宠那块键盘，一般不用动）")
        gridk = QGridLayout(boxk)
        for i, (key, name, lo, hi, div) in enumerate(self.KB_SLIDERS):
            lab = QLabel(name)
            s = QSlider(Qt.Horizontal)
            s.setRange(lo, hi)
            sp = QDoubleSpinBox()
            sp.setDecimals(1 if div >= 10 else 0)
            sp.setRange(lo / float(div), hi / float(div))
            sp.setSingleStep(1.0 / div)
            sp.setButtonSymbols(QDoubleSpinBox.NoButtons)
            sp.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
            sp.setMinimumWidth(80)
            sp.setKeyboardTracking(False)
            s.valueChanged.connect(self._on_kb_slider)
            sp.valueChanged.connect(lambda val, k=key: self._on_kb_spin(k, val))
            gridk.addWidget(lab, i, 0)
            gridk.addWidget(s, i, 1)
            gridk.addWidget(sp, i, 2)
            self.kb_sliders[key] = s
            self.kb_spins[key] = sp
        right.addWidget(boxk)

        # 4) 按钮
        b_save = QPushButton("保存并生效（写 arm_poses.json + loose_layers.json）")
        b_save.setMinimumHeight(40)
        b_save.clicked.connect(self.do_save)
        right.addWidget(b_save)

        b_fit = QPushButton("把手拍到这颗键上（我的手对准键帽）")
        b_fit.clicked.connect(self.do_fit_key)
        right.addWidget(b_fit)

        b_clear = QPushButton("清掉这个键的姿势（恢复默认）")
        b_clear.clicked.connect(self.do_clear_key)
        right.addWidget(b_clear)

        b_res = QPushButton("这个模块复位（偏移/拉伸/旋转全归零）")
        b_res.clicked.connect(self.do_reset_mod)
        right.addWidget(b_res)

        b_fitkb = QPushButton("键帽网格复位（回到桌宠键盘的默认位置）")
        b_fitkb.clicked.connect(self.do_reset_kb)
        right.addWidget(b_fitkb)

        b_open = QPushButton("打开形象目录")
        b_open.clicked.connect(lambda: __import__("os").startfile(str(self.dir)))
        right.addWidget(b_open)

        tip = QLabel("左边按住模块能直接拖。静止姿态＝没动鼠标时双手在哪儿；\n"
                     "选中某个键再摆一次，就是这颗键专属的手指位置。\n"
                     "参数：%s" % (self.dir / "arm_poses.json").name)
        tip.setStyleSheet("color:#666")
        tip.setWordWrap(True)
        right.addWidget(tip)
        right.addStretch(1)

        scroll = QScrollArea()
        scroll.setWidget(host)
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        scroll.setMinimumWidth(430)
        scroll.setMaximumWidth(470)

        lay = QHBoxLayout(self)
        lay.addWidget(self.preview, 1)
        lay.addWidget(scroll, 0)

        self._on_mod()
        self._sync_kb_ui()
        self._sync_rig_ui()
        self._refresh_pose_combo()
        self._sync_mod_rows()
        self.refresh()

    # ---------------- 数据 ---------------- #
    def _loose_path(self):
        return self.dir / "loose_layers.json"

    def _poses_path(self):
        return self.dir / "arm_poses.json"

    def _load(self):
        loose = {}
        try:
            loose = json.loads(self._loose_path().read_text(encoding="utf-8"))
        except Exception:
            loose = {}
        poses = {}
        try:
            poses = json.loads(self._poses_path().read_text(encoding="utf-8"))
        except Exception:
            poses = {}
        if isinstance(poses.get("kb"), dict):
            self.kb.update({k: v for k, v in poses["kb"].items() if k in KB_DEFAULT})
        rig = poses.get("rig") if isinstance(poses.get("rig"), dict) else {}
        for k, dv in RIG_DEFAULT.items():
            try:
                self.rig[k] = float(rig.get(k, dv))
            except Exception:
                self.rig[k] = dv
        rest_src = poses.get("rest") if isinstance(poses.get("rest"), dict) else {}
        for mod in MODS:
            st = dict(ST_DEFAULT)
            st.update(MOD_DEFAULT[mod])
            if isinstance(loose.get(mod), dict):
                st.update(loose[mod])
            if isinstance(rest_src.get(mod), dict):
                st.update(rest_src[mod])
            st.pop("name", None)
            self.rest[mod] = st
        keys = poses.get("keys") if isinstance(poses.get("keys"), dict) else {}
        self.keys = {str(k): v for k, v in keys.items() if isinstance(v, dict)}

    def state_of(self, mod):
        """当前正在编辑的那套状态（静止 or 某个键）"""
        if self.pose_mode == "key" and self.cur_key:
            ent = self.keys.get(self.cur_key) or {}
            base = dict(self.rest[mod])
            base.update(ent.get(mod) or {})
            return base
        return self.rest[mod]

    def _store_state(self, mod, st):
        fields = ("ox", "oy", "sx", "sy", "rot", "shear", "feather", "rad", "vis", "rect",
                  "feather_t", "feather_b", "feather_l", "feather_r")
        if self.pose_mode == "key" and self.cur_key:
            ent = self.keys.setdefault(self.cur_key, {})
            vals = {k: st.get(k) for k in fields}
            # 跟静止一模一样就不写进去 —— 桌宠那边看到"没摆过"才会让它按比例跟着手掌走，
            # 否则手臂会被钉死在原地，手一挪就跟小臂断开
            if self._same_as_rest(mod, vals):
                ent.pop(mod, None)
            else:
                ent[mod] = vals
            ent["which"] = self.cur_key_hand()
        else:
            self.rest[mod].update({k: st.get(k) for k in fields})
        self._sync_mod_rows()

    def _same_as_rest(self, mod, vals):
        rest = self.rest[mod]
        tol = {"ox": 0.02, "oy": 0.02, "sx": 0.002, "sy": 0.002, "rot": 0.05,
               "shear": 0.002, "feather": 0.15, "rad": 0.005,
               "feather_t": 0.15, "feather_b": 0.15, "feather_l": 0.15, "feather_r": 0.15}
        for k, t in tol.items():
            try:
                if abs(float(vals.get(k, 0) or 0) - float(rest.get(k, 0) or 0)) > t:
                    return False
            except Exception:
                return False
        if bool(vals.get("vis", True)) != bool(rest.get("vis", True)):
            return False
        r1 = list(vals.get("rect") or MOD_DEFAULT[mod]["rect"])
        r2 = list(rest.get("rect") or MOD_DEFAULT[mod]["rect"])
        return all(abs(float(a) - float(b)) <= 0.05 for a, b in zip(r1, r2))

    def cur_key_hand(self):
        """这颗键按哪只手（跟 pet.py 一样：屏幕左半＝她的右手）；「用哪只手」手动指定优先"""
        cb = getattr(self, "cb_which", None)
        if self.pose_mode == "key" and self.cur_key and cb is not None:
            v = cb.currentData()
            if v in ("hand_l", "hand_r"):
                return v
            w = (self.keys.get(self.cur_key) or {}).get("which")
            if w in ("hand_l", "hand_r"):
                return w
        return self.auto_hand(self.cur_key)

    def auto_hand(self, name):
        th = getattr(self, "typing_hand", "left")
        if th == "left":
            return "hand_l"      # 左手单手打字：默认每颗键都用她的左手
        if th == "right":
            return "hand_r"
        if not name or name not in KEY_UV:
            return "hand_r"
        side = None
        if KEY_TOUCH is not None:
            try:
                side, _fin = KEY_TOUCH(name)
            except Exception:
                side = None
        if side is None:
            side = "l" if KEY_UV[name][0] < 0.5 else "r"
        return "hand_r" if side == "l" else "hand_l"

    # ---------------- 交互 ---------------- #
    def _refresh_pose_combo(self):
        """键列表标 ✔：哪几颗已经单独摆过了（74 颗一颗颗编，得看得见进度）"""
        cur = self.cb_pose.currentData()
        done = set(k for k, ent in self.keys.items()
                   if isinstance(ent, dict)
                   and any(isinstance(ent.get(m), dict) and ent.get(m) for m in MODS))
        self.cb_pose.blockSignals(True)
        self.cb_pose.clear()
        self.cb_pose.addItem("静止（鼠标没动时双手的位置）", None)
        for n in KEY_ORDER:
            self.cb_pose.addItem(("按键：%s  ✔" % n) if n in done else ("按键：%s" % n), n)
        idx = self.cb_pose.findData(cur)
        self.cb_pose.setCurrentIndex(max(0, idx))
        self.cb_pose.blockSignals(False)
        try:
            self.lbl_done.setText("已摆过 %d / %d 个键" % (len(done), len(KEY_ORDER)))
        except Exception:
            pass

    def _on_pose(self, _i):
        name = self.cb_pose.currentData()
        if name:
            self.pose_mode = "key"
            self.cur_key = name
            hand = self.cur_key_hand()
            self.cur_mod = hand
            idx = self.cb_mod.findData(hand)
            if idx >= 0:
                self.cb_mod.blockSignals(True)
                self.cb_mod.setCurrentIndex(idx)
                self.cb_mod.blockSignals(False)
            # 没存过就从空白开始（四块都跟静止一样，按的时候会按比例跟着手掌走）
            if name not in self.keys:
                self.keys[name] = {"which": self.auto_hand(name)}
            w = (self.keys.get(name) or {}).get("which")
            wi = self.cb_which.findData(w if w in ("hand_l", "hand_r") else None)
            self.cb_which.blockSignals(True)
            self.cb_which.setCurrentIndex(max(0, wi))
            self.cb_which.blockSignals(False)
        else:
            self.pose_mode = "rest"
            self.cur_key = None
            self.cb_which.blockSignals(True)
            self.cb_which.setCurrentIndex(0)
            self.cb_which.blockSignals(False)
        self.cb_which.setEnabled(bool(name))
        self._sync_sliders()
        self._sync_mod_rows()
        self.refresh()

    def _on_mod(self, _i=None):
        self.cur_mod = self.cb_mod.currentData() or "hand_r"
        self._sync_sliders()
        self.preview.update()

    # ---------- 四块配合 ---------- #
    def _on_which(self, _i=None):
        if self.pose_mode == "key" and self.cur_key:
            v = self.cb_which.currentData()
            ent = self.keys.setdefault(self.cur_key, {"which": None})
            ent["which"] = v if v in ("hand_l", "hand_r") else self.auto_hand(self.cur_key)
            hand = self.cur_key_hand()
            self.cur_mod = hand
            idx = self.cb_mod.findData(hand)
            if idx >= 0:
                self.cb_mod.blockSignals(True)
                self.cb_mod.setCurrentIndex(idx)
                self.cb_mod.blockSignals(False)
            self._sync_sliders()
            self._sync_mod_rows()
            self.refresh()

    def _on_rig(self, *_a):
        for key, s in self.rig_sliders.items():
            self.rig[key] = round(s.value() / 100.0, 4)
            sp = self.rig_spins[key]
            sp.blockSignals(True)
            sp.setValue(self.rig[key] * 100.0)
            sp.blockSignals(False)

    def _on_rig_spin(self, key, val):
        s = self.rig_sliders[key]
        s.blockSignals(True)
        s.setValue(int(round(float(val) * 100)))
        s.blockSignals(False)
        self._on_rig()

    def _sync_rig_ui(self):
        for key, s in self.rig_sliders.items():
            v = float(self.rig.get(key, RIG_DEFAULT.get(key, 0.0)) or 0.0)
            s.blockSignals(True)
            s.setValue(int(round(v * 100)))
            s.blockSignals(False)
            sp = self.rig_spins[key]
            sp.blockSignals(True)
            sp.setValue(v * 100.0)
            sp.blockSignals(False)

    def _sync_mod_rows(self):
        """这颗键的四块状态：哪块单独摆过、摆了多少"""
        for mod in self.mod_state:
            lab = self.mod_state[mod]
            ent = (self.keys.get(self.cur_key) or {}) if (self.pose_mode == "key" and self.cur_key) else {}
            v = ent.get(mod)
            if isinstance(v, dict) and v:
                lab.setText("单独摆过  X %+.1f / Y %+.1f" %
                            (float(v.get("ox", 0) or 0), float(v.get("oy", 0) or 0)))
                lab.setStyleSheet("color:#0a7d4b;font-weight:600")
            else:
                lab.setText("跟静止一样（按比例跟随）")
                lab.setStyleSheet("color:#888")
            self.mod_clear[mod].setEnabled(bool(v))
        # 顺手把下拉里这颗键的 ✔ 和进度刷新一下
        try:
            if self.pose_mode == "key" and self.cur_key:
                idx = self.cb_pose.findData(self.cur_key)
                has = any(isinstance(ent.get(m), dict) and ent.get(m) for m in MODS)
                if idx > 0:
                    self.cb_pose.blockSignals(True)
                    self.cb_pose.setItemText(idx, ("按键：%s  ✔" % self.cur_key) if has
                                             else ("按键：%s" % self.cur_key))
                    self.cb_pose.blockSignals(False)
            done = sum(1 for _k, e in self.keys.items()
                       if isinstance(e, dict)
                       and any(isinstance(e.get(m), dict) and e.get(m) for m in MODS))
            self.lbl_done.setText("已摆过 %d / %d 个键" % (done, len(KEY_ORDER)))
        except Exception:
            pass

    def edit_mod(self, mod):
        idx = self.cb_mod.findData(mod)
        if idx >= 0:
            self.cb_mod.setCurrentIndex(idx)
        self._on_mod()

    def clear_mod(self, mod):
        if self.pose_mode == "key" and self.cur_key:
            ent = self.keys.get(self.cur_key) or {}
            ent.pop(mod, None)
            if not [m for m in MODS if isinstance(ent.get(m), dict) and ent.get(m)]:
                # 四块都回静止了，这个键干脆不留记录
                self.keys.pop(self.cur_key, None)
        else:
            self.rest[mod].update({"ox": 0.0, "oy": 0.0, "sx": 1.0, "sy": 1.0,
                                   "rot": 0.0, "shear": 0.0, "feather": 0.0,
                                   "rad": float(MOD_DEFAULT[mod].get("rad", 0.0))})
        self._sync_sliders()
        self._sync_mod_rows()
        self.refresh()

    def do_rig_apply(self):
        """把当前这块的位移按比例贴给配对的：手掌→同侧手臂、另一只手、另一侧手臂"""
        af = float(self.rig.get("arm_follow", 0.35) or 0.0)
        of = float(self.rig.get("other_follow", 0.10) or 0.0)
        st = self.state_of(self.cur_mod)
        base = {f: float(st.get(f, 0.0) or 0.0) for f in ("ox", "oy", "rot")}
        if self.cur_mod.startswith("arm"):
            k = max(0.05, af)
            base = {f: v / k for f, v in base.items()}
            hand = "hand_l" if self.cur_mod == "arm_l" else "hand_r"
        else:
            hand = self.cur_mod
        arm = "arm_l" if hand == "hand_l" else "arm_r"
        other_hand = "hand_l" if hand == "hand_r" else "hand_r"
        other_arm = "arm_l" if other_hand == "hand_l" else "arm_r"
        plan = {arm: (af, 0.6), other_hand: (of, 0.0), other_arm: (of * af, 0.6)}
        for mod, (fr, rf) in plan.items():
            s2 = self.state_of(mod)
            s2["ox"] = round(base["ox"] * fr, 2)
            s2["oy"] = round(base["oy"] * fr, 2)
            s2["rot"] = round(base["rot"] * fr * rf, 2)
            self._store_state(mod, s2)
        self._sync_sliders()
        self._sync_mod_rows()
        self.refresh()

    def _on_vis(self, _v):
        st = self.state_of(self.cur_mod)
        st["vis"] = bool(self.chk_vis.isChecked())
        self._store_state(self.cur_mod, st)
        self.refresh()

    def _sync_sliders(self):
        if not hasattr(self, "chk_vis"):
            return
        st = self.state_of(self.cur_mod)
        for key, s in self.sliders.items():
            div = dict((k, d) for k, _n, _lo, _hi, d in self.SLIDERS)[key]
            v = float(st.get(key, 0.0 if key not in ("sx", "sy") else 1.0) or 0.0)
            s.blockSignals(True)
            s.setValue(int(round(v * div)))
            s.blockSignals(False)
            sp = self.spins[key]
            sp.blockSignals(True)
            sp.setValue(v)
            sp.blockSignals(False)
        self.chk_vis.blockSignals(True)
        self.chk_vis.setChecked(bool(st.get("vis", True)))
        self.chk_vis.blockSignals(False)
        self._sync_rect(st)

    def _on_slider(self, *_a):
        st = self.state_of(self.cur_mod)
        for key, s in self.sliders.items():
            div = dict((k, d) for k, _n, _lo, _hi, d in self.SLIDERS)[key]
            v = s.value() / float(div)
            st[key] = v
            sp = self.spins[key]
            sp.blockSignals(True)
            sp.setValue(v)
            sp.blockSignals(False)
        self._store_state(self.cur_mod, st)
        self._timer.start()

    def _on_spin(self, key, val):
        div = dict((k, d) for k, _n, _lo, _hi, d in self.SLIDERS)[key]
        s = self.sliders[key]
        s.blockSignals(True)
        s.setValue(int(round(float(val) * div)))
        s.blockSignals(False)
        self._on_slider()

    # ---------- 取图范围 ---------- #
    def _sync_rect(self, st):
        rect = list(st.get("rect") or MOD_DEFAULT[self.cur_mod]["rect"])
        for idx, s in self.rect_sliders.items():
            s.blockSignals(True)
            s.setValue(int(round(float(rect[idx]) * 10)))
            s.blockSignals(False)
            sp = self.rect_spins[idx]
            sp.blockSignals(True)
            sp.setValue(float(rect[idx]))
            sp.blockSignals(False)

    def _on_rect_slider(self, *_a):
        st = self.state_of(self.cur_mod)
        rect = list(st.get("rect") or MOD_DEFAULT[self.cur_mod]["rect"])
        for idx, s in self.rect_sliders.items():
            rect[idx] = round(s.value() / 10.0, 2)
            sp = self.rect_spins[idx]
            sp.blockSignals(True)
            sp.setValue(rect[idx])
            sp.blockSignals(False)
        st["rect"] = rect
        self._store_state(self.cur_mod, st)
        self._timer.start()

    def _on_rect_spin(self, idx, val):
        s = self.rect_sliders[idx]
        s.blockSignals(True)
        s.setValue(int(round(float(val) * 10)))
        s.blockSignals(False)
        self._on_rect_slider()

    def _on_kb_slider(self, *_a):
        for key, s in self.kb_sliders.items():
            div = dict((k, d) for k, _n, _lo, _hi, d in self.KB_SLIDERS)[key]
            self.kb[key] = s.value() / float(div)
            sp = self.kb_spins[key]
            sp.blockSignals(True)
            sp.setValue(self.kb[key])
            sp.blockSignals(False)
        self.preview.update()

    def _on_kb_spin(self, key, val):
        div = dict((k, d) for k, _n, _lo, _hi, d in self.KB_SLIDERS)[key]
        s = self.kb_sliders[key]
        s.blockSignals(True)
        s.setValue(int(round(float(val) * div)))
        s.blockSignals(False)
        self._on_kb_slider()

    def _sync_kb_ui(self):
        for key, s in self.kb_sliders.items():
            div = dict((k, d) for k, _n, _lo, _hi, d in self.KB_SLIDERS)[key]
            s.blockSignals(True)
            s.setValue(int(round(float(self.kb.get(key, 0.0)) * div)))
            s.blockSignals(False)
            sp = self.kb_spins[key]
            sp.blockSignals(True)
            sp.setValue(float(self.kb.get(key, 0.0)))
            sp.blockSignals(False)

    def set_module_offsets(self, ox, oy):
        st = self.state_of(self.cur_mod)
        st["ox"] = round(clamp(ox, -300, 300), 2)
        st["oy"] = round(clamp(oy, -300, 300), 2)
        self._store_state(self.cur_mod, st)
        self._sync_sliders()
        self._timer.start()

    def pick_key(self, name):
        idx = self.cb_pose.findData(name)
        if idx >= 0:
            self.cb_pose.setCurrentIndex(idx)

    def key_at(self, px, py):
        """点到的键帽（立绘百分比坐标）"""
        best = None
        for name in KEY_ORDER:
            u, v, wu, hu = KEY_UV[name]
            x1, y1 = kb_point(u - wu / 2, v - hu / 2, self.kb)
            x2, y2 = kb_point(u + wu / 2, v + hu / 2, self.kb)
            if min(x1, x2) <= px <= max(x1, x2) and min(y1, y2) <= py <= max(y1, y2):
                best = name
        return best

    # ---------------- 画面 ---------------- #
    def refresh(self):
        flags = {m: True for m in MODS}
        img = compose(self.art, {m: self.state_of(m) for m in MODS}, flags)
        # 把桌宠那块键盘也垫在下面：编辑器里看到的就是桌宠实际的样子
        if self.board is not None and self.chk_board.isChecked():
            if self.board.size != img.size:
                bd = self.board.resize(img.size, Image.BICUBIC)
            else:
                bd = self.board
            out = bd.copy()
            out.alpha_composite(img)
            img = out
        self.preview.set_pixmap(pil_to_pixmap(img))

    # ---------------- 按钮 ---------------- #
    def do_fit_key(self):
        if not self.cur_key:
            QMessageBox.information(self, "先选一个键", "上面「编辑哪种姿势」里先选一颗键。")
            return
        hand = self.cur_key_hand()
        self.cur_mod = hand
        idx = self.cb_mod.findData(hand)
        if idx >= 0:
            self.cb_mod.setCurrentIndex(idx)
        u, v, _wu, _hu = KEY_UV[self.cur_key]
        tx, ty = kb_point(u, v, self.kb)
        st = self.state_of(hand)
        # 食指指尖在立绘里的真实位置（跟 pet.py 的 FINGER_ANCHOR_DEFAULT 一致）
        # 以前按「手部方框第几列 + 靠上 0.22」估，指尖根本落不到键上
        finger_x, finger_y = (62.2, 95.2) if hand == "hand_l" else (22.0, 80.7)
        fin = 2
        st["ox"] = round(clamp(tx - finger_x, -300, 300), 2)
        st["oy"] = round(clamp(ty - finger_y, -300, 300), 2)
        self._store_state(hand, st)
        arm = "arm_l" if hand == "hand_l" else "arm_r"
        sat = self.state_of(arm)
        af = float(self.rig.get("arm_follow", 0.35) or 0.0)
        sat["ox"] = round(st["ox"] * af, 2)
        sat["oy"] = round(st["oy"] * af, 2)
        self._store_state(arm, sat)
        self._sync_sliders()
        self._sync_mod_rows()
        self.refresh()

    def do_clear_key(self):
        if not self.cur_key:
            return
        self.keys.pop(self.cur_key, None)
        self.keys[self.cur_key] = {"which": self.auto_hand(self.cur_key)}
        self._sync_sliders()
        self._sync_mod_rows()
        self.refresh()
        QMessageBox.information(self, "清掉了", "这颗键恢复成「按左右半边挑手」的老样子，保存后生效。")

    def do_reset_mod(self):
        mod = self.cur_mod
        st = self.state_of(mod)
        st.update({"ox": 0.0, "oy": 0.0, "sx": 1.0, "sy": 1.0, "rot": 0.0,
                   "shear": 0.0, "feather": 0.0, "rad": float(MOD_DEFAULT[mod].get("rad", 0.0))})
        self._store_state(mod, st)
        self._sync_sliders()
        self.refresh()

    def do_reset_kb(self):
        self.kb = dict(KB_DEFAULT)
        self._sync_kb_ui()
        self.refresh()

    def do_save(self):
        try:
            self.dir.mkdir(parents=True, exist_ok=True)
            rest = {}
            for mod in MODS:
                st = self.rest[mod]
                rest[mod] = {k: st.get(k) for k in
                             ("vis", "ox", "oy", "sx", "sy", "rot", "shear", "feather", "rad",
                              "rect")}
            # 只留下真有内容的键（which 单独一条不算姿势）
            keys = {}
            for k, ent in self.keys.items():
                if not isinstance(ent, dict):
                    continue
                e2 = {m: ent[m] for m in MODS if isinstance(ent.get(m), dict) and ent.get(m)}
                if e2:
                    e2["which"] = ent.get("which")
                    keys[str(k)] = e2
            data = {"version": 2, "kb": dict(self.kb), "rig": dict(self.rig),
                    "rest": rest, "keys": keys}
            self._poses_path().write_text(json.dumps(data, ensure_ascii=False, indent=2),
                                          encoding="utf-8")
            # 静止姿势同步写进 loose_layers.json（桌宠本来就吃这份）
            try:
                loose = json.loads(self._loose_path().read_text(encoding="utf-8"))
            except Exception:
                loose = {}
            for mod in MODS:
                ent = dict(loose.get(mod) or {})
                ent.update({k: self.rest[mod].get(k) for k in
                            ("ox", "oy", "sx", "sy", "rot", "shear", "feather", "rad", "vis",
                             "rect")})
                ent["rect"] = list(self.rest[mod].get("rect") or MOD_DEFAULT[mod]["rect"])
                loose[mod] = ent
            self._loose_path().write_text(json.dumps(loose, ensure_ascii=False, indent=2),
                                          encoding="utf-8")
            img = compose(self.art, {m: self.state_of(m) for m in MODS}, {m: True for m in MODS})
            img.save(str(self.dir / "_arm_pose_preview.png"))
        except Exception as e:
            QMessageBox.warning(self, "保存失败", str(e))
            return
        QMessageBox.information(
            self, "好了",
            "已写进 %s（静止 %d 个模块 + %d 个键的姿势）\n预览图：_arm_pose_preview.png\n"
            "桌宠会自己热重载，不用重启。" %
            (self._poses_path().name, len(MODS), len(self.keys)))


def main():
    app = QApplication(sys.argv)
    w = Win()
    w.show()
    if "--shot" in sys.argv:
        def shot():
            out = ROOT / "_shot_arm_editor.png"
            w.grab().save(str(out))
            print("saved", out)
            app.quit()
        QTimer.singleShot(1500, shot)
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
