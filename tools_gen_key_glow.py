# -*- coding: utf-8 -*-
"""发亮的字母映射生成器（键帽双态图）

用途
----
给桌宠生成「每颗键的两个状态」小图，以及整块键盘的拼板预览：

    off（没按）  ：只有字母，黑色，透明底
    on （按下）  ：字母变白，键帽边框点亮成粉色，外面一圈粉色辉光

产物全部落在二级目录（默认 assets_lib\\桌宠_03_少女\\keys_glow）：

    config.json            可改参数，下次运行自动读它
    map.json               字符 / 键名 -> 图片文件 + 键位 UV，程序照这个查表
    off\\<key>.png          没按状态（黑字母）
    on\\<key>.png           按下状态（白字母 + 粉框发光）
    keyboard_off.png       整块键盘全部没按
    keyboard_press_q.png   整块键盘只有 Q 按下（示例）
    preview.png            对照预览（给眼睛看的）

改样式只改 config.json（或命令行参数）后重跑，图片原地覆盖。

用法
----
    python tools_gen_key_glow.py                  # 按 config.json 全量重生成
    python tools_gen_key_glow.py --frame-color "#FF3D9A" --glow-radius 16
    python tools_gen_key_glow.py --only q         # 只重出 Q 这颗（调样式时快）
    python tools_gen_key_glow.py --demo-key e
"""

import argparse
import json
import math
import os
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

HERE = Path(__file__).resolve().parent
# 2026-12-19：装成 exe 后 __file__ 在 _MEI 临时目录，素材和输出都在 exe 旁边
if getattr(sys, "frozen", False):
    try:
        HERE = Path(sys.executable).resolve().parent
    except Exception:
        pass
DEFAULT_OUT = HERE / "assets_lib" / "桌宠_03_少女" / "keys_glow"
FONT_DIR = Path(os.environ.get("WINDIR", r"C:\Windows")) / "Fonts"

# --------------------------------------------------------------------------- #
# 键位表：跟 pet.py 的 _kb_build_layout() 完全一致（主键区 15u 宽，6 行）
# 这里单独抄一份，生成器就不用去 import 整个 Qt 程序
# --------------------------------------------------------------------------- #
ROWS = [
    (0.01, 0.17, [("esc", 0.0, 15.0 / 13.0)] +
     [("f%d" % (i + 1), (i + 1) * (15.0 / 13.0), 15.0 / 13.0) for i in range(12)]),
    (0.19, 0.34, [(c, float(i), 1.0) for i, c in enumerate("`1234567890-=")] + [("backspace", 13.0, 2.0)]),
    (0.35, 0.50, [("tab", 0.0, 1.5)] + [(c, 1.5 + i, 1.0) for i, c in enumerate("qwertyuiop[]")] + [("\\", 13.5, 1.5)]),
    (0.51, 0.66, [("caps", 0.0, 1.75)] + [(c, 1.75 + i, 1.0) for i, c in enumerate("asdfghjkl;'")] + [("enter", 12.75, 2.25)]),
    (0.67, 0.82, [("lshift", 0.0, 2.25)] + [(c, 2.25 + i, 1.0) for i, c in enumerate("zxcvbnm,./")] + [("rshift", 12.25, 2.75)]),
    (0.83, 0.99, [("lctrl", 0.0, 1.25), ("lwin", 1.25, 1.25), ("lalt", 2.5, 1.25),
                  ("space", 3.75, 6.25), ("ralt", 10.0, 1.25), ("rwin", 11.25, 1.25),
                  ("menu", 12.5, 1.25), ("rctrl", 13.75, 1.25)]),
]

# 键帽上印什么字（字母统一大写，功能键给短名）
LABELS = {
    "esc": "Esc", "backspace": "Backspace", "tab": "Tab", "caps": "Caps",
    "enter": "Enter", "lshift": "Shift", "rshift": "Shift",
    "lctrl": "Ctrl", "rctrl": "Ctrl", "lalt": "Alt", "ralt": "Alt",
    "lwin": "Win", "rwin": "Win", "menu": "Menu", "space": "",
}
for _i in range(1, 13):
    LABELS["f%d" % _i] = "F%d" % _i

# 字符 -> 键名（跟 pet.py 的 kb_lookup 同义，只收 ASCII 主键区）
SHIFT_MAP = {"~": "`", "!": "1", "@": "2", "#": "3", "$": "4", "%": "5", "^": "6",
             "&": "7", "*": "8", "(": "9", ")": "0", "_": "-", "+": "=",
             "{": "[", "}": "]", "|": "\\", ":": ";", '"': "'",
             "<": ",", ">": ".", "?": "/"}

DEFAULT_CFG = {
    "cell": 314,               # 一颗标准键的键面边长（px），宽键按 u 数乘开（314 ≈ 4K 画布）
    "pad": 83,                 # 单键图四周留白（辉光要地方）
    "radius": 0.18,            # 键帽圆角，按 cell 的比例
    "font": "consolab.ttf",    # 键帽字体（Windows 字体文件名），找不到退回 arialbd.ttf
    "label_size": 0.46,        # 字号 = cell * 这个比例
    "label_max_w": 0.80,       # 字最长只能占键面宽度的这个比例，超了自动缩
    "off_label": "#000000",    # 没按时字母颜色（黑）
    "on_label": "#FFFFFF",     # 按下时字母颜色（只在 on_letter 打开时才印）
    "on_letter": False,        # 按下时键帽上再印白字母？False = 只亮粉框 + 发光，不印字（2026-12-19 用户要求）
    "frame": "#FF62B0",        # 按下时键帽边框的粉色
    "frame_width": 0.030,      # 边框粗细，按 cell 的比例
    "fill_alpha": 90,          # 按下时键面里垫一层淡粉（0 = 不垫），白字才有对比
    "glow_radius": 12,         # 粉框外发光半径（px）
    "glow_alpha": 210,         # 外发光浓度
    "glow_passes": 3,          # 发光叠几层，越多越亮
    "letter_glow": 7,          # 按下时字母自带的白光半径（0 = 关闭）
    "letter_glow_alpha": 120,
    "off_frame": True,         # 没按时要不要画键帽（白键面 + 深色细边，像参考图那块键盘）
    "off_frame_color": "#B9BAC4",
    "off_face": True,          # 没按时键面填白（False = 只剩黑字母，透明底）
    "off_face_color": "#F7F7FA",
    "off_face_alpha": 242,
    "off_edge": "#2B2B33",     # 键帽深色描边
    "off_edge_width": 0.018,   # 描边粗细（按 cell 比例）
    "demo_key": "q",           # 整块键盘示例里按下的那颗
    "demo_set": ["q"],         # 也可以一次点亮多颗（例如打 "hello" 的全部键）
    # --- 整块键盘的摆放：默认值 = 「桌宠_03_少女」2026-12-19 定稿的实测位置 ---
    "kb_canvas": [3840, 4608],  # 画布 = 人物图尺寸；写 [0,0] 就按键盘自身大小紧贴输出
    "kb_center_pct": [62.0, 88.0],  # 键盘中心落在画布的位置（百分比）
    "kb_rotate": 198.0,        # 旋转角度，正数 = 顺时针
    "kb_scale": 0.38,          # 总大小（1.0 = 平面键盘原尺寸，很大）
    "kb_layer": "below",       # below = 键盘在人物下面（手压着键盘，推荐）/ above = 盖在人物上
    "kb_scale_x": 0.91,        # 横向单独拉
    "kb_scale_y": 0.78,        # 纵向单独拉
    "kb_shear": 0.0,           # 水平斜切（越大越像斜着摆在桌上）
    "kb_pos": [0, 0],          # 在上面那个位置的基础上再微调（px，正数往右下）
}


def build_table():
    """键名 -> (u, v, w, h)，跟 pet.py 的 KB_KEY_UV 一样是 0~1 比例"""
    table = {}
    for v0, v1, keys in ROWS:
        for name, xu, wu in keys:
            table[name] = ((xu + wu / 2.0) / 15.0, (v0 + v1) / 2.0, wu / 15.0, (v1 - v0))
    return table


FILE_SAFE = {"\\": "backslash", "/": "slash", ":": "colon", "*": "star",
             "?": "question", '"': "quote", "<": "lt", ">": "gt", "|": "pipe",
             "`": "grave", "-": "minus", "=": "equal", "[": "lbracket", "]": "rbracket",
             ";": "semicolon", "'": "apostrophe", ",": "comma", ".": "period", " ": "space"}


def file_stem(name):
    """键名 -> 安全文件名（\\ / . 这些不能直接当文件名）"""
    return FILE_SAFE.get(name, name)


def key_label(name):
    if name in LABELS:
        return LABELS[name]
    return name.upper() if len(name) == 1 else name


def _font_path(name):
    p = FONT_DIR / name
    if p.exists():
        return str(p)
    return str(FONT_DIR / "arialbd.ttf")


def _hex(c, a=255):
    c = str(c).lstrip("#")
    return (int(c[0:2], 16), int(c[2:4], 16), int(c[4:6], 16), a)


def _fit_font(label, cfg, cell, box_w):
    """按宽度自动缩字号，长标签（Backspace）也塞得下"""
    px = max(8, int(round(cell * float(cfg["label_size"]))))
    limit = box_w * float(cfg["label_max_w"])
    path = _font_path(cfg["font"])
    while px > 8:
        f = ImageFont.truetype(path, px)
        try:
            w = f.getbbox(label)[2] - f.getbbox(label)[0]
        except Exception:
            w = 0
        if w <= limit:
            return f
        px -= 2
    return ImageFont.truetype(path, 8)


def _text_layer(size, label, font, color):
    """把字母单独画在一层透明图上（方便加发光）。按「墨迹包围盒」居中，不靠基线"""
    lay = Image.new("RGBA", size, (0, 0, 0, 0))
    d = ImageDraw.Draw(lay)
    l, t, r, b = font.getbbox(label)
    tw, th = r - l, b - t
    # 先画在左上角，再整层平移到几何中心（字形的上下留白不参与居中）
    d.text((-l, -t), label, font=font, fill=color)
    ink = lay.crop((0, 0, max(1, tw), max(1, th)))
    out = Image.new("RGBA", size, (0, 0, 0, 0))
    out.alpha_composite(ink, (int(round((size[0] - tw) / 2.0)), int(round((size[1] - th) / 2.0))))
    return out


def _glow(mask_img, color, radius, alpha, passes=1):
    """拿一层图的 alpha 当形状，做高斯外发光"""
    if radius <= 0:
        return None
    a = mask_img.split()[3].filter(ImageFilter.GaussianBlur(radius))
    if alpha < 255:
        a = a.point(lambda v: int(v * alpha / 255.0))
    out = Image.new("RGBA", mask_img.size, color[:3] + (0,))
    out.putalpha(a)
    if passes > 1:
        acc = out
        for _ in range(passes - 1):
            acc = Image.alpha_composite(acc, out)
        out = acc
    return out


def render_key(name, cfg, state="off"):
    """出一颗键的图。state: off / on。宽键（Shift、空格）按 u 数拉宽。"""
    cell = int(cfg["cell"])
    pad = int(cfg["pad"])
    u, v, wu, hu = build_table()[name]
    face_w = max(cell, int(round(wu * 15.0 * cell)))
    face_h = cell
    size = (face_w + pad * 2, face_h + pad * 2)
    img = Image.new("RGBA", size, (0, 0, 0, 0))

    label = key_label(name)
    rad = int(round(min(face_w, face_h) * float(cfg["radius"])))
    # 键面留缝：相邻两颗键正好 1u 挨着，键面填满就会连成一整块白板，
    # 四边各收进去一点才有「一颗一颗」的方框感（face_gap 按 cell 的比例算）
    gap = int(round(cell * float(cfg.get("face_gap", 0.06) or 0.0)))
    box = [pad + gap, pad + gap, pad + face_w - 1 - gap, pad + face_h - 1 - gap]
    frame_col = _hex(cfg["frame"])
    frame_w = max(1, int(round(cell * float(cfg["frame_width"]))))

    # 1) 按下状态：粉色外发光（边框形状先画在单独层上再糊）
    if state == "on" and cfg["glow_radius"] > 0:
        lay = Image.new("RGBA", size, (0, 0, 0, 0))
        ImageDraw.Draw(lay).rounded_rectangle(box, radius=rad, outline=frame_col, width=max(2, frame_w))
        g = _glow(lay, frame_col, float(cfg["glow_radius"]), int(cfg["glow_alpha"]), int(cfg["glow_passes"]))
        if g is not None:
            img = Image.alpha_composite(img, g)

    # 2) 键面
    d = ImageDraw.Draw(img)
    if state == "on":
        fa = int(cfg["fill_alpha"])
        if fa > 0:
            d.rounded_rectangle(box, radius=rad, fill=frame_col[:3] + (fa,))
    else:
        # 没按：白键面 + 深色细边（照参考图那块键盘的样子），黑字母才看得见
        if cfg.get("off_face", False):
            fa = int(cfg.get("off_face_alpha", 255))
            d.rounded_rectangle(box, radius=rad, fill=_hex(cfg.get("off_face_color", "#F7F7FA"), fa))
        if cfg.get("off_frame", False):
            ew = max(1, int(round(cell * float(cfg.get("off_edge_width", 0.018)))))
            d.rounded_rectangle(box, radius=rad, outline=_hex(cfg.get("off_edge", "#2B2B33")), width=ew)

    # 3) 字母（按下时默认不再印白字母，只留粉框 + 发光；要印就把 on_letter 打开）
    show_letter = bool(cfg.get("on_letter", False)) if state == "on" else True
    if label and show_letter:
        if state == "on":
            font = _fit_font(label, cfg, cell, face_w)
            core = _text_layer(size, label, font, _hex(cfg["on_label"]))
            lr = float(cfg["letter_glow"])
            if lr > 0:
                g = _glow(core, frame_col, lr, int(cfg["letter_glow_alpha"]), 2)
                if g is not None:
                    img = Image.alpha_composite(img, g)
            img = Image.alpha_composite(img, core)
        else:
            font = _fit_font(label, cfg, cell, face_w)
            img = Image.alpha_composite(img, _text_layer(size, label, font, _hex(cfg["off_label"])))
    elif not label and show_letter:
        # 空格：画一条小横杠当引导（按下才亮）
        if state == "on":
            d.rounded_rectangle([size[0] * 0.38, size[1] * 0.62, size[0] * 0.62, size[1] * 0.62 + 3],
                                radius=2, fill=_hex(cfg["on_label"]))

    # 4) 按下状态：最上面补一圈清晰的粉边（发光的芯）
    if state == "on":
        ImageDraw.Draw(img).rounded_rectangle(box, radius=rad, outline=frame_col, width=frame_w)
    return img


def render_keyboard(cfg, pressed=()):
    """整块键盘拼板；pressed 里列出的键出「按下」样式，其余出「没按」样式"""
    cell = int(cfg["cell"])
    pad = int(cfg["pad"])
    table = build_table()
    W = int(round(15.0 * cell)) + pad * 2
    H = int(round(6.0 * cell)) + pad * 2
    board = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    pressed = {str(k).lower() for k in pressed}
    for name in table:
        u, v, wu, hu = table[name]
        one = render_key(name, cfg, "on" if name in pressed else "off")
        # 单键图里的键面从 (pad, pad) 开始，贴的时候减掉这块留白
        x = int(round(u * 15.0 * cell)) - int(round(wu * 15.0 * cell)) / 2.0
        y = int(round(v * 6.0 * cell)) - cell / 2.0
        board.alpha_composite(one, (int(round(x)), int(round(y))))
    return board


def place_info(board_size, cfg):
    """算摆放参数：先缩放+斜切，再旋转，最后挪到画布中心。
    图片和坐标都走这一套，所以 map.json 里的落点和图里的键严格对得上。"""
    W0, H0 = board_size
    cx0, cy0 = W0 / 2.0, H0 / 2.0
    rot = math.radians(float(cfg.get("kb_rotate", 0.0) or 0.0))
    sx = float(cfg.get("kb_scale", 1.0) or 1.0) * float(cfg.get("kb_scale_x", 1.0) or 1.0)
    sy = float(cfg.get("kb_scale", 1.0) or 1.0) * float(cfg.get("kb_scale_y", 1.0) or 1.0)
    sh = float(cfg.get("kb_shear", 0.0) or 0.0)
    px, py = (cfg.get("kb_pos") or [0, 0])[:2]
    m = int(cfg.get("pad", 34))

    xs, ys = [], []
    for x, y in ((-cx0, -cy0), (cx0, -cy0), (cx0, cy0), (-cx0, cy0)):
        x1 = x * sx + sh * y * sy
        y1 = y * sy
        xs.append(x1 * math.cos(rot) - y1 * math.sin(rot))
        ys.append(x1 * math.sin(rot) + y1 * math.cos(rot))
    cv = cfg.get("kb_canvas") or [0, 0]
    if len(cv) >= 2 and float(cv[0]) > 0 and float(cv[1]) > 0:
        # 按人物图画布摆：键盘中心落在 kb_center_pct 百分比处（"主键盘的位置"）
        W, H = int(round(float(cv[0]))), int(round(float(cv[1])))
        cx_pct, cy_pct = (cfg.get("kb_center_pct") or [50, 50])[:2]
        ccx = W * float(cx_pct) / 100.0 + float(px)
        ccy = H * float(cy_pct) / 100.0 + float(py)
    else:
        W = int(math.ceil(max(xs) - min(xs))) + 2 * m
        H = int(math.ceil(max(ys) - min(ys))) + 2 * m
        ccx, ccy = W / 2.0 + float(px), H / 2.0 + float(py)
    return {"src": (W0, H0), "cx0": cx0, "cy0": cy0,
            "rot": rot, "sx": sx, "sy": sy, "sh": sh,
            "ccx": ccx, "ccy": ccy, "size": (W, H)}


def to_placed(px, py, info):
    """平面键盘上的点 -> 摆放后画布上的点"""
    x = (px - info["cx0"]) * info["sx"] + info["sh"] * (py - info["cy0"]) * info["sy"]
    y = (py - info["cy0"]) * info["sy"]
    r = info["rot"]
    return (x * math.cos(r) - y * math.sin(r) + info["ccx"],
            x * math.sin(r) + y * math.cos(r) + info["ccy"])


def place_board(board, info):
    """按 place_info 把整块键盘摆上去（自己算逆映射 + 双线性采样，边缘不会像 resize 那样发糊）"""
    W, H = info["size"]
    src = np.asarray(board, dtype=np.float32)          # H0,W0,4（RGBA 非预乘）
    H0, W0 = src.shape[:2]
    r = info["rot"]
    cs, sn = math.cos(r), math.sin(r)
    xs = np.arange(W, dtype=np.float32) + 0.5
    ys = np.arange(H, dtype=np.float32) + 0.5
    gx, gy = np.meshgrid(xs, ys)
    dx = gx - info["ccx"]
    dy = gy - info["ccy"]
    # 逆旋转
    xr = dx * cs + dy * sn
    yr = -dx * sn + dy * cs
    # 逆缩放+斜切
    y1 = yr / info["sy"]
    x1 = (xr - info["sh"] * y1 * info["sy"]) / info["sx"]
    mx = x1 + info["cx0"] - 0.5
    my = y1 + info["cy0"] - 0.5

    x0 = np.floor(mx).astype(np.int32)
    y0 = np.floor(my).astype(np.int32)
    fx = (mx - x0)[..., None]
    fy = (my - y0)[..., None]
    out = np.zeros((H, W, 4), np.float32)
    for ox, oy, w in ((0, 0, (1 - fx) * (1 - fy)), (1, 0, fx * (1 - fy)),
                      (0, 1, (1 - fx) * fy), (1, 1, fx * fy)):
        xx = np.clip(x0 + ox, 0, W0 - 1)
        yy = np.clip(y0 + oy, 0, H0 - 1)
        inside = ((x0 + ox >= 0) & (x0 + ox < W0) & (y0 + oy >= 0) & (y0 + oy < H0))
        out += src[yy, xx] * w * inside[..., None]
    return Image.fromarray(np.clip(out, 0, 255).astype(np.uint8), "RGBA")


def keys_rect():
    """pet.py 认的那块键盘区域（loose_layers.json 里 keys 的 rect，百分比）"""
    p = HERE / "assets_lib" / "桌宠_03_少女" / "loose_layers.json"
    try:
        d = json.loads(p.read_text(encoding="utf-8"))
        r = d["keys"]["rect"]
        return [float(r[0]), float(r[1]), float(r[2]), float(r[3])]
    except Exception:
        return [40.7, 51.5, 41.8, 9.4]


def fit_keys(cfg, board_size):
    """把整块键盘压进 keys 矩形：中心=矩形中心，横向铺满矩形宽，纵向铺满矩形高"""
    cv = cfg.get("kb_canvas") or [1406, 1677]
    W, H = float(cv[0]), float(cv[1])
    x, y, w, h = keys_rect()
    bw, bh = float(board_size[0]), float(board_size[1])
    s = (w / 100.0 * W) / bw
    out = {"kb_center_pct": [x + w / 2.0, y + h / 2.0],
           "kb_scale": s,
           "kb_scale_y": ((h / 100.0 * H) / bh) / s}
    return out


def _cjk_font(px):
    p = FONT_DIR / "msyhbd.ttc"
    if p.exists():
        return ImageFont.truetype(str(p), px)
    return ImageFont.load_default()


def load_art(d=None):
    """人物立绘（编辑底图用），找不到就算了。d = 形象目录，不给就用默认那张"""
    p = (Path(d) if d else (HERE / "assets_lib" / "桌宠_03_少女")) / "character.png"
    if p.exists():
        try:
            return Image.open(p).convert("RGBA")
        except Exception:
            return None
    return None


def render_preview(cfg, out_dir, board_off, board_on, demo_key, info=None):
    """对照预览：整块键盘 没按 / 按下（铺在人物立绘上），再放大一颗键看细节"""
    W = 1600
    margin = 40
    title_f = _cjk_font(28)
    small_f = _cjk_font(22)
    bg = (242, 242, 245, 255)
    art = load_art(Path(out_dir).parent if out_dir else None)
    if art is not None and art.size != board_off.size:
        art = art.resize(board_off.size, Image.LANCZOS)
    canvas_mode = bool((cfg.get("kb_canvas") or [0, 0])[0])

    def flat(im):
        """透明的地方铺浅灰，黑字母才看得清"""
        base = Image.new("RGBA", im.size, (238, 238, 243, 255))
        return Image.alpha_composite(base, im)

    def fit(im, w):
        h = int(round(im.height * w / float(im.width)))
        return im.resize((w, h), Image.LANCZOS)

    col_w = (W - margin * 3) // 2
    below = str(cfg.get("kb_layer", "below")).lower() != "above"

    def stack(board_img):
        if art is None:
            return flat(board_img)
        if below:      # 键盘在人物下面：手压着键盘
            return Image.alpha_composite(board_img, art.copy())
        return Image.alpha_composite(art.copy(), board_img)

    if canvas_mode and art is not None:
        c1, c2 = fit(stack(board_off), col_w), fit(stack(board_on), col_w)
    else:
        c1, c2 = fit(flat(board_off), col_w), fit(flat(board_on), col_w)

    # 放大看单键（按摆放后的实际位置裁，旋转/缩放后也能裁准）
    cell = int(cfg["cell"])
    u, v, wu, hu = build_table()[demo_key]
    fx, fy = u * 15 * cell + cfg["pad"], v * 6 * cell + cfg["pad"]
    if info:
        cx, cy = to_placed(fx, fy, info)
        kx, ky = info["sx"], info["sy"]
    else:
        cx, cy, kx, ky = fx, fy, 1.0, 1.0
    # 放大对照直接用单键源图（清晰），不从摆放后的小图上放大
    k_off = render_key(demo_key, cfg, "off")
    k_on = render_key(demo_key, cfg, "on")
    zo = flat(k_off).resize((k_off.width * 2, k_off.height * 2), Image.LANCZOS)
    zn = flat(k_on).resize((k_on.width * 2, k_on.height * 2), Image.LANCZOS)

    gap = 26
    top = 40
    H = margin * 2 + top + c1.height + gap + 34 + max(zo.height, zn.height) + 20
    canvas = Image.new("RGBA", (W, H), bg)
    d = ImageDraw.Draw(canvas)

    y = margin
    d.text((margin, y), "按键前：字母黑色", font=title_f, fill=(30, 30, 34, 255))
    d.text((margin + col_w + margin, y), "按下 %s：粉框发光（不印白字母）" % key_label(demo_key),
           font=title_f, fill=(30, 30, 34, 255))
    y += top
    canvas.alpha_composite(c1, (margin, y))
    canvas.alpha_composite(c2, (margin + col_w + margin, y))
    y += c1.height + gap

    d.text((margin, y), "放大对照（左：没按　右：按下）", font=small_f, fill=(80, 80, 88, 255))
    y += 34
    canvas.alpha_composite(zo, (margin, y))
    canvas.alpha_composite(zn, (margin + zo.width + gap, y))
    canvas.convert("RGB").save(out_dir / "preview.png")
    return canvas.size


def ensure_cfg(out_dir, overrides=None):
    """读二级目录里的 config.json；没有就写一份默认的"""
    out_dir.mkdir(parents=True, exist_ok=True)
    cp = out_dir / "config.json"
    cfg = dict(DEFAULT_CFG)
    if cp.exists():
        try:
            cfg.update(json.loads(cp.read_text(encoding="utf-8")))
        except Exception:
            pass
    else:
        cp.write_text(json.dumps(DEFAULT_CFG, ensure_ascii=False, indent=2), encoding="utf-8")
    if overrides:
        cfg.update({k: v for k, v in overrides.items() if v is not None})
    cp.write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf-8")
    return cfg


def shift_place(out_dir=DEFAULT_OUT, dx=0.0, dy=0.0):
    """只把整块键盘平移到新位置：改 map.json 的键中心和 transform.pos，
    不重出任何 PNG（编辑器里用左键拖键盘时走这条，秒回）。"""
    p = Path(out_dir) / "map.json"
    meta = json.loads(p.read_text(encoding="utf-8"))
    t = meta["transform"]
    W, H = [float(v) for v in t.get("canvas") or [1, 1]]
    for item in meta.get("keys", {}).values():
        cx, cy = item["center"]
        item["center"] = [round(cx + dx, 1), round(cy + dy, 1)]
        item["center_pct"] = [round(item["center"][0] * 100.0 / W, 3),
                              round(item["center"][1] * 100.0 / H, 3)]
    if "center" in t:
        t["center"] = [round(float(t["center"][0]) + dx, 2),
                       round(float(t["center"][1]) + dy, 2)]
        t["center_pct"] = [round(t["center"][0] * 100.0 / W, 3),
                           round(t["center"][1] * 100.0 / H, 3)]
    pos = t.get("pos") or [0, 0]
    t["pos"] = [round(float(pos[0]) + dx, 2), round(float(pos[1]) + dy, 2)]
    p.write_text(json.dumps(meta, ensure_ascii=False, indent=1), encoding="utf-8")
    return dx, dy


def commit_place(out_dir=DEFAULT_OUT, overrides=None, demo_key=None):
    """只更新「摆放」：重出整块键盘的底图 + map.json + config.json，键帽小图不动。
    编辑器里挪位置（拖键盘 / 拉滑杆）之后立刻调这个，桌宠才不会还画着旧位置。"""
    return gen(out_dir, overrides, demo_key=demo_key, skip_keys=True)


def gen(out_dir=DEFAULT_OUT, overrides=None, only=None, demo_key=None, skip_keys=False):
    cfg = ensure_cfg(out_dir, overrides)
    if demo_key:
        cfg["demo_key"] = demo_key
    (out_dir / "off").mkdir(exist_ok=True)
    (out_dir / "on").mkdir(exist_ok=True)

    table = build_table()
    names = list(table)
    if only:
        names = [n for n in names if n in set(str(o).lower() for o in only)]
    if skip_keys:                      # 只挪位置：74 颗键的图没变，不用重出（省 1~2 秒）
        names = []
    for n in names:
        render_key(n, cfg, "off").save(out_dir / "off" / ("%s.png" % file_stem(n)))
        render_key(n, cfg, "on").save(out_dir / "on" / ("%s.png" % file_stem(n)))

    # 字符 -> 文件 的查表（字母/数字/符号都指到同一颗键）
    char_map = {}
    for n in table:
        u, v, wu, hu = table[n]
        item = {"key": n, "label": key_label(n), "uv": [round(u, 5), round(v, 5), round(wu, 5), round(hu, 5)],
                "off": "off/%s.png" % file_stem(n), "on": "on/%s.png" % file_stem(n)}
        if len(n) == 1:
            char_map[n] = item
            char_map[n.upper()] = item
    for ch, base in SHIFT_MAP.items():
        if base in char_map:
            char_map[ch] = dict(char_map[base], key=base)
    char_map[" "] = dict(char_map.get("space") or {"key": "space", "label": "",
                                                  "uv": [0.5, 0.91, 0.41667, 0.16],
                                                  "off": "off/space.png", "on": "on/space.png"})
    char_map["\n"] = dict(char_map.get("enter") or {}, key="enter")

    demo = cfg.get("demo_set") or [cfg.get("demo_key", "q")]
    board_off = render_keyboard(cfg)
    board_on = render_keyboard(cfg, demo)
    info = place_info(board_off.size, cfg)
    if not only:
        placed_off = place_board(board_off, info)
        placed_on = place_board(board_on, info)
        placed_off.save(out_dir / "keyboard_off.png")
        placed_on.save(out_dir / ("keyboard_press_%s.png" % "_".join(str(k) for k in demo)))
        render_preview(cfg, out_dir, placed_off, placed_on, cfg.get("demo_key", "q"), info)

    keys_meta = {}
    for n in table:
        fx = table[n][0] * 15.0 * cfg["cell"] + cfg["pad"]
        fy = table[n][1] * 6.0 * cfg["cell"] + cfg["pad"]
        cx, cy = to_placed(fx, fy, info)
        keys_meta[n] = {"label": key_label(n),
                        "uv": [round(v_, 5) for v_ in table[n]],
                        "center": [round(cx, 1), round(cy, 1)],
                        "center_pct": [round(cx * 100.0 / info["size"][0], 3),
                                       round(cy * 100.0 / info["size"][1], 3)],
                        "off": "off/%s.png" % file_stem(n),
                        "on": "on/%s.png" % file_stem(n)}

    meta = {"version": 1, "cell": cfg["cell"], "pad": cfg["pad"],
            "cols": 15.0, "rows": 6.0,
            "font": cfg["font"],
            "colors": {"off_label": cfg["off_label"], "on_label": cfg["on_label"],
                       "frame": cfg["frame"]},
            "glow": {"radius": cfg["glow_radius"], "alpha": cfg["glow_alpha"]},
            # 整块键盘的摆放参数 + 画布尺寸（运行时要按同一套参数画，键才能对上）
            "transform": {"rotate": round(float(cfg.get("kb_rotate", 0) or 0), 3),
                          "scale": round(float(cfg.get("kb_scale", 1) or 1), 4),
                          "scale_x": round(float(cfg.get("kb_scale_x", 1) or 1), 4),
                          "scale_y": round(float(cfg.get("kb_scale_y", 1) or 1), 4),
                          "shear": round(float(cfg.get("kb_shear", 0) or 0), 4),
                          "pos": [float(x) for x in (cfg.get("kb_pos") or [0, 0])[:2]],
                          "canvas": [int(info["size"][0]), int(info["size"][1])],
                          "center": [round(info["ccx"], 2), round(info["ccy"], 2)],
                          "center_pct": [round(info["ccx"] * 100.0 / info["size"][0], 3),
                                         round(info["ccy"] * 100.0 / info["size"][1], 3)],
                          "center_pct_cfg": [float(x) for x in (cfg.get("kb_center_pct") or [50, 50])[:2]]},
            "keys": keys_meta,
            "chars": char_map}
    (out_dir / "map.json").write_text(json.dumps(meta, ensure_ascii=False, indent=1), encoding="utf-8")
    return out_dir, len(names)


def main(argv=None):
    ap = argparse.ArgumentParser(description="生成发亮的字母映射（键帽 off/on 双态图）")
    ap.add_argument("--dir", default=str(DEFAULT_OUT), help="输出目录（默认二级目录 keys_glow）")
    ap.add_argument("--only", nargs="*", default=None, help="只重出这几颗键，例如 --only q w")
    ap.add_argument("--demo-key", default=None, help="整块键盘示例里按下的那颗键")
    ap.add_argument("--cell", type=int, default=None)
    ap.add_argument("--pad", type=int, default=None)
    ap.add_argument("--font", default=None)
    ap.add_argument("--label-size", type=float, default=None)
    ap.add_argument("--off-label", default=None, help="没按时字母颜色，例如 #000000")
    ap.add_argument("--on-label", default=None, help="按下时字母颜色，例如 #FFFFFF")
    ap.add_argument("--frame-color", default=None, help="按下时边框/发光颜色，例如 #FF62B0")
    ap.add_argument("--frame-width", type=float, default=None)
    ap.add_argument("--fill-alpha", type=int, default=None)
    ap.add_argument("--glow-radius", type=float, default=None)
    ap.add_argument("--glow-alpha", type=int, default=None)
    ap.add_argument("--glow-passes", type=int, default=None)
    ap.add_argument("--letter-glow", type=float, default=None)
    ap.add_argument("--off-frame", type=int, default=None, help="1 = 没按也画淡灰键框")
    ap.add_argument("--rotate", type=float, default=None, help="整块键盘旋转角度，正=顺时针")
    ap.add_argument("--scale", type=float, default=None, help="整块键盘总大小，1=原尺寸")
    ap.add_argument("--scale-x", type=float, default=None, help="横向单独拉伸")
    ap.add_argument("--scale-y", type=float, default=None, help="纵向单独拉伸")
    ap.add_argument("--shear", type=float, default=None, help="水平斜切，0.2 左右像斜摆在桌上")
    ap.add_argument("--pos", nargs=2, type=float, default=None, help="画布内位移 --pos 30 -20")
    ap.add_argument("--center", nargs=2, type=float, default=None,
                    help="键盘中心在画布上的百分比位置 --center 52 80（主键盘的位置）")
    ap.add_argument("--canvas", nargs=2, type=int, default=None, help="画布尺寸 --canvas 1406 1677")
    ap.add_argument("--fit-keys", action="store_true",
                    help="把整块键盘压进 pet.py 的键盘区（keys 矩形）并写回 config")
    args = ap.parse_args(argv)

    overrides = {
        "cell": args.cell, "pad": args.pad, "font": args.font, "label_size": args.label_size,
        "off_label": args.off_label, "on_label": args.on_label, "frame": args.frame_color,
        "frame_width": args.frame_width, "fill_alpha": args.fill_alpha,
        "glow_radius": args.glow_radius, "glow_alpha": args.glow_alpha,
        "glow_passes": args.glow_passes, "letter_glow": args.letter_glow,
        "kb_rotate": args.rotate, "kb_scale": args.scale,
        "kb_scale_x": args.scale_x, "kb_scale_y": args.scale_y,
        "kb_shear": args.shear, "kb_pos": args.pos,
        "kb_center_pct": args.center, "kb_canvas": args.canvas,
    }
    if args.off_frame is not None:
        overrides["off_frame"] = bool(args.off_frame)

    out, n = gen(Path(args.dir), overrides, only=args.only, demo_key=args.demo_key)
    if args.fit_keys:
        cfg = ensure_cfg(Path(args.dir))
        board = render_keyboard(cfg)
        cfg.update(fit_keys(cfg, board.size))
        cfg["kb_rotate"] = 0.0
        cfg["kb_shear"] = 0.0
        cfg["kb_layer"] = "above"
        ensure_cfg(Path(args.dir), cfg)
        out, n = gen(Path(args.dir), cfg)
        print("已把键盘对齐到 keys 矩形（%.1f%%/%.1f%%，%s）" % (
            cfg["kb_center_pct"][0], cfg["kb_center_pct"][1], cfg["kb_scale"]))
    print("生成完成：%d 颗键 -> %s" % (n, out))
    return 0


if __name__ == "__main__":
    sys.exit(main())




