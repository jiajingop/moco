# -*- coding: utf-8 -*-
"""准确去背（v2）：白底原图 -> 透明 PNG

v1 的问题：把「离白很远」当成硬阈值一刀切，白色衣服/淡灰投影被啃掉、边缘成锯齿。
v2 的做法：
  1) 只在「贴着画布边缘、且几乎纯白」的区域里做连通扩散，得到真正的外部背景；
  2) 内部（哪怕也是白的）一律保留 —— 衣服不会被吃；
  3) 只在背景边界外 2~3 px 的窄带里按「离白程度」做软过渡 alpha，并把边缘像素的颜色从白色里解混（去白边）；
  4) 大面积的极淡中性灰（贴地的软投影）按亮度衰减，不留在桌面上变脏斑。

用法：
  python tools_cutout_v2.py            # 处理 14 个角色
  python tools_cutout_v2.py --one 桌宠_09_老年女
  python tools_cutout_v2.py --sheet    # 出对照图 _grid/cut_v2_check.png
"""
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont
import scipy.ndimage as ndi

ROOT = Path(__file__).resolve().parent
LIB = ROOT / "assets_lib"
GRID = ROOT / "_grid"

TARGET = (1406, 1677)          # 统一版式
REF = "桌宠_03_少女"            # 版式基准（对齐用）

NAMES = ["桌宠_01_幼年女", "桌宠_02_幼年男", "桌宠_04_少年", "桌宠_05_年轻女",
         "桌宠_06_年轻男", "桌宠_07_中年女", "桌宠_08_中年男", "桌宠_09_老年女",
         "桌宠_10_老年男", "桌宠11_黑发幼年女", "诸葛亮桌宠04", "诸葛亮桌宠05",
         "诸葛亮桌宠06", "诸葛亮琴桌宠09"]

BG_WHITE = 250        # 单通道 >= 这个值算「纯白」
BAND = 3.0            # 边缘软过渡带宽（px）
FLOOD_TOL = 10        # 外部白底扩散允许的离白量（越小越保守，衣服越安全）


def whiteness(rgb):
    """离白程度（0=纯白）"""
    return (255.0 - rgb.min(axis=2)).astype(np.float32)


def exterior_mask(rgb):
    """贴边、纯白、可扩散到的外部背景"""
    h, w, _ = rgb.shape
    dev = whiteness(rgb)
    pure = dev <= FLOOD_TOL
    lab, n = ndi.label(pure, structure=np.ones((3, 3), bool))
    edge = np.concatenate([lab[0, :], lab[-1, :], lab[:, 0], lab[:, -1]])
    keep = set(int(v) for v in np.unique(edge) if v != 0)
    if not keep:
        return np.zeros((h, w), bool)
    return np.isin(lab, list(keep))


def cutout(img):
    """白底 RGBA -> 透明 RGBA（返回 float alpha 用到的中间量也算好）"""
    rgb = np.asarray(img.convert("RGB")).astype(np.float32)
    H, W, _ = rgb.shape
    bg = exterior_mask(rgb)

    # 距离背景多远（px）
    dist = ndi.distance_transform_edt(~bg)

    dev = whiteness(rgb)
    # 软过渡：仅背景外侧 BAND 内，按离白程度给 alpha（越白越透）
    ramp = np.clip((dev - 1.5) / 10.0, 0.0, 1.0)
    alpha = np.where(dist <= BAND, ramp * np.clip(dist / BAND, 0.0, 1.0) + (1 - np.clip(dist / BAND, 0, 1)) * ramp,
                    np.ones_like(dev))
    alpha = np.where(dist <= BAND, ramp, 1.0)

    # 极淡中性灰软投影：贴着背景、几乎无彩、亮度很高 -> 按亮度衰减
    mx = rgb.max(axis=2)
    mn = rgb.min(axis=2)
    chroma = mx - mn
    shadowish = (bg == False) & (dist <= 90) & (chroma < 12) & (mn > 200)
    fade = np.clip((255.0 - mn) / 55.0, 0.0, 1.0)      # 越亮越透
    alpha = np.where(shadowish, np.minimum(alpha, fade), alpha)

    # 去白边：半透明像素先从白底里解混
    a = np.clip(alpha, 1e-4, 1.0)[..., None]
    with np.errstate(invalid="ignore"):
        unmix = (rgb - (1.0 - a) * 255.0) / a
    unmix = np.clip(unmix, 0, 255)
    edge_zone = (alpha > 0.02) & (alpha < 0.98)
    out_rgb = np.where(edge_zone[..., None], unmix, rgb)

    # 只有背景设为完全透明
    alpha = np.where(bg, 0.0, alpha)
    alpha = ndi.gaussian_filter(alpha, 0.6)
    alpha = np.clip(alpha, 0.0, 1.0)
    alpha = np.where(alpha < 0.03, 0.0, alpha)

    out = np.dstack([out_rgb, alpha * 255.0]).astype(np.uint8)
    return Image.fromarray(out, "RGBA")


def align_to_ref(im):
    """按「桌宠_03_少女」的实测 bbox 把人物摆进统一版式"""
    ref = Image.open(LIB / REF / "character_clean.png").convert("RGBA")
    rb = ref.getbbox()
    if rb is None:
        return im.resize(TARGET, Image.LANCZOS)
    # 基准：宽 86.5% / 高 87.3% / 左 11.9% / 上 1.0%
    l0 = rb[0] / ref.width * TARGET[0]
    t0 = rb[1] / ref.height * TARGET[1]
    w0 = (rb[2] - rb[0]) / ref.width * TARGET[0]
    h0 = (rb[3] - rb[1]) / ref.height * TARGET[1]

    b = im.getbbox()
    if b is None:
        return im.resize(TARGET, Image.LANCZOS)
    crop = im.crop(b)
    sc = min(w0 / crop.width, h0 / crop.height)
    crop = crop.resize((max(1, int(round(crop.width * sc))), max(1, int(round(crop.height * sc)))), Image.LANCZOS)
    canvas = Image.new("RGBA", TARGET, (0, 0, 0, 0))
    canvas.alpha_composite(crop, (int(round(l0)), int(round(t0))))
    return canvas


def process(name, align=True):
    p = LIB / name
    src = p / "character_pose.png"
    if not src.exists():
        src = p / "character.png"
    im = Image.open(src)
    import tools_cut_core as C
    cut = C.cut(im)
    if align:
        cut = align_to_ref(cut)
    return cut


def backup(p: Path):
    b = p.with_suffix(p.suffix + ".bak_v1")
    if p.exists() and not b.exists():
        b.write_bytes(p.read_bytes())


def sheet(names):
    cols, cw, ch = 5, 300, 372
    rows = (len(names) + cols - 1) // cols
    s = Image.new("RGB", (cols * cw, rows * (ch + 20)), (18, 18, 22))
    d = ImageDraw.Draw(s)
    f = ImageFont.truetype("C:/Windows/Fonts/msyh.ttc", 15)
    for i, n in enumerate(names):
        im = Image.open(LIB / n / "character_clean.png").convert("RGBA")
        bg = Image.new("RGBA", (cw, ch), (16, 18, 26, 255))
        t = im.copy()
        t.thumbnail((cw - 4, ch - 4))
        bg.alpha_composite(t, ((cw - t.width) // 2, (ch - t.height) // 2))
        x, y = (i % cols) * cw, (i // cols) * (ch + 20)
        s.paste(bg.convert("RGB"), (x, y + 20))
        d.text((x + 4, y + 2), n, font=f, fill=(255, 255, 255))
    GRID.mkdir(exist_ok=True)
    out = GRID / "cut_v2_check.png"
    s.save(out)
    print("sheet ->", out)


def main():
    args = sys.argv[1:]
    names = NAMES
    if "--one" in args:
        names = [args[args.index("--one") + 1]]
    for n in names:
        cut = process(n)
        p = LIB / n
        backup(p / "character.png")
        backup(p / "character_clean.png")
        cut.save(p / "character_clean.png")
        cut.save(p / "character.png")
        ys, xs = np.where(np.asarray(cut.getchannel("A")) > 8)
        print("%-16s %s  bbox=%s" % (n, cut.size, (xs.min(), ys.min(), xs.max(), ys.max()) if len(xs) else None))
    if "--sheet" in args or len(names) > 1:
        sheet(names if len(names) <= 14 else NAMES)


if __name__ == "__main__":
    main()
