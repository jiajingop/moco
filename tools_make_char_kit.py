# -*- coding: utf-8 -*-
"""一张图 → 一整套桌宠素材（4K 立绘 + 透明底 + 键盘全景/键帽 + 键位表 + 配置）

用法：
  .venv\\Scripts\\python.exe tools_make_char_kit.py --dir "assets_lib\\桌宠_03_少女" --img "D:\\in.png"
  .venv\\Scripts\\python.exe tools_make_char_kit.py --dir "assets_lib\\新建形象" --img in.png --no-keys
  .venv\\Scripts\\python.exe tools_make_char_kit.py --dir ... --ref     # 只按已有立绘重出键盘那套

做的事：
 1. 去背：四角是实底就从四周 floodfill 掏掉背景，边缘留 1px 软边
 2. 缩放到长边 --long（默认 4608 = 4K 竖版），存 character.png / character_clean.png，
    原图先备份成 character_orig.png
 3. 自动找白色键盘的四角（百分比），写 keyboard_quad.json
 4. 按四角反算出「中心/旋转/缩放」，用 4K 参数（cell 314）重出 keys_glow 全套：
    keyboard_off.png、keyboard_press_q.png、74 颗键的 off/on、map.json、config.json、preview.png

打印一行 JSON 结果，给 pet.py 判断用。
"""
import argparse
import json
import shutil
import sys
from pathlib import Path

import numpy as np
from PIL import Image

HERE = Path(__file__).resolve().parent
# 2026-12-19：exe 里 __file__ 在 _MEI，形象库在 exe 旁边
if getattr(sys, "frozen", False):
    try:
        HERE = Path(sys.executable).resolve().parent
    except Exception:
        pass
sys.path.insert(0, str(HERE))


# ---------------------------------------------------------------- 去背
def flood_alpha(rgb, tol=30):
    """从四条边往里灌，跟边框颜色相近的算背景（返回 bool 掩膜）"""
    h, w = rgb.shape[:2]
    visited = np.zeros((h, w), bool)
    bg = np.zeros((h, w), bool)
    seeds = [(0, 0), (0, w - 1), (h - 1, 0), (h - 1, w - 1)]
    for x in range(0, w, max(1, w // 64)):
        seeds.append((0, x)); seeds.append((h - 1, x))
    for y in range(0, h, max(1, h // 64)):
        seeds.append((y, 0)); seeds.append((y, w - 1))
    stack = [(y, x, rgb[y, x].astype(np.int16)) for y, x in seeds]
    while stack:
        y, x, ref = stack.pop()
        if y < 0 or x < 0 or y >= h or x >= w or visited[y, x]:
            continue
        visited[y, x] = True
        c = rgb[y, x].astype(np.int16)
        if int(np.abs(c - ref).sum()) > tol * 3:
            continue
        bg[y, x] = True
        for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            yy, xx = y + dy, x + dx
            if 0 <= yy < h and 0 <= xx < w and not visited[yy, xx]:
                stack.append((yy, xx, ref))
    return bg


def cutout(im: Image.Image):
    """RGBA -> 去背后的 RGBA（四角都已透明就直接返回）"""
    a = np.array(im.convert("RGBA"))
    al = a[:, :, 3]
    if al[0, 0] < 8 and al[0, -1] < 8 and al[-1, 0] < 8 and al[-1, -1] < 8:
        return a, "原图已带透明底"
    bg = flood_alpha(a[:, :, :3].astype(np.int16))
    al2 = np.where(bg, 0, 255).astype(np.uint8)
    # 边缘柔一下，别出现硬锯齿
    f = al2.astype(np.float32)
    for _ in range(2):
        b = f.copy()
        b[1:, :] = np.maximum(b[1:, :], f[:-1, :] * 0.55)
        b[:-1, :] = np.maximum(b[:-1, :], f[1:, :] * 0.55)
        b[:, 1:] = np.maximum(b[:, 1:], f[:, :-1] * 0.55)
        b[:, :-1] = np.maximum(b[:, :-1], f[:, 1:] * 0.55)
        f = b
    f[bg] = 0
    a2 = a.copy()
    a2[:, :, 3] = np.clip(f, 0, 255).astype(np.uint8)
    return a2, "实心底，已自动去背（%d%% 被掏掉）" % int(bg.mean() * 100)


# ---------------------------------------------------------------- 找键盘
def find_keyboard_quad(a):
    """立绘（RGBA numpy）里找白色键盘四角，返回百分比 quad 或 None。逻辑同 pet.py"""
    h, w = a.shape[:2]
    rgb = a[:, :, :3].astype(np.int16)
    al = a[:, :, 3]
    mx = rgb.max(axis=2); mn = rgb.min(axis=2)
    white = (mn > 185) & ((mx - mn) < 30) & (al > 200)
    white[:int(h * 0.28)] = False
    white[int(h * 0.86):] = False
    for _ in range(2):
        p2 = white.copy()
        p2[1:, :] &= white[:-1, :]; p2[:-1, :] &= white[1:, :]
        p2[:, 1:] &= white[:, :-1]; p2[:, :-1] &= white[:, 1:]
        white = p2
    if white.sum() < w * h * 0.002:
        return None
    step = max(1, int(max(w, h) / 420))
    sub = white[::step, ::step]
    ys, xs = np.where(sub)
    pts = set(zip(ys.tolist(), xs.tolist()))
    seen, comps = set(), []
    for p in pts:
        if p in seen:
            continue
        stack, comp = [p], []
        seen.add(p)
        while stack:
            y, x = stack.pop()
            comp.append((y, x))
            for dy in (-1, 0, 1):
                for dx in (-1, 0, 1):
                    q = (y + dy, x + dx)
                    if q in pts and q not in seen:
                        seen.add(q)
                        stack.append(q)
        if len(comp) > 60:
            comps.append(comp)
    if not comps:
        return None
    best, best_score = None, -1e9
    for comp in comps:
        cy = [p[0] * step for p in comp]
        cx = [p[1] * step for p in comp]
        bw, bh = max(cx) - min(cx), max(cy) - min(cy)
        if bw <= 0 or bh <= 0:
            continue
        ar = bw / bh
        wp, hp = bw / w * 100, bh / h * 100
        cyc = (min(cy) + max(cy)) / 2 / h
        sc = 0.0
        sc += 60 if 2.2 <= ar <= 6.5 else -80
        sc += 40 if 2.5 <= hp <= 12 else -60
        sc += 40 if 12 <= wp <= 62 else -60
        sc += 40 if 0.45 <= cyc <= 0.74 else -40
        sc += min(30.0, len(comp) / 400.0)
        if sc > best_score:
            best, best_score = comp, sc
    if best is None or best_score < 40:
        return None
    cx = np.array([p[1] * step for p in best], float)
    cy = np.array([p[0] * step for p in best], float)
    P = np.stack([cx - cx.mean(), cy - cy.mean()], axis=1)
    cov = P.T @ P / max(1, len(P))
    evals, evecs = np.linalg.eigh(cov)
    e1 = evecs[:, int(np.argmax(evals))]
    e2 = np.array([-e1[1], e1[0]])
    u = P @ e1
    v = P @ e2
    u0, u1 = np.percentile(u, 1.5), np.percentile(u, 98.5)
    v0, v1 = np.percentile(v, 2.0), np.percentile(v, 98.0)
    corners = []
    for uu, vv in ((u0, v0), (u1, v0), (u1, v1), (u0, v1)):
        corners.append([(cx.mean() + uu * e1[0] + vv * e2[0]) / w * 100,
                        (cy.mean() + uu * e1[1] + vv * e2[1]) / h * 100])
    corners.sort(key=lambda c: c[1])
    back = sorted(corners[:2], key=lambda c: c[0])
    front = sorted(corners[2:], key=lambda c: c[0])
    quad = {"bl": [round(back[0][0], 2), round(back[0][1], 2)],
            "br": [round(back[1][0], 2), round(back[1][1], 2)],
            "fl": [round(front[0][0], 2), round(front[0][1], 2)],
            "fr": [round(front[1][0], 2), round(front[1][1], 2)]}
    padx = (quad["br"][0] - quad["bl"][0]) * 0.03
    pady = (quad["fl"][1] - quad["bl"][1]) * 0.06
    quad["bl"][0] -= padx; quad["bl"][1] -= pady
    quad["br"][0] += padx; quad["br"][1] -= pady
    quad["fl"][0] -= padx; quad["fl"][1] += pady
    quad["fr"][0] += padx; quad["fr"][1] += pady
    return quad


# ---------------------------------------------------------------- 立绘
def degringe(a, shrink=2):
    """去掉半透明边缘那一圈白边：alpha 往里收 2px + 剪紧虚边（只动 alpha，不吃内存）"""
    m = a[:, :, 3].copy()
    for _ in range(shrink):
        b = m.copy()
        b[1:, :] = np.minimum(b[1:, :], m[:-1, :]); b[:-1, :] = np.minimum(b[:-1, :], m[1:, :])
        b[:, 1:] = np.minimum(b[:, 1:], m[:, :-1]); b[:, :-1] = np.minimum(b[:, :-1], m[:, 1:])
        m = b
    out = a.copy()
    out[:, :, 3] = np.clip((m.astype(np.int32) - 8) * 255 // 240, 0, 255).astype(np.uint8)
    return out


def make_art(src: Image.Image, dst_dir: Path, long_side=4608, max_up=2.5):
    arr, note = cutout(src)
    arr = degringe(arr)
    note += "（边缘白边已修）"
    im = Image.fromarray(arr, "RGBA")
    w, h = im.size
    k = long_side / float(max(w, h))
    if k > max_up:            # 小图硬拉到 4K 只会糊，最多放到 2.5 倍
        k = max_up
        note += "（原图偏小，只放大到 %.1f 倍）" % k
    if abs(k - 1.0) > 0.01:
        im = im.resize((max(1, int(round(w * k))), max(1, int(round(h * k)))), Image.LANCZOS)
    dst_dir.mkdir(parents=True, exist_ok=True)
    p = dst_dir / "character.png"
    if p.exists() and not (dst_dir / "character_orig.png").exists():
        shutil.copy2(p, dst_dir / "character_orig.png")
    im.save(p, optimize=True)
    shutil.copy2(p, dst_dir / "character_clean.png")
    return im.size, note


# ---------------------------------------------------------------- 键盘
def quad_to_place(quad, W, H, cell=314):
    """四角（百分比）→ keys_glow 的摆放参数"""
    import math
    p = {k: (v[0] / 100.0 * W, v[1] / 100.0 * H) for k, v in quad.items()}
    cx = (p["bl"][0] + p["br"][0] + p["fl"][0] + p["fr"][0]) / 4.0
    cy = (p["bl"][1] + p["br"][1] + p["fl"][1] + p["fr"][1]) / 4.0
    # 左右向（后排和前排取平均）
    ux = ((p["br"][0] - p["bl"][0]) + (p["fr"][0] - p["fl"][0])) / 2.0
    uy = ((p["br"][1] - p["bl"][1]) + (p["fr"][1] - p["fl"][1])) / 2.0
    vy = ((p["fl"][1] - p["bl"][1]) + (p["fr"][1] - p["br"][1])) / 2.0
    vx = ((p["fl"][0] - p["bl"][0]) + (p["fr"][0] - p["br"][0])) / 2.0
    lx = math.hypot(ux, uy)
    ly = math.hypot(vx, vy)
    rot = math.degrees(math.atan2(uy, ux)) % 360.0
    if rot > 180.0:
        rot -= 360.0          # 取 -180~180，看着舒服
    sx = lx / (15.0 * cell)
    sy = ly / (6.0 * cell)
    if sx <= 0 or sy <= 0:
        return None
    return {"kb_canvas": [W, H], "kb_center_pct": [round(cx * 100.0 / W, 3), round(cy * 100.0 / H, 3)],
            "kb_rotate": round(rot, 2), "kb_scale": round(sx, 4),
            "kb_scale_x": 1.0, "kb_scale_y": round(sy / sx, 4), "kb_shear": 0.0, "kb_pos": [0.0, 0.0]}


def gen_keys(dst_dir: Path, place, cell=314):
    import tools_gen_key_glow as G
    out = dst_dir / "keys_glow"
    ov = {"cell": cell, "pad": int(round(cell * 0.265)), "glow_radius": int(round(cell * 0.032)),
          "letter_glow": int(round(cell * 0.022)), "kb_layer": "below", "demo_key": "q",
          "demo_set": ["q"]}
    ov.update(place)
    G.gen(out, ov, demo_key="q")
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", required=True, help="形象目录（assets_lib\\xxx）")
    ap.add_argument("--img", help="要导入的立绘；不给就按目录里现有的 character.png 重出键盘")
    ap.add_argument("--long", type=int, default=4608, help="立绘长边（默认 4608 = 4K 竖版）")
    ap.add_argument("--cell", type=int, default=314, help="键面基准边长（314 ≈ 4K）")
    ap.add_argument("--no-keys", action="store_true", help="只处理立绘，不重出键盘")
    a = ap.parse_args()

    d = Path(a.dir)
    if not d.is_absolute():
        d = HERE / d
    res = {"dir": str(d)}

    if a.img:
        src = Path(a.img)
        if not src.is_absolute():
            src = Path.cwd() / src
        im = Image.open(src)
        size, note = make_art(im, d, a.long)
        res["art"] = {"size": list(size), "note": note}
        arr = np.array(Image.open(d / "character.png").convert("RGBA"))
    else:
        p = d / "character.png"
        if not p.exists():
            print(json.dumps({"ok": False, "err": "没有 character.png"}, ensure_ascii=False))
            return
        arr = np.array(Image.open(p).convert("RGBA"))
        res["art"] = {"size": [arr.shape[1], arr.shape[0]], "note": "沿用现有立绘"}

    H, W = arr.shape[:2]
    # 侧手整帧 / 无手底图：新形象还没有就用立绘本身占位，
    # 这样打字时「左右手切换 / 底图淡出」这些特效通路是通的（画面等于原地不动），
    # 以后想换姿势把 hand_rside.png / hand_lside.png 换成真姿势图即可，别的不用改。
    made = []
    for f in ("character_base.png", "hand_rside.png", "hand_lside.png"):
        p = d / f
        if not p.exists():
            shutil.copy2(d / "character.png", p)
            made.append(f)
    if made:
        res["stubs"] = made

    quad = find_keyboard_quad(arr)
    if quad:
        (d / "keyboard_quad.json").write_text(json.dumps(quad, ensure_ascii=False, indent=1), encoding="utf-8")
        res["quad"] = quad
    else:
        res["quad"] = None

    if not a.no_keys and quad:
        place = quad_to_place(quad, W, H, a.cell)
        if place:
            gen_keys(d, place, a.cell)
            res["keys"] = place
    elif not a.no_keys:
        # 立绘里没有键盘（很多人像是空手坐姿）：照样摆一块。
        # 2026-12-19 用户定稿：默认位置 / 初始大小一律取「桌宠_03_少女」现在这套实测值
        #   中心 [62.0%, 88.0%]、旋转 198°、缩放 0.38（3840 画布基准）、scale_x 0.91、scale_y 0.78
        place = {"kb_canvas": [W, H], "kb_center_pct": [62.0, 88.0], "kb_rotate": 198.0,
                 "kb_scale": round(0.38 * W / 3840.0, 4), "kb_scale_x": 0.91,
                 "kb_scale_y": 0.78, "kb_shear": 0.0, "kb_pos": [0.0, 0.0]}
        gen_keys(d, place, a.cell)
        res["keys"] = place
        res["keys_note"] = "没认出键盘，按默认定稿位置摆好了（03_少女同款：中心 62/88、转 198°、缩放 0.38）"
    print(json.dumps({"ok": True, **res}, ensure_ascii=False))


if __name__ == "__main__":
    main()
