# -*- coding: utf-8 -*-
"""去背 v3：白底 -> 透明（white-on-white 专用）

思路：白底和衣服常常都是纯白 255，纯靠颜色分不开。
所以走「结构」：
  1) 对象种子 = 明显不是白的像素（离白 >= T）；
  2) 闭运算把线条连起来，再去掉「贴着画布边缘的外部白」；
  3) 填洞：被线条围起来的纯白（袖口、衣摆内部）整块留下；
  4) 边缘用离白程度做 1.5px 软过渡 + 从白里解混去白边。
"""
import numpy as np
from PIL import Image
import scipy.ndimage as ndi


def _dev(rgb):
    return 255.0 - rgb.min(axis=2)


def cut(img, T=2.0, close_r=3, feather=1.2):
    rgb = np.asarray(img.convert("RGB")).astype(np.float32)
    dev = _dev(rgb)

    seed = dev >= T
    seed = ndi.binary_closing(seed, ndi.generate_binary_structure(2, 2), iterations=close_r)
    seed = ndi.binary_opening(seed, ndi.generate_binary_structure(2, 1), iterations=1)

    # 外部背景：不是种子的、能从画布边缘连出去的部分
    not_seed = ~seed
    lab, n = ndi.label(not_seed, structure=np.ones((3, 3), bool))
    edge_ids = set(int(v) for v in np.unique(np.concatenate(
        [lab[0, :], lab[-1, :], lab[:, 0], lab[:, -1]])) if v != 0)
    exterior = np.isin(lab, list(edge_ids))

    obj = ~exterior
    obj = ndi.binary_fill_holes(obj)          # 内部纯白整块留下
    # 去掉零星小岛/毛刺/残留的软投影碎屑
    lab2, n2 = ndi.label(obj, structure=np.ones((3, 3), bool))
    if n2:
        sizes = ndi.sum(obj, lab2, range(1, n2 + 1))
        main_id = int(np.argmax(sizes)) + 1
        main_mask = lab2 == main_id
        # 贴着主体的邻居（头发丝、袖子边这类分开但紧邻的碎片）留下
        near = ndi.binary_dilation(main_mask, np.ones((3, 3), bool), iterations=8)
        keep = []
        for i in range(1, n2 + 1):
            if i == main_id:
                keep.append(i)
                continue
            comp = lab2 == i
            s = float(sizes[i - 1])
            if s >= 0.02 * obj.size:                 # 大块独立部件
                keep.append(i)
            elif (comp & near).any():                # 紧贴主体（<8px）
                keep.append(i)
        obj = np.isin(lab2, keep)
    # 收一下 1px 的毛边（手指缝里的碎白）
    obj = ndi.binary_closing(obj, np.ones((3, 3), bool), iterations=1)

    alpha = obj.astype(np.float32)
    # 软边：在对象轮廓内外 feather 范围里，按离白程度过渡
    if feather > 0:
        dist_in = ndi.distance_transform_edt(obj)
        dist_out = ndi.distance_transform_edt(~obj)
        band = np.clip((feather - dist_in) / feather, 0, 1) * obj + \
               np.clip((feather - dist_out) / feather, 0, 1) * (~obj)
        ramp = np.clip(dev / 12.0, 0, 1)
        soft = np.minimum(1.0, np.maximum(alpha, ramp * 0.85))
        alpha = np.where(band > 0, np.minimum(alpha, soft), alpha)
        alpha = np.where((~obj) & (dist_out <= feather), ramp * 0.9, alpha)

    alpha = np.clip(alpha, 0, 1)
    # 去白边
    a = np.clip(alpha, 1e-4, 1.0)[..., None]
    with np.errstate(invalid="ignore"):
        unmix = (rgb - (1.0 - a) * 255.0) / a
    unmix = np.clip(unmix, 0, 255)
    edge_zone = (alpha > 0.02) & (alpha < 0.985)
    out_rgb = np.where(edge_zone[..., None], unmix, rgb)
    alpha = ndi.gaussian_filter(alpha, 0.5)
    alpha = np.clip(alpha, 0, 1)
    alpha = np.where(alpha < 0.06, 0.0, alpha)
    return Image.fromarray(np.dstack([out_rgb, alpha * 255.0]).astype(np.uint8), "RGBA")
