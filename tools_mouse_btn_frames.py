# -*- coding: utf-8 -*-
"""鼠标左 / 中 / 右 按下帧生成器（以主图那套白色鼠标为底）

底图：键盘鼠标动作\\mouse_white.png（1373×1717，正面俯视）
输出：mouse_white_l.png / mouse_white_m.png / mouse_white_r.png

原理：只在「按键那块」压暗一点（软边径向渐变，边缘不动、中间最深），
      跟手画的按下帧一个观感，但三个键是同一套参数，不会一个深一个浅。

用法：
    .venv\\Scripts\\python.exe tools_mouse_btn_frames.py --list
    .venv\\Scripts\\python.exe tools_mouse_btn_frames.py --btn m --apply
    .venv\\Scripts\\python.exe tools_mouse_btn_frames.py --btn all --apply
"""
import argparse
import sys
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parent
# 2026-12-19：exe 里 __file__ 在 _MEI，鼠标底图在 exe 旁边那份
if getattr(sys, "frozen", False):
    try:
        ROOT = Path(sys.executable).resolve().parent
    except Exception:
        pass
DEST = ROOT / "键盘鼠标动作"
BASE = DEST / "mouse_white.png"

# 三个键在底图上的位置（px，含软边半径）与压暗强度
BTN = {
    "l": {"cx": 300, "cy": 330, "rx": 300, "ry": 300, "strength": 0.26},   # 左键：机身左上那一大片
    "m": {"cx": 560, "cy": 285, "rx": 130, "ry": 120, "strength": 0.30},   # 中键：滚轮
    "r": {"cx": 960, "cy": 300, "rx": 330, "ry": 300, "strength": 0.26},   # 右键：机身右上
}
NAME = {"l": "左键", "m": "中键（滚轮）", "r": "右键"}


def build(btn, base_img=None, params=None):
    """返回按下帧 Image（RGBA）。只压暗该键区域，形状外像素一个字节都不动。"""
    p = dict(BTN[btn])
    if params:
        p.update(params)
    im = (base_img or Image.open(BASE)).convert("RGBA")
    a = np.asarray(im).astype(np.float32)
    h, w = a.shape[:2]
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    # 归一化椭圆距离 → 软边（1 在中心，0 在边界）
    d = np.sqrt(((xx - p["cx"]) / max(1.0, p["rx"])) ** 2 +
                ((yy - p["cy"]) / max(1.0, p["ry"])) ** 2)
    m = np.clip(1.0 - d, 0.0, 1.0) ** 1.4          # 平滑衰减
    m *= (a[:, :, 3] / 255.0)                       # 只在鼠标本体上生效（透明处不动）
    m *= p["strength"]
    for c in range(3):
        a[:, :, c] = a[:, :, c] * (1.0 - m)
    return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8), "RGBA")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--btn", default="m", help="l / m / r / all")
    ap.add_argument("--apply", action="store_true")
    ap.add_argument("--list", action="store_true")
    ap.add_argument("--cx", type=int)
    ap.add_argument("--cy", type=int)
    ap.add_argument("--rx", type=int)
    ap.add_argument("--ry", type=int)
    ap.add_argument("--strength", type=float)
    a = ap.parse_args()

    if not BASE.exists():
        raise SystemExit("⛔ 没找到底图：%s" % BASE)
    if a.list:
        im = Image.open(BASE)
        print("底图 %s %s" % (BASE.name, im.size))
        for k, v in BTN.items():
            f = DEST / ("mouse_white_%s.png" % k)
            print("  %s %-12s 中心(%d,%d) 半径(%d,%d) 强度%.2f  现文件:%s"
                  % (k, NAME[k], v["cx"], v["cy"], v["rx"], v["ry"], v["strength"],
                     "有" if f.exists() else "缺"))
        return

    params = {k: getattr(a, k) for k in ("cx", "cy", "rx", "ry", "strength")
              if getattr(a, k) is not None}
    btns = ["l", "m", "r"] if a.btn == "all" else [a.btn]
    base = Image.open(BASE)
    for k in btns:
        img = build(k, base, params)
        out = DEST / ("mouse_white_%s.png" % k)
        if a.apply:
            if out.exists():
                bak = DEST / ("mouse_white_%s.orig.png" % k)
                if not bak.exists():
                    out.replace(bak)                      # 第一次覆盖前留一份原帧
            img.save(out)
            print("已写 %s（%s）%s" % (out.name, NAME[k], img.size))
        else:
            prev = ROOT / "_grid" / ("preview_mouse_%s.png" % k)
            prev.parent.mkdir(exist_ok=True)
            img.save(prev)
            print("[预览] %s → %s（加 --apply 才覆盖真图）" % (NAME[k], prev))


if __name__ == "__main__":
    main()
