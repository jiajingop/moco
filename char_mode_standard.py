# -*- coding: utf-8 -*-
"""「标准模式」—— 以主图 桌宠_03_少女 为路径模板，一次性配齐鼠标 / 键盘 / 手跟随

为什么要有它：
    拖进来一张新图，pet.py 只会给它换脸；鼠标摆哪儿、多大、按左中右长什么样、
    键盘贴哪儿、手跟不跟鼠标走，这些参数都还在「主图那套」里写着。
    这个模块就是把主图那套参数当成"标准模式"，缺什么补什么地搬过去。

内容分四块：
    1) 鼠标位置/大小/旋转/层级   → mouse_place.json、mouse_move.json、mouse_desk.png
    2) 鼠标左中右按下帧           → 键盘鼠标动作\\mouse_white_{l,m,r}.png（全局一套，缺就生成）
    3) 键盘四角 + 键帽/键位表     → keyboard.json、keyboard_quad.json、keys_glow\\*
    4) 手跟随鼠标的参数           → 写进 cfg（全局）：hand_follow_mouse / hand_mouse_gain / hand_hide_*

所有拷贝都是「目标没有才拷」，所以主图自己的参数永远不被覆盖。
"""
import json
import shutil
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent
# 2026-12-19：exe 里 __file__ 在 _MEI，形象库和鼠标素材都在 exe 旁边
if getattr(sys, "frozen", False):
    try:
        ROOT = Path(sys.executable).resolve().parent
    except Exception:
        pass
LIB = ROOT / "assets_lib"
ACT = ROOT / "键盘鼠标动作"

MODE_NAME = "标准模式"
BASE_CHAR = "桌宠_03_少女"
MODE_FILE = "mode.json"

# 直接搬的单个文件
COPY_FILES = (
    "mouse_place.json",      # 鼠标位置 / 大小 / 旋转 / 层级
    "mouse_move.json",       # 鼠标在被手带动的位移范围
    "mouse_desk.png",        # 鼠标贴图兜底
    "keyboard.json",         # 键盘四角（贴图用）
    "keyboard_quad.json",    # 键盘四角（键帽用）
    "arm_poses.json",        # 手臂姿态
)
# keys_glow 里要跟着走的（键帽底图、按下帧、键位表、配色）
COPY_KEYS_GLOW = (
    "map.json", "config.initial.json", "keyboard_off.png", "keyboard_press_q.png",
)

# 手跟随鼠标 / 鼠标跟随的出厂参数（只补 cfg 里没有的键）
CFG_DEFAULTS = {
    "mouse_show": True,
    "mouse_follow": True,
    "mouse_mirror": True,
    "mouse_mirror_y": True,
    "mouse_amp_x": 1.0,
    "mouse_amp_y": 0.75,
    "mouse_click_hl": True,
    "hand_follow_mouse": True,
    "hand_mouse_gain": 100,
}


def base_dir():
    d = LIB / BASE_CHAR
    return d if (d / "mouse_place.json").exists() else None


def ensure_mouse_frames():
    """左中右三个按下帧都得在；缺的就用同一套参数从 mouse_white.png 生成"""
    made = []
    try:
        import tools_mouse_btn_frames as mf
    except Exception:
        return made
    for k in ("l", "m", "r"):
        f = ACT / ("mouse_white_%s.png" % k)
        if not f.exists():
            try:
                mf.build(k).save(f)
                made.append(f.name)
            except Exception:
                pass
    return made


def apply(d, overwrite=False):
    """把「标准模式」套到一个形象目录上；返回都动了哪些东西"""
    d = Path(d)
    rep = {"dir": str(d), "mode": MODE_NAME, "copied": [], "frames": [], "cfg": [], "skipped": []}
    base = base_dir()
    if base is None:
        rep["skipped"].append("主图 %s 不在（没有 mouse_place.json）" % BASE_CHAR)
        return rep
    if not d.is_dir():
        rep["skipped"].append("目标目录不存在")
        return rep

    for fn in COPY_FILES:
        src, dst = base / fn, d / fn
        if not src.exists():
            continue
        if dst.exists() and not overwrite:
            continue
        try:
            shutil.copy2(src, dst)
            rep["copied"].append(fn)
        except Exception as e:
            rep["skipped"].append("%s（%r）" % (fn, e))

    kg_src, kg_dst = base / "keys_glow", d / "keys_glow"
    for fn in COPY_KEYS_GLOW:
        src, dst = kg_src / fn, kg_dst / fn
        if not src.exists():
            continue
        if dst.exists() and not overwrite:
            continue
        try:
            kg_dst.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dst)
            rep["copied"].append("keys_glow/" + fn)
        except Exception as e:
            rep["skipped"].append("keys_glow/%s（%r）" % (fn, e))

    rep["frames"] = ensure_mouse_frames()

    try:
        marker = d / MODE_FILE
        old = {}
        if marker.exists():
            old = json.loads(marker.read_text(encoding="utf-8"))
        old.update({"mode": MODE_NAME, "base": BASE_CHAR,
                    "applied": datetime.now().strftime("%Y-%m-%d %H:%M:%S")})
        marker.write_text(json.dumps(old, ensure_ascii=False, indent=2), encoding="utf-8")
    except Exception as e:
        rep["skipped"].append("mode.json（%r）" % (e,))
    return rep


def apply_cfg(cfg):
    """手跟随 / 鼠标跟随这些开关，缺的补出厂值；返回补了哪些键"""
    added = []
    for k, v in CFG_DEFAULTS.items():
        if k not in cfg:
            cfg[k] = v
            added.append(k)
    return added


def mode_of(d):
    """这个形象是不是标准模式（返回 marker 内容或 None）"""
    try:
        p = Path(d) / MODE_FILE
        return json.loads(p.read_text(encoding="utf-8")) if p.exists() else None
    except Exception:
        return None
