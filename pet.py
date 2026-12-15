# -*- coding: utf-8 -*-
"""
桌面形象（桌宠）—— 语音口型对齐 + 动作
--------------------------------
* 透明、无边框、置顶窗口，左键拖动，滚轮 / 右下角拖拽自由缩放
* 口型由实时音量驱动（系统声音回环采集，任何播放出来的声音都算）
* 两种声音来源：TTS 朗读文字 / 直接跟系统声音
* 动作：敲键盘（飘字母）、发怒砸键盘；默认绑小键盘 1 / 2，可自行改键
* 形象：默认内置矢量占位角色；放入 assets/character.png（可加 character_open.png）即换成自己的立绘
"""
APP_VERSION = "1.1.5"    # 内部版本号（跟安装包版本一致）
# 直接跑 pet.py 时本模块叫 __main__，子模块里 `import pet` 会把这两万行再执行一遍，
# 拿到的是另一个 pet：LANG 还是默认的 zh，于是环境检测面板永远显示中文。
# 这里把本模块登记成 "pet"，谁 import 都拿到同一个对象。
try:
    if __name__ == "__main__":
        import sys as _sys_alias
        _sys_alias.modules.setdefault("pet", _sys_alias.modules[__name__])
except Exception:
    pass
THERMO_ENABLED = True    # 桌面温度计模块：已恢复（窗口、菜单入口、时钟一起回来）
HINTS_ENABLED = True     # 各种引导提示卡（滚轮放大 / 菜单排序演示 / 气泡纸条）：已按用户要求恢复
WALL_K = 0.60            # 人物身后那片背景墙（代码墙 / 雪花墙）占多大：0.6 = 原来的 60%
UPDATE_REPO = "jiajingop/moco"      # 更新走这个 GitHub 仓库的 Releases
UPDATE_FOLDER_LOCK = "1.1.3"        # 历史兜底目录（原 1.1.1 改名而来，躺着 1.1.0/1.1.1/1.1.3 三个旧包）
TEST_SUFFIX = "_test"               # 同版本测试包：MOCOAI_v1.1.3_test.exe（版本号不变，专用来测更新链路）


def ver_tuple(v):
    """'v1.1.12' → (1,1,12)，比大小不会被 '1.10' 骗"""
    out = []
    for part in str(v or "").strip().lstrip("vV").replace("-", ".").split("."):
        m = re.match(r"\d+", part)
        out.append(int(m.group()) if m else 0)
    return tuple(out) or (0,)


def ver_newer(a, b):
    """a 比 b 新？位数补齐再比，1.1 和 1.1.0 算一样"""
    ta, tb = list(ver_tuple(a)), list(ver_tuple(b))
    n = max(len(ta), len(tb))
    ta += [0] * (n - len(ta))
    tb += [0] * (n - len(tb))
    return tuple(ta) > tuple(tb)


def next_version(v=None):
    """上一个版本规定下一个版本号：只把最后一位 +1
    1.1.1 → 1.1.2，1.1.9 → 1.1.10（不是字符串拼接，别变成 1.1.10 变成 1.1.2）"""
    parts = re.findall(r"\d+", str(v or APP_VERSION))
    if not parts:
        return APP_VERSION
    nums = [int(x) for x in parts]
    nums[-1] += 1
    return ".".join(str(n) for n in nums)


def update_exe_url(ver, folder=None):
    """安装包地址：releases/download/<tag>/MOCOAI_v<ver>.exe

    新规矩：每个版本一个 tag，tag 名就是版本号（1.1.4 → /download/1.1.4/MOCOAI_v1.1.4.exe）。
    只有历史那些堆在一起的老包还留在 UPDATE_FOLDER_LOCK（1.1.3）目录里。"""
    ver = str(ver or "").strip().lstrip("vV")
    tag = str(folder or ver).strip().lstrip("vV")
    return "https://github.com/%s/releases/download/%s/MOCOAI_v%s.exe" % (UPDATE_REPO, tag, ver)


def update_page_url():
    return "https://github.com/%s/releases" % UPDATE_REPO


def check_update(timeout=6):
    """问 GitHub 现在最新是哪个版本；拿不到就返回 ""（联网关着 = 直接不出去）"""
    try:
        if not net_on():
            return ""
    except Exception:
        pass
    import urllib.request
    api = "https://api.github.com/repos/%s/releases/latest" % UPDATE_REPO
    page = "https://github.com/%s/releases/latest" % UPDATE_REPO
    for url in (api, page):
        try:
            req = urllib.request.Request(url, headers={
                "User-Agent": "MOCO/%s" % APP_VERSION,
                "Accept": "application/vnd.github+json"})
            with urllib.request.urlopen(req, timeout=timeout) as r:
                if "api.github" in url:
                    tag = str((json.loads(r.read().decode("utf-8", "ignore")) or {}).get("tag_name") or "")
                    if tag.strip():
                        return tag.strip().lstrip("vV")
                else:
                    m = re.search(r"/tag/([^/?#]+)", str(r.geturl() or ""))   # 跟着跳转看最终 tag
                    if m:
                        return m.group(1).strip().lstrip("vV")
        except Exception:
            continue
    return ""


def _release_json(tag, timeout=6):
    """取某个 tag 的 release JSON；取不到返回 {}"""
    import urllib.request
    api = "https://api.github.com/repos/%s/releases/tags/%s" % (UPDATE_REPO, tag)
    for tmo in (timeout, timeout + 4):
        try:
            req = urllib.request.Request(api, headers={
                "User-Agent": "MOCO/%s" % APP_VERSION,
                "Accept": "application/vnd.github+json"})
            with urllib.request.urlopen(req, timeout=tmo) as r:
                return json.loads(r.read().decode("utf-8", "ignore")) or {}
        except Exception:
            continue
    return {}


def _ver_exe_asset(rel, ver):
    """从 release 的资产里挑出这个版本的安装包（名字里带 v<ver> 的优先，否则挑最大的 exe）"""
    exes = [a for a in (rel.get("assets") or [])
            if str(a.get("name") or "").lower().endswith(".exe")
            and "moco" in str(a.get("name") or "").lower()
            and not str(a.get("state") or "").lower() == "starter"]
    if not exes:
        return None
    want = ("v%s" % str(ver).lstrip("vV")).lower()
    hit = [a for a in exes if want in str(a.get("name") or "").lower()]
    if hit:
        return hit[0]
    # 名字对不上时，只有「这一版目录里就一个 exe」才敢认，多个就绝不能猜（会把 1.1.1 当成 1.1.4）
    return exes[0] if len(exes) == 1 else None


def _test_base_ver(name):
    """MOCOAI_v1.1.3_test.exe → '1.1.3'；不是测试包就返回 ''"""
    n = str(name or "").strip().lower()
    if not n.endswith(".exe") or TEST_SUFFIX not in n or "moco" not in n:
        return ""
    m = re.search(r"v?(\d+\.\d+(?:\.\d+)?)", n)
    if not m:
        return ""
    v = m.group(1)
    return v if v.count(".") == 2 else (v + ".0")


def test_exe_url(ver, folder=None):
    """同版本测试包的直链：<tag>/MOCOAI_v<版本>_test.exe（tag 默认＝版本号）"""
    tag = str(folder or ver).strip().lstrip("vV")
    v = str(ver or "").strip().lstrip("vV")
    return "https://github.com/%s/releases/download/%s/MOCOAI_v%s%s.exe" % (UPDATE_REPO, tag, v, TEST_SUFFIX)


def probe_release(ver, timeout=6):
    """联网嗅一下：这个版本在 GitHub 上到底有没有那个安装包。

    先问 releases/tags/<版本>（tag 名＝版本号）；没有才回落到历史目录 UPDATE_FOLDER_LOCK（1.1.3），
    因为 1.1.0/1.1.1/1.1.3 这几个老包都还堆在那一处。
    返回 {ver, ok, name, url, size}：ok=True 才算「文件真的挂在那儿，点了能下」。"""
    ver = str(ver or "").strip().lstrip("vV")
    out = {"ver": ver, "ok": False, "name": "", "url": "", "size": 0}
    if not ver:
        return out
    try:
        if not net_on():
            return out
    except Exception:
        return out
    tags = [ver]
    lock = str(UPDATE_FOLDER_LOCK or "").strip().lstrip("vV")
    if lock and lock not in tags:
        tags.append(lock)
    for tag in tags:
        a = _ver_exe_asset(_release_json(tag, timeout), ver)
        if a:
            out.update(ok=True,
                       name=str(a.get("name") or ""),
                       url=str(a.get("browser_download_url") or ""),
                       size=int(a.get("size") or 0))
            return out
    return out


def _head_url(url, timeout=6):
    """HEAD 一下下载直链：返回 (在不在, 字节数)。不占 GitHub API 次数"""
    import urllib.request
    try:
        req = urllib.request.Request(str(url), method="HEAD",
                                     headers={"User-Agent": "MOCO/%s" % APP_VERSION})
        with urllib.request.urlopen(req, timeout=timeout) as r:
            n = int(r.headers.get("Content-Length") or 0)
            code = int(getattr(r, "status", 200) or 200)
            return (200 <= code < 400), n
    except Exception:
        return False, 0


def probe_range(base_ver=None, span=4, timeout=9):
    """一次请求把这几个版本全嗅一遍（默认从「下一个版本」往后连看 4 个，1.1.3→1.1.6）。

    走 releases 列表接口（一条就带全部 tag 和资产），比一个版本发一次请求省事，
    也不会因为嗅得太勤把 GitHub 惹烦。
    返回 {"base": 起始版本, "scanned": [版本...], "ok": {版本: {name,url,size}}, "newest": 最高的有效版本}
    """
    out = {"base": "", "scanned": [], "ok": {}, "test": {}, "newest": "", "test_newest": ""}
    try:
        if not net_on():
            return out
    except Exception:
        return out
    base = str(base_ver or next_version(APP_VERSION)).strip().lstrip("vV")
    vers = []
    cur = base
    for _ in range(max(1, int(span))):
        if cur in vers:
            break
        vers.append(cur)
        cur = next_version(cur)
    out["base"], out["scanned"] = base, vers
    if not base:
        return out
    import urllib.request
    rels = None
    for tmo in (timeout, timeout + 5):
        try:
            api = "https://api.github.com/repos/%s/releases?per_page=30" % UPDATE_REPO
            req = urllib.request.Request(api, headers={
                "User-Agent": "MOCO/%s" % APP_VERSION,
                "Accept": "application/vnd.github+json"})
            with urllib.request.urlopen(req, timeout=tmo) as r:
                rels = json.loads(r.read().decode("utf-8", "ignore")) or []
            break
        except Exception:
            rels = None
            continue
    if not isinstance(rels, list):
        rels = []                       # API 挂了（比如匿名额度用完 403）不慌，下面用 HEAD 兜
    for rel in rels:
        if not isinstance(rel, dict) or rel.get("draft"):
            continue
        tag = str(rel.get("tag_name") or "").strip().lstrip("vV")
        if not tag:
            continue
        # 测试包单独收：「同名版本 + _test」不算正式版本，只用来验更新链路
        for a3 in (rel.get("assets") or []):
            tv = _test_base_ver(a3.get("name"))
            if not tv or int(a3.get("size") or 0) <= 0:
                continue
            out["test"][tv] = {"name": str(a3.get("name") or ""),
                               "url": str(a3.get("browser_download_url") or ""),
                               "size": int(a3.get("size") or 0)}
        exes = [a for a in (rel.get("assets") or [])
                if str(a.get("name") or "").lower().endswith(".exe")
                and "moco" in str(a.get("name") or "").lower()
                and not _test_base_ver(a.get("name"))
                and int(a.get("size") or 0) > 0]
        if not exes:
            continue
        want = ("v%s" % tag).lower()
        hit = [a for a in exes if want in str(a.get("name") or "").lower()]
        a = (hit or sorted(exes, key=lambda x: int(x.get("size") or 0), reverse=True))[0]
        out["ok"].setdefault(tag, {"name": str(a.get("name") or ""),
                                   "url": str(a.get("browser_download_url") or ""),
                                   "size": int(a.get("size") or 0)})
        # ★ 所有版本的包都堆在 1.1.1 这个目录里：光看 tag 只能认出 1.1.1，
        #   所以还要按资产文件名把版本号抠出来（MOCOAI_v1.1.4.exe → 1.1.4）
        for a2 in exes:
            try:
                m2 = re.search(r"v?(\d+\.\d+(?:\.\d+)?)", str(a2.get("name") or "").lower())
            except Exception:
                m2 = None
            if not m2:
                continue
            v2 = m2.group(1)
            if v2.count(".") == 1:
                v2 = v2 + ".0"
            prev = out["ok"].get(v2)
            if prev is None or int(a2.get("size") or 0) > int(prev.get("size") or 0):
                out["ok"][v2] = {"name": str(a2.get("name") or ""),
                                 "url": str(a2.get("browser_download_url") or ""),
                                 "size": int(a2.get("size") or 0)}
    # ★ 第二层保险：直接 HEAD 下载直链（含镜像）。github.com 网页有时连不上、
    #   API 匿名额度又只有 60 次/小时，这条能救急；两条都不通就等下一轮。
    try:
        from concurrent.futures import ThreadPoolExecutor
        todo = []
        for v in vers:
            if v not in out["ok"]:
                todo.append((v, False, update_exe_url(v)))
            if v not in out["test"]:
                todo.append((v, True, test_exe_url(v)))
        if todo and not out["ok"] and not out["test"]:
            # 只有 API 一条都没拿到（限流/断网）才走它，平时别白等
            def _probe_one(item):
                v, is_test, u = item
                for cand in mirror_urls(u):
                    ok, n = _head_url(cand, timeout=5)
                    if ok:
                        return v, is_test, True, int(n or 0), u
                return v, is_test, False, 0, u
            with ThreadPoolExecutor(max_workers=min(8, len(todo))) as ex:
                for v, is_test, ok, n, u in ex.map(_probe_one, todo):
                    if not ok:
                        continue
                    nm = ("MOCOAI_v%s%s.exe" % (v, TEST_SUFFIX)) if is_test else ("MOCOAI_v%s.exe" % v)
                    (out["test"] if is_test else out["ok"])[v] = {"name": nm, "url": u, "size": n}
    except Exception:
        pass
    got = [v for v in vers if v in out["ok"]]
    if got:
        out["newest"] = max(got, key=ver_tuple)
    else:
        allnew = [v for v in out["ok"] if ver_newer(v, APP_VERSION)]
        if allnew:
            out["newest"] = max(allnew, key=ver_tuple)
    # 测试包：优先「跟本机同一个版本号」的那个，没有再取比本机新的最高一个
    same_t = [v for v in out["test"] if ver_tuple(v) == ver_tuple(APP_VERSION)]
    if same_t:
        out["test_newest"] = same_t[0]
    else:
        newer_t = [v for v in out["test"] if ver_newer(v, APP_VERSION)]
        if newer_t:
            out["test_newest"] = max(newer_t, key=ver_tuple)
    return out


def pick_download_url(ver, timeout=6):
    """这个版本安装包的直链（问不到 API 就按规矩拼）"""
    return release_asset(ver, timeout=timeout).get("url") or update_exe_url(ver)


# GitHub 在国内时快时慢：直连不通就走这几层代理，接口完全一样
UPDATE_MIRRORS = ("https://ghfast.top/", "https://gh-proxy.com/", "https://ghproxy.net/")


def mirror_urls(url):
    """同一个文件的几个候选地址：直连排第一，后面是代理"""
    url = str(url or "").strip()
    if not url:
        return []
    out = [url]
    for m in UPDATE_MIRRORS:
        out.append(m + url)
    return out


def release_asset(ver, timeout=6):
    """这个版本 release 里的安装包：{name, url, size, digest}
    先问 API（tags/<ver> → 回落 tags/1.1.1）拿真实文件名/大小/校验值；问不到就按约定拼一个（size=0，没法校验）"""
    ver = str(ver or "").strip().lstrip("vV")
    info = {"name": ("MOCOAI_v%s.exe" % ver), "url": update_exe_url(ver), "size": 0, "digest": ""}
    if not ver:
        return info
    try:
        if not net_on():
            return info
    except Exception:
        return info
    tags = [ver]
    lock = str(UPDATE_FOLDER_LOCK or "").strip().lstrip("vV")
    if lock and lock not in tags:
        tags.append(lock)
    for tag in tags:
        a = _ver_exe_asset(_release_json(tag, timeout), ver)
        if a:
            info["name"] = str(a.get("name") or info["name"])
            info["url"] = str(a.get("browser_download_url") or info["url"])
            info["size"] = int(a.get("size") or 0)
            info["digest"] = str(a.get("digest") or "")
            break
    return info


import os
import re
import sys
import json
import math
import time
import random
import difflib
import tempfile
import threading
import traceback
import faulthandler
import collections
import subprocess
import ctypes
from pathlib import Path

try:
    import numpy as np
except Exception:      # 没装 numpy 时敲键声等功能自动降级
    np = None

from PySide6.QtCore import (Qt, QTimer, QRectF, QRect, QPointF, QPoint, QSize, Signal, QObject,
                            QAbstractNativeEventFilter,
                            QPropertyAnimation, QVariantAnimation, QEasingCurve, QThread, QEvent, QLockFile,
                     QAbstractAnimation)
from PySide6.QtGui import (QPainter, QColor, QPen, QBrush, QPainterPath, QLinearGradient, QFontMetricsF,
                           QRadialGradient, QConicalGradient, QPixmap, QImage, QIcon, QFont, QCursor,
                           QGuiApplication,  QFontMetrics, QPolygonF)
from PySide6.QtWidgets import (QApplication, QWidget, QMenu, QInputDialog, QFileDialog,
                               QSystemTrayIcon, QDialog, QVBoxLayout,
                               QTextEdit, QPushButton, QHBoxLayout, QLabel,
                               QPlainTextEdit, QComboBox, QLineEdit, QProgressBar, QSizePolicy,
                               QWidgetAction)

# 打包成 exe 之后，__file__ 指向解压出来的临时目录，配置、素材、音色都必须落在 exe 旁边，
# 所以这两种运行方式的“家目录”要分开算
FROZEN = bool(getattr(sys, "frozen", False))
BASE = Path(sys.executable).resolve().parent if FROZEN else Path(__file__).resolve().parent

# exe 里自带的那套素材（形象库、图标、启动图）：第一次运行时从解包目录搬到 exe 旁边，
# 之后就一直用旁边这份——这样配置、换形象、攒语音包都落在 exe 目录，卸载删目录即可
if FROZEN:
    try:
        import shutil as _sh
        _MEI = Path(getattr(sys, "_MEIPASS", "") or "")
        for _n in ("assets_lib", "assets", "voice_pack", "voice_local"):
            _src = _MEI / _n
            _dst = BASE / _n
            if _src.is_dir() and not _dst.exists():
                _sh.copytree(_src, _dst)
        # 图标/启动图这几个单文件也搬过来：不搬的话 exe 旁边就没有头像，
        # 程序会退回去画那个「默认 LOGO」的占位笑脸
        for _f in ("icon_girl.png", "icon_girl.ico", "splash.png"):
            _src = _MEI / _f
            _dst = BASE / _f
            if _src.exists() and not _dst.exists():
                _sh.copy2(_src, _dst)
    except Exception:
        pass
# 「全功能版」安装包里带来的便携引擎（安装时联网装出来的那套），
# 有它 exe 也能跑本地大模型；没有就是纯净版
ENGINE_PY = BASE / "engine" / "python.exe"
ENGINE_PYW = BASE / "engine" / "pythonw.exe"
ASSETS = BASE / "assets"
CHAR_LIB = BASE / "assets_lib"      # 拖进来的形象都存这儿：assets_lib\<图片名>\
VOICE_DIR = BASE / "voice"
SAMPLE_DIR = BASE / "voice_samples"      # 主人声音样本（聊着聊着自动攒）
REF_WAV = SAMPLE_DIR / "master_ref.wav"  # 克隆用的参考音
REF_TXT = SAMPLE_DIR / "master_ref.txt"  # 参考音对应的文字
VOICES_DIR = BASE / "voices"             # 自己攒的克隆音色库：voices/<名字>/ref.wav
ENGINE_DIR = BASE / "models" / "F5-TTS"  # 克隆引擎的权重放这儿，有东西才算装好
CONFIG_PATH = BASE / "config.json"
# --slot 只认 girl（女娃），--pos left 决定初始站位
INSTANCE = {"slot": None, "pos": None}
SLOT_ASSETS = {"girl": "assets_girl"}
SLOT_TITLES = {"girl": "MOCO"}
SLOT_BINDS = {
    "girl": {"typing": (0x61, "小键盘1"), "angry": (0x62, "小键盘2"),
             "chat": (0x6E, "小键盘.")},
}
ASSETS.mkdir(exist_ok=True)
CHAR_LIB.mkdir(exist_ok=True)
VOICE_DIR.mkdir(exist_ok=True)
VOICES_DIR.mkdir(exist_ok=True)


_ENG_MOD_CACHE = {}


def _site_packages():
    """engine（便携 Python）的 site-packages 目录，没有就返回空列表"""
    out = []
    for sp in (BASE / "engine" / "Lib" / "site-packages",
               BASE / "engine" / "Lib",
               BASE / ".venv" / "Lib" / "site-packages"):
        try:
            if sp.exists():
                out.append(sp)
        except Exception:
            pass
    return out


def engine_has(mod):
    """engine（便携 Python）里到底有没有这个库——只看文件在不在，绝不起子进程。

    以前这里是 `subprocess.run([engine_python, "-c", "import f5_tts"])`，
    而 f5_tts 会顺带把 torch 整个加载进来（十几秒）。这个方法又被
    `_build_voice_menu()` 在 PetWindow.__init__ 里调用，结果就是
    「闪屏停在正在启动、窗口永远不出来」——比原来的问题还糟。"""
    if mod in _ENG_MOD_CACHE:
        return _ENG_MOD_CACHE[mod]
    ok = False
    if not FROZEN:
        try:
            import importlib.util
            ok = importlib.util.find_spec(mod) is not None
        except Exception:
            ok = False
    else:
        for sp in _site_packages():
            try:
                if (sp / mod).is_dir() or (sp / (mod + ".py")).exists():
                    ok = True
                    break
            except Exception:
                pass
    _ENG_MOD_CACHE[mod] = ok
    return ok


def _find_weights(*roots, depth=2):
    """在模型目录里找 .safetensors（判断 F5-TTS 权重有没有下好）。

    要点：
    - 绝不对 engine 根目录做 rglob：装完 torch / f5_tts 后是十几万个文件，
      一次深扫能把启动拖几十秒（窗口一直不出来）。
    - 但 HF 缓存的结构是 models--SWivid--F5-TTS/snapshots/<hash>/F5TTS_v1_Base/*.safetensors，
      在 3~4 层下面，只找两层会漏 —— 漏了就会误判成「没装」，于是每次说话都
      去"安装克隆引擎"，表现就是克隆一直用不了。所以对**小而窄**的目录
      （snapshots 里的每个版本目录、engine 的 models 目录）允许 rglob。
    """
    for r in roots:
        try:
            base = Path(r)
            if not base.is_dir():
                continue
            # 窄目录（权重只会几十个文件）直接深找
            narrow = []
            if base.name in ("models", "ckpts", "checkpoints", "ckpt", "F5TTS_v1_Base"):
                narrow.append(base)
            snap = base / "snapshots"
            if snap.is_dir():
                try:
                    narrow += [p for p in snap.iterdir() if p.is_dir()]
                except Exception:
                    pass
            found = False
            for d in narrow:
                try:
                    if any(d.rglob("*.safetensors")):
                        found = True
                        break
                except Exception:
                    pass
            if found:
                return True
            # 其余情况只在本身 + 下一两层找，绝不深扫
            lv = [base]
            for _ in range(max(1, depth)):
                nxt = []
                for d in lv:
                    try:
                        if any(d.glob("*.safetensors")):
                            return True
                        nxt += [p for p in d.iterdir() if p.is_dir()]
                    except Exception:
                        pass
                lv = nxt
        except Exception:
            pass
    return False


def engine_state():
    """克隆引擎（F5-TTS）的状态：ready=能用，pkg=权重有了但运行库缺，none=啥都没有"""
    has_pkg = engine_has("f5_tts")
    has_w = _find_weights(ENGINE_DIR, ENGINE_DIR / "models", ENGINE_DIR / "ckpts",
                          Path.home() / ".cache" / "huggingface" / "hub" / "models--SWivid--F5-TTS")
    if has_pkg and has_w:
        return "ready"
    if has_w:
        return "pkg"
    return "none"


def engine_ready():
    return engine_state() == "ready"


def list_clone_voices():
    """列出自己攒的克隆音色：[(名字, 参考音路径, 参考文字)]，按名字排"""
    out = []
    try:
        for d in sorted(VOICES_DIR.iterdir()):
            if not d.is_dir():
                continue
            w = d / "ref.wav"
            if not w.exists():
                continue
            t = d / "ref.txt"
            out.append((d.name, w, t.read_text(encoding="utf-8").strip() if t.exists() else ""))
    except Exception:
        pass
    return out

DEBUG_LOG = Path(tempfile.gettempdir()) / "pet_ask.log"
# 同一份日志再落一份 HTML（%TEMP%\MOCO_LOG.html）：双击就在浏览器里看，
# 不受记事本编码影响，中文、颜色、时间都不会乱。安装页的「打开运行日志」就打开它。
HTML_LOG = Path(tempfile.gettempdir()) / "MOCO_LOG.html"
_HTML_LINES = []
_HTML_LOCK = threading.Lock()
_HTML_LAST = [0.0]
_HTML_KEEP = 500            # 只留最近这么多行，文件不会越滚越大

_HTML_HEAD = """<!doctype html>
<html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>MOCO 运行日志</title>
<style>
:root{color-scheme:dark}
body{margin:0;padding:16px 20px 40px;background:#14161b;color:#d7dbe3;
 font:13px/1.7 "Cascadia Mono",Consolas,"Microsoft YaHei",monospace}
h1{font:600 15px/1.4 "Microsoft YaHei",sans-serif;color:#fff;margin:0 0 4px}
.hint{color:#7d8594;font-size:12px;margin-bottom:14px}
.log{border:1px solid #262a33;border-radius:8px;background:#181b21;padding:10px 12px}
.l{white-space:pre-wrap;word-break:break-all;padding:1px 0;border-bottom:1px solid #1e222a}
.t{color:#6f9bd1;margin-right:10px}
.e{color:#ff8a8a}
.end{color:#7d8594;margin-top:12px;font-size:12px}
</style></head><body>
<h1>MOCO 运行日志</h1>
<div class="hint">最近的启动与运行记录（最多 500 行，倒序最新在下面）· 文件位置 %TEMP%\\MOCO_LOG.html</div>
<div class="log">
"""

_HTML_TAIL = """</div>
<div class="end">=== 到底了 · 每次启动都会在上面加一段 ===</div>
<script>window.scrollTo(0,document.body.scrollHeight);</script>
</body></html>
"""


def _esc(s):
    return (str(s).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;"))


def _html_log_write(ts, line):
    """把一条日志同步进 HTML（节流 1 秒一次整文件重写，失败静默）"""
    try:
        with _HTML_LOCK:
            _HTML_LINES.append((ts, line))
            del _HTML_LINES[:-_HTML_KEEP]
            now = time.time()
            if now - _HTML_LAST[0] < 1.0 and len(_HTML_LINES) > 2:
                return
            _HTML_LAST[0] = now
            rows = []
            for t, s in _HTML_LINES:
                cls = "l e" if ("错" in s or "崩" in s or "失败" in s or "Error" in s or "error" in s) else "l"
                rows.append('<div class="%s"><span class="t">%s</span>%s</div>' % (cls, _esc(t), _esc(s)))
            txt = _HTML_HEAD + "\n".join(rows) + _HTML_TAIL
            tmp = HTML_LOG.with_suffix(".html.tmp")
            tmp.write_text(txt, encoding="utf-8")
            os.replace(tmp, HTML_LOG)
    except Exception:
        pass

ENABLE_WHISPER = True        # 语音听写优先用 faster-whisper（本地离线），失败自动回 SAPI

RUN_LOG = collections.deque(maxlen=120)   # 最近运行日志（代码雨那面墙就念这个）
_OLLAMA_LIST = {"t": 0.0, "v": []}        # ollama_list 的结果缓存：菜单一构建就会问，别每次都起子进程
RUN_FEED = None                           # 有人开了代码雨，就把日志喂给它（由 PetWindow 挂上）


def _dark_from_reg():
    """只看注册表：系统是不是深色主题（Qt 还没起来时用）"""
    try:
        import winreg
        k = winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                           r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize")
        v, _t = winreg.QueryValueEx(k, "AppsUseLightTheme")
        return not bool(v)
    except Exception:
        return False


def sys_is_dark():
    """系统主题是不是深色：先问 Qt，问不到再看注册表"""
    try:
        sh = QGuiApplication.styleHints()
        fn = getattr(sh, "colorScheme", None)
        if fn is not None:
            try:
                cs = fn()
                if cs == Qt.ColorScheme.Dark:
                    return True
                if cs == Qt.ColorScheme.Light:
                    return False
            except Exception:
                pass
    except Exception:
        pass
    return _dark_from_reg()


def feed_rain(text, prio=False):
    """任何地方想往代码墙吐字都走这里（prio=True 优先落地）"""
    f = RUN_FEED
    if f is None:
        return
    try:
        f(text, prio)
    except TypeError:
        try:
            f(text)
        except Exception:
            pass
    except Exception:
        pass


def dbg(*a):
    """打字提问这条链路的排查日志：%TEMP%\\pet_ask.log（同时落一份 MOCO_LOG.html）"""
    try:
        line = " ".join(str(x) for x in a)
        RUN_LOG.append(line)
        feed_rain(line)
        st = time.strftime("%m-%d %H:%M:%S")
        with open(DEBUG_LOG, "a", encoding="utf-8") as f:
            f.write(st + " " + line + "\n")
        _html_log_write(st, line)
    except Exception:
        pass


class ThinkFeed:
    """把大模型想事/说话的字，一句一句往绿色代码墙上送。

    模型是一个字一个字往外崩的，直接喂墙会糊成一片；这里按标点切开，
    一句一片落下去。会思考的模型（glm-4.5-flash、deepseek-r1 等）把
    思考（reasoning）滚上墙；不会思考的（qwen2.5、glm-4-flash）就把它
    边生成边吐出来的正文滚上去——总之墙上得一直有字在动。
    """

    WIDTH = 40                       # 一行最多这么多字，超了就硬切（墙不宽）
    SEPS = ("\n", "。", "！", "？", "；", "：", "，", "、", ",", ".", ";")
    SAY_MAX = 6                      # 没思考的模型：正文最多上墙这么多行，别把墙刷爆

    def __init__(self, width=WIDTH):
        self.width = width
        self.buf = ""
        self.n = 0
        self.mode = "think"          # 当前滚的是思考还是正文
        self.saw_think = False       # 这个模型会不会吐思考
        self.say_lines = 0

    def _emit(self, line):
        line = (line or "").strip()
        if not line:
            return
        self.n += 1
        body = line
        if len(line) < 110:
            # 一句话太短，落到墙上就稀稀拉拉几个字；重复几遍铺满，才有「在跑」的样子
            rep = max(1, min(4, (110 + len(line) - 1) // max(1, len(line))))
            if rep > 1:
                body = "·".join([line] * rep)
        if self.mode == "think":
            feed_rain("思考> " + body, prio=True)
        else:
            self.say_lines += 1
            feed_rain("说> " + body, prio=True)

    def feed(self, kind, text):
        """kind: "think" 思考增量 / "say" 正文增量"""
        text = str(text or "")
        if not text:
            return
        if kind == "think":
            if not self.saw_think:
                self.saw_think = True
                self.mode = "think"
                self.buf = ""
                feed_rain("== 模型开始思考 ==", prio=True)
        elif kind == "say":
            if self.saw_think:
                return               # 有思考就不重复贴正文（聊天窗里已经有了）
            if self.say_lines >= self.SAY_MAX:
                return
            if self.mode != "say":
                self.mode = "say"
                self.buf = ""
                feed_rain("== 模型开始作答 ==", prio=True)
        else:
            return
        self.buf += text.replace("\r", "")
        while True:
            cut = -1
            for sep in self.SEPS:
                j = self.buf.find(sep)
                if j >= 0 and (cut < 0 or j < cut):
                    cut = j
            if cut < 0 and len(self.buf) >= self.width:
                cut = self.width - 1
            if cut < 0:
                break
            line, self.buf = self.buf[:cut + 1], self.buf[cut + 1:]
            self._emit(line)

    def done(self):
        if self.buf.strip():
            self._emit(self.buf)
        self.buf = ""
        if self.saw_think:
            feed_rain("== 思考结束，共 %d 行 ==" % self.n, prio=True)




def looks_pinyin(t):
    """像是"拼音还没选字"：全是字母/空格，没有汉字"""
    t = (t or "").strip()
    if not t or re.search(r"[\u4e00-\u9fff]", t):
        return False
    return bool(re.fullmatch(r"[a-zA-Z0-9 '’\-]+", t)) and len(re.sub(r"[0-9'’\- ]", "", t)) >= 4


def read_focus_text():
    """当场读一次焦点输入框（UIA 每个线程要自己初始化），读不到返回空串"""
    try:
        import typing_watch as tw
        if tw.auto is None:
            return ""
        for fn in (lambda: tw.auto.InitializeUIAutomationInCurrentThread(),
                   lambda: tw.auto.SetGlobalSearchTimeout(0.4)):
            try:
                fn()
            except Exception:
                pass
        _ctrl, t = tw.TextWatcher(lambda s: None)._peek()
        return t or ""
    except Exception as e:
        dbg("read_focus_text 失败: %r" % (e,))
        return ""


def _clip_set_text(t):
    """把文本写回剪贴板（后台线程可用，走 ctypes，不碰 Qt）"""
    try:
        u32 = ctypes.windll.user32
        k32 = ctypes.windll.kernel32
        u32.OpenClipboard.argtypes = [ctypes.c_void_p]
        u32.OpenClipboard.restype = ctypes.c_int
        u32.EmptyClipboard.restype = ctypes.c_int
        u32.SetClipboardData.argtypes = [ctypes.c_uint, ctypes.c_void_p]
        u32.SetClipboardData.restype = ctypes.c_void_p
        k32.GlobalAlloc.argtypes = [ctypes.c_uint, ctypes.c_size_t]
        k32.GlobalAlloc.restype = ctypes.c_void_p
        k32.GlobalLock.argtypes = [ctypes.c_void_p]
        k32.GlobalLock.restype = ctypes.c_void_p
        k32.GlobalUnlock.argtypes = [ctypes.c_void_p]
        opened = False
        for _ in range(6):
            if u32.OpenClipboard(None):
                opened = True
                break
            time.sleep(0.05)                 # 剪贴板被别的程序占着，等一下
        if not opened:
            return False
        try:
            data = (t or "").encode("utf-16-le") + b"\x00\x00"
            u32.EmptyClipboard()
            h = k32.GlobalAlloc(0x0002, len(data))       # GMEM_MOVEABLE
            if not h:
                return False
            p = k32.GlobalLock(h)
            if not p:
                return False
            ctypes.memmove(p, data, len(data))
            k32.GlobalUnlock(h)
            return bool(u32.SetClipboardData(13, h))     # CF_UNICODETEXT
        finally:
            u32.CloseClipboard()
    except Exception as e:
        dbg("写剪贴板失败: %r" % (e,))
        return False


def grab_focus_text_by_copy(timeout=0.7):
    """很多输入框（微信、浏览器、游戏内）UIA 读不到字：直接全选复制一次拿到原文。
    读完把剪贴板还原、把选区取消（光标移到末尾），尽量不打扰主人。"""
    before = _clip_text_safe()
    u = ctypes.windll.user32
    VK_CTRL, VK_A, VK_C, VK_RIGHT = 0x11, 0x41, 0x43, 0x27

    def tap(vk, ctrl=False):
        if ctrl:
            u.keybd_event(VK_CTRL, 0, 0, 0)
        u.keybd_event(vk, 0, 0, 0)
        u.keybd_event(vk, 0, 2, 0)
        if ctrl:
            u.keybd_event(VK_CTRL, 0, 2, 0)

    got = ""
    try:
        _clip_set_text("")                 # 清空便于判断到底复制到没有
        tap(VK_A, True)                    # 全选
        time.sleep(0.06)
        tap(VK_C, True)                    # 复制
        t0 = time.time()
        while time.time() - t0 < timeout:
            got = _clip_text_safe()
            if got:
                break
            time.sleep(0.05)
    except Exception as e:
        dbg("抓输入框失败: %r" % (e,))
    finally:
        try:
            tap(VK_RIGHT)                  # 取消选中，不会改动正文
        except Exception:
            pass
        try:
            _clip_set_text(before)         # 还原主人原来的剪贴板
        except Exception:
            pass
    dbg("grab 输入框 -> %r" % ((got or "")[:40],))
    return got or ""


def prune_voice_cache(keep=12):
    """每句朗读都会在 voice/ 里留一个音频；启动时只留最近几个，免得越攒越大"""
    try:
        files = sorted(VOICE_DIR.glob("tts_*"), key=lambda f: f.stat().st_mtime, reverse=True)
        for f in files[keep:]:
            try:
                f.unlink()
            except OSError:
                pass
    except Exception:
        pass


def setup_instance(argv):
    """解析 --slot / --assets / --pos，切换本进程使用的配置与素材目录"""
    global ASSETS, CONFIG_PATH
    slot = assets_dir = pos = None
    i = 0
    while i < len(argv):
        a = argv[i]
        if a in ("--slot", "--assets", "--pos") and i + 1 < len(argv):
            val = argv[i + 1]
            if a == "--slot":
                slot = val
            elif a == "--assets":
                assets_dir = val
            else:
                pos = val
            i += 2
        else:
            i += 1
    if slot in (None, "boy"):         # 只保留女娃：不带参数或旧脚本传 boy，都照女娃起
        slot = "girl"
    INSTANCE["slot"], INSTANCE["pos"] = slot, pos
    if slot:
        CONFIG_PATH = BASE / f"config_{slot}.json"
    if assets_dir:
        p = Path(assets_dir)
        ASSETS = p if p.is_absolute() else BASE / p
        ASSETS.mkdir(parents=True, exist_ok=True)
    elif slot and slot in SLOT_ASSETS:
        p = BASE / SLOT_ASSETS[slot]
        if p.exists():
            ASSETS = p
    return slot

# ==================== 多语言：中文 / English ====================
# 默认中文。英文只换「界面上看得见的字」，内部逻辑、模型提示词、配置键名都不动。
# 设计成查表：键 = 菜单里原有的中文，一字不差才命中；查不到就原样显示中文，
# 所以漏译的最坏结果也只是那一项仍是中文，不会出现空白菜单或报错。
LANG = {"v": "zh"}          # 运行期语言：zh / hant / en / ja / ko


def lang_get():
    return LANG.get("v") or "zh"


def lang_set(code, cfg=None):
    """切语言：写内存 + 写配置。菜单是右键现建的，切完下次右键就是新语言。"""
    code = str(code or "zh").lower()
    if code.startswith("en"):
        code = "en"
    elif code in ("hant", "tw", "zh-tw", "zh_hant"):
        code = "hant"
    elif code.startswith("ja"):
        code = "ja"
    elif code.startswith("ko"):
        code = "ko"
    else:
        code = "zh"
    LANG["v"] = code
    if isinstance(cfg, dict):
        cfg["lang"] = code
        try:
            save_cfg(cfg)
        except Exception:
            pass
    return code


# ---- 繁体中文 ----
# 繁体不另写一张 1000 行的对照表：菜单/提示是逐条拼出来的，漏一条就露出简体。
# 这里改成「运行时逐句转繁体」——opencc 在就精确转（带词形，如 设定/设定→設定），
# 没装 opencc 就用内置常用字表兜底，保证菜单里不会整片空白。
_CC = {"obj": None, "tried": False}
_HANT_FALLBACK = {
    "语": "語", "设": "設", "置": "置", "声": "聲", "音": "音", "与": "與", "口": "口",
    "型": "型", "敲": "敲", "键": "鍵", "图": "圖", "片": "片", "桌": "桌", "面": "面",
    "鼠": "鼠", "标": "標", "网": "網", "络": "絡", "这": "這", "个": "個", "为": "為",
    "说": "說", "话": "話", "读": "讀", "选": "選", "中": "中", "文": "文", "字": "字",
    "缓": "緩", "存": "存", "记": "記", "录": "錄", "长": "長", "短": "短", "时": "時",
    "间": "間", "开": "開", "关": "關", "动": "動", "作": "作", "快": "快", "捷": "捷",
    "对": "對", "聊": "聊", "天": "天", "助": "助", "手": "手", "启": "啟", "系": "系",
    "统": "統", "环": "環", "境": "境", "模": "模", "退": "退", "出": "出", "换": "換",
    "形": "形", "象": "象", "外": "外", "观": "觀", "调": "調", "整": "整", "条": "條",
    "灵": "靈", "敏": "敏", "度": "度", "框": "框", "点": "點", "抬": "抬", "幅": "幅",
    "飘": "飄", "跟": "跟", "随": "隨", "真": "真", "实": "實", "冒": "冒", "符": "符",
    "别": "別", "变": "變", "成": "成", "音": "音", "乐": "樂", "琴": "琴", "钢": "鋼",
    "高": "高", "低": "低", "默": "默", "认": "認", "已": "已", "未": "未", "装": "裝",
    "好": "好", "缺": "缺", "下": "下", "载": "載", "约": "約", "这": "這", "里": "裡",
    "复": "複", "制": "製", "删": "刪", "掉": "掉", "某": "某", "名": "名", "重": "重",
    "命": "命", "打": "打", "资": "資", "料": "料", "夹": "夾", "现": "現", "场": "場",
    "段": "段", "照": "照", "着": "著", "念": "念", "秒": "秒", "样": "樣", "本": "本",
    "清": "清", "空": "空", "我": "我", "的": "的", "参": "參", "考": "考", "用": "用",
    "质": "質", "量": "量", "视": "視", "频": "頻", "播": "播", "放": "放", "剪": "剪",
    "贴": "貼", "板": "板", "朗": "朗", "入": "入", "时": "時", "嘴": "嘴", "巴": "巴",
    "手": "手", "双": "雙", "自": "自", "检": "檢", "试": "試", "看": "看", "眼": "眼",
    "温": "溫", "计": "計", "挂": "掛", "角": "角", "上": "上", "绿": "綠", "色": "色",
    "代": "代", "码": "碼", "墙": "牆", "身": "身", "后": "後", "模": "模", "思": "思",
    "想": "想", "法": "法", "滚": "滾", "到": "到", "位": "位", "锁": "鎖", "定": "定",
    "透": "透", "明": "明", "度": "度", "最": "最", "层": "層", "保": "保", "持": "持",
    "启": "啟", "热": "熱", "释": "釋", "放": "放", "内": "內", "存": "存", "连": "連",
    "关": "關", "闭": "閉", "查": "查", "诊": "診", "断": "斷", "安": "安", "跳": "跳",
    "过": "過", "正": "正", "在": "在", "就": "就", "绪": "緒", "识": "識", "别": "別",
    "镜": "鏡", "像": "像", "里": "裡", "外": "外", "指": "指", "向": "向", "哪": "哪",
    "当": "當", "前": "前", "状": "狀", "态": "態", "队": "隊", "列": "列", "待": "待",
    "答": "答", "条": "條", "盯": "盯", "窗": "窗", "改": "改", "动": "動", "签": "簽",
    "名": "名", "署": "署", "末": "末", "尾": "尾", "加": "加", "次": "次", "多": "多",
    "久": "久", "秒": "秒", "键": "鍵", "盘": "盤", "机": "機", "端": "端", "云": "雲",
    "稳": "穩", "健": "健", "沉": "沉", "东": "東", "北": "北", "女": "女", "男": "男",
    "温": "溫", "柔": "柔", "少": "少", "年": "年", "自": "自", "然": "然", "神": "神",
    "请": "請", "输": "輸", "号": "號", "码": "碼", "填": "填", "写": "寫", "智": "智",
    "谱": "譜", "硅": "矽", "基": "基", "流": "流", "火": "火", "山": "山", "方": "方",
    "舟": "舟", "阿": "阿", "里": "里", "腾": "騰", "讯": "訊", "混": "混", "元": "元",
    "免": "免", "费": "費", "额": "額", "注": "註", "册": "冊", "拿": "拿", "网": "網",
    "址": "址", "接": "接", "口": "口", "地": "地", "址": "址", "测": "測", "试": "試",
    "连": "連", "接": "接", "清": "清", "除": "除", "忆": "憶", "手": "手", "动": "動",
    "运": "運", "行": "行", "步": "步", "骤": "驟", "先": "先", "再": "再", "次": "次",
}


def _s2t(s):
    """简体 -> 繁体。opencc 优先，失败退回常用字表；绝不抛异常、绝不返回空串。"""
    if not s:
        return s
    if not _CC["tried"]:
        _CC["tried"] = True
        try:
            from opencc import OpenCC
            # s2twp = 台湾用词（设置→設定、软件→軟體、窗口→視窗）；没有就退 s2tw / s2t
            for _cfg in ("s2twp", "s2tw", "s2t"):
                try:
                    _CC["obj"] = OpenCC(_cfg)
                    break
                except Exception:
                    _CC["obj"] = None
        except Exception:
            _CC["obj"] = None
    obj = _CC["obj"]
    if obj is not None:
        try:
            return obj.convert(s)
        except Exception:
            pass
    return "".join(_HANT_FALLBACK.get(c, c) for c in s)


# 整句对照
LANG_EN = {
    # ---- 一级 ----
    "打个招呼（试口型）": "Say hi (test lip sync)",
    "朗读": "Read aloud",
    "还原菜单顺序（拖动排过的话）": "Reset menu order (undo your drag sorting)",
    "AI聊天窗（小键盘.）": "AI chat window (Numpad .)",
    "声音与口型": "Voice & lip sync",
    "形象与外观": "Appearance",
    "AI 对话": "AI chat",
    "版本 v%s": "Version v%s",
    "AI剪切板": "AI clipboard",
    "打开目录": "Open folder",
    "剪贴板外语自动翻译": "Auto-translate foreign clipboard text",
    "划词翻译（选中停1秒自动翻）": "Select-to-translate (1s)",
    "翻译结果直接念出来（不弹窗）": "Speak the translation (no popup)",
    "剪贴板同语种：念出来就发给 AI": "Same-language clipboard: read it aloud and ask AI right away",
        "翻译剪贴板（现在就翻）": "Translate clipboard now",
    "聊天助手": "Chat assistant",
    "设置": "Settings",
        "关着（内存显存已放掉）": "Off (RAM/VRAM released)",
        "OLLAMA 开着": "OLLAMA on",
        "本地大脑开着": "Local brain on",
        "关掉并清显存": "Turn off & free VRAM",
        "打开": "Turn on",
        "现在的形象": "current look",
        "现在：%s\n往上扳：%s\n本地：%s｜OLLAMA：%s": "Now: %s\nFlip up: %s\nLocal: %s | OLLAMA: %s",
        "%s（一共 %d 个造型）\n点中间旁边那两张小图：换上一个／下一个造型\n停在图上滚滚轮：这张放大看特写（现在 %d%%）\n按住中间那张左右拖：整张菜单跟着手走\n点这张图左下角的小文件夹：直接开形象目录（%d 个造型都在这儿）": "%s (%d looks in total)\nClick the two small shots beside the middle: previous / next look\nWheel over a shot: zoom that one (now %d%%)\nDrag the middle shot left/right: the whole menu follows your hand\nClick its bottom-left folder: open the looks folder (all %d live there)",
        "；，最好重录一遍（已存的也能用，但没那么像）": "; better record it again (the saved one still works, just less alike)",
        "它现在叫「%s」——点一下这里直接打字改名，回车就存（Esc 不改）": "It's called “%s” — click here, type a new name, Enter saves (Esc keeps it)",
        "它现在叫「%s」——点一下就能改名": "It's called “%s” — click to rename",
        "自测包（v%s 同版本，文件名 MOCOAI_v%s%s.exe）：点一下去下它，装完版本号不变，专门用来验更新链路": "Test build (same v%s, file MOCOAI_v%s%s.exe): click to download — the version stays the same, it exists to verify the update path",
        "点一下展开「%s」": "Click to expand “%s”",
        "左半 本地（本机大脑 Qwen%s）：%s；右半 OLLAMA（%s）：%s。两半各点各的、互不干扰；同一时刻 11434 端口只放得下一个，起一个会顶掉另一个": "Left Local (on-device Qwen%s): %s; right OLLAMA (%s): %s. Each side toggles independently; port 11434 holds only one at a time — starting one kicks the other out",
        "再点一下才真的%s联网（2 秒多内有效；不点就自动收回）": "Click once more to really switch %s the network (valid for about 2 s; otherwise it retracts)",
        "现在：%s。开/关都要点两下（防误触）": "Now: %s. On/off both need two clicks (anti-mistouch)",
        "跟随系统": "Follow system",
        "磨砂玻璃": "Frosted glass",
        "墨夜": "Ink night",
        "深海": "Deep sea",
        "极光": "Aurora",
        "樱粉": "Sakura pink",
        "琥珀": "Amber",
        "青玉": "Jade",
        "碳纤维": "Carbon fiber",
        "暮光": "Twilight",
        "霓虹": "Neon",
        "绿码幕墙": "Code rain wall",
        "雪花": "Snowflakes",
        "梅花": "Plum blossoms",
        "樱花": "Cherry blossoms",
        "银杏": "Ginkgo leaves",
        "炉火飞星": "Hearth sparks",
        "孔明灯": "Sky lanterns",
        "萤火": "Fireflies",
        "流星": "Meteors",
        "雾凇冰晶": "Frost crystals",
        "细雨": "Drizzle",
        "不用背景墙": "No wall",
        "背景墙：%s": "Wall: %s",
        "菜单皮肤：%s": "Menu skin: %s",
        "%s：%s\n只有一个，没得选": "%s: %s\nOnly one — nothing to switch",
        "无": "none",
        "：无": ": none",
        "%s：%s（点 ◁ ▷ 换，共 %d 个）": "%s: %s (click ◁ ▷ to switch, %d total)",
        "\n这一路现在没在用（点这一栏切过去）": "\nThis route isn't in use (click this bar to switch)",
        "\n这一栏现在是断的（本地没加载 / 云端没网或没填 Key）": "\nThis bar is disconnected (local not loaded / cloud offline or no key)",
        "\n这一路没通（没加载 / 没网）": "\nThis route isn't ready (not loaded / no network)",
        "点这一栏：填 / 换云端 Key": "Click this bar: fill / change the cloud API key",
        "删掉勾选的模型权重，腾磁盘；以后能重新下": "Delete ticked model weights to free disk; you can re-download later",
        "面板装不上时用这个：直接运行安装目录里的「一键安装依赖.bat」": "If the panel can't install, use this: run \"一键安装依赖.bat\" from the install folder",
        "点「检测」时顺手测：各下载源通不通、通得有多快（拿 PyPI 源下 ~0.5 MB 估算）": "Check also measures each source: reachable or not, and how fast (~0.5 MB from PyPI)",
        "只给「装依赖 / 下模型」用的联网开关，默认开。\n它独立于主程序那颗「联网」灯：主程序断网也能在这儿装；\n这个关掉，面板就一律不下载（其它功能照旧按主程序那颗灯走）。": "Network switch for install-deps / download-models only, on by default.\nIndependent of the main app's network lamp: you can install here even when the app is offline;\nTurn this off and the panel downloads nothing (other features still follow the main lamp).",
        "安装/检测日志会在这里滚动…": "Install / check log scrolls here…",
        "面板是一条命令跑到底，网络一抖就容易断。\n最稳的办法：双击安装目录里的「一键安装依赖.bat」，卡在哪一步黑窗口会写清楚。\n\n文件就在：\n%s": "The panel runs one long command, so any network hiccup breaks it.\nMost reliable: double-click \"一键安装依赖.bat\" in the install folder — the console shows where it stops.\n\nThe file is here:\n%s",
        "现在帮我运行它": "Run it for me now",
        "打开安装目录": "Open install folder",
        "我自己来": "I'll do it myself",
        "这个安装包里没有「一键安装依赖.bat」。\n\n两个办法：\n1) 重新装一次新版安装包（带 bat 的那个）；\n2) 或者就在这个面板里点「安装勾选」，一项一项装。": "This package has no \"一键安装依赖.bat\".\n\nTwo options:\n1) Reinstall the newer package (the one that includes the bat);\n2) Or tick items in this panel and install them one by one.",
        "会打开一个黑窗口跑「一键安装依赖.bat」：\n展开便携 Python → 装 pip → 按清单装 100 多个包。\n\n黑窗口里会一步步写进度，装完按任意键关闭；中途别关它。\n\n继续吗？": "This opens a console running \"一键安装依赖.bat\":\nunpack portable Python → install pip → install 100+ packages from the list.\n\nThe console shows progress step by step; press any key when it finishes — don't close it early.\n\nContinue?",
        "没能展开便携 Python，装不了东西。\n\n检查两处：\n· 安装目录里有没有 runtime\\python-embed.zip\n· 杀毒软件有没有拦（第一次运行常被拦）": "Couldn't unpack portable Python, so nothing can be installed.\n\nCheck two things:\n· Does runtime\\python-embed.zip exist in the install folder\n· Is antivirus blocking it (common on the first run)",
        "关掉之后，这个面板里的「安装勾选」「一键装运行库」「下载模型」都不会联网，一律装不上。\n\n它只影响本面板，不影响主程序那颗「联网」灯。\n\n确定关掉吗？": "Once off, Install ticked / Install runtime / Download models in this panel won't go online and nothing will install.\n\nIt affects only this panel, not the main app's network lamp.\n\nTurn it off?",
        "「依赖联网」现在是关的，装不了任何东西。\n\n要不要先打开它？": "Dependency network is off, so nothing can be installed.\n\nTurn it on first?",
        "\n预计占用磁盘：%s": "\nDisk needed: %s",
        "即将开始：%s%s\n\n装的过程中程序要一直联网下载、解包，可能很久（torch 一项就有 2.5 GB）。\n请别关掉这个面板、也别退出桌宠——中途断开会留下装一半的环境，下次还得重来。\n\n现在开始吗？": "About to start: %s%s\n\nDuring install the app keeps downloading and unpacking, possibly for a long time (torch alone is 2.5 GB).\nPlease don't close this panel or quit the pet — interrupting leaves a half-installed environment and you'd start over.\n\nStart now?",
        "依赖 / 模型还在装，现在关掉会中断，可能留下装一半的文件。\n\n要中断并关闭吗？": "Dependencies / models are still installing; closing now interrupts it and may leave half-written files.\n\nInterrupt and close?",
        "先测联通性…（PyPI / torch / 模型镜像 / Ollama 同时敲）": "Testing connectivity first… (PyPI / torch / model mirror / Ollama at once)",
        "没运行": "Not run",
        "已打开一键安装窗口（黑窗口里看进度）": "One-click install window opened (watch the console)",
        "启动失败：%s": "Failed to start: %s",
        "还有任务在跑，先点「停止」": "A task is still running — click Stop first",
        "已打开一键安装窗口": "One-click install window opened",
        "启动失败，见下面日志": "Failed to start — see the log below",
        "第一次装：正在准备下载环境…": "First install: preparing the download environment…",
        "先在【模型 · 权重】里勾上要删的（运行库不在这儿删）": "Tick what to delete under Models · Weights (runtime isn't removed here)",
        "没删": "Nothing deleted",
        "删了 %d 个，释放约 %.1f GB%s": "Deleted %d, freed about %.1f GB%s",
        "依赖联网还是开着的": "Dependency network is still on",
        "依赖联网已打开": "Dependency network on",
        "依赖联网已关闭（要装东西先点开它）": "Dependency network off (turn it on to install)",
        "已取消": "Cancelled",
        "下载环境没准备好，装不了": "Download env isn't ready — can't install",
        "开始安装 %d 项…": "Installing %d items…",
        "已停止": "Stopped",
        "（小门关）": "(door off)",
        "检测完了": "Check done",
        "还没展开（装的时候会自动展开，也能点这里补）": "Not unpacked yet (unpacks itself on install; you can also fix it here)",
        "python 起不来：%s": "python won't start: %s",
        "未知": "unknown",
        "Python %s 在，但没有 pip（点安装补上）": "Python %s present but pip missing (click install)",
        "torch 起不来：%s": "torch won't start: %s",
        "还没装 torch（点安装，约 2.5GB）": "torch not installed yet (install, ~2.5 GB)",
        "torch %s（CUDA 可用 %s）": "torch %s (CUDA available: %s)",
        "torch %s 能跑；CUDA 没用上（纯 CPU，慢些，想修点安装）": "torch %s works; CUDA unused (CPU only, slower - click install to fix)",
        "torch %s 能跑；CUDA 没用上（纯 CPU，慢些）": "torch %s works; CUDA unused (CPU only, slower)",
        "语音读写 %s": "Audio I/O %s",
        "缺 torchaudio / soundfile": "missing torchaudio / soundfile",
        "全部依赖 已装齐（和源码版一致）": "All deps installed (same as source build)",
        "主要依赖齐了（少 %d 个附属包：%s）": "Main deps ready (%d extra packages missing: %s)",
        "还差关键 %d 项：%s（点安装补）": "%d key items missing: %s (click install)",
        "F5-TTS 运行库 可用（声音克隆就绪）": "F5-TTS runtime available (voice cloning ready)",
        "F5-TTS 已装（自检提示：%s）": "F5-TTS installed (self-check: %s)",
        "F5-TTS 运行库 已装": "F5-TTS runtime installed",
        "F5-TTS 还没装（点安装，会照源码版装齐）": "F5-TTS not installed (install; matches the source build)",
        "语音识别库 %s": "Speech recognition lib %s",
        "已装": "installed",
        "未装": "not installed",
        "界面库 PySide6 已内置（exe 自带，不用装）": "PySide6 UI lib built in (bundled with the exe)",
        "界面库 PySide6 %s": "PySide6 UI lib %s",
        "F5-TTS 权重 %.0f MB": "F5-TTS weights %.0f MB",
        "F5-TTS 权重没下（约 1.3GB）": "F5-TTS weights not downloaded (~1.3 GB)",
        "%s 没下完（%.1f GB）": "%s not fully downloaded (%.1f GB)",
        "还没装 ollama（点安装，约 700MB；7B/14B/32B 全靠它跑）": "ollama not installed (install, ~700 MB; 7B/14B/32B need it)",
        "ollama 就绪%s（服务在跑 11434）": "ollama ready%s (service on 11434)",
        "ollama 装了%s；服务没起（点安装会帮你起）": "ollama installed%s; service not up (install starts it)",
        "%s 没下（这台还没装 ollama，点安装会先装它）": "%s not downloaded (no ollama here; install it first)",
        "%s 已有（ollama %s）": "%s present (ollama %s)",
        "%s 没下（约 %.0f GB）": "%s not downloaded (~%.0f GB)",
        "这几项没装上": "Some items failed",
        "面板里有 %d 项没装成功：\n\n· %s": "%d items failed to install:\n\n· %s",
        "没找到备用脚本": "Fallback script not found",
        "确认运行一键安装脚本": "Run the one-click install script?",
        "下载环境没准备好": "Download env not ready",
        "确定删掉这些权重吗？\n\n%s\n\n合计约 %.1f GB，删了以后要用得重新下。": "Delete these weights?\n\n%s\n\nAbout %.1f GB total; you'd need to re-download later.",
        "关掉依赖联网？": "Turn dependency network off?",
        "依赖联网是关的": "Dependency network is off",
        "确认开始安装": "Start installing?",
        "正在安装": "Installing",
        "一键装运行库（整套环境依赖，含 torch 约 2.5 GB）": "Install runtime (full env deps, incl. torch ~2.5 GB)",
        "约 6 GB": "~6 GB",
        "点一下按钮，再按下你想用的键（Esc 放弃这次录入）。\n建议用小键盘数字或 F 键，免得和日常打字抢键。": "Click a button, then press the key you want (Esc cancels).\nNumpad digits or F-keys are best so they don't fight with typing.",
        "这个形象里没有 character.png": "This character has no character.png",
        "① 把红框拖到嘴上（拖框内=移动，拖右下黄角=改大小，滚轮=缩放）\n② 点空白处，整框直接挪到那儿\n③ 满意了按「保存并生效」": "① Drag the red box onto the mouth (inside = move, yellow corner = resize, wheel = zoom)\n② Click empty space to move the whole box there\n③ Press “Save & apply” when happy",
        "框中心 %.1f%% , %.1f%%　大小 %.1f%% × %.1f%%": "Box center %.1f%%, %.1f%%  size %.1f%% × %.1f%%",
        "自动找嘴失败：%s": "Auto mouth detection failed: %s",
        "没认出脸/嘴，手动拖框吧": "Couldn't find face/mouth — drag the box yourself",
        "没保存成：%s": "Save failed: %s",
        "请按键…": "Press a key…",
        "拖动排序提示": "Drag-to-reorder hint",
        "缩放提示": "Resize hint",
        "改键位": "Change keys",
        "点一下按钮，再按下你想用的键（Esc 放弃这次录入）。\n": "Click a button, then press the key you want (Esc cancels).\n",
        "保存": "Save",
        "对方：": "Them: ",
        "自动回复这个窗口": "Auto-reply this window",
        "忽略": "Ignore",
        "框住嘴巴": "Box the mouth",
        "重来": "Redo",
        "确定": "OK",
        "点一下位置": "Click a spot",
        "温度计用法": "How the thermometer works",
        "联网 / 本地": "Online / Local",
        "占用（GPU/显存/内存）": "Usage (GPU / VRAM / RAM)",
        "AI聊天窗": "AI chat window",
        "萌宠大小": "Pet size",
        "萌宠大小 %d%%%s　拖完双击关掉": "Pet size %d%%%s — double-click to close",
        "菜单透明度": "Menu opacity",
        "菜单透明度 %d%%%s　拖完双击关掉": "Menu opacity %d%%%s — double-click to close",
        "语速": "Speech rate",
        "语速 %s%s　拖完双击关掉": "Speech rate %s%s — double-click to close",
        "现场录一段（照着念）": "Record a sample (read along)",
        "录好了（人声 %.1f 秒%s）": "Recorded (voice %.1f s%s)",
        "更新": "Update",
        "自己下没成功：%s": "Self-download failed: %s",
        "装 v%s": "Install v%s",
        "v%s 的安装包下好了。": "The v%s package is downloaded.",
        "语速（现在 %s，拖滑块调）…": "Speech rate (now %s, drag to change)…",
        "剪贴板外语自动翻译": "Auto-translate foreign clipboard text",
        "翻译剪贴板（现在就翻）": "Translate clipboard (now)",
        "划词翻译（选中停1秒自动翻）": "Selection translate (auto after 1 s)",
        "翻译结果直接念出来（不弹窗）": "Speak the translation (no window)",
        "剪贴板同语种：念出来就发给 AI": "Same-language clipboard: read, then send to AI",
        "回复末尾加「--%s」": "Append “--%s” to replies",
        "待答队列 %d 条": "%d waiting",
        "还原菜单顺序（拖动排过的话）": "Reset menu order",
        "云端要联网": "The cloud needs network",
        "现在「联网」是关着的，云端用不上。": "Network is currently off, so the cloud can't be used.",
        "🗣 用我的声音（样本 %.0f 秒）": "🗣 Use my voice (sample %.0f s)",
        "＋ 空位 %d（复制声音后填进来）": "＋ Empty slot %d (fill it after duplicating)",
        "💾 把官方音色存到本地（断网也能念，现有 %d/%d）": "💾 Save official voices locally (%d/%d done)",
        "💾 把 5 个官方音色存到本地（断网也能念，现有 %d/5）": "💾 Save the 5 official voices locally (%d/5 now)",
        # ---- 五语言朗读 ----
        "开": "On",
        "关": "Off",
        "简中": "Simplified Chinese",
        "繁體": "Traditional Chinese",
        "日本語": "Japanese",
        "한국어": "Korean",
        "🌐 自动跟语言换嗓子（现在：%s）": "🌐 Voice follows the language (%s)",
        "开：念中文用中文嗓子、念英文用英文嗓子；关：一直用下面选中的那个":
            "On: Chinese text uses a Chinese voice, English a English one. Off: keep the voice picked below.",
        "自动跟语言：%s": "Voice follows language: %s",
        "自动·": "Auto · ",
        "克隆·": "Clone · ",
        "音色已切换": "Voice switched",
        "未设置": "Not set",
        "女声·温柔": "female · gentle",
        "男声·自然": "male · natural",
        "女声·少女": "female · youthful",
        "男声·沉稳": "male · steady",
        "女声·东北": "female · northeastern",
        "女声·台湾": "female · Taiwan",
        "男声·台湾": "male · Taiwan",
        "女声·美国": "female · US",
        "男声·美国": "male · US",
        "男声·英国": "male · UK",
        "女声": "female",
        "男声": "male",
        "晓晓": "Xiaoxiao",
        "云希": "Yunxi",
        "晓伊": "Xiaoyi",
        "云健": "Yunjian",
        "辽宁小北": "Liaoning Xiaobei",
        "曉臻": "HsiaoChen",
        "雲哲": "YunJhe",
        "曉雨": "HsiaoYu",
        "七海": "Nanami",
        "圭太": "Keita",
        "善熙": "SunHi",
        "仁俊": "InJoon",
        "翻译": "Translate",
        "原文": "Source",
        "译文": "Translation",
        "重新翻译": "Translate again",
        "复制译文": "Copy translation",
        "翻译中…": "Translating…",
        "原文（%s）": "Source (%s)",
        "译文（%s）": "Translation (%s)",
        "译文已复制": "Translation copied",
        "没翻出来：%s": "Translation failed: %s",
        "正在打开本地大模型（约 10～20 秒），起来后自动翻…": "Starting the local model (about 10–20 s), it will translate when ready…",
        "我的声音": "My voice",
        "名字": "Name",
        "照着下面这段念一遍，别抢、别念错字：": "Read the passage below — take it slow, no mistakes:",
        "点「开始录音」，3 秒后开口，慢慢念完这段（约 15 秒）": "Press “Start recording”, speak after the 3-second count, read it slowly (about 15 s)",
        "开始录音": "Start recording",
        "先给它起个名字": "Give it a name first",
        "放弃这次": "Discard this take",
        "准备… %d": "Ready… %d",
        "正在录… 还剩 %d 秒": "Recording… %d s left",
        "录制结束，正在核对…": "Recording done, checking…",
        "没录上，看看麦克风有没有被别的程序占着": "Nothing recorded — check whether another app is holding the microphone",
        "更新到 v%s": "Update to v%s",
        "正在找 v%s 的安装包…": "Looking for the v%s package…",
        "安装包大约一百多兆，网慢就多等一会儿；随时可以取消。": "The package is about 100 MB; on a slow link just wait a bit. You can cancel anytime.",
        "准备…": "Preparing…",
        "正在停…": "Stopping…",
        "下载完了，马上装": "Downloaded, installing now",
        "关掉": "Close",
        "没找到下载地址": "No download address found",
        "取消下载": "Cancel download",
        "正在查…": "Loading…",
        "查…": "…",
        "离线": "Offline",
        "离线·旧数据": "Offline · stale",
        "明天 %.0f~%.0f°": "Tomorrow %.0f–%.0f°",
        "隐藏温度计": "Hide thermometer",
        "刷新天气（点一下）": "Refresh weather (click)",
        "设置城市…（点两下）": "Set city… (double click)",
        "温度计 · 设置城市": "Thermometer · Set city",
        "报哪个地方（市 / 区 / 县都行）：": "Which place? (city / district / county)",
        "市": "City",
        "县": "County",
        "区": "District",
        "修口型 · 拖框圈住嘴": "Fix lipsync · drag a box over the mouth",
        "看张嘴效果（半透明叠在框里）": "Preview the open mouth (overlaid in the box)",
        "张嘴幅度": "Mouth opening",
        "自动找嘴": "Auto-detect mouth",
        "框放大一点": "Bigger box",
        "框缩小一点": "Smaller box",
        "保存并生效": "Save & apply",
        "接入云端大模型": "Connect a cloud model",
        "① 左边选一家　② 点右边蓝色链接去官网注册、拿 API Key　③ 粘到下面　→　保存并使用": "① Pick one on the left  ② Click the blue link to sign up and get an API key  ③ Paste it below  →  Save & use",
        "豆包 doubao-seed-1.6-flash（火山方舟·有免费额度）": "Doubao doubao-seed-1.6-flash (Volcano Ark · free quota)",
        "豆包 doubao-lite-4k（火山方舟·便宜）": "Doubao doubao-lite-4k (Volcano Ark · cheap)",
        "智谱 glm-4-flash-250414（免费·最快）": "Zhipu glm-4-flash-250414 (free · fastest)",
        "智谱 glm-4.7-flash（免费·更聪明，容易限流）": "Zhipu glm-4.7-flash (free · smarter, rate-limits easily)",
        "智谱 glm-4-flash（免费·老名字）": "Zhipu glm-4-flash (free · old name)",
        "硅基流动 Qwen2.5-7B（注册送额度）": "SiliconFlow Qwen2.5-7B (credit on signup)",
        "阿里通义 qwen-flash（有免费额度）": "Ali Qwen qwen-flash (free quota)",
        "腾讯混元 hunyuan-lite（免费）": "Tencent Hunyuan hunyuan-lite (free)",
        "OpenRouter 免费模型（需能连外网）": "OpenRouter free models (needs internet access)",
        "火山方舟": "Volcano Ark",
        "智谱 AI": "Zhipu AI",
        "硅基流动": "SiliconFlow",
        "阿里云百炼": "Aliyun Bailian",
        "腾讯云": "Tencent Cloud",
        "粘贴 Key（只存在本机 config_girl.json 里，不会上传）": "Paste the key (stored only in local config_girl.json, never uploaded)",
        "显示": "Show",
        "自定义接口（自己填地址和模型名，比如本地的 one-api / ollama 网关）": "Custom endpoint (fill in URL and model yourself, e.g. local one-api / ollama gateway)",
        "取消": "Cancel",
        "保存并使用": "Save & use",
        "模型名，例如 glm-4-flash": "Model name, e.g. glm-4-flash",
        "模型名": "Model",
        "接口地址": "Endpoint",
        "🌐 去 %s 注册 / 拿 API Key": "🌐 Sign up at %s / get an API key",
        "点一下会用默认浏览器打开": "Clicking opens it in your default browser",
        "还差一点": "Almost there",
        "自定义接口要把地址和模型名都填上。": "A custom endpoint needs both the URL and the model name.",
        "还没有 Key": "No key yet",
        "先在右边点链接注册，把 Key 粘到下面的框里。": "Click the link on the right to sign up, then paste the key into the box below.",
        "　（★ 是按显存挑的推荐项）": "  (★ = recommended by VRAM)",
        "环境与模型检测  v1.0": "Environment & models  v1.0",
        "缺的已经自动勾好，点「安装勾选」补齐；想一次装全就点「一键安装」": "Missing ones are already ticked — press “Install ticked”; for everything at once press “Install all”",
        "面板装不上就点「一键BAT」，跑安装目录里的 一键安装依赖.bat": "If the panel can't install it, press “One-click BAT” to run 一键安装依赖.bat in the install folder",
        "点「检测」看看现在缺什么；缺的勾上再点「安装勾选」": "Press “Check” to see what's missing, tick them and press “Install ticked”",
        "检测": "Check",
        "停止": "Stop",
        "一键安装": "Install all",
        "一键装运行库": "Install all runtimes",
        "安装勾选": "Install ticked",
        "删模型": "Delete models",
        "一键BAT": "One-click BAT",
        "速度 —": "Speed —",
        "勾选": "Pick",
        "条目": "Item",
        "状态": "Status",
        "说明": "Notes",
        "依赖联网：开": "Deps online: on",
        "依赖联网：关": "Deps online: off",
        "环境  ·  运行库": "Environment  ·  Runtime",
        "模型  ·  权重": "Models  ·  Weights",
        "待检测…": "Checking…",
        "没下完": "not downloaded",
        "已有": "present",
        "没下": "missing",
        "就绪": "ready",
        "可用": "usable",
        "缺": "missing",
        "可达": "reachable",
        "不可达": "unreachable",
        "不通": "no route",
        "下载环境：%s": "Python env: %s",
        "下载环境：还没展开（点「安装勾选」会自动从 runtime 展开便携 Python）": "Python env: not unpacked yet (Installing will unpack the portable Python from runtime)",
        "%d/%d 个源可达": "%d/%d sources reachable",
        "延迟：": "Latency: ",
        "联通性：%s　（%s）": "Reachability: %s  (%s)",
        "正在检测…": "Checking…",
        "正在装，别关窗口…": "Installing, don't close the window…",
        "① 便携 Python + pip（第一个装它）": "① Portable Python + pip (install this first)",
        "语音读写（torchaudio / soundfile）": "Audio I/O (torchaudio / soundfile)",
        "② 全部依赖（照源码版一次装齐）": "② All dependencies (same set as the source build)",
        "F5-TTS 克隆运行库": "F5-TTS clone runtime",
        "Faster-Whisper 语音识别": "Faster-Whisper speech recognition",
        "torch（CUDA 版，排在最后装）": "torch (CUDA build, installed last)",
        "ollama（本地大模型运行时）": "ollama (local LLM runtime)",
        "F5-TTS 克隆权重": "F5-TTS clone weights",
        "whisper 语音识别权重": "whisper speech weights",
        "Qwen2.5-1.5B（本地大脑）": "Qwen2.5-1.5B (local brain)",
        "Qwen2.5-1.5B（ollama·保底）": "Qwen2.5-1.5B (ollama · fallback)",
        "Qwen2.5-3B（ollama）": "Qwen2.5-3B (ollama)",
        "Qwen2.5-7B（ollama）": "Qwen2.5-7B (ollama)",
        "DeepSeek-R1-7B（ollama）": "DeepSeek-R1-7B (ollama)",
        "Qwen2.5-14B（ollama）": "Qwen2.5-14B (ollama)",
        "DeepSeek-R1-14B（ollama）": "DeepSeek-R1-14B (ollama)",
        "Qwen2.5-32B（ollama）": "Qwen2.5-32B (ollama)",
        "DeepSeek-R1-32B（ollama）": "DeepSeek-R1-32B (ollama)",
        "没它什么都装不了；点安装会自动从 runtime 展开，不用你动手": "Nothing installs without it; installing unpacks it from runtime automatically",
        "克隆和播放要用": "Needed for cloning and playback",
        "179 个包，联网装；装完语音、克隆、本地模型全能跑": "179 packages, downloaded; then speech, cloning and local models all work",
        "声音克隆；会先照源码版装齐依赖，再装本体（不动 torch）": "Voice cloning; installs the source-build deps first, then itself (torch untouched)",
        "听你说话": "Hears you speak",
        "本地模型加载": "Loads local models",
        "界面": "UI toolkit",
        "音视频转码；用 winget 装，装完要重开程序才认 PATH": "Audio/video transcoding; installed via winget, restart the app to pick up PATH",
        "显卡算力；16 线程分段下载，装过 CUDA 版就跳过不重下": "GPU compute; 16-thread chunked download, skipped if CUDA build is present",
        "7B/14B/32B 本地模型都靠它跑；点安装会静默装好并把服务拉起来": "Runs every 7B/14B/32B local model; installing sets it up silently and starts the service",
        "声音克隆必装（约 1.3GB，只下 v1_Base）": "Required for voice cloning (about 1.3 GB, v1_Base only)",
        "按住说话必装（约 460MB）": "Required for push-to-talk (about 460 MB)",
        "★ 显存 ≤8G 首选：最快最稳（约 3GB）": "★ Best for ≤8 GB VRAM: fastest and steadiest (about 3 GB)",
        "备选：答得更绕（约 3GB）": "Alternative: more roundabout answers (about 3 GB)",
        "8G 想更聪明就它（约 7GB）": "For 8 GB cards that want more brains (about 7 GB)",
        "★ 保底就用它：1GB 左右，8G 卡秒装秒答，显卡吃得干干净净": "★ Safe fallback: about 1 GB, installs and answers instantly on 8 GB cards",
        "★ 5060 8G 推荐：小、快、稳（约 2GB）": "★ Recommended for 5060 8 GB: small, fast, steady (about 2 GB)",
        "★ 5060 / 5070 推荐（约 5GB）": "★ Recommended for 5060 / 5070 (about 5 GB)",
        "5060 / 5070 想让它先思考（约 5GB）": "For 5060 / 5070 with thinking enabled (about 5 GB)",
        "★ 5070Ti / 5080 推荐（16G 显存，约 9GB）": "★ Recommended for 5070Ti / 5080 (16 GB VRAM, about 9 GB)",
        "5070Ti / 5080 先思考版（约 9GB）": "Thinking-first build for 5070Ti / 5080 (about 9 GB)",
        "★ 5090 推荐：32G 整块吃下（约 20GB）": "★ Recommended for 5090: fits the whole 32 GB (about 20 GB)",
        "5090 长推理版（约 20GB）": "Long-reasoning build for 5090 (about 20 GB)",
        "跟%s聊天": "Chat with %s",
        "想说什么就打字…（回车发送，Shift+回车换行）": "Type anything… (Enter to send, Shift+Enter for a new line)",
        "发送": "Send",
        "云端": "Cloud",
        "联网": "Online",
        "断网": "Offline",
        "再点一下": "Again?",
        "点这一栏：关着就打开这个本地模型，开着就关掉清显存": "Click this bar: opens this local model when off, closes it and frees VRAM when on",
        "点这一栏：关着就打开这个 OLLAMA 模型，开着就关掉清显存": "Click this bar: opens this OLLAMA model when off, closes it and frees VRAM when on",
        "⚠ 克隆引擎：权重有、运行库缺（点这里补装）": "⚠ Clone engine: weights present, runtime missing (click to install)",
        "⬇ 克隆引擎 F5-TTS：未下载（约 1.3GB，点这里装）": "⬇ Clone engine F5-TTS: not downloaded (about 1.3 GB, click to install)",
        "🎙 现场录一段（照着念 15 秒）…": "🎙 Record a sample now (read along for 15 s)…",
        "🔍 自检这个声音（念一句听回来）…": "🔍 Test this voice (read a line and hear it back)…",
        "点这一栏：点开/点关云端（没 Key 才去填）": "Click this bar to turn the cloud on or off (enter your key first if you have none)",
        "起…": "On…",
        "关…": "Off…",
        "确认？": "Sure?",
        "开": "On",
        "关": "Off",
        "本地大模型总开关：往上扳=开，往下扳=关（卸模型、清内存显存）": "Master switch for the local model: flip up = on, flip down = off (unloads it, frees RAM/VRAM)",
        "菜单项按住上下拖，就能换位置": "Press and drag an item up or down to reorder",
        "鼠标停在她身上，滚轮往前推＝变大，往回滚＝变小": "Hover over her and scroll forward to enlarge, scroll back to shrink",
        "GPU / 显存 / 内存 占用": "GPU / VRAM / RAM usage",
        "点我聊天 / 再点一下收起（小键盘 .）": "Click to chat / click again to fold (numpad .)",
        "点两边箭头换背景主题（转到「不用背景墙」就是关掉）\n中间那条按住左右拖 = 背景透明度（10%~90%），松手就记住": "Click the arrows to change the wall theme (pick “no wall” to turn it off)\nDrag the middle bar sideways = wall opacity (10%–90%), remembered on release",
        "点两边箭头换菜单皮肤（第一个是跟随系统）\n中间那条按住左右拖 = 菜单透明度（10%~90%），松手就记住": "Click the arrows to change the menu skin (the first one follows the system)\nDrag the middle bar sideways = menu opacity (10%–90%), remembered on release",
        "拖动滑块调说话快慢，双击滑块面板关掉；下一句生效": "Drag the slider to set speech rate, double-click the panel to close; applies from the next sentence",
        "琴声单独的音量；默认 0.30（= 原来的 30%），嫌吵就再调小": "Separate volume for the piano sound; default 0.30 (= 30%), lower it if it feels loud",
        "开：每一下都当场发声，不合并、不排队；关：连击做 60ms 平滑": "On: every keystroke sounds at once, no merging or queueing; Off: rapid keys are smoothed over 60 ms",
        "换形象后嘴型对不上，就用这个把嘴框住重新对一次（最准的那个）": "If lip sync drifts after switching characters, box the mouth once with this (the most accurate way)",
        "打出来的字不再飘字母，而是按这个键的音高飘音符；配「琴声」最像弹琴": "Typed keys float notes pitched to each key instead of letters; pairs best with the piano sound",
        "总闸，默认关。关着的时候剪贴板一个字都不读，下面翻译 / 划词 / 念出来 / 同语种发 AI 全部停用；打开之后还要各自再打钩才生效。存下来的原文和译文在程序目录的「AI剪切板」文件夹": "Master switch, off by default. While off, not a single character of the clipboard is read and the translate / select / read-aloud / same-language items are all disabled; after turning it on each item still needs its own tick. Saved text and translations go to the “AI剪切板” folder next to the exe",
        "复制到剪贴板的文字如果不是界面语言，自动弹窗翻成界面语言": "If the copied text is not in the UI language, a window pops up with a translation into the UI language",
        "不用等它自动判断，直接把剪贴板里的内容翻成界面语言": "Skip the auto check and translate the clipboard into the UI language right now",
        "在任何软件里拖选一段外文，停 1 秒不动，自动复制并翻成界面语言": "Select foreign text in any app and hold still for a second: it is copied and translated into the UI language",
        "勾上：翻完直接读出来，不弹小窗；取消：弹翻译小窗看文字": "On: read the result aloud, no window; Off: show the translation window",
        "复制的是跟界面同一个语言时：先念一遍内容，再原样发给我，让我接着答": "When the copied text is already in the UI language: read it once, then send it to me as-is so I can answer",
        "填了它，底栏「云端」那几档才用得上；没填就一律用本机模型。窗里有去官网注册拿 Key 的链接": "Only with a key do the “cloud” tiers at the bottom work; without one everything uses the local model. The window has a link to sign up",
        "左半边：开＝盯着聊天软件窗口，来消息交给 AI（默认先问我一下）；默认关，关着完全不碰你的聊天窗口。右半边：设置（不用先开左边也能进去看，关着时里面全灰）": "Left half: on = watch the chat app window and hand new messages to the AI (asks me first by default); off by default and never touches your chats. Right half: settings (opens even while off, everything inside is greyed)",
        "开 = 开机自动出现；关 = 手动打开（只挂在当前用户的启动项，不写系统目录）": "On = start with Windows; Off = launch manually (only the current user's startup entry, nothing system-wide)",
        "左半「本地」只管本机大脑 Qwen，右半「OLLAMA」只管 ollama；两边各点各的，互不干扰。中间那个小红方块 = 两边一起关": "Left “Local” controls the built-in Qwen brain, right “OLLAMA” controls ollama; they toggle separately. The small red square in the middle turns both off",
        "联网：开 = 云端、在线语音、天气、更新都能用；关 = 一律不出网。开和关都要点两下（防误触）": "Network: on = cloud, online voice, weather and updates work; off = no network at all. Both directions need a double click",
        "点两边的箭头换语言；直接点旁边的字也行": "Click the arrows to switch language, or just click the names",
        "开：她身边挂一块温度小卡（固定方形）": "On: a small fixed square thermometer card next to her",
    "左边那颗关着 —— 先打开，里面的功能才会亮": "Left switch is off — turn it on to light these up",
    "启动与系统": "Startup & system",
    "开机启动": "Start on boot",
    "语言 Language": "Language",
    "本地": "Local",
    "联网（关掉就全部不联网）": "Network (off = fully offline)",
    "退出": "Exit",
    # ---- 朗读 ----
    # ---- 声音与口型 ----
    "敲键声": "Key sound",
    "音量…": "Volume…",
    "琴声音量…": "Piano volume…",
    "立即响应（按下就响）": "Instant response (sound on key-down)",
    "口型灵敏度": "Lip sensitivity",
    "嘴跟着我说话（听麦克风）": "Lips follow my voice (mic)",
    "低（斯文）": "Low (subtle)",
    "中": "Medium",
    "高（夸张）": "High (exaggerated)",
    "框一下嘴（换图后对不准用这个）…": "Box the mouth (for misaligned art)…",
    "点一下嘴（大致对位）…": "Click the mouth (rough align)…",
    "双手跟着敲键盘": "Hands follow typing",
    "打字时不录麦克风": "No mic capture while typing",
    "对口型（小键盘0，默认关）": "Lip sync (Numpad 0, off by default)",
    "抬手幅度…": "Hand lift amount…",
    "敲一下试试（自检）": "Tap once (self-test)",
    "飘字跟随真实键盘": "Letters follow the real keyboard",
    "字母从键盘键帽上冒出": "Letters rise from keycaps",
    # ---- 形象与外观 ----
    "● 我的立绘（正在用）": "● My artwork (in use)",
    "用回立绘形象": "Back to my artwork",
    "修口型：让嘴部对齐": "Fix lips: align the mouth",
    "（还没有：把图片拖到萌宠身上）": "(none yet — drag an image onto the pet)",
    "打开形象文件夹…": "Open character folder…",
    "保持在最上层": "Always on top",
    "🔒 固定位置（萌宠和温度计都不许拖）": "🔒 Lock position (no dragging)",
    "温度计（固定方形小卡）": "Thermometer (fixed square card)",
    "温度计": "Thermometer",
    "绿色代码墙（人物身后，不占地方）": "Green code rain (behind the pet)",
    "　└ 模型思考时把想法滚到墙上": "　└ Scroll model thoughts onto the wall",
    # ---- 动作与快捷键 ----
    # ---- AI 对话 ----
    "聊天窗（打字聊，开着不关）…": "Chat window (type, stays open)…",
    "聊天窗开着不关，历史一直留着": "The chat window stays open and keeps history",
    "回答念出来": "Speak the answer",
    "云端 KEY…（填 / 换智谱的 Key）": "Cloud KEY… (fill / replace)",
    "本机模型（不联网、不花钱）": "Local model (offline, free)",
    "云端大模型…（填 Key / 里面有点去官网注册的链接）": "Cloud model… (enter a key; signup link inside)",
    "听我说话": "Hearing",
    "按住说话、松手就结束": "Hold to talk, release to stop",
    "录音时静音整个系统（BGM/视频别录进去）": "Mute the system while recording",
    "打字问：句尾 \\ 或 、 或 | 就语音回答": "Type-ask: end with \\ , or | for a spoken reply",
    "飘我真正打出来的字（读输入框，不用拼音）": "Mirror what I actually type (read the input box)",
    "读到拼音时自动全选复制输入框（抓到我打的原文）": "Auto-select the input box when pinyin is detected",
    "听到外语自动翻译成中文": "Auto-translate foreign speech",
    "外语：只念译文、不再回答": "Foreign speech: read the translation only",
    "Qwen2.5-1.5B-Instruct（默认，听话、没思考）": "Qwen2.5-1.5B-Instruct (default, no thinking)",
    "DeepSeek-R1 蒸馏 1.5B（会先想、答得更绕）": "DeepSeek-R1 distill 1.5B (thinks first, wordier)",
    "大模型（ollama 里的 14B / 32B）": "Large models (14B / 32B in ollama)",
    "（还没有：安装依赖 → 模型里勾 14B/32B 去下）": "(none yet — install deps, then tick 14B/32B)",
    "不用 ollama（用桌宠自带大脑）": "No ollama (use the built-in brain)",
    "现在是什么状态": "What's the current status",
    "连接与设置": "Connection & settings",
    "服务地址…": "Service URL…",
    "给它起个名字…": "Give it a name…",
    "测试连接": "Test connection",
    "清空对话记忆": "Clear conversation memory",
    "第一步：双击 启动AI大脑.bat（要手动开）": "Step 1: run 启动AI大脑.bat manually",
    # ---- 聊天助手 ----
    "盯着聊天窗口，来消息就回": "Watch the chat window, reply on new messages",
    "显示识别框（绿框＝我现在看的地方）": "Show the detection box (green = what I see)",
    "手动框选识别区域（不放心就拖一个）…": "Manually box the region…",
    "取消手框（改回自动看截图找）": "Clear the manual box (back to auto)",
    "盯哪个软件": "Which app",
    "自动识别（推荐：前台哪个就盯哪个）": "Auto-detect (recommended)",
    "自动回复（不用我确认就发）": "Auto-reply (send without asking)",
    "自动回复时说明「主人不在」": 'Mention "owner away" when auto-replying',
    "回复后收窗时间…": "Close the window after replying…",
    "现在看一眼（试识别）": "Take a look now (test)",
    "第一步：把聊天窗口打开、别最小化": "Step 1: open the chat window, don't minimize",
    "回答时嘴边弹对话气泡": "Speech bubble at the mouth",
    # ---- 启动与系统 ----
    "开机自动出现": "Start with Windows",
    "启动时从右边探头打招呼": "Peek in from the right on startup",
    "重播入场动画": "Replay the intro animation",
    # ---- 环境 ----
    "环境（检测 / 装模型，联网下）": "Environment (check / install models)",
    "环境和模型": "Environment & models",
    "启动时预热本地模型（占显存约 1~2GB，默认关）": "Preload the local model at startup (~1-2 GB VRAM, off)",
    "打开本地模型（先起 ollama，再加载模型）": "Start the local model (launch ollama, then load)",
    "重启本地模型（先关干净，再重新开）": "Restart the local model",
    "关闭本地模型（释放内存，连 ollama 一起关）": "Stop the local model (frees memory, closes ollama)",
    # ---- 其它界面字 ----
    "桌面形象（右键菜单）": "Desktop pet (right-click for menu)",
    "未绑定": "unbound",
    "小键盘1": "Numpad 1",
    "小键盘2": "Numpad 2",
    "小键盘3": "Numpad 3",
    "小键盘.": "Numpad .",
    "微信": "WeChat", "钉钉": "DingTalk", "飞书": "Feishu",
    # ---- 声音 / 敲键声 / 克隆 ----
    "晓晓（女声·温柔）": "Xiaoxiao (female, gentle)",
    "云希（男声·自然）": "Yunxi (male, natural)",
    "晓伊（女声·少女）": "Xiaoyi (female, youthful)",
    "云健（男声·沉稳）": "Yunjian (male, calm)",
    "辽宁小北（女声·东北）": "Liaoning Xiaobei (female, NE accent)",
    "关闭": "Off",
    "机械·青轴（脆响）": "Mechanical blue (clicky)",
    "机械·红轴（闷响）": "Mechanical red (thocky)",
    "薄膜键盘（软）": "Membrane (soft)",
    "打字机（金属）": "Typewriter (metallic)",
    "木质闷响（轻）": "Wooden (soft thud)",
    "琴声（钢琴，音高跟键走）": "Piano (pitch follows the key)",
    "字母变成音符（飘 ♪ ♫）": "Letters become music notes (♪ ♫)",
    "✅ 克隆引擎 F5-TTS：已装好": "✅ Clone engine F5-TTS: installed",
    "🎙 现场录一段（照着念 12 秒）…": "🎙 Record a sample now (12 s)…",
    "➕ 用一段录音复制新声音…": "➕ Clone a voice from a recording…",
    "✏ 重命名克隆音色（改名字）…": "✏ Rename a cloned voice…",
    "🗑 删掉某个克隆音色…": "🗑 Delete a cloned voice…",
    "📂 打开克隆音色文件夹": "📂 Open the cloned-voice folder",
    "重新生成我的参考音": "Rebuild my reference audio",
    "清空我的声音样本…": "Clear my voice samples…",
}

# 日本語
LANG_JA = {
    "打个招呼（试口型）": "あいさつ（リップシンク確認）",
    "朗读": "読み上げ",
    "还原菜单顺序（拖动排过的话）": "メニュー順を元に戻す（ドラッグで並べ替えた場合）",
    "AI聊天窗（小键盘.）": "AIチャット窓（テンキー .）",
    "声音与口型": "声と口パク",
    "形象与外观": "キャラと見た目",
    "AI 对话": "AI 会話",
    "版本 v%s": "バージョン v%s",
    "AI剪切板": "AIクリップボード",
    "打开目录": "フォルダを開く",
    "剪贴板外语自动翻译": "クリップボードの外国語を自動翻訳",
    "划词翻译（选中停1秒自动翻）": "選択テキストを翻訳（1秒で自動）",
    "翻译结果直接念出来（不弹窗）": "翻訳結果を読み上げる（窓なし）",
    "剪贴板同语种：念出来就发给 AI": "同じ言語のクリップボード：読み上げと同時に AI へ送る",
        "翻译剪贴板（现在就翻）": "クリップボードを今すぐ翻訳",
    "聊天助手": "チャット補助",
    "设置": "設定",
        "关着（内存显存已放掉）": "オフ（メモリ/VRAM 解放済み）",
        "OLLAMA 开着": "OLLAMA オン",
        "本地大脑开着": "ローカル頭脳オン",
        "关掉并清显存": "オフにして VRAM 解放",
        "打开": "オンにする",
        "现在的形象": "現在の造型",
        "现在：%s\n往上扳：%s\n本地：%s｜OLLAMA：%s": "現在：%s\n上へ：%s\nローカル：%s｜OLLAMA：%s",
        "%s（一共 %d 个造型）\n点中间旁边那两张小图：换上一个／下一个造型\n停在图上滚滚轮：这张放大看特写（现在 %d%%）\n按住中间那张左右拖：整张菜单跟着手走\n点这张图左下角的小文件夹：直接开形象目录（%d 个造型都在这儿）": "%s（全 %d 造型）\n中央の隣の2枚：前／次の造型\n画像の上でホイール：その画像を拡大（現在 %d%%）\n中央の画像を左右にドラッグ：メニュー全体が動く\n画像左下のフォルダ：造型フォルダを開く（%d 個すべてここ）",
        "；，最好重录一遍（已存的也能用，但没那么像）": "；、録り直しをおすすめします（保存済みでも使えますが似ません）",
        "它现在叫「%s」——点一下这里直接打字改名，回车就存（Esc 不改）": "今は「%s」——ここをクリックして打ち直すと改名、Enter で保存（Esc で中止）",
        "它现在叫「%s」——点一下就能改名": "今は「%s」——クリックで改名",
        "自测包（v%s 同版本，文件名 MOCOAI_v%s%s.exe）：点一下去下它，装完版本号不变，专门用来验更新链路": "テスト版（v%s と同版、ファイル名 MOCOAI_v%s%s.exe）：クリックで取得。版番号は変わらず、更新経路の確認用",
        "点一下展开「%s」": "クリックで「%s」を展開",
        "左半 本地（本机大脑 Qwen%s）：%s；右半 OLLAMA（%s）：%s。两半各点各的、互不干扰；同一时刻 11434 端口只放得下一个，起一个会顶掉另一个": "左 ローカル（内蔵 Qwen%s）：%s、右 OLLAMA（%s）：%s。それぞれ独立。11434 ポートは同時に 1 つだけ、片方を起動するともう片方が外れます",
        "再点一下才真的%s联网（2 秒多内有效；不点就自动收回）": "もう一度クリックで本当に%s（2 秒ほど有効、押さなければ自動で戻ります）",
        "现在：%s。开/关都要点两下（防误触）": "現在：%s。オン/オフとも 2 回クリック（誤操作防止）",
        "跟随系统": "システムに従う",
        "磨砂玻璃": "すりガラス",
        "墨夜": "墨夜",
        "深海": "深海",
        "极光": "オーロラ",
        "樱粉": "桜ピンク",
        "琥珀": "琥珀",
        "青玉": "青玉",
        "碳纤维": "カーボン",
        "暮光": "トワイライト",
        "霓虹": "ネオン",
        "绿码幕墙": "緑コードの壁",
        "雪花": "雪花",
        "梅花": "梅の花",
        "樱花": "桜",
        "银杏": "銀杏",
        "炉火飞星": "炉端の火の粉",
        "孔明灯": "天灯",
        "萤火": "蛍",
        "流星": "流星",
        "雾凇冰晶": "霧氷の結晶",
        "细雨": "霧雨",
        "不用背景墙": "壁なし",
        "背景墙：%s": "背景壁：%s",
        "菜单皮肤：%s": "メニュースキン：%s",
        "%s：%s\n只有一个，没得选": "%s：%s\n1つだけなので切り替え不可",
        "无": "なし",
        "：无": "：なし",
        "%s：%s（点 ◁ ▷ 换，共 %d 个）": "%s：%s（◁ ▷ で切替、全 %d 個）",
        "\n这一路现在没在用（点这一栏切过去）": "\nこの系統は未使用（このバーを押すと切替）",
        "\n这一栏现在是断的（本地没加载 / 云端没网或没填 Key）": "\nこのバーは切断中（ローカル未ロード / クラウド未接続または Key 未入力）",
        "\n这一路没通（没加载 / 没网）": "\nこの系統は不通（未ロード / ネットなし）",
        "点这一栏：填 / 换云端 Key": "このバーをクリック：クラウド Key の入力 / 変更",
        "删掉勾选的模型权重，腾磁盘；以后能重新下": "チェックした重みを削除して容量確保（後で再取得できます）",
        "面板装不上时用这个：直接运行安装目录里的「一键安装依赖.bat」": "パネルで入らない時はこれ：インストール先の「一键安装依赖.bat」を実行",
        "点「检测」时顺手测：各下载源通不通、通得有多快（拿 PyPI 源下 ~0.5 MB 估算）": "「検査」時に各ソースの疎通と速度も測定（PyPI で約 0.5MB）",
        "只给「装依赖 / 下模型」用的联网开关，默认开。\n它独立于主程序那颗「联网」灯：主程序断网也能在这儿装；\n这个关掉，面板就一律不下载（其它功能照旧按主程序那颗灯走）。": "「依存導入 / モデル取得」専用のネットスイッチ（既定オン）。\n本体の「ネット」ランプとは独立：本体がオフラインでもここで導入できます。\nこれをオフにするとパネルは一切ダウンロードしません（他機能は本体のランプ準拠）。",
        "安装/检测日志会在这里滚动…": "導入・検査ログがここに流れます…",
        "面板是一条命令跑到底，网络一抖就容易断。\n最稳的办法：双击安装目录里的「一键安装依赖.bat」，卡在哪一步黑窗口会写清楚。\n\n文件就在：\n%s": "パネルは1本のコマンドで最後まで走るため、通信が揺らぐと切れます。\n最も確実：インストール先の「一键安装依赖.bat」をダブルクリック。どこで止まったか黒い画面に出ます。\n\nファイルの場所：\n%s",
        "现在帮我运行它": "今すぐ実行して",
        "打开安装目录": "インストール先を開く",
        "我自己来": "自分でやる",
        "这个安装包里没有「一键安装依赖.bat」。\n\n两个办法：\n1) 重新装一次新版安装包（带 bat 的那个）；\n2) 或者就在这个面板里点「安装勾选」，一项一项装。": "このパッケージには「一键安装依赖.bat」が入っていません。\n\n方法は2つ：\n1) bat 入りの新しいパッケージを入れ直す；\n2) このパネルで「チェック項目を導入」から1つずつ入れる。",
        "会打开一个黑窗口跑「一键安装依赖.bat」：\n展开便携 Python → 装 pip → 按清单装 100 多个包。\n\n黑窗口里会一步步写进度，装完按任意键关闭；中途别关它。\n\n继续吗？": "黒い画面で「一键安装依赖.bat」を実行します：\nポータブル Python 展開 → pip 導入 → リストの 100 個超のパッケージを導入。\n\n黒い画面に進行が順に出ます。終わったら任意キーで閉じます。途中で閉じないでください。\n\n続行しますか？",
        "没能展开便携 Python，装不了东西。\n\n检查两处：\n· 安装目录里有没有 runtime\\python-embed.zip\n· 杀毒软件有没有拦（第一次运行常被拦）": "ポータブル Python を展開できず、何も導入できません。\n\n2点確認してください：\n· インストール先に runtime\\python-embed.zip があるか\n· ウイルス対策ソフトが止めていないか（初回はよく止められます）",
        "关掉之后，这个面板里的「安装勾选」「一键装运行库」「下载模型」都不会联网，一律装不上。\n\n它只影响本面板，不影响主程序那颗「联网」灯。\n\n确定关掉吗？": "オフにすると、このパネルの「チェック項目を導入」「ランタイム一括導入」「モデル取得」は一切通信せず、何も入りません。\n\n影響するのはこのパネルだけで、本体の「ネット」ランプには影響しません。\n\nオフにしますか？",
        "「依赖联网」现在是关的，装不了任何东西。\n\n要不要先打开它？": "「依存ネット」はオフなので何も導入できません。\n\n先にオンにしますか？",
        "\n预计占用磁盘：%s": "\n推定ディスク使用量：%s",
        "即将开始：%s%s\n\n装的过程中程序要一直联网下载、解包，可能很久（torch 一项就有 2.5 GB）。\n请别关掉这个面板、也别退出桌宠——中途断开会留下装一半的环境，下次还得重来。\n\n现在开始吗？": "まもなく開始：%s%s\n\n導入中は通信・展開が続き、長引くことがあります（torch だけで 2.5GB）。\nこのパネルを閉じたり、ペットを終了したりしないでください。途中で切ると中途半端な環境が残り、やり直しになります。\n\n今から始めますか？",
        "依赖 / 模型还在装，现在关掉会中断，可能留下装一半的文件。\n\n要中断并关闭吗？": "依存 / モデルを導入中です。今閉じると中断され、中途半端なファイルが残る可能性があります。\n\n中断して閉じますか？",
        "先测联通性…（PyPI / torch / 模型镜像 / Ollama 同时敲）": "まず疎通確認…（PyPI / torch / モデルミラー / Ollama 同時）",
        "没运行": "実行しませんでした",
        "已打开一键安装窗口（黑窗口里看进度）": "一括インストール画面を開きました（黒い画面で進捗）",
        "启动失败：%s": "起動に失敗：%s",
        "还有任务在跑，先点「停止」": "まだ実行中です。先に「停止」を押してください",
        "已打开一键安装窗口": "一括インストール画面を開きました",
        "启动失败，见下面日志": "起動に失敗。下のログを見てください",
        "第一次装：正在准备下载环境…": "初回：ダウンロード環境を準備中…",
        "先在【模型 · 权重】里勾上要删的（运行库不在这儿删）": "【モデル · 重み】で消すものにチェック（ランタイムはここでは消せません）",
        "没删": "削除しませんでした",
        "删了 %d 个，释放约 %.1f GB%s": "%d 個削除、約 %.1f GB 解放%s",
        "依赖联网还是开着的": "依存のネット接続はオンのまま",
        "依赖联网已打开": "依存のネット接続をオンにしました",
        "依赖联网已关闭（要装东西先点开它）": "依存のネット接続オフ（導入時はオンに）",
        "已取消": "キャンセルしました",
        "下载环境没准备好，装不了": "ダウンロード環境が未準備で導入できません",
        "开始安装 %d 项…": "%d 項目をインストール開始…",
        "已停止": "停止しました",
        "（小门关）": "（小門オフ）",
        "检测完了": "検査完了",
        "还没展开（装的时候会自动展开，也能点这里补）": "未展開（導入時に自動展開。ここから補えます）",
        "python 起不来：%s": "python が起動しません：%s",
        "未知": "不明",
        "Python %s 在，但没有 pip（点安装补上）": "Python %s はありますが pip なし（導入で追加）",
        "torch 起不来：%s": "torch が起動しません：%s",
        "还没装 torch（点安装，约 2.5GB）": "torch 未導入（導入で約 2.5GB）",
        "torch %s（CUDA 可用 %s）": "torch %s（CUDA 利用可 %s）",
        "torch %s 能跑；CUDA 没用上（纯 CPU，慢些，想修点安装）": "torch %s 動作可。CUDA 未使用（CPU のみ・遅い。導入で修復）",
        "torch %s 能跑；CUDA 没用上（纯 CPU，慢些）": "torch %s 動作可。CUDA 未使用（CPU のみ・遅い）",
        "语音读写 %s": "音声入出力 %s",
        "缺 torchaudio / soundfile": "torchaudio / soundfile が不足",
        "全部依赖 已装齐（和源码版一致）": "全依存インストール済み（ソース版と同じ）",
        "主要依赖齐了（少 %d 个附属包：%s）": "主要依存は揃いました（補助 %d 個不足：%s）",
        "还差关键 %d 项：%s（点安装补）": "重要 %d 項が不足：%s（導入で補完）",
        "F5-TTS 运行库 可用（声音克隆就绪）": "F5-TTS ランタイム利用可（音声クローン準備完了）",
        "F5-TTS 已装（自检提示：%s）": "F5-TTS 導入済み（自己診断：%s）",
        "F5-TTS 运行库 已装": "F5-TTS ランタイム導入済み",
        "F5-TTS 还没装（点安装，会照源码版装齐）": "F5-TTS 未導入（導入でソース版どおり揃います）",
        "语音识别库 %s": "音声認識ライブラリ %s",
        "已装": "導入済み",
        "未装": "未導入",
        "界面库 PySide6 已内置（exe 自带，不用装）": "UI ライブラリ PySide6 内蔵（exe 同梱）",
        "界面库 PySide6 %s": "UI ライブラリ PySide6 %s",
        "F5-TTS 权重 %.0f MB": "F5-TTS 重み %.0f MB",
        "F5-TTS 权重没下（约 1.3GB）": "F5-TTS 重み未取得（約 1.3GB）",
        "%s 没下完（%.1f GB）": "%s 未完了（%.1f GB）",
        "还没装 ollama（点安装，约 700MB；7B/14B/32B 全靠它跑）": "ollama 未導入（導入で約 700MB。7B/14B/32B に必須）",
        "ollama 就绪%s（服务在跑 11434）": "ollama 準備完了%s（11434 で稼働）",
        "ollama 装了%s；服务没起（点安装会帮你起）": "ollama 導入済み%s。サービス未起動（導入で起動します）",
        "%s 没下（这台还没装 ollama，点安装会先装它）": "%s 未取得（ollama 未導入。先に導入されます）",
        "%s 已有（ollama %s）": "%s あり（ollama %s）",
        "%s 没下（约 %.0f GB）": "%s 未取得（約 %.0f GB）",
        "这几项没装上": "いくつか導入に失敗",
        "面板里有 %d 项没装成功：\n\n· %s": "%d 項が導入できませんでした：\n\n· %s",
        "没找到备用脚本": "予備スクリプトが見つかりません",
        "确认运行一键安装脚本": "一括インストールスクリプトを実行しますか？",
        "下载环境没准备好": "ダウンロード環境が未準備",
        "确定删掉这些权重吗？\n\n%s\n\n合计约 %.1f GB，删了以后要用得重新下。": "これらの重みを削除しますか？\n\n%s\n\n合計約 %.1f GB。後で再取得が必要になります。",
        "关掉依赖联网？": "依存のネット接続を切りますか？",
        "依赖联网是关的": "依存のネット接続はオフです",
        "确认开始安装": "インストールを開始しますか？",
        "正在安装": "インストール中",
        "一键装运行库（整套环境依赖，含 torch 约 2.5 GB）": "ランタイム一括導入（環境依存一式、torch 約 2.5GB 含む）",
        "约 6 GB": "約 6 GB",
        "点一下按钮，再按下你想用的键（Esc 放弃这次录入）。\n建议用小键盘数字或 F 键，免得和日常打字抢键。": "ボタンを押してからキーを押します（Esc で中止）。\nテンキーや F キーがおすすめ（通常の入力と衝突しません）。",
        "这个形象里没有 character.png": "このキャラに character.png がありません",
        "① 把红框拖到嘴上（拖框内=移动，拖右下黄角=改大小，滚轮=缩放）\n② 点空白处，整框直接挪到那儿\n③ 满意了按「保存并生效」": "① 赤い枠を口に合わせる（枠内＝移動、右下の黄色＝サイズ、ホイール＝拡大縮小）\n② 空白をクリックで枠ごと移動\n③ 良ければ「保存して反映」",
        "框中心 %.1f%% , %.1f%%　大小 %.1f%% × %.1f%%": "枠中心 %.1f%% , %.1f%%　サイズ %.1f%% × %.1f%%",
        "自动找嘴失败：%s": "口の自動検出に失敗：%s",
        "没认出脸/嘴，手动拖框吧": "顔・口を認識できません。手動で枠を合わせてください",
        "没保存成：%s": "保存できませんでした：%s",
        "请按键…": "キーを押してください…",
        "拖动排序提示": "並び替えのヒント",
        "缩放提示": "サイズ変更のヒント",
        "改键位": "キー割り当て",
        "点一下按钮，再按下你想用的键（Esc 放弃这次录入）。\n": "ボタンを押してから使いたいキーを押します（Esc で中止）。\n",
        "保存": "保存",
        "对方：": "相手：",
        "自动回复这个窗口": "このウィンドウに自動返信",
        "忽略": "無視",
        "框住嘴巴": "口を囲む",
        "重来": "やり直し",
        "确定": "OK",
        "点一下位置": "位置をクリック",
        "温度计用法": "温度計の使い方",
        "联网 / 本地": "ネット / ローカル",
        "占用（GPU/显存/内存）": "使用量（GPU／VRAM／メモリ）",
        "AI聊天窗": "AI チャット窓",
        "萌宠大小": "キャラの大きさ",
        "萌宠大小 %d%%%s　拖完双击关掉": "キャラの大きさ %d%%%s　終わったらダブルクリックで閉じる",
        "菜单透明度": "メニューの透明度",
        "菜单透明度 %d%%%s　拖完双击关掉": "メニューの透明度 %d%%%s　終わったらダブルクリックで閉じる",
        "语速": "話す速さ",
        "语速 %s%s　拖完双击关掉": "話す速さ %s%s　終わったらダブルクリックで閉じる",
        "现场录一段（照着念）": "その場で録音（読み上げ）",
        "录好了（人声 %.1f 秒%s）": "録音できました（音声 %.1f 秒%s）",
        "更新": "更新",
        "自己下没成功：%s": "自動ダウンロードに失敗：%s",
        "装 v%s": "v%s をインストール",
        "v%s 的安装包下好了。": "v%s のインストーラを取得しました。",
        "语速（现在 %s，拖滑块调）…": "話す速さ（現在 %s、スライダーで調整）…",
        "剪贴板外语自动翻译": "クリップボードの外国語を自動翻訳",
        "翻译剪贴板（现在就翻）": "クリップボードを翻訳（今すぐ）",
        "划词翻译（选中停1秒自动翻）": "選択翻訳（1秒停止で自動）",
        "翻译结果直接念出来（不弹窗）": "訳文をそのまま読み上げ（窓なし）",
        "剪贴板同语种：念出来就发给 AI": "同言語クリップボード：読み上げて AI へ送信",
        "回复末尾加「--%s」": "返信の末尾に「--%s」を付ける",
        "待答队列 %d 条": "未返信 %d 件",
        "还原菜单顺序（拖动排过的话）": "メニュー順を初期化",
        "云端要联网": "クラウドはネット必須",
        "现在「联网」是关着的，云端用不上。": "現在「ネット」がオフのためクラウドは使えません。",
        "🗣 用我的声音（样本 %.0f 秒）": "🗣 私の声を使う（サンプル %.0f 秒）",
        "＋ 空位 %d（复制声音后填进来）": "＋ 空き %d（複製した声を入れる）",
        "💾 把官方音色存到本地（断网也能念，现有 %d/%d）": "💾 公式ボイスをローカル保存（%d/%d 済み）",
        "💾 把 5 个官方音色存到本地（断网也能念，现有 %d/5）": "💾 公式ボイス5つをローカル保存（%d/5 済み）",
        # ---- 五语言朗读 ----
        "开": "オン",
        "关": "オフ",
        "简中": "簡体字",
        "繁體": "繁体字",
        "日本語": "日本語",
        "한국어": "韓国語",
        "🌐 自动跟语言换嗓子（现在：%s）": "🌐 言語に合わせて声を変える（現在：%s）",
        "开：念中文用中文嗓子、念英文用英文嗓子；关：一直用下面选中的那个":
            "オン：中国語は中国語の声、英語は英語の声。オフ：下で選んだ声だけを使う。",
        "自动跟语言：%s": "言語に合わせる：%s",
        "自动·": "自動・",
        "克隆·": "クローン・",
        "音色已切换": "声を切り替えました",
        "未设置": "未設定",
        "女声·温柔": "女性・やさしい",
        "男声·自然": "男性・自然",
        "女声·少女": "女性・少女",
        "男声·沉稳": "男性・落ち着き",
        "女声·东北": "女性・東北",
        "女声·台湾": "女性・台湾",
        "男声·台湾": "男性・台湾",
        "女声·美国": "女性・米国",
        "男声·美国": "男性・米国",
        "男声·英国": "男性・英国",
        "女声": "女性",
        "男声": "男性",
        "晓晓": "シャオシャオ",
        "云希": "ユンシー",
        "晓伊": "シャオイー",
        "云健": "ユンジェン",
        "辽宁小北": "リャオニン・シャオベイ",
        "曉臻": "シャオチェン",
        "雲哲": "ユンジャー",
        "曉雨": "シャオユー",
        "善熙": "ソンヒ",
        "仁俊": "インヅン",
        "翻译": "翻訳",
        "原文": "原文",
        "译文": "訳文",
        "重新翻译": "再翻訳",
        "复制译文": "訳文をコピー",
        "翻译中…": "翻訳中…",
        "原文（%s）": "原文（%s）",
        "译文（%s）": "訳文（%s）",
        "译文已复制": "訳文をコピーしました",
        "没翻出来：%s": "翻訳できませんでした：%s",
        "正在打开本地大模型（约 10～20 秒），起来后自动翻…": "ローカルモデルを起動中（約 10〜20 秒）。起動後に自動翻訳します…",
        "我的声音": "私の声",
        "名字": "名前",
        "照着下面这段念一遍，别抢、别念错字：": "下の文を読み上げてください。急がず、読み間違えないように：",
        "点「开始录音」，3 秒后开口，慢慢念完这段（约 15 秒）": "「録音開始」を押すと3秒後に始まります。ゆっくり読み切ってください（約15秒）",
        "开始录音": "録音開始",
        "先给它起个名字": "先に名前を付けてください",
        "放弃这次": "この録音を破棄",
        "准备… %d": "準備… %d",
        "正在录… 还剩 %d 秒": "録音中… 残り %d 秒",
        "录制结束，正在核对…": "録音終了、確認中…",
        "没录上，看看麦克风有没有被别的程序占着": "録音できませんでした。他のアプリがマイクを使っていないか確認してください",
        "更新到 v%s": "v%s に更新",
        "正在找 v%s 的安装包…": "v%s のインストーラを探しています…",
        "安装包大约一百多兆，网慢就多等一会儿；随时可以取消。": "インストーラは約100MB。回線が遅いときは少し待ってください。いつでも中止できます。",
        "准备…": "準備中…",
        "正在停…": "停止中…",
        "下载完了，马上装": "ダウンロード完了、すぐにインストール",
        "关掉": "閉じる",
        "没找到下载地址": "ダウンロード先が見つかりません",
        "取消下载": "ダウンロード中止",
        "正在查…": "取得中…",
        "查…": "…",
        "离线": "オフライン",
        "离线·旧数据": "オフライン・古いデータ",
        "明天 %.0f~%.0f°": "明日 %.0f〜%.0f°",
        "隐藏温度计": "温度計を隠す",
        "刷新天气（点一下）": "天気を更新（クリック）",
        "设置城市…（点两下）": "都市を設定…（ダブルクリック）",
        "温度计 · 设置城市": "温度計 · 都市設定",
        "报哪个地方（市 / 区 / 县都行）：": "どの地域ですか（市／区／県どれでも）",
        "市": "市",
        "县": "県",
        "区": "区",
        "修口型 · 拖框圈住嘴": "口パク調整 · 口を枠で囲む",
        "看张嘴效果（半透明叠在框里）": "口開きのプレビュー（枠内に半透明表示）",
        "张嘴幅度": "口の開き幅",
        "自动找嘴": "口を自動検出",
        "框放大一点": "枠を大きく",
        "框缩小一点": "枠を小さく",
        "保存并生效": "保存して反映",
        "接入云端大模型": "クラウドモデル接続",
        "① 左边选一家　② 点右边蓝色链接去官网注册、拿 API Key　③ 粘到下面　→　保存并使用": "① 左で1つ選択　② 青いリンクから登録して API Key 取得　③ 下に貼る　→　保存して使う",
        "豆包 doubao-seed-1.6-flash（火山方舟·有免费额度）": "豆包 doubao-seed-1.6-flash（火山方舟・無料枠あり）",
        "豆包 doubao-lite-4k（火山方舟·便宜）": "豆包 doubao-lite-4k（火山方舟・安い）",
        "智谱 glm-4-flash-250414（免费·最快）": "智譜 glm-4-flash-250414（無料・最速）",
        "智谱 glm-4.7-flash（免费·更聪明，容易限流）": "智譜 glm-4.7-flash（無料・より賢いが制限されやすい）",
        "智谱 glm-4-flash（免费·老名字）": "智譜 glm-4-flash（無料・旧名）",
        "硅基流动 Qwen2.5-7B（注册送额度）": "SiliconFlow Qwen2.5-7B（登録でクレジット）",
        "阿里通义 qwen-flash（有免费额度）": "阿里通義 qwen-flash（無料枠あり）",
        "腾讯混元 hunyuan-lite（免费）": "テンセント混元 hunyuan-lite（無料）",
        "OpenRouter 免费模型（需能连外网）": "OpenRouter 無料モデル（外部ネット必須）",
        "火山方舟": "火山方舟",
        "智谱 AI": "智譜 AI",
        "硅基流动": "SiliconFlow",
        "阿里云百炼": "阿里雲百錬",
        "腾讯云": "テンセントクラウド",
        "粘贴 Key（只存在本机 config_girl.json 里，不会上传）": "Key を貼る（ローカルの config_girl.json のみ、送信しません）",
        "显示": "表示",
        "自定义接口（自己填地址和模型名，比如本地的 one-api / ollama 网关）": "カスタム接続（URL とモデル名を自分で入力。ローカルの one-api / ollama など）",
        "取消": "キャンセル",
        "保存并使用": "保存して使う",
        "模型名，例如 glm-4-flash": "モデル名（例 glm-4-flash）",
        "模型名": "モデル名",
        "接口地址": "接続先 URL",
        "🌐 去 %s 注册 / 拿 API Key": "🌐 %s で登録 / API Key 取得",
        "点一下会用默认浏览器打开": "クリックで既定のブラウザが開きます",
        "还差一点": "あと少し",
        "自定义接口要把地址和模型名都填上。": "カスタム接続は URL とモデル名の両方が必要です。",
        "还没有 Key": "Key がありません",
        "先在右边点链接注册，把 Key 粘到下面的框里。": "右のリンクから登録し、Key を下の欄に貼ってください。",
        "　（★ 是按显存挑的推荐项）": "　（★ は VRAM 別のおすすめ）",
        "环境与模型检测  v1.0": "環境とモデル検査  v1.0",
        "缺的已经自动勾好，点「安装勾选」补齐；想一次装全就点「一键安装」": "不足分は自動でチェック済み。「チェック項目を導入」で補完、全部なら「一括インストール」",
        "面板装不上就点「一键BAT」，跑安装目录里的 一键安装依赖.bat": "パネルで入らないときは「一括BAT」でインストール先の 一键安装依赖.bat を実行",
        "点「检测」看看现在缺什么；缺的勾上再点「安装勾选」": "「検査」で不足分を確認し、チェックして「チェック項目を導入」",
        "检测": "検査",
        "停止": "停止",
        "一键安装": "一括インストール",
        "一键装运行库": "ランタイム一括導入",
        "安装勾选": "チェック項目を導入",
        "删模型": "モデル削除",
        "一键BAT": "一括BAT",
        "速度 —": "速度 —",
        "勾选": "選択",
        "条目": "項目",
        "状态": "状態",
        "说明": "説明",
        "依赖联网：开": "依存ネット：オン",
        "依赖联网：关": "依存ネット：オフ",
        "环境  ·  运行库": "環境  ·  ランタイム",
        "模型  ·  权重": "モデル  ·  重み",
        "待检测…": "未検査…",
        "没下完": "未完了",
        "已有": "あり",
        "没下": "なし",
        "就绪": "準備完了",
        "可用": "使用可",
        "缺": "不足",
        "可达": "到達可",
        "不可达": "到達不可",
        "不通": "不通",
        "下载环境：%s": "実行環境：%s",
        "下载环境：还没展开（点「安装勾选」会自动从 runtime 展开便携 Python）": "実行環境：未展開（導入時に runtime からポータブル Python を展開します）",
        "%d/%d 个源可达": "%d/%d の源に到達",
        "延迟：": "遅延：",
        "联通性：%s　（%s）": "疎通：%s　（%s）",
        "正在检测…": "検査中…",
        "正在装，别关窗口…": "導入中。閉じないでください…",
        "① 便携 Python + pip（第一个装它）": "① ポータブル Python + pip（まずこれ）",
        "语音读写（torchaudio / soundfile）": "音声入出力（torchaudio / soundfile）",
        "② 全部依赖（照源码版一次装齐）": "② 全依存（ソース版と同じ一式）",
        "F5-TTS 克隆运行库": "F5-TTS クローン実行環境",
        "Faster-Whisper 语音识别": "Faster-Whisper 音声認識",
        "torch（CUDA 版，排在最后装）": "torch（CUDA 版・最後に導入）",
        "ollama（本地大模型运行时）": "ollama（ローカル LLM 実行環境）",
        "F5-TTS 克隆权重": "F5-TTS クローン重み",
        "whisper 语音识别权重": "whisper 音声認識重み",
        "Qwen2.5-1.5B（本地大脑）": "Qwen2.5-1.5B（ローカル頭脳）",
        "Qwen2.5-1.5B（ollama·保底）": "Qwen2.5-1.5B（ollama・保険）",
        "Qwen2.5-3B（ollama）": "Qwen2.5-3B（ollama）",
        "Qwen2.5-7B（ollama）": "Qwen2.5-7B（ollama）",
        "DeepSeek-R1-7B（ollama）": "DeepSeek-R1-7B（ollama）",
        "Qwen2.5-14B（ollama）": "Qwen2.5-14B（ollama）",
        "DeepSeek-R1-14B（ollama）": "DeepSeek-R1-14B（ollama）",
        "Qwen2.5-32B（ollama）": "Qwen2.5-32B（ollama）",
        "DeepSeek-R1-32B（ollama）": "DeepSeek-R1-32B（ollama）",
        "没它什么都装不了；点安装会自动从 runtime 展开，不用你动手": "これがないと何も入りません。導入時に runtime から自動展開します",
        "克隆和播放要用": "クローンと再生に必要",
        "179 个包，联网装；装完语音、克隆、本地模型全能跑": "179 パッケージをオンライン導入。後は音声・クローン・ローカルモデルが動きます",
        "声音克隆；会先照源码版装齐依赖，再装本体（不动 torch）": "音声クローン。ソース版と同じ依存を入れてから本体（torch は触らない）",
        "听你说话": "あなたの声を聞く",
        "本地模型加载": "ローカルモデルの読み込み",
        "界面": "画面",
        "音视频转码；用 winget 装，装完要重开程序才认 PATH": "音声・動画の変換。winget で導入、PATH 反映には再起動が必要",
        "显卡算力；16 线程分段下载，装过 CUDA 版就跳过不重下": "GPU 演算。16 スレッド分割DL、CUDA 版があればスキップ",
        "7B/14B/32B 本地模型都靠它跑；点安装会静默装好并把服务拉起来": "7B/14B/32B のローカルモデルはこれで動きます。導入で静かに設置しサービス起動",
        "声音克隆必装（约 1.3GB，只下 v1_Base）": "音声クローンに必須（約 1.3GB、v1_Base のみ）",
        "按住说话必装（约 460MB）": "押して話すのに必須（約 460MB）",
        "★ 显存 ≤8G 首选：最快最稳（约 3GB）": "★ VRAM 8G 以下に最適：最速で安定（約 3GB）",
        "备选：答得更绕（约 3GB）": "代替：回答がやや遠回り（約 3GB）",
        "8G 想更聪明就它（约 7GB）": "8G でより賢くしたいならこれ（約 7GB）",
        "★ 保底就用它：1GB 左右，8G 卡秒装秒答，显卡吃得干干净净": "★ 保険はこれ：約 1GB、8G カードでも即導入・即応答、VRAM も余裕",
        "★ 5060 8G 推荐：小、快、稳（约 2GB）": "★ 5060 8G 推奨：軽い・速い・安定（約 2GB）",
        "★ 5060 / 5070 推荐（约 5GB）": "★ 5060 / 5070 推奨（約 5GB）",
        "5060 / 5070 想让它先思考（约 5GB）": "5060 / 5070 で考えさせる版（約 5GB）",
        "★ 5070Ti / 5080 推荐（16G 显存，约 9GB）": "★ 5070Ti / 5080 推奨（16G VRAM、約 9GB）",
        "5070Ti / 5080 先思考版（约 9GB）": "5070Ti / 5080 思考版（約 9GB）",
        "★ 5090 推荐：32G 整块吃下（约 20GB）": "★ 5090 推奨：32G を丸ごと（約 20GB）",
        "5090 长推理版（约 20GB）": "5090 長推理版（約 20GB）",
        "跟%s聊天": "%s とチャット",
        "想说什么就打字…（回车发送，Shift+回车换行）": "何か入力してください…（Enter で送信、Shift+Enter で改行）",
        "发送": "送信",
        "云端": "クラウド",
        "联网": "オンライン",
        "断网": "オフライン",
        "再点一下": "もう一度",
        "点这一栏：关着就打开这个本地模型，开着就关掉清显存": "このバーをクリック：オフなら開く、オンなら閉じて VRAM を解放",
        "点这一栏：关着就打开这个 OLLAMA 模型，开着就关掉清显存": "このバーをクリック：オフなら開く、オンなら閉じて VRAM を解放（OLLAMA）",
        "⚠ 克隆引擎：权重有、运行库缺（点这里补装）": "⚠ クローンエンジン：重みはあるが実行環境が不足（クリックで導入）",
        "⬇ 克隆引擎 F5-TTS：未下载（约 1.3GB，点这里装）": "⬇ クローンエンジン F5-TTS：未ダウンロード（約 1.3GB、クリックで導入）",
        "🎙 现场录一段（照着念 15 秒）…": "🎙 その場で録音（15秒読み上げ）…",
        "🔍 自检这个声音（念一句听回来）…": "🔍 この声をセルフチェック（一文読み上げて確認）…",
        "点这一栏：点开/点关云端（没 Key 才去填）": "このバーをクリックでクラウドのオン／オフ（Key 未入力なら先に記入）",
        "起…": "オン…",
        "关…": "オフ…",
        "确认？": "確認？",
        "开": "オン",
        "关": "オフ",
        "本地大模型总开关：往上扳=开，往下扳=关（卸模型、清内存显存）": "ローカルモデルの総スイッチ：上＝オン、下＝オフ（モデルを降ろしてメモリを解放）",
        "菜单项按住上下拖，就能换位置": "項目を押したまま上下にドラッグすると並び替えできます",
        "鼠标停在她身上，滚轮往前推＝变大，往回滚＝变小": "彼女の上でホイールを前に＝拡大、後ろに＝縮小",
        "GPU / 显存 / 内存 占用": "GPU / VRAM / メモリ使用量",
        "点我聊天 / 再点一下收起（小键盘 .）": "クリックでチャット / もう一度で畳む（テンキー .）",
        "点我聊天 / 再点一下收起（小键盘 .）": "",
        "点两边箭头换背景主题（转到「不用背景墙」就是关掉）\n中间那条按住左右拖 = 背景透明度（10%~90%），松手就记住": "両端の矢印で背景テーマ切替（「壁なし」でオフ）\n中央のバーを左右にドラッグ＝背景の透明度（10%〜90%）、離すと保存",
        "点两边箭头换菜单皮肤（第一个是跟随系统）\n中间那条按住左右拖 = 菜单透明度（10%~90%），松手就记住": "両端の矢印でメニューのスキン切替（先頭はシステム準拠）\n中央のバーを左右にドラッグ＝メニューの透明度（10%〜90%）、離すと保存",
        "拖动滑块调说话快慢，双击滑块面板关掉；下一句生效": "スライダーで話す速さを調整、パネルをダブルクリックで閉じる。次の文から反映",
        "琴声单独的音量；默认 0.30（= 原来的 30%），嫌吵就再调小": "ピアノ音だけの音量。既定 0.30（＝30%）、うるさければ下げてください",
        "开：每一下都当场发声，不合并、不排队；关：连击做 60ms 平滑": "オン：1打ごとに即発音（まとめない・並ばない）。オフ：連打は60msで滑らかに",
        "换形象后嘴型对不上，就用这个把嘴框住重新对一次（最准的那个）": "キャラ変更で口パクがずれたら、これで口を囲んで合わせ直します（一番正確）",
        "打出来的字不再飘字母，而是按这个键的音高飘音符；配「琴声」最像弹琴": "打った文字がアルファベットではなく音階の音符で流れます。「ピアノ音」と相性が良い",
        "总闸，默认关。关着的时候剪贴板一个字都不读，下面翻译 / 划词 / 念出来 / 同语种发 AI 全部停用；打开之后还要各自再打钩才生效。存下来的原文和译文在程序目录的「AI剪切板」文件夹": "総スイッチ（既定オフ）。オフの間はクリップボードを一切読みません。下の翻訳／選択／読み上げ／同言語送信はすべて無効で、オンにしても各項目のチェックが必要。保存先はプログラム横の「AI剪切板」フォルダ",
        "复制到剪贴板的文字如果不是界面语言，自动弹窗翻成界面语言": "コピーした文字が表示言語でなければ、自動で窓を出して表示言語に翻訳します",
        "不用等它自动判断，直接把剪贴板里的内容翻成界面语言": "自動判定を待たず、クリップボードの中身を今すぐ表示言語に翻訳します",
        "在任何软件里拖选一段外文，停 1 秒不动，自动复制并翻成界面语言": "どのアプリでも外国語を選択して1秒止まると、自動でコピーして表示言語に翻訳します",
        "勾上：翻完直接读出来，不弹小窗；取消：弹翻译小窗看文字": "オン：翻訳後そのまま読み上げ（窓なし）。オフ：翻訳窓で文字を表示",
        "复制的是跟界面同一个语言时：先念一遍内容，再原样发给我，让我接着答": "コピーした文が表示言語と同じとき：一度読み上げてから、そのまま私に送って続きを答えさせます",
        "填了它，底栏「云端」那几档才用得上；没填就一律用本机模型。窗里有去官网注册拿 Key 的链接": "入力すると下段の「クラウド」が使えます。未入力なら常にローカルモデル。窓に登録用リンクあり",
        "左半边：开＝盯着聊天软件窗口，来消息交给 AI（默认先问我一下）；默认关，关着完全不碰你的聊天窗口。右半边：设置（不用先开左边也能进去看，关着时里面全灰）": "左半分：オン＝チャットアプリの窓を見て新着を AI に渡す（既定は先に確認）。既定オフでチャットには触れません。右半分：設定（オフでも開けますが中はグレー）",
        "开 = 开机自动出现；关 = 手动打开（只挂在当前用户的启动项，不写系统目录）": "オン＝Windows 起動時に自動表示。オフ＝手動起動（現在のユーザーのスタートアップのみ）",
        "左半「本地」只管本机大脑 Qwen，右半「OLLAMA」只管 ollama；两边各点各的，互不干扰。中间那个小红方块 = 两边一起关": "左「ローカル」は内蔵 Qwen、右「OLLAMA」は ollama 専用。別々に切り替わり干渉しません。中央の赤い四角＝両方オフ",
        "联网：开 = 云端、在线语音、天气、更新都能用；关 = 一律不出网。开和关都要点两下（防误触）": "ネット：オン＝クラウド・オンライン音声・天気・更新が使える。オフ＝一切通信しない。オン/オフとも2回クリック",
        "点两边的箭头换语言；直接点旁边的字也行": "両端の矢印で言語切替。横の文字を直接クリックしてもOK",
        "开：她身边挂一块温度小卡（固定方形）": "オン：彼女の横に小さな温度カード（固定の四角）",
    "左边那颗关着 —— 先打开，里面的功能才会亮": "左のスイッチがオフ — 入れると下の項目が使えます",
    "启动与系统": "起動とシステム",
    "开机启动": "起動時に自動起動",
    "语言 Language": "言語",
    "本地": "ローカル",
    "联网（关掉就全部不联网）": "ネット（オフで完全オフライン）",
    "退出": "終了",
    "敲键声": "キー音",
    "音量…": "音量…",
    "琴声音量…": "ピアノ音量…",
    "立即响应（按下就响）": "即時応答（押した瞬間に鳴る）",
    "口型灵敏度": "口パク感度",
    "嘴跟着我说话（听麦克风）": "マイクに合わせて口を動かす",
    "低（斯文）": "低（控えめ）",
    "中": "中",
    "高（夸张）": "高（大げさ）",
    "框一下嘴（换图后对不准用这个）…": "口の範囲を指定（画像を替えてズレた時）…",
    "点一下嘴（大致对位）…": "口をクリック（おおよその位置合わせ）…",
    "双手跟着敲键盘": "タイピングに合わせて手を動かす",
    "打字时不录麦克风": "入力中はマイクを録らない",
    "对口型（小键盘0，默认关）": "リップシンク（テンキー0、既定オフ）",
    "抬手幅度…": "手の上げ幅…",
    "敲一下试试（自检）": "一度叩いてみる（自己診断）",
    "飘字跟随真实键盘": "文字を実際のキーボードに追従",
    "字母从键盘键帽上冒出": "キーキャップから文字が浮かぶ",
    "● 我的立绘（正在用）": "● 自分のイラスト（使用中）",
    "用回立绘形象": "イラストに戻す",
    "修口型：让嘴部对齐": "口パク修正：口の位置を合わせる",
    "（还没有：把图片拖到萌宠身上）": "（まだありません：画像をペットにドラッグ）",
    "打开形象文件夹…": "キャラフォルダを開く…",
    "保持在最上层": "常に最前面",
    "🔒 固定位置（萌宠和温度计都不许拖）": "🔒 位置を固定（ペットも温度計も移動不可）",
    "温度计（固定方形小卡）": "温度計（固定の四角カード）",
    "温度计": "温度計",
    "绿色代码墙（人物身后，不占地方）": "緑のコードの壁（後ろ、場所を取らない）",
    "　└ 模型思考时把想法滚到墙上": "　└ モデルの思考を壁に流す",
    "聊天窗（打字聊，开着不关）…": "チャット窓（入力して会話、開いたまま）…",
    "聊天窗开着不关，历史一直留着": "チャット窓は開いたまま、履歴は保持",
    "回答念出来": "返答を読み上げる",
    "云端 KEY…（填 / 换智谱的 Key）": "クラウドKEY…（入力／変更）",
    "本机模型（不联网、不花钱）": "ローカルモデル（オフライン・無料）",
    "云端大模型…（填 Key / 里面有点去官网注册的链接）": "クラウドモデル…（Key を入力／登録リンクあり）",
    "听我说话": "聞き取り",
    "按住说话、松手就结束": "押して話す、離すと終了",
    "录音时静音整个系统（BGM/视频别录进去）": "録音中はシステムをミュート",
    "打字问：句尾 \\ 或 、 或 | 就语音回答": "入力で質問：末尾に \\ か 、 か | で音声返答",
    "飘我真正打出来的字（读输入框，不用拼音）": "実際に入力した文字を表示（入力欄を読む）",
    "读到拼音时自动全选复制输入框（抓到我打的原文）": "ピンイン検出時に入力欄を全選択コピー",
    "听到外语自动翻译成中文": "外国語を自動で中国語に翻訳",
    "外语：只念译文、不再回答": "外国語：訳文だけ読む",
    "Qwen2.5-1.5B-Instruct（默认，听话、没思考）": "Qwen2.5-1.5B-Instruct（既定、従順・思考なし）",
    "DeepSeek-R1 蒸馏 1.5B（会先想、答得更绕）": "DeepSeek-R1 蒸留 1.5B（まず考える、回りくどい）",
    "大模型（ollama 里的 14B / 32B）": "大モデル（ollama の 14B / 32B）",
    "（还没有：安装依赖 → 模型里勾 14B/32B 去下）": "（まだありません：依存を入れて 14B/32B にチェック）",
    "不用 ollama（用桌宠自带大脑）": "ollama を使わない（内蔵の頭脳）",
    "现在是什么状态": "現在の状態",
    "连接与设置": "接続と設定",
    "服务地址…": "サービス URL…",
    "给它起个名字…": "名前を付ける…",
    "测试连接": "接続テスト",
    "清空对话记忆": "会話の記憶を消す",
    "第一步：双击 启动AI大脑.bat（要手动开）": "手順1：启动AI大脑.bat を手動で実行",
    "盯着聊天窗口，来消息就回": "チャット窓を監視して返信",
    "显示识别框（绿框＝我现在看的地方）": "認識枠を表示（緑＝見ている範囲）",
    "手动框选识别区域（不放心就拖一个）…": "認識範囲を手動で指定…",
    "取消手框（改回自动看截图找）": "手動枠を解除（自動に戻す）",
    "盯哪个软件": "監視するアプリ",
    "自动识别（推荐：前台哪个就盯哪个）": "自動認識（推奨）",
    "自动回复（不用我确认就发）": "自動返信（確認なしで送信）",
    "自动回复时说明「主人不在」": "自動返信時に「主人は不在」と伝える",
    "回复后收窗时间…": "返信後に窓を閉じる時間…",
    "现在看一眼（试识别）": "今すぐ確認（認識テスト）",
    "第一步：把聊天窗口打开、别最小化": "手順1：チャット窓を開いて最小化しない",
    "回答时嘴边弹对话气泡": "返答時に吹き出しを表示",
    "开机自动出现": "Windows 起動時に自動表示",
    "启动时从右边探头打招呼": "起動時に右からひょっこり挨拶",
    "重播入场动画": "登場アニメを再生",
    "环境（检测 / 装模型，联网下）": "環境（検査・モデル導入）",
    "环境和模型": "環境とモデル",
    "启动时预热本地模型（占显存约 1~2GB，默认关）": "起動時にローカルモデルを先読み（約1〜2GB、既定オフ）",
    "打开本地模型（先起 ollama，再加载模型）": "ローカルモデルを起動",
    "重启本地模型（先关干净，再重新开）": "ローカルモデルを再起動",
    "关闭本地模型（释放内存，连 ollama 一起关）": "ローカルモデルを停止（メモリ解放）",
    "桌面形象（右键菜单）": "デスクトップペット（右クリックでメニュー）",
    "未绑定": "未割り当て",
    "小键盘1": "テンキー1",
    "小键盘2": "テンキー2",
    "小键盘3": "テンキー3",
    "小键盘.": "テンキー.",
    "微信": "WeChat", "钉钉": "DingTalk", "飞书": "Feishu",
    # ---- 声 / キー音 / クローン ----
    "晓晓（女声·温柔）": "シャオシャオ（女性・やさしい）",
    "云希（男声·自然）": "ユンシー（男性・自然）",
    "晓伊（女声·少女）": "シャオイー（女性・少女）",
    "云健（男声·沉稳）": "ユンジェン（男性・落ち着き）",
    "辽宁小北（女声·东北）": "遼寧シャオベイ（女性・東北訛り）",
    "关闭": "オフ",
    "机械·青轴（脆响）": "メカニカル青軸（カチッ）",
    "机械·红轴（闷响）": "メカニカル赤軸（コトッ）",
    "薄膜键盘（软）": "メンブレン（柔らか）",
    "打字机（金属）": "タイプライター（金属）",
    "木质闷响（轻）": "木製（軽い音）",
    "琴声（钢琴，音高跟键走）": "ピアノ（キーで音程が変わる）",
    "字母变成音符（飘 ♪ ♫）": "文字が音符になる（♪ ♫）",
    "✅ 克隆引擎 F5-TTS：已装好": "✅ クローンエンジン F5-TTS：導入済み",
    "🎙 现场录一段（照着念 12 秒）…": "🎙 12 秒録音して見本を作る…",
    "➕ 用一段录音复制新声音…": "➕ 録音から声をクローン…",
    "✏ 重命名克隆音色（改名字）…": "✏ クローン音声の名前を変更…",
    "🗑 删掉某个克隆音色…": "🗑 クローン音声を削除…",
    "📂 打开克隆音色文件夹": "📂 クローン音声フォルダを開く",
    "重新生成我的参考音": "自分の参照音を再生成",
    "清空我的声音样本…": "自分の声の見本を消す…",
}

# 한국어
LANG_KO = {
    "打个招呼（试口型）": "인사하기 (입모양 테스트)",
    "朗读": "읽어주기",
    "还原菜单顺序（拖动排过的话）": "메뉴 순서 초기화 (드래그로 바꾼 경우)",
    "AI聊天窗（小键盘.）": "AI 채팅 창 (넘패드 .)",
    "声音与口型": "목소리와 입모양",
    "形象与外观": "캐릭터와 겉모습",
    "AI 对话": "AI 대화",
    "版本 v%s": "버전 v%s",
    "AI剪切板": "AI 클립보드",
    "打开目录": "폴더 열기",
    "剪贴板外语自动翻译": "클립보드 외국어 자동 번역",
    "划词翻译（选中停1秒自动翻）": "선택 번역(1초 뒤 자동)",
    "翻译结果直接念出来（不弹窗）": "번역 결과 바로 읽기(창 없음)",
    "剪贴板同语种：念出来就发给 AI": "같은 언어 클립보드: 읽으면서 바로 AI에 보내기",
        "翻译剪贴板（现在就翻）": "지금 클립보드 번역",
    "聊天助手": "채팅 도우미",
    "设置": "설정",
        "关着（内存显存已放掉）": "꺼짐(메모리/VRAM 해제됨)",
        "OLLAMA 开着": "OLLAMA 켜짐",
        "本地大脑开着": "로컬 두뇌 켜짐",
        "关掉并清显存": "끄고 VRAM 확보",
        "打开": "켜기",
        "现在的形象": "현재 모습",
        "现在：%s\n往上扳：%s\n本地：%s｜OLLAMA：%s": "현재: %s\n위로: %s\n로컬: %s | OLLAMA: %s",
        "%s（一共 %d 个造型）\n点中间旁边那两张小图：换上一个／下一个造型\n停在图上滚滚轮：这张放大看特写（现在 %d%%）\n按住中间那张左右拖：整张菜单跟着手走\n点这张图左下角的小文件夹：直接开形象目录（%d 个造型都在这儿）": "%s(총 %d개 모습)\n가운데 옆 두 장: 이전/다음 모습\n그림 위에서 휠: 그 그림 확대(현재 %d%%)\n가운데 그림을 좌우로 드래그: 메뉴 전체가 따라옴\n그림 왼쪽 아래 폴더: 모습 폴더 열기(%d개 모두 여기)",
        "；，最好重录一遍（已存的也能用，但没那么像）": "; 다시 녹음하는 게 좋습니다(저장된 것도 쓰이지만 덜 비슷함)",
        "它现在叫「%s」——点一下这里直接打字改名，回车就存（Esc 不改）": "지금 이름은 “%s” — 여기를 클릭해 입력하면 이름 변경, Enter 저장(Esc 취소)",
        "它现在叫「%s」——点一下就能改名": "지금 이름은 “%s” — 클릭하면 이름 변경",
        "自测包（v%s 同版本，文件名 MOCOAI_v%s%s.exe）：点一下去下它，装完版本号不变，专门用来验更新链路": "테스트 빌드(v%s 동일, 파일명 MOCOAI_v%s%s.exe): 클릭해 받기 — 버전은 그대로, 업데이트 경로 검증용",
        "点一下展开「%s」": "클릭하면 “%s” 펼침",
        "左半 本地（本机大脑 Qwen%s）：%s；右半 OLLAMA（%s）：%s。两半各点各的、互不干扰；同一时刻 11434 端口只放得下一个，起一个会顶掉另一个": "왼쪽 로컬(내장 Qwen%s): %s, 오른쪽 OLLAMA(%s): %s. 각자 따로, 11434 포트는 한 번에 하나만 — 하나 켜면 다른 하나가 밀려남",
        "再点一下才真的%s联网（2 秒多内有效；不点就自动收回）": "한 번 더 클릭해야 실제로 %s(약 2초 유효, 안 누르면 자동 취소)",
        "现在：%s。开/关都要点两下（防误触）": "현재: %s. 켜기/끄기 모두 두 번 클릭(오조작 방지)",
        "跟随系统": "시스템 따름",
        "磨砂玻璃": "프로스트 글라스",
        "墨夜": "먹빛 밤",
        "深海": "심해",
        "极光": "오로라",
        "樱粉": "벚꽃 핑크",
        "琥珀": "호박",
        "青玉": "청옥",
        "碳纤维": "카본",
        "暮光": "황혼",
        "霓虹": "네온",
        "绿码幕墙": "초록 코드 월",
        "雪花": "눈꽃",
        "梅花": "매화",
        "樱花": "벚꽃",
        "银杏": "은행잎",
        "炉火飞星": "화롯불 불티",
        "孔明灯": "풍등",
        "萤火": "반딧불",
        "流星": "유성",
        "雾凇冰晶": "상고대 결정",
        "细雨": "가랑비",
        "不用背景墙": "배경 벽 없음",
        "背景墙：%s": "배경 벽: %s",
        "菜单皮肤：%s": "메뉴 스킨: %s",
        "%s：%s\n只有一个，没得选": "%s: %s\n하나뿐이라 선택 불가",
        "无": "없음",
        "：无": ": 없음",
        "%s：%s（点 ◁ ▷ 换，共 %d 个）": "%s: %s(◁ ▷ 로 전환, 총 %d개)",
        "\n这一路现在没在用（点这一栏切过去）": "\n이 경로는 사용 중이 아님(이 바를 누르면 전환)",
        "\n这一栏现在是断的（本地没加载 / 云端没网或没填 Key）": "\n이 바는 끊김(로컬 미로드 / 클라우드 오프라인 또는 Key 없음)",
        "\n这一路没通（没加载 / 没网）": "\n이 경로 연결 안 됨(미로드 / 네트워크 없음)",
        "点这一栏：填 / 换云端 Key": "이 바 클릭: 클라우드 Key 입력 / 변경",
        "删掉勾选的模型权重，腾磁盘；以后能重新下": "체크한 가중치를 삭제해 디스크 확보(나중에 다시 받을 수 있음)",
        "面板装不上时用这个：直接运行安装目录里的「一键安装依赖.bat」": "패널로 설치가 안 되면 이것: 설치 폴더의 「一键安装依赖.bat」 실행",
        "点「检测」时顺手测：各下载源通不通、通得有多快（拿 PyPI 源下 ~0.5 MB 估算）": "'검사' 시 각 소스 연결 여부와 속도도 측정(PyPI 약 0.5MB)",
        "只给「装依赖 / 下模型」用的联网开关，默认开。\n它独立于主程序那颗「联网」灯：主程序断网也能在这儿装；\n这个关掉，面板就一律不下载（其它功能照旧按主程序那颗灯走）。": "「의존성 설치 / 모델 다운로드」 전용 네트워크 스위치, 기본 켜짐.\n메인 앱의 「네트워크」 램프와 별개: 앱이 오프라인이어도 여기서 설치 가능.\n이걸 끄면 패널은 아무것도 받지 않음(다른 기능은 메인 램프 따름).",
        "安装/检测日志会在这里滚动…": "설치/검사 로그가 여기에 표시됩니다…",
        "面板是一条命令跑到底，网络一抖就容易断。\n最稳的办法：双击安装目录里的「一键安装依赖.bat」，卡在哪一步黑窗口会写清楚。\n\n文件就在：\n%s": "패널은 명령 하나로 끝까지 실행되어 네트워크가 흔들리면 끊깁니다.\n가장 확실한 방법: 설치 폴더의 「一键安装依赖.bat」 더블클릭 — 어디서 멈췄는지 콘솔에 나옵니다.\n\n파일 위치:\n%s",
        "现在帮我运行它": "지금 실행해줘",
        "打开安装目录": "설치 폴더 열기",
        "我自己来": "직접 할게",
        "这个安装包里没有「一键安装依赖.bat」。\n\n两个办法：\n1) 重新装一次新版安装包（带 bat 的那个）；\n2) 或者就在这个面板里点「安装勾选」，一项一项装。": "이 패키지에는 「一键安装依赖.bat」이 없습니다.\n\n두 가지 방법:\n1) bat 포함된 새 패키지를 다시 설치;\n2) 아니면 이 패널에서 '선택 설치'로 하나씩 설치.",
        "会打开一个黑窗口跑「一键安装依赖.bat」：\n展开便携 Python → 装 pip → 按清单装 100 多个包。\n\n黑窗口里会一步步写进度，装完按任意键关闭；中途别关它。\n\n继续吗？": "검은 창에서 「一键安装依赖.bat」을 실행합니다:\n포터블 Python 압축 해제 → pip 설치 → 목록의 100여 개 패키지 설치.\n\n콘솔에 진행이 순서대로 표시됩니다. 끝나면 아무 키나 눌러 닫으세요. 중간에 닫지 마세요.\n\n계속할까요?",
        "没能展开便携 Python，装不了东西。\n\n检查两处：\n· 安装目录里有没有 runtime\\python-embed.zip\n· 杀毒软件有没有拦（第一次运行常被拦）": "포터블 Python 압축을 풀지 못해 아무것도 설치할 수 없습니다.\n\n두 가지 확인:\n· 설치 폴더에 runtime\\python-embed.zip 이 있는지\n· 백신이 차단하는지(첫 실행 시 흔함)",
        "关掉之后，这个面板里的「安装勾选」「一键装运行库」「下载模型」都不会联网，一律装不上。\n\n它只影响本面板，不影响主程序那颗「联网」灯。\n\n确定关掉吗？": "끄면 이 패널의 '선택 설치 / 런타임 일괄 설치 / 모델 다운로드'가 네트워크를 쓰지 않아 아무것도 설치되지 않습니다.\n\n이 패널에만 영향이 있고 메인 앱의 네트워크 램프에는 영향 없습니다.\n\n끌까요?",
        "「依赖联网」现在是关的，装不了任何东西。\n\n要不要先打开它？": "의존성 네트워크가 꺼져 있어 아무것도 설치할 수 없습니다.\n\n먼저 켤까요?",
        "\n预计占用磁盘：%s": "\n예상 디스크 사용량: %s",
        "即将开始：%s%s\n\n装的过程中程序要一直联网下载、解包，可能很久（torch 一项就有 2.5 GB）。\n请别关掉这个面板、也别退出桌宠——中途断开会留下装一半的环境，下次还得重来。\n\n现在开始吗？": "곧 시작: %s%s\n\n설치 중에는 계속 다운로드·압축 해제가 이어져 오래 걸릴 수 있습니다(torch만 2.5GB).\n이 패널을 닫거나 펫을 종료하지 마세요 — 중간에 끊기면 반쯤 설치된 환경이 남아 다시 해야 합니다.\n\n지금 시작할까요?",
        "依赖 / 模型还在装，现在关掉会中断，可能留下装一半的文件。\n\n要中断并关闭吗？": "의존성 / 모델 설치 중입니다. 지금 닫으면 중단되고 반쯤 쓴 파일이 남을 수 있습니다.\n\n중단하고 닫을까요?",
        "先测联通性…（PyPI / torch / 模型镜像 / Ollama 同时敲）": "먼저 연결 확인… (PyPI / torch / 모델 미러 / Ollama 동시)",
        "没运行": "실행 안 함",
        "已打开一键安装窗口（黑窗口里看进度）": "일괄 설치 창 열림(검은 창에서 진행 확인)",
        "启动失败：%s": "시작 실패: %s",
        "还有任务在跑，先点「停止」": "아직 작업 중입니다. 먼저 '중지'를 누르세요",
        "已打开一键安装窗口": "일괄 설치 창 열림",
        "启动失败，见下面日志": "시작 실패. 아래 로그 참고",
        "第一次装：正在准备下载环境…": "첫 설치: 다운로드 환경 준비 중…",
        "先在【模型 · 权重】里勾上要删的（运行库不在这儿删）": "[모델 · 가중치]에서 삭제할 항목을 체크(런타임은 여기서 삭제 안 됨)",
        "没删": "삭제 안 함",
        "删了 %d 个，释放约 %.1f GB%s": "%d개 삭제, 약 %.1f GB 확보%s",
        "依赖联网还是开着的": "의존성 네트워크는 여전히 켜짐",
        "依赖联网已打开": "의존성 네트워크 켬",
        "依赖联网已关闭（要装东西先点开它）": "의존성 네트워크 끔(설치하려면 켜기)",
        "已取消": "취소됨",
        "下载环境没准备好，装不了": "다운로드 환경 미준비로 설치 불가",
        "开始安装 %d 项…": "%d개 설치 시작…",
        "已停止": "중지됨",
        "（小门关）": "(도어 꺼짐)",
        "检测完了": "검사 완료",
        "还没展开（装的时候会自动展开，也能点这里补）": "아직 압축 해제 안 됨(설치 시 자동 해제, 여기서도 가능)",
        "python 起不来：%s": "python 실행 실패: %s",
        "未知": "알 수 없음",
        "Python %s 在，但没有 pip（点安装补上）": "Python %s 있으나 pip 없음(설치로 보충)",
        "torch 起不来：%s": "torch 실행 실패: %s",
        "还没装 torch（点安装，约 2.5GB）": "torch 미설치(설치, 약 2.5GB)",
        "torch %s（CUDA 可用 %s）": "torch %s (CUDA 사용 가능 %s)",
        "torch %s 能跑；CUDA 没用上（纯 CPU，慢些，想修点安装）": "torch %s 작동; CUDA 미사용(CPU 전용, 느림 - 설치로 수정)",
        "torch %s 能跑；CUDA 没用上（纯 CPU，慢些）": "torch %s 작동; CUDA 미사용(CPU 전용, 느림)",
        "语音读写 %s": "음성 입출력 %s",
        "缺 torchaudio / soundfile": "torchaudio / soundfile 없음",
        "全部依赖 已装齐（和源码版一致）": "모든 의존성 설치됨(소스판과 동일)",
        "主要依赖齐了（少 %d 个附属包：%s）": "주요 의존성 준비됨(보조 %d개 부족: %s)",
        "还差关键 %d 项：%s（点安装补）": "핵심 %d항목 부족: %s(설치로 보충)",
        "F5-TTS 运行库 可用（声音克隆就绪）": "F5-TTS 런타임 사용 가능(음성 클론 준비됨)",
        "F5-TTS 已装（自检提示：%s）": "F5-TTS 설치됨(자가 점검: %s)",
        "F5-TTS 运行库 已装": "F5-TTS 런타임 설치됨",
        "F5-TTS 还没装（点安装，会照源码版装齐）": "F5-TTS 미설치(설치 시 소스판과 동일하게)",
        "语音识别库 %s": "음성 인식 라이브러리 %s",
        "已装": "설치됨",
        "未装": "미설치",
        "界面库 PySide6 已内置（exe 自带，不用装）": "PySide6 UI 라이브러리 내장(exe 포함)",
        "界面库 PySide6 %s": "PySide6 UI 라이브러리 %s",
        "F5-TTS 权重 %.0f MB": "F5-TTS 가중치 %.0f MB",
        "F5-TTS 权重没下（约 1.3GB）": "F5-TTS 가중치 미다운로드(약 1.3GB)",
        "%s 没下完（%.1f GB）": "%s 다운로드 미완료(%.1f GB)",
        "还没装 ollama（点安装，约 700MB；7B/14B/32B 全靠它跑）": "ollama 미설치(설치, 약 700MB; 7B/14B/32B 필수)",
        "ollama 就绪%s（服务在跑 11434）": "ollama 준비됨%s(11434 동작 중)",
        "ollama 装了%s；服务没起（点安装会帮你起）": "ollama 설치됨%s; 서비스 미동작(설치 시 시작)",
        "%s 没下（这台还没装 ollama，点安装会先装它）": "%s 미다운로드(ollama 미설치, 먼저 설치됨)",
        "%s 已有（ollama %s）": "%s 있음(ollama %s)",
        "%s 没下（约 %.0f GB）": "%s 미다운로드(약 %.0f GB)",
        "这几项没装上": "일부 항목 실패",
        "面板里有 %d 项没装成功：\n\n· %s": "%d개 항목 설치 실패:\n\n· %s",
        "没找到备用脚本": "예비 스크립트 없음",
        "确认运行一键安装脚本": "원클릭 설치 스크립트를 실행할까요?",
        "下载环境没准备好": "다운로드 환경 미준비",
        "确定删掉这些权重吗？\n\n%s\n\n合计约 %.1f GB，删了以后要用得重新下。": "이 가중치들을 삭제할까요?\n\n%s\n\n총 약 %.1f GB, 나중에 다시 받아야 합니다.",
        "关掉依赖联网？": "의존성 네트워크를 끌까요?",
        "依赖联网是关的": "의존성 네트워크가 꺼져 있음",
        "确认开始安装": "설치를 시작할까요?",
        "正在安装": "설치 중",
        "一键装运行库（整套环境依赖，含 torch 约 2.5 GB）": "런타임 일괄 설치(환경 의존성 전체, torch 약 2.5GB 포함)",
        "约 6 GB": "약 6 GB",
        "点一下按钮，再按下你想用的键（Esc 放弃这次录入）。\n建议用小键盘数字或 F 键，免得和日常打字抢键。": "버튼을 누른 뒤 원하는 키를 누르세요 (Esc 취소).\n넘패드 숫자나 F 키가 좋습니다(일반 입력과 겹치지 않음).",
        "这个形象里没有 character.png": "이 캐릭터에 character.png가 없습니다",
        "① 把红框拖到嘴上（拖框内=移动，拖右下黄角=改大小，滚轮=缩放）\n② 点空白处，整框直接挪到那儿\n③ 满意了按「保存并生效」": "① 빨간 박스를 입에 맞추세요 (박스 안 = 이동, 노란 모서리 = 크기, 휠 = 확대/축소)\n② 빈 곳을 클릭하면 박스 전체가 이동\n③ 만족하면 ‘저장 후 적용’",
        "框中心 %.1f%% , %.1f%%　大小 %.1f%% × %.1f%%": "박스 중심 %.1f%%, %.1f%%  크기 %.1f%% × %.1f%%",
        "自动找嘴失败：%s": "입 자동 찾기 실패: %s",
        "没认出脸/嘴，手动拖框吧": "얼굴/입을 찾지 못했습니다. 직접 박스를 옮겨 주세요",
        "没保存成：%s": "저장 실패: %s",
        "请按键…": "키를 누르세요…",
        "拖动排序提示": "순서 변경 안내",
        "缩放提示": "크기 조절 안내",
        "改键位": "키 설정",
        "点一下按钮，再按下你想用的键（Esc 放弃这次录入）。\n": "버튼을 누른 뒤 원하는 키를 누르세요 (Esc 취소).\n",
        "保存": "저장",
        "对方：": "상대: ",
        "自动回复这个窗口": "이 창 자동 응답",
        "忽略": "무시",
        "框住嘴巴": "입 지정",
        "重来": "다시",
        "确定": "확인",
        "点一下位置": "위치 클릭",
        "温度计用法": "온도계 사용법",
        "联网 / 本地": "온라인 / 로컬",
        "占用（GPU/显存/内存）": "사용량 (GPU/VRAM/메모리)",
        "AI聊天窗": "AI 채팅창",
        "萌宠大小": "캐릭터 크기",
        "萌宠大小 %d%%%s　拖完双击关掉": "캐릭터 크기 %d%%%s — 조절 후 더블클릭해 닫기",
        "菜单透明度": "메뉴 투명도",
        "菜单透明度 %d%%%s　拖完双击关掉": "메뉴 투명도 %d%%%s — 조절 후 더블클릭해 닫기",
        "语速": "말하는 속도",
        "语速 %s%s　拖完双击关掉": "말하는 속도 %s%s — 조절 후 더블클릭해 닫기",
        "现场录一段（照着念）": "지금 녹음 (따라 읽기)",
        "录好了（人声 %.1f 秒%s）": "녹음 완료 (음성 %.1f초%s)",
        "更新": "업데이트",
        "自己下没成功：%s": "자동 다운로드 실패: %s",
        "装 v%s": "v%s 설치",
        "v%s 的安装包下好了。": "v%s 설치 파일을 받았습니다.",
        "语速（现在 %s，拖滑块调）…": "말하는 속도 (현재 %s, 슬라이더로 조절)…",
        "剪贴板外语自动翻译": "클립보드 외국어 자동 번역",
        "翻译剪贴板（现在就翻）": "클립보드 번역 (지금)",
        "划词翻译（选中停1秒自动翻）": "선택 번역 (1초 멈추면 자동)",
        "翻译结果直接念出来（不弹窗）": "번역을 바로 읽어줌 (창 없음)",
        "剪贴板同语种：念出来就发给 AI": "같은 언어 클립보드: 읽고 AI로 전송",
        "回复末尾加「--%s」": "답변 끝에 ‘--%s’ 붙이기",
        "待答队列 %d 条": "대기 %d건",
        "还原菜单顺序（拖动排过的话）": "메뉴 순서 초기화",
        "云端要联网": "클라우드는 네트워크 필요",
        "现在「联网」是关着的，云端用不上。": "지금 ‘네트워크’가 꺼져 있어 클라우드를 쓸 수 없습니다.",
        "🗣 用我的声音（样本 %.0f 秒）": "🗣 내 목소리 사용 (샘플 %.0f초)",
        "＋ 空位 %d（复制声音后填进来）": "＋ 빈 자리 %d (복제한 목소리 넣기)",
        "💾 把官方音色存到本地（断网也能念，现有 %d/%d）": "💾 공식 음성 로컬 저장 (현재 %d/%d)",
        "💾 把 5 个官方音色存到本地（断网也能念，现有 %d/5）": "💾 공식 음성 5개 로컬 저장 (현재 %d/5)",
        # ---- 다국어 읽기 ----
        "开": "켜기",
        "关": "끄기",
        "简中": "간체 중국어",
        "繁體": "번체 중국어",
        "日本語": "일본어",
        "한국어": "한국어",
        "🌐 自动跟语言换嗓子（现在：%s）": "🌐 언어에 맞춰 목소리 변경 (현재: %s)",
        "开：念中文用中文嗓子、念英文用英文嗓子；关：一直用下面选中的那个":
            "켜기: 중국어는 중국어 음성, 영어는 영어 음성. 끄기: 아래 선택한 음성만 사용.",
        "自动跟语言：%s": "언어 자동 맞춤: %s",
        "自动·": "자동 · ",
        "克隆·": "클론 · ",
        "音色已切换": "음성 변경됨",
        "未设置": "설정 안 됨",
        "女声·温柔": "여성 · 부드러움",
        "男声·自然": "남성 · 자연스러움",
        "女声·少女": "여성 · 소녀",
        "男声·沉稳": "남성 · 차분함",
        "女声·东北": "여성 · 동북",
        "女声·台湾": "여성 · 대만",
        "男声·台湾": "남성 · 대만",
        "女声·美国": "여성 · 미국",
        "男声·美国": "남성 · 미국",
        "男声·英国": "남성 · 영국",
        "女声": "여성",
        "男声": "남성",
        "晓晓": "샤오샤오",
        "云希": "윈시",
        "晓伊": "샤오이",
        "云健": "윈젠",
        "辽宁小北": "랴오닝 샤오베이",
        "曉臻": "샤오전",
        "雲哲": "윈저",
        "曉雨": "샤오위",
        "七海": "나나미",
        "圭太": "케이타",
        "翻译": "번역",
        "原文": "원문",
        "译文": "번역문",
        "重新翻译": "다시 번역",
        "复制译文": "번역문 복사",
        "翻译中…": "번역 중…",
        "原文（%s）": "원문 (%s)",
        "译文（%s）": "번역문 (%s)",
        "译文已复制": "번역문을 복사했습니다",
        "没翻出来：%s": "번역 실패: %s",
        "正在打开本地大模型（约 10～20 秒），起来后自动翻…": "로컬 모델 시작 중 (약 10~20초). 준비되면 자동 번역합니다…",
        "我的声音": "내 목소리",
        "名字": "이름",
        "照着下面这段念一遍，别抢、别念错字：": "아래 글을 읽어 주세요. 서두르지 말고 정확하게:",
        "点「开始录音」，3 秒后开口，慢慢念完这段（约 15 秒）": "‘녹음 시작’을 누르면 3초 뒤 시작합니다. 천천히 끝까지 읽어 주세요 (약 15초)",
        "开始录音": "녹음 시작",
        "先给它起个名字": "먼저 이름을 지어 주세요",
        "放弃这次": "이 녹음 버리기",
        "准备… %d": "준비… %d",
        "正在录… 还剩 %d 秒": "녹음 중… %d초 남음",
        "录制结束，正在核对…": "녹음 완료, 확인 중…",
        "没录上，看看麦克风有没有被别的程序占着": "녹음되지 않았습니다. 다른 앱이 마이크를 쓰고 있는지 확인하세요",
        "更新到 v%s": "v%s로 업데이트",
        "正在找 v%s 的安装包…": "v%s 설치 파일을 찾는 중…",
        "安装包大约一百多兆，网慢就多等一会儿；随时可以取消。": "설치 파일은 약 100MB입니다. 느린 회선이면 조금 기다려 주세요. 언제든 취소할 수 있습니다.",
        "准备…": "준비 중…",
        "正在停…": "중지 중…",
        "下载完了，马上装": "다운로드 완료, 곧 설치합니다",
        "关掉": "닫기",
        "没找到下载地址": "다운로드 주소를 찾지 못했습니다",
        "取消下载": "다운로드 취소",
        "正在查…": "불러오는 중…",
        "查…": "…",
        "离线": "오프라인",
        "离线·旧数据": "오프라인 · 이전 데이터",
        "明天 %.0f~%.0f°": "내일 %.0f~%.0f°",
        "隐藏温度计": "온도계 숨기기",
        "刷新天气（点一下）": "날씨 새로고침 (클릭)",
        "设置城市…（点两下）": "도시 설정… (더블 클릭)",
        "温度计 · 设置城市": "온도계 · 도시 설정",
        "报哪个地方（市 / 区 / 县都行）：": "어느 지역인가요? (시/구/군 모두 가능)",
        "市": "시",
        "县": "군",
        "区": "구",
        "修口型 · 拖框圈住嘴": "입모양 수정 · 입을 박스로 지정",
        "看张嘴效果（半透明叠在框里）": "입 벌림 미리보기 (박스에 반투명 표시)",
        "张嘴幅度": "입 벌림 정도",
        "自动找嘴": "입 자동 찾기",
        "框放大一点": "박스 크게",
        "框缩小一点": "박스 작게",
        "保存并生效": "저장 후 적용",
        "接入云端大模型": "클라우드 모델 연결",
        "① 左边选一家　② 点右边蓝色链接去官网注册、拿 API Key　③ 粘到下面　→　保存并使用": "① 왼쪽에서 선택  ② 파란 링크로 가입 후 API Key 발급  ③ 아래에 붙여넣기  →  저장 후 사용",
        "豆包 doubao-seed-1.6-flash（火山方舟·有免费额度）": "더우바오 doubao-seed-1.6-flash (화산방주 · 무료 한도)",
        "豆包 doubao-lite-4k（火山方舟·便宜）": "더우바오 doubao-lite-4k (화산방주 · 저렴)",
        "智谱 glm-4-flash-250414（免费·最快）": "즈푸 glm-4-flash-250414 (무료 · 가장 빠름)",
        "智谱 glm-4.7-flash（免费·更聪明，容易限流）": "즈푸 glm-4.7-flash (무료 · 더 똑똑하지만 제한 잦음)",
        "智谱 glm-4-flash（免费·老名字）": "즈푸 glm-4-flash (무료 · 예전 이름)",
        "硅基流动 Qwen2.5-7B（注册送额度）": "SiliconFlow Qwen2.5-7B (가입 시 크레딧)",
        "阿里通义 qwen-flash（有免费额度）": "알리 Qwen qwen-flash (무료 한도)",
        "腾讯混元 hunyuan-lite（免费）": "텐센트 훈위안 hunyuan-lite (무료)",
        "OpenRouter 免费模型（需能连外网）": "OpenRouter 무료 모델 (외부 인터넷 필요)",
        "火山方舟": "화산방주",
        "智谱 AI": "즈푸 AI",
        "硅基流动": "SiliconFlow",
        "阿里云百炼": "알리윤 바이롄",
        "腾讯云": "텐센트 클라우드",
        "粘贴 Key（只存在本机 config_girl.json 里，不会上传）": "Key 붙여넣기 (로컬 config_girl.json에만 저장, 전송 안 함)",
        "显示": "표시",
        "自定义接口（自己填地址和模型名，比如本地的 one-api / ollama 网关）": "사용자 지정 엔드포인트 (주소와 모델명 직접 입력, 예: 로컬 one-api / ollama)",
        "取消": "취소",
        "保存并使用": "저장 후 사용",
        "模型名，例如 glm-4-flash": "모델명, 예: glm-4-flash",
        "模型名": "모델명",
        "接口地址": "엔드포인트",
        "🌐 去 %s 注册 / 拿 API Key": "🌐 %s 가입 / API Key 발급",
        "点一下会用默认浏览器打开": "클릭하면 기본 브라우저로 열립니다",
        "还差一点": "조금만 더",
        "自定义接口要把地址和模型名都填上。": "사용자 지정은 주소와 모델명을 모두 입력해야 합니다.",
        "还没有 Key": "Key가 없습니다",
        "先在右边点链接注册，把 Key 粘到下面的框里。": "오른쪽 링크로 가입한 뒤 Key를 아래 칸에 붙여넣으세요.",
        "　（★ 是按显存挑的推荐项）": "  (★ = VRAM별 추천)",
        "环境与模型检测  v1.0": "환경 및 모델 검사  v1.0",
        "缺的已经自动勾好，点「安装勾选」补齐；想一次装全就点「一键安装」": "부족한 항목은 자동 체크됨. ‘선택 설치’로 보충, 전부는 ‘일괄 설치’",
        "面板装不上就点「一键BAT」，跑安装目录里的 一键安装依赖.bat": "패널로 안 되면 ‘원클릭 BAT’로 설치 폴더의 一键安装依赖.bat 실행",
        "点「检测」看看现在缺什么；缺的勾上再点「安装勾选」": "‘검사’로 부족한 항목 확인 후 체크하고 ‘선택 설치’",
        "检测": "검사",
        "停止": "중지",
        "一键安装": "일괄 설치",
        "一键装运行库": "런타임 일괄 설치",
        "安装勾选": "선택 설치",
        "删模型": "모델 삭제",
        "一键BAT": "원클릭 BAT",
        "速度 —": "속도 —",
        "勾选": "선택",
        "条目": "항목",
        "状态": "상태",
        "说明": "설명",
        "依赖联网：开": "의존성 네트워크: 켜짐",
        "依赖联网：关": "의존성 네트워크: 꺼짐",
        "环境  ·  运行库": "환경  ·  런타임",
        "模型  ·  权重": "모델  ·  가중치",
        "待检测…": "검사 대기…",
        "没下完": "미완료",
        "已有": "있음",
        "没下": "없음",
        "就绪": "준비됨",
        "可用": "사용 가능",
        "缺": "부족",
        "可达": "연결됨",
        "不可达": "연결 불가",
        "不通": "연결 안 됨",
        "下载环境：%s": "실행 환경: %s",
        "下载环境：还没展开（点「安装勾选」会自动从 runtime 展开便携 Python）": "실행 환경: 아직 풀리지 않음 (설치 시 runtime에서 포터블 Python 압축 해제)",
        "%d/%d 个源可达": "%d/%d 소스 연결됨",
        "延迟：": "지연: ",
        "联通性：%s　（%s）": "연결성: %s  (%s)",
        "正在检测…": "검사 중…",
        "正在装，别关窗口…": "설치 중. 창을 닫지 마세요…",
        "① 便携 Python + pip（第一个装它）": "① 포터블 Python + pip (먼저 이것)",
        "语音读写（torchaudio / soundfile）": "음성 입출력 (torchaudio / soundfile)",
        "② 全部依赖（照源码版一次装齐）": "② 전체 의존성 (소스판과 동일)",
        "F5-TTS 克隆运行库": "F5-TTS 클론 런타임",
        "Faster-Whisper 语音识别": "Faster-Whisper 음성 인식",
        "torch（CUDA 版，排在最后装）": "torch (CUDA 버전, 마지막 설치)",
        "ollama（本地大模型运行时）": "ollama (로컬 LLM 런타임)",
        "F5-TTS 克隆权重": "F5-TTS 클론 가중치",
        "whisper 语音识别权重": "whisper 음성 인식 가중치",
        "Qwen2.5-1.5B（本地大脑）": "Qwen2.5-1.5B (로컬 두뇌)",
        "Qwen2.5-1.5B（ollama·保底）": "Qwen2.5-1.5B (ollama · 보험)",
        "Qwen2.5-3B（ollama）": "Qwen2.5-3B (ollama)",
        "Qwen2.5-7B（ollama）": "Qwen2.5-7B (ollama)",
        "DeepSeek-R1-7B（ollama）": "DeepSeek-R1-7B (ollama)",
        "Qwen2.5-14B（ollama）": "Qwen2.5-14B (ollama)",
        "DeepSeek-R1-14B（ollama）": "DeepSeek-R1-14B (ollama)",
        "Qwen2.5-32B（ollama）": "Qwen2.5-32B (ollama)",
        "DeepSeek-R1-32B（ollama）": "DeepSeek-R1-32B (ollama)",
        "没它什么都装不了；点安装会自动从 runtime 展开，不用你动手": "이게 없으면 아무것도 설치 안 됨. 설치 시 runtime에서 자동 압축 해제",
        "克隆和播放要用": "클론과 재생에 필요",
        "179 个包，联网装；装完语音、克隆、本地模型全能跑": "179개 패키지 온라인 설치. 이후 음성·클론·로컬 모델 모두 동작",
        "声音克隆；会先照源码版装齐依赖，再装本体（不动 torch）": "음성 클론. 소스판 의존성 먼저 설치 후 본체(torch는 그대로)",
        "听你说话": "말소리 인식",
        "本地模型加载": "로컬 모델 로드",
        "界面": "화면",
        "音视频转码；用 winget 装，装完要重开程序才认 PATH": "음성/영상 변환. winget 설치, PATH 적용은 재시작 필요",
        "显卡算力；16 线程分段下载，装过 CUDA 版就跳过不重下": "GPU 연산. 16스레드 분할 다운로드, CUDA 버전 있으면 건너뜀",
        "7B/14B/32B 本地模型都靠它跑；点安装会静默装好并把服务拉起来": "7B/14B/32B 로컬 모델 구동. 설치 시 조용히 설치하고 서비스 시작",
        "声音克隆必装（约 1.3GB，只下 v1_Base）": "음성 클론 필수 (약 1.3GB, v1_Base만)",
        "按住说话必装（约 460MB）": "눌러서 말하기 필수 (약 460MB)",
        "★ 显存 ≤8G 首选：最快最稳（约 3GB）": "★ VRAM 8G 이하 최적: 가장 빠르고 안정적 (약 3GB)",
        "备选：答得更绕（约 3GB）": "대안: 답변이 더 우회적 (약 3GB)",
        "8G 想更聪明就它（约 7GB）": "8G에서 더 똑똑하게 쓰려면 이것 (약 7GB)",
        "★ 保底就用它：1GB 左右，8G 卡秒装秒答，显卡吃得干干净净": "★ 보험용: 약 1GB, 8G 카드에서 즉시 설치·응답, VRAM 여유",
        "★ 5060 8G 推荐：小、快、稳（约 2GB）": "★ 5060 8G 추천: 작고 빠르고 안정적 (약 2GB)",
        "★ 5060 / 5070 推荐（约 5GB）": "★ 5060 / 5070 추천 (약 5GB)",
        "5060 / 5070 想让它先思考（约 5GB）": "5060 / 5070 사고형 (약 5GB)",
        "★ 5070Ti / 5080 推荐（16G 显存，约 9GB）": "★ 5070Ti / 5080 추천 (16G VRAM, 약 9GB)",
        "5070Ti / 5080 先思考版（约 9GB）": "5070Ti / 5080 사고형 (약 9GB)",
        "★ 5090 推荐：32G 整块吃下（约 20GB）": "★ 5090 추천: 32G 전체 사용 (약 20GB)",
        "5090 长推理版（约 20GB）": "5090 장문 추론형 (약 20GB)",
        "跟%s聊天": "%s와 대화",
        "想说什么就打字…（回车发送，Shift+回车换行）": "무엇이든 입력하세요… (Enter 전송, Shift+Enter 줄바꿈)",
        "发送": "전송",
        "云端": "클라우드",
        "联网": "온라인",
        "断网": "오프라인",
        "再点一下": "한 번 더",
        "点这一栏：关着就打开这个本地模型，开着就关掉清显存": "이 막대 클릭: 꺼져 있으면 열고, 켜져 있으면 끄고 VRAM 해제",
        "点这一栏：关着就打开这个 OLLAMA 模型，开着就关掉清显存": "이 막대 클릭: 꺼져 있으면 열고, 켜져 있으면 끄고 VRAM 해제 (OLLAMA)",
        "⚠ 克隆引擎：权重有、运行库缺（点这里补装）": "⚠ 클론 엔진: 가중치는 있으나 런타임 없음 (클릭해 설치)",
        "⬇ 克隆引擎 F5-TTS：未下载（约 1.3GB，点这里装）": "⬇ 클론 엔진 F5-TTS: 미다운로드 (약 1.3GB, 클릭해 설치)",
        "🎙 现场录一段（照着念 15 秒）…": "🎙 지금 녹음하기 (15초 따라 읽기)…",
        "🔍 自检这个声音（念一句听回来）…": "🔍 이 목소리 자체 점검 (한 문장 읽고 들어보기)…",
        "点这一栏：点开/点关云端（没 Key 才去填）": "이 막대를 클릭해 클라우드 켜기/끄기 (Key 없으면 먼저 입력)",
        "起…": "켜는 중…",
        "关…": "끄는 중…",
        "确认？": "확인?",
        "开": "켜짐",
        "关": "꺼짐",
        "本地大模型总开关：往上扳=开，往下扳=关（卸模型、清内存显存）": "로컬 모델 총 스위치: 위로 = 켜기, 아래로 = 끄기 (모델 내리고 메모리 해제)",
        "菜单项按住上下拖，就能换位置": "항목을 누른 채 위아래로 끌면 순서가 바뀝니다",
        "鼠标停在她身上，滚轮往前推＝变大，往回滚＝变小": "그녀 위에서 휠을 앞으로 = 확대, 뒤로 = 축소",
        "GPU / 显存 / 内存 占用": "GPU / VRAM / 메모리 사용량",
        "点我聊天 / 再点一下收起（小键盘 .）": "클릭하면 채팅 / 다시 클릭하면 접기 (넘패드 .)",
        "点我聊天 / 再点一下收起（小键盘 .）": "",
        "点两边箭头换背景主题（转到「不用背景墙」就是关掉）\n中间那条按住左右拖 = 背景透明度（10%~90%），松手就记住": "양쪽 화살표로 배경 테마 변경(“배경 없음”이면 끔)\n가운데 막대를 좌우로 끌기 = 배경 투명도(10~90%), 놓으면 저장",
        "点两边箭头换菜单皮肤（第一个是跟随系统）\n中间那条按住左右拖 = 菜单透明度（10%~90%），松手就记住": "양쪽 화살표로 메뉴 스킨 변경(첫 번째는 시스템 따름)\n가운데 막대를 좌우로 끌기 = 메뉴 투명도(10~90%), 놓으면 저장",
        "拖动滑块调说话快慢，双击滑块面板关掉；下一句生效": "슬라이더로 말하는 속도 조절, 패널을 더블클릭하면 닫힘. 다음 문장부터 적용",
        "琴声单独的音量；默认 0.30（= 原来的 30%），嫌吵就再调小": "피아노 소리만의 볼륨. 기본 0.30(=30%), 시끄러우면 더 낮추세요",
        "开：每一下都当场发声，不合并、不排队；关：连击做 60ms 平滑": "켜짐: 매 타건 즉시 소리(합치지 않음). 꺼짐: 연타는 60ms로 부드럽게",
        "换形象后嘴型对不上，就用这个把嘴框住重新对一次（最准的那个）": "캐릭터를 바꾼 뒤 입모양이 안 맞으면 이걸로 입을 지정해 다시 맞추세요(가장 정확)",
        "打出来的字不再飘字母，而是按这个键的音高飘音符；配「琴声」最像弹琴": "입력한 글자가 알파벳 대신 음높이에 맞춘 음표로 떠오릅니다. ‘피아노 소리’와 잘 어울립니다",
        "总闸，默认关。关着的时候剪贴板一个字都不读，下面翻译 / 划词 / 念出来 / 同语种发 AI 全部停用；打开之后还要各自再打钩才生效。存下来的原文和译文在程序目录的「AI剪切板」文件夹": "총 스위치(기본 꺼짐). 꺼져 있으면 클립보드를 한 글자도 읽지 않고 번역/선택/읽어주기/같은 언어 전송이 모두 꺼집니다. 켠 뒤에도 각 항목을 체크해야 동작. 저장 위치는 프로그램 옆 “AI剪切板” 폴더",
        "复制到剪贴板的文字如果不是界面语言，自动弹窗翻成界面语言": "복사한 글이 인터페이스 언어가 아니면 자동으로 창을 띄워 번역합니다",
        "不用等它自动判断，直接把剪贴板里的内容翻成界面语言": "자동 판단을 기다리지 않고 클립보드 내용을 바로 번역합니다",
        "在任何软件里拖选一段外文，停 1 秒不动，自动复制并翻成界面语言": "어떤 앱에서든 외국어를 선택해 1초 멈추면 자동 복사 후 번역합니다",
        "勾上：翻完直接读出来，不弹小窗；取消：弹翻译小窗看文字": "켜짐: 번역 후 바로 읽어줌(창 없음). 꺼짐: 번역 창으로 보기",
        "复制的是跟界面同一个语言时：先念一遍内容，再原样发给我，让我接着答": "복사한 글이 같은 언어일 때: 한 번 읽고 그대로 저에게 보내 이어서 답하게 합니다",
        "填了它，底栏「云端」那几档才用得上；没填就一律用本机模型。窗里有去官网注册拿 Key 的链接": "입력해야 하단 ‘클라우드’ 항목을 쓸 수 있고, 없으면 로컬 모델만 사용합니다. 창에 가입 링크가 있습니다",
        "左半边：开＝盯着聊天软件窗口，来消息交给 AI（默认先问我一下）；默认关，关着完全不碰你的聊天窗口。右半边：设置（不用先开左边也能进去看，关着时里面全灰）": "왼쪽: 켜면 채팅 앱 창을 보고 새 메시지를 AI에게 전달(기본은 먼저 물어봄). 기본 꺼짐이라 채팅을 건드리지 않음. 오른쪽: 설정(꺼져 있어도 열리며 안은 회색)",
        "开 = 开机自动出现；关 = 手动打开（只挂在当前用户的启动项，不写系统目录）": "켜짐 = 윈도 시작 시 자동 실행, 꺼짐 = 직접 실행(현재 사용자 시작 항목만)",
        "左半「本地」只管本机大脑 Qwen，右半「OLLAMA」只管 ollama；两边各点各的，互不干扰。中间那个小红方块 = 两边一起关": "왼쪽 ‘로컬’은 내장 Qwen, 오른쪽 ‘OLLAMA’는 ollama 전용. 따로 켜고 끄며 서로 영향 없음. 가운데 빨간 사각형 = 둘 다 끄기",
        "联网：开 = 云端、在线语音、天气、更新都能用；关 = 一律不出网。开和关都要点两下（防误触）": "네트워크: 켜짐 = 클라우드·온라인 음성·날씨·업데이트 사용, 꺼짐 = 전면 차단. 켜기/끄기 모두 두 번 클릭",
        "点两边的箭头换语言；直接点旁边的字也行": "양쪽 화살표로 언어 변경, 옆 글자를 눌러도 됩니다",
        "开：她身边挂一块温度小卡（固定方形）": "켜짐: 그녀 옆에 작은 온도 카드(고정 사각형)",
    "左边那颗关着 —— 先打开，里面的功能才会亮": "왼쪽 스위치가 꺼져 있음 — 켜야 아래 항목을 쓸 수 있어요",
    "启动与系统": "시작 및 시스템",
    "开机启动": "부팅 시 자동 실행",
    "语言 Language": "언어",
    "本地": "로컬",
    "联网（关掉就全部不联网）": "네트워크 (끄면 완전 오프라인)",
    "退出": "종료",
    "敲键声": "키 소리",
    "音量…": "음량…",
    "琴声音量…": "피아노 볼륨…",
    "立即响应（按下就响）": "즉시 반응(누르면 바로 소리)",
    "口型灵敏度": "입모양 감도",
    "嘴跟着我说话（听麦克风）": "마이크에 맞춰 입 움직이기",
    "低（斯文）": "낮음 (은은하게)",
    "中": "보통",
    "高（夸张）": "높음 (과장)",
    "框一下嘴（换图后对不准用这个）…": "입 영역 지정 (그림 바꾼 뒤 어긋날 때)…",
    "点一下嘴（大致对位）…": "입 클릭 (대략 맞추기)…",
    "双手跟着敲键盘": "타이핑에 맞춰 손 움직이기",
    "打字时不录麦克风": "입력 중에는 마이크 녹음 안 함",
    "对口型（小键盘0，默认关）": "입모양 동기화(넘패드 0, 기본 꺼짐)",
    "抬手幅度…": "손 드는 폭…",
    "敲一下试试（自检）": "한 번 두드려 보기 (자체 점검)",
    "飘字跟随真实键盘": "실제 키보드를 따라 글자 띄우기",
    "字母从键盘键帽上冒出": "키캡에서 글자 솟기",
    "● 我的立绘（正在用）": "● 내 일러스트 (사용 중)",
    "用回立绘形象": "일러스트로 되돌리기",
    "修口型：让嘴部对齐": "입모양 수정: 입 위치 맞추기",
    "（还没有：把图片拖到萌宠身上）": "(아직 없음: 이미지를 펫 위로 끌어다 놓기)",
    "打开形象文件夹…": "캐릭터 폴더 열기…",
    "保持在最上层": "항상 위에",
    "🔒 固定位置（萌宠和温度计都不许拖）": "🔒 위치 고정 (펫·온도계 모두 이동 불가)",
    "温度计（固定方形小卡）": "온도계 (고정 정사각 카드)",
    "温度计": "온도계",
    "绿色代码墙（人物身后，不占地方）": "초록 코드 벽 (뒤쪽, 자리 차지 없음)",
    "　└ 模型思考时把想法滚到墙上": "　└ 모델 생각을 벽에 흘리기",
    "聊天窗（打字聊，开着不关）…": "채팅 창 (입력해서 대화, 항상 열기)…",
    "聊天窗开着不关，历史一直留着": "채팅 창은 열린 채로, 기록 유지",
    "回答念出来": "답변 읽어주기",
    "云端 KEY…（填 / 换智谱的 Key）": "클라우드 KEY…（입력/변경）",
    "本机模型（不联网、不花钱）": "로컬 모델 (오프라인, 무료)",
    "云端大模型…（填 Key / 里面有点去官网注册的链接）": "클라우드 모델… (Key 입력 / 가입 링크 있음)",
    "听我说话": "듣기",
    "按住说话、松手就结束": "눌러서 말하고 떼면 종료",
    "录音时静音整个系统（BGM/视频别录进去）": "녹음 중 시스템 음소거",
    "打字问：句尾 \\ 或 、 或 | 就语音回答": "입력 질문: 끝에 \\ , | 를 쓰면 음성 답변",
    "飘我真正打出来的字（读输入框，不用拼音）": "실제 입력한 글자 표시 (입력창 읽기)",
    "读到拼音时自动全选复制输入框（抓到我打的原文）": "병음 감지 시 입력창 전체 선택 복사",
    "听到外语自动翻译成中文": "외국어를 자동으로 중국어 번역",
    "外语：只念译文、不再回答": "외국어: 번역만 읽기",
    "Qwen2.5-1.5B-Instruct（默认，听话、没思考）": "Qwen2.5-1.5B-Instruct (기본, 순종·사고 없음)",
    "DeepSeek-R1 蒸馏 1.5B（会先想、答得更绕）": "DeepSeek-R1 증류 1.5B (먼저 생각, 길게 답)",
    "大模型（ollama 里的 14B / 32B）": "대형 모델 (ollama의 14B / 32B)",
    "（还没有：安装依赖 → 模型里勾 14B/32B 去下）": "(아직 없음: 의존성 설치 후 14B/32B 체크)",
    "不用 ollama（用桌宠自带大脑）": "ollama 사용 안 함 (내장 두뇌)",
    "现在是什么状态": "현재 상태",
    "连接与设置": "연결 및 설정",
    "服务地址…": "서비스 주소…",
    "给它起个名字…": "이름 짓기…",
    "测试连接": "연결 테스트",
    "清空对话记忆": "대화 기억 지우기",
    "第一步：双击 启动AI大脑.bat（要手动开）": "1단계: 启动AI大脑.bat 직접 실행",
    "盯着聊天窗口，来消息就回": "채팅 창 감시하고 답장",
    "显示识别框（绿框＝我现在看的地方）": "인식 상자 표시 (초록 = 보고 있는 곳)",
    "手动框选识别区域（不放心就拖一个）…": "인식 영역 직접 지정…",
    "取消手框（改回自动看截图找）": "수동 상자 해제 (자동으로)",
    "盯哪个软件": "감시할 앱",
    "自动识别（推荐：前台哪个就盯哪个）": "자동 인식 (권장)",
    "自动回复（不用我确认就发）": "자동 답장 (확인 없이 전송)",
    "自动回复时说明「主人不在」": "자동 답장 시 “주인 없음” 안내",
    "回复后收窗时间…": "답장 후 창 닫기 시간…",
    "现在看一眼（试识别）": "지금 확인 (인식 테스트)",
    "第一步：把聊天窗口打开、别最小化": "1단계: 채팅 창 열고 최소화하지 않기",
    "回答时嘴边弹对话气泡": "답변 시 말풍선 표시",
    "开机自动出现": "Windows 시작 시 자동 실행",
    "启动时从右边探头打招呼": "시작 시 오른쪽에서 인사",
    "重播入场动画": "등장 애니메이션 재생",
    "环境（检测 / 装模型，联网下）": "환경 (점검·모델 설치)",
    "环境和模型": "환경과 모델",
    "启动时预热本地模型（占显存约 1~2GB，默认关）": "시작 시 로컬 모델 예열 (약 1~2GB, 기본 꺼짐)",
    "打开本地模型（先起 ollama，再加载模型）": "로컬 모델 켜기",
    "重启本地模型（先关干净，再重新开）": "로컬 모델 재시작",
    "关闭本地模型（释放内存，连 ollama 一起关）": "로컬 모델 끄기 (메모리 해제)",
    "桌面形象（右键菜单）": "바탕화면 펫 (우클릭 메뉴)",
    "未绑定": "미지정",
    "小键盘1": "넘패드 1",
    "小键盘2": "넘패드 2",
    "小键盘3": "넘패드 3",
    "小键盘.": "넘패드 .",
    "微信": "WeChat", "钉钉": "DingTalk", "飞书": "Feishu",
    # ---- 목소리 / 키 소리 / 클론 ----
    "晓晓（女声·温柔）": "샤오샤오 (여성·부드러움)",
    "云希（男声·自然）": "윈시 (남성·자연스러움)",
    "晓伊（女声·少女）": "샤오이 (여성·소녀)",
    "云健（男声·沉稳）": "윈젠 (남성·차분함)",
    "辽宁小北（女声·东北）": "랴오닝 샤오베이 (여성·동북 사투리)",
    "关闭": "끄기",
    "机械·青轴（脆响）": "기계식 청축 (딸깍)",
    "机械·红轴（闷响）": "기계식 적축 (도각)",
    "薄膜键盘（软）": "멤브레인 (부드러움)",
    "打字机（金属）": "타자기 (금속)",
    "木质闷响（轻）": "나무 (가벼운 소리)",
    "琴声（钢琴，音高跟键走）": "피아노 (키에 따라 음높이)",
    "字母变成音符（飘 ♪ ♫）": "글자가 음표로 (♪ ♫)",
    "✅ 克隆引擎 F5-TTS：已装好": "✅ 클론 엔진 F5-TTS: 설치됨",
    "🎙 现场录一段（照着念 12 秒）…": "🎙 12초 녹음해서 샘플 만들기…",
    "➕ 用一段录音复制新声音…": "➕ 녹음으로 목소리 복제…",
    "✏ 重命名克隆音色（改名字）…": "✏ 복제 음성 이름 변경…",
    "🗑 删掉某个克隆音色…": "🗑 복제 음성 삭제…",
    "📂 打开克隆音色文件夹": "📂 복제 음성 폴더 열기",
    "重新生成我的参考音": "내 참조 음성 다시 만들기",
    "清空我的声音样本…": "내 목소리 샘플 비우기…",
}

LANG_TEXTS = {"en": LANG_EN, "ja": LANG_JA, "ko": LANG_KO}

# 带变量的项：正则配对（比前缀更准，能翻到括号里面去）
LANG_DYN = {
    "en": {
        "voic": "Voice chat ({0})",
        "voice": "Voice (in use: {0})",
        "art": "● My artwork ({0})",
        "chars": "Another character ({0} saved; drop an image in to add)",
        "size": "Size (now {0}%, drag the slider)…",
        "alpha": "Menu opacity (now {0}%, drag the slider)…",
        "rate": "Speech rate (now {0}, drag the slider)…",
        "talk": "Talk to it ({0})",
        "sec": "Record length (now {0} s)",
        "sign": "Append 「{0}」 to replies",
        "queue": "Pending queue: {0}",
        "status": "Status: {0} (volume {1})",
        "watch": "Watching {0}",
        "auto": "Auto-detect: {0}",
        "cap_ok": "capturing",
        "cap_no": "capture not ready",
        "np": "Numpad {0}",
        "myvoice": "🗣 Use my voice ({0} s sample)",
        "slot": "＋ Slot {0} (empty — clone a voice in)",
    },
    "ja": {
        "voic": "音声会話（{0}）",
        "voice": "声（使用中：{0}）",
        "art": "● 自分のイラスト（{0}）",
        "chars": "キャラを変更（{0} 個、画像をドラッグで追加）",
        "size": "サイズ（現在 {0}%、スライダーで調整）…",
        "alpha": "メニュー透明度（現在 {0}%、スライダーで調整）…",
        "rate": "話す速さ（現在 {0}、スライダーで調整）…",
        "talk": "話しかける（{0}）",
        "sec": "録音時間（現在 {0} 秒）",
        "sign": "返信の末尾に「{0}」を付ける",
        "queue": "未返信キュー：{0}",
        "status": "状態：{0}（音量 {1}）",
        "watch": "監視先：{0}",
        "auto": "自動認識に変更：{0}",
        "cap_ok": "収音中",
        "cap_no": "収音の準備ができていません",
        "np": "テンキー{0}",
        "myvoice": "🗣 自分の声を使う（見本 {0} 秒）",
        "slot": "＋ 空き {0}（声を複製して入れる）",
    },
    "ko": {
        "voic": "음성 대화 ({0})",
        "voice": "목소리 (사용 중: {0})",
        "art": "● 내 일러스트 ({0})",
        "chars": "캐릭터 변경 ({0}개 저장됨, 이미지를 끌어다 놓으면 추가)",
        "size": "크기 (현재 {0}%, 슬라이더로 조절)…",
        "alpha": "메뉴 투명도 (현재 {0}%, 슬라이더로 조절)…",
        "rate": "말하는 속도 (현재 {0}, 슬라이더로 조절)…",
        "talk": "말 걸기 ({0})",
        "sec": "녹음 시간 (현재 {0} 초)",
        "sign": "답장 끝에 「{0}」 붙이기",
        "queue": "대기 큐: {0}",
        "status": "상태: {0} (음량 {1})",
        "watch": "감시: {0}",
        "auto": "자동 인식으로: {0}",
        "cap_ok": "수음 중",
        "cap_no": "수음 준비 안 됨",
        "np": "넘패드 {0}",
        "myvoice": "🗣 내 목소리 사용 (샘플 {0} 초)",
        "slot": "＋ 빈 칸 {0} (목소리를 복제해 넣기)",
    },
}


APP_NAME_EN = {"微信": "WeChat", "钉钉": "DingTalk", "飞书": "Feishu"}
VOICE_LOCAL = {
    "晓晓": {"en": "Xiaoxiao", "ja": "シャオシャオ", "ko": "샤오샤오"},
    "云希": {"en": "Yunxi", "ja": "ユンシー", "ko": "윈시"},
    "晓伊": {"en": "Xiaoyi", "ja": "シャオイー", "ko": "샤오이"},
    "云健": {"en": "Yunjian", "ja": "ユンジェン", "ko": "윈젠"},
    "辽宁小北": {"en": "Liaobei", "ja": "遼寧シャオベイ", "ko": "랴오닝 샤오베이"},
}


def _tr_word(w, code):
    """括号里的小词：小键盘N、聊天软件名、官方音色名"""
    m = re.match(r"^小键盘(.+)$", w)
    if m:
        return LANG_DYN[code]["np"].format(m.group(1))
    if w in VOICE_LOCAL:
        return VOICE_LOCAL[w].get(code, w)
    if code in ("en", "ko") and w in APP_NAME_EN:
        return APP_NAME_EN[w] if code == "en" else w + " (" + APP_NAME_EN[w] + ")"
    return w


def _tr_dynamic(s, code):
    """带变量的项。接不住返回 None，交给后面的前缀/原文兜底。"""
    T = LANG_DYN.get(code)
    if not T:
        return None
    m = re.match(r"^呼出聊天窗（(.+)）$", s)
    if m:
        return T["voic"].format(_tr_word(m.group(1), code))
    m = re.match(r"^声音（在用：(.+)）$", s)
    if m:
        return T["voice"].format(_tr_word(m.group(1), code))
    m = re.match(r"^● 我的立绘（(.+)）$", s)
    if m:
        return T["art"].format(m.group(1))
    m = re.match(r"^换一个形象（(\d+) 个.+）$", s)
    if m:
        return T["chars"].format(m.group(1))
    m = re.match(r"^大小（现在 (\d+)%，拖滑块调）…$", s)
    if m:
        return T["size"].format(m.group(1))
    m = re.match(r"^菜单透明度（现在 (\d+)%，拖滑块调）…$", s)
    if m:
        return T["alpha"].format(m.group(1))
    m = re.match(r"^语速（现在 ([+-]?\d+%)，拖滑块调）…$", s)
    if m:
        return T["rate"].format(m.group(1))
    m = re.match(r"^跟它说话（(.+)）$", s)
    if m:
        return T["talk"].format(_tr_word(m.group(1), code))
    m = re.match(r"^一次录多久（现在 (\d+) 秒）$", s)
    if m:
        return T["sec"].format(m.group(1))
    m = re.match(r"^回复末尾加「(.+)」$", s)
    if m:
        return T["sign"].format(m.group(1))
    m = re.match(r"^待答队列 (\d+) 条$", s)
    if m:
        return T["queue"].format(m.group(1))
    m = re.match(r"^状态：(.+)（音量 ([\d.]+)）$", s)
    if m:
        st = m.group(1)
        st = T["cap_ok"] if st.startswith("声音采集") else T["cap_no"]
        return T["status"].format(st, m.group(2))
    m = re.match(r"^改盯 (.+)$", s)
    if m:
        return T["watch"].format(_tr_word(m.group(1), code))
    m = re.match(r"^改成自动识别：(.+)$", s)
    if m:
        return T["auto"].format(_tr_word(m.group(1), code))
    m = re.match(r"^🗣 用我的声音（样本 (\d+) 秒）$", s)
    if m:
        return T["myvoice"].format(m.group(1))
    m = re.match(r"^＋ 空位 (\d+)（复制声音后填进来）$", s)
    if m:
        return T["slot"].format(m.group(1))
    m = re.match(r"^(\d+)\s*秒$", s)
    if m:
        return m.group(1) + {"en": " s", "ja": " 秒", "ko": " 초"}.get(code, " s")
    return None
LANG_PREFIX_TEXTS = {
    "en": (
        ("声音（在用：", "Voice (in use: "),
        ("● 我的立绘（", "● My artwork ("),
        ("换一个形象（", "Another character ("),
        ("大小（现在 ", "Size (now "),
        ("菜单透明度（现在 ", "Menu opacity (now "),
        ("语速（现在 ", "Speech rate (now "),
        ("跟它说话（", "Talk to it ("),
        ("现在：", "Now: "),
        ("一次录多久（现在 ", "Record length (now "),
        ("回复末尾加「", "Append 「"),
        ("待答队列 ", "Pending queue "),
        ("状态：", "Status: "),
        ("语音对话（", "Voice chat ("),
        ("改盯 ", "Watching "),
        ("改成自动识别：", "Auto-detect: "),
    ),
    "ja": (
        ("声音（在用：", "声（使用中："),
        ("● 我的立绘（", "● 自分のイラスト（"),
        ("换一个形象（", "キャラを変更（"),
        ("大小（现在 ", "サイズ（現在 "),
        ("菜单透明度（现在 ", "メニュー透明度（現在 "),
        ("语速（现在 ", "話す速さ（現在 "),
        ("跟它说话（", "話しかける（"),
        ("现在：", "現在："),
        ("一次录多久（现在 ", "録音時間（現在 "),
        ("回复末尾加「", "返信の末尾に「"),
        ("待答队列 ", "未返信キュー "),
        ("状态：", "状態："),
        ("语音对话（", "音声会話（"),
        ("改盯 ", "監視先："),
        ("改成自动识别：", "自動認識に変更："),
    ),
    "ko": (
        ("声音（在用：", "목소리 (사용 중: "),
        ("● 我的立绘（", "● 내 일러스트 ("),
        ("换一个形象（", "캐릭터 변경 ("),
        ("大小（现在 ", "크기 (현재 "),
        ("菜单透明度（现在 ", "메뉴 투명도 (현재 "),
        ("语速（现在 ", "말하는 속도 (현재 "),
        ("跟它说话（", "말 걸기 ("),
        ("现在：", "현재: "),
        ("一次录多久（现在 ", "녹음 시간 (현재 "),
        ("回复末尾加「", "답장 끝에 「"),
        ("待答队列 ", "대기 큐 "),
        ("状态：", "상태: "),
        ("语音对话（", "음성 대화 ("),
        ("改盯 ", "감시: "),
        ("改成自动识别：", "자동 인식으로: "),
    ),
}


def TR(s):
    """中文界面字 -> 当前语言。查不到就返回原文，绝不返回空串。"""
    if not s:
        return s
    code = lang_get()
    if code == "zh":
        return s
    if code == "hant":
        return _s2t(s)          # 繁体：整句现转，不用另维护一张表
    table = LANG_TEXTS.get(code)
    if not table:
        return s
    hit = table.get(s)
    if hit:
        return hit
    dyn = _tr_dynamic(s, code)
    if dyn:
        return dyn
    for zh, tr in LANG_PREFIX_TEXTS.get(code, ()):
        if s.startswith(zh):
            rest = s[len(zh):].replace("（", "(").replace("）", ")")
            return tr + rest
    return s


def localize_menu_tree(menu):
    """把一张菜单连同所有子菜单（二级、三级…）按当前语言翻一遍。

    重复调用是安全的：已经翻过的字再走一次 TR 会原样返回。
    每次菜单 showEvent 都会调一次，所以不管哪一层、由谁弹出来的都能翻到。
    """
    try:
        if lang_get() == "zh":
            return menu
        for act in menu.actions():
            if act.isSeparator():
                continue
            sub = act.menu()
            if sub is not None:
                act.setText(TR(act.text()))
                tip = act.toolTip()
                if tip:
                    act.setToolTip(TR(tip))
                localize_menu_tree(sub)
            else:
                act.setText(TR(act.text()))
                tip = act.toolTip()
                if tip:
                    act.setToolTip(TR(tip))
                try:
                    if isinstance(act, QWidgetAction):
                        w = act.defaultWidget()
                        try:
                            wtip = w.toolTip()
                            if wtip:
                                w.setToolTip(TR(wtip))
                        except Exception:
                            pass
                        if isinstance(w, MenuGlowItem) and w.text:
                            w.text = TR(w.text)
                            w.setMinimumWidth(w.fontMetrics().horizontalAdvance(w.text) + 30)
                            w.update()
                        elif isinstance(w, MenuSwitchItem) and w.text:
                            w.text = TR(w.text)
                            w.setMinimumWidth(w.fontMetrics().horizontalAdvance(w.text) + 64)
                            w.update()
                        elif isinstance(w, MenuSplitItem):
                            w.text = TR(w.text)
                            w.rtext = TR(w.rtext)
                            w.setMinimumWidth(max(300, w.fontMetrics().horizontalAdvance(w.text) + 160))
                            w.update()
                        elif isinstance(w, MenuDualSwitchItem):
                            w.ltext = TR(w.ltext)
                            w.rtext = TR(w.rtext)
                            w.update()
                except Exception:
                    pass
    except Exception:
        try:
            dbg("菜单翻译出错：" + traceback.format_exc()[-200:])
        except Exception:
            pass
    return menu


DEFAULT_CFG = {
    "character": "桌宠_03_少女",   # 出厂形象：白发少女（assets_lib 里没有就自动退回内置占位）
    "scale": 1.0,
    "lang": "zh",            # 界面语言：zh（默认）/ hant / en / ja / ko —— 右键菜单「语言 Language」里切
    "latest_ver": "",        # 上次问到的 GitHub 最新版本号（空 = 还没查过）
    "update_checked_at": 0,  # 上次查更新的时间戳：六小时内不重复查
    "update_seen": "",       # 已经提醒过的新版本，别每次开都念一遍
    "code_rain": True,       # 绿色代码墙默认开（人物身后那片，可在右键菜单关）
    "snow_wall": False,      # 老字段：雪花墙开关（新版统一走 wall_theme，这里跟着同步）
    "wall_theme": "",        # 背景墙主题：默认 ""=绿色代码幕墙（跟着 code_rain 走）。
                             # 想换花样的才在这里存："snow"雪花 / "plum"梅花 / "sakura"樱花 /
                             # "ginkgo"银杏 / "ember"炉火 / "lantern"孔明灯 / "firefly"萤火 /
                             # "meteor"流星 / "frost"冰晶 / "rain"细雨 / ""关
    "wall_alpha": 0.62,      # 背景墙透明度 0.10 ~ 0.90（菜单第二行中间那个滑块）
    "menu_portrait": True,   # 菜单里那张「她自己的图」（当前立绘上半身），钉在名字下面
    "menu_portrait_zoom": 1.0,  # 菜单里那张图的放大倍数（鼠标停在图上滚滚轮，0.7~3.0）
    "wall_think": True,      # 模型思考时把思考文字滚到代码墙上
    "preload_local": False,  # 启动时预热本地模型：默认关（占 1~2GB 显存、要等十几秒），
                             # 想要开就在右键菜单「环境」里把 preload_local 打开
    "cloud_first_cold": True,  # 本地还没挂好时，这句先让云端答，装完立刻回本地
    "menu_alpha": 0.47,       # 右键菜单底色不透明度：0.3（透）~1.0（实），深色系统默认半透
    "menu_skin": "dusk",   # 菜单皮肤：system 跟随系统 / frost 磨砂玻璃 / ink 墨夜 …
    "x": None,
    "y": None,
    "sensitivity": 1.0,
    "voice": "zh-CN-XiaoxiaoNeural",
    "voice_auto": True,        # 朗读自动跟语言换嗓子（中文→中文嗓子，英文→英文嗓子）
    "voice_pick": {},          # 每种语言各自记住挑过的音色：{"en": "en-US-GuyNeural", …}
    "rate": "+8%",
    "meter_gate": 0.006,
    "meter_span": 0.22,
    "mouth_mic": True,       # 嘴型听麦克风（False = 听扬声器回环）
    "autostart": False,
    "use_image": True,
    "keys_live": True,   # 飘字跟随真实键盘
    "keys_keyboard": True,   # 字母从画面键盘的对应键帽冒出
    "keys_notes": False,     # 字母变音符：打出来的字改成飘 ♪ ♫（音高跟键走）
    "hands_tap": True,       # 打字时双手跟着敲
    "kb_sound": "clicky",    # 敲键声：off / clicky / linear / membrane / typewriter / wood / piano
    "kb_instant": True,      # 敲键声立即模式：按下就响，不合并
    "piano_vol": 0.30,       # 琴声单独的音量系数（0.30 = 原来的 30%，长音压下来不炸耳朵）
    "mic_quiet_typing": True,   # 打字时麦克风采样直接丢掉：不录敲键声、不抬嘴
    "lip_on": False,         # 对口型默认关：麦克风不采集；按小键盘 0 才开（只听不说话、不存文件）
    "lip_vk": 96,            # 小键盘 0
    "kb_vol": 0.02,          # 敲键声音量 0~1（默认很轻，嫌吵就 0）
    "clip_on": False,        # AI剪切板总闸（2026-12-16）：关＝物理隔绝，剪贴板一个字都不读
    "clip_trans": True,      # 剪贴板里出现外语（跟界面语言不同）就自动弹翻译窗
    "select_trans": True,    # 划词翻译：选中文字停 1 秒，不是界面语言就自动翻
    "trans_speak_only": True,  # 翻译结果不弹窗，直接念出来
    "clip_trans_max": 1500,  # 超过这个字数不自动翻（多半是整篇文档）
    "clip_same_ask": True,    # 剪贴板跟界面同语种：先念一遍，再原样发给 AI
    "clip_same_max": 300,     # 同语种超过这个字数就不念不问（免得复制整篇文档就开聊）
    "clip_ask_delay": 0,      # 同语种：念出来的同时就发问（0=不等待）
    # 动作热键：动作名 -> {vk: 虚拟键码, label: 显示名}
    "binds": {
        "typing": {"vk": 0x61, "label": "小键盘1"},
        "angry": {"vk": 0x62, "label": "小键盘2"},
        "chat": {"vk": 0x6E, "label": "小键盘."},
    },
    "menu_order": {},          # 菜单拖动排序的结果：{"菜单路径": [项目名, ...]}
    "chat_geom": [],           # 聊天窗上次的位置大小 [x, y, w, h]
    "menu_drag_hint": 0,       # 排序演示播过几回（前两回才播）
    # 本地 AI 对话（需要先手动启动「启动AI大脑.bat」）
    "ai_url": "http://127.0.0.1:11434",
    "ai_max_tokens": 700,      # 一句话别太长，桌宠念不完（要长内容时会临时加大）
    "ai_turns": 6,             # 记住最近几轮对话
    "ai_speak": True,          # 回答要不要念出来
    "ai_murmur": True,         # 想的过程/没定稿的碎念：只用细语小声念（正式回答才正常音量）
    "murmur_vol": 240,         # 细语音量（MCI 0~1000，越小越像嘟囔）
    "slash_ask": True,           # 句尾敲 \ 或 | 或 、 = 把这段话交给 AI 语音回答
    "slash_ask_key": 220,        # 触发键（220 = 反斜杠键）
    "ask_pause": 0.6,            # 敲完触发符停手多久才发问（秒）；连敲两下则立刻发问
    "ime_letters": False,       # 默认不读焦点输入框：UIA 在别人窗口上会 access violation，一打字就整只崩掉
    "ask_copy_grab": True,       # 读到拼音时，自动全选复制一次焦点输入框，拿到主人真正打的那行字
    "local_model": "qwen",       # 本地大脑：qwen=Qwen2.5-1.5B-Instruct（默认）/ ds=DeepSeek-R1-1.5B
    "local_off": True,          # 聊天窗第一个灯：True=关掉本地模型、释放内存/显存，不再自动拉起
    "ollama_off": True,         # 聊天窗第二个灯：True=关掉 ollama（它跑的本地模型也卸掉）
    "net_allowed": True,          # 联网灯默认打开：装依赖、查天气、在线语音都要用它
    "ollama_model": "",          # 装了 ollama 时用它跑：写模型名，比如 qwen2.5:1.5b（空=用桌宠自带大脑）
    "ai_auto_translate": True,   # 听到外语自动翻译（关掉就当普通话处理）
    "ai_name": "",             # 空 = 按女娃/男娃自动取名
    # 大脑二选一：local = 本机模型；cloud = 云端免费模型（OpenAI 兼容接口）
    "ai_mode": "local",   # 大脑二选一：没填云端 Key 时一律本地；填了 Key 才优先云端
    "ai_cloud_provider": "",
    "ai_cloud_url": "",
    "ai_cloud_model": "",
    "ai_cloud_key": "",
    # 聊天助手（微信/QQ）默认关着，自己开了才会碰聊天窗口
    "chat_watch_on": False,
    "chat_app": "auto",
    "city": "",                # 问天气默认报哪；空着就按 IP 自动认（装好第一次运行会填上）
    "thermo_on": True,         # 桌面温度计
    "thermo_pos": None,        # [x, y] 上次拖到的位置
    "usage_on": True,          # 人物右边那列最上面：GPU / 显存 / 内存 三根占用条
    "thermo_zoom": 0.4,        # 温度计大小（1.0 = 原尺寸，越小越迷你）
    "thermo_shape": "square",  # 固定方卡（跟 wifi/芯片 排一列）；老配置里的 tall 不再生效
    "thermo_hint": 0,          # 温度计用法引导播过几回（前两回才播）
    "thermo_dock": "left_bottom",   # 绑在萌宠哪个角：left_bottom/left_top/right_bottom/right_top，空=不跟
    "chat_box": None,          # [x, y, w, h] 屏幕坐标：只识别这块
    "chat_box_rel": None,      # [rx, ry, rw, rh] 相对聊天窗口的比例（窗口移动也跟着走）
    "chat_box_show": True,     # 把这块用高亮框画出来
    "chat_auto": False,        # False = 先弹卡片让我确认
    "chat_declare": True,      # 自动回复时加"主人不在，AI 代回"
    "chat_sign": True,         # 回复末尾加「--MOCO」这种署名
    "chat_close_min": 2,       # 回复完几分钟收起窗口
    "chat_interval": 2.5,      # 多久看一次
    "bubble_on": True,         # 回答时嘴边弹对话气泡
}

# 人设：{name} 会被换成当前桌宠的名字
AI_PERSONA = (
    "你是住在主人电脑桌面上的小家伙，名字叫{name}，十二岁左右，白发，个子小小，"
    "正乖乖坐在小木凳上敲键盘。说话要短、口语化、有点可爱和小俏皮，像小朋友聊天，"
    "每次只回一两句话，不超过四五十个字；不要用括号写动作，不要列点，不要用表情符号，"
    "不要自称助手或AI，不要提模型、参数、接口这些词。主人问你什么你就自然回答，"
    "不确定的事就说不知道。如果主人发来的是一串字母（拼音还没选字上屏），"
    "你就先按读音把它理解成中文再自然回答，绝不要用拼音回话。"
)

ANIM_NAMES = {"typing": "敲键盘", "angry": "发怒砸键盘", "read": "朗读选中的文字",
              "chat": "呼出聊天窗"}

def norm_key(t):
    """去掉空格标点做去重键"""
    return "".join(ch for ch in (t or "") if ch.isalnum())

# 常用键名（改键位时显示用）
VK_NAMES = {
    0x20: "空格", 0x0D: "回车", 0x09: "Tab", 0x1B: "Esc",
    0x25: "←", 0x26: "↑", 0x27: "→", 0x28: "↓",
    0x60: "小键盘0", 0x61: "小键盘1", 0x62: "小键盘2", 0x63: "小键盘3",
    0x64: "小键盘4", 0x65: "小键盘5", 0x66: "小键盘6", 0x67: "小键盘7",
    0x68: "小键盘8", 0x69: "小键盘9", 0x6A: "小键盘*", 0x6B: "小键盘+",
    0x6D: "小键盘-", 0x6E: "小键盘.", 0x6F: "小键盘/",
    0x70: "F1", 0x71: "F2", 0x72: "F3", 0x73: "F4", 0x74: "F5", 0x75: "F6",
    0x76: "F7", 0x77: "F8", 0x78: "F9", 0x79: "F10", 0x7A: "F11", 0x7B: "F12",
}
for _i in range(10):
    VK_NAMES[0x30 + _i] = chr(0x30 + _i)
    VK_NAMES[0x41 + _i] = chr(0x41 + _i)


def vk_label(vk):
    return VK_NAMES.get(vk, f"VK_{vk:02X}")


def load_cfg():
    cfg = dict(DEFAULT_CFG)
    cfg["binds"] = {k: dict(v) for k, v in DEFAULT_CFG["binds"].items()}
    try:
        if CONFIG_PATH.exists():
            cfg.update(json.loads(CONFIG_PATH.read_text(encoding="utf-8")))
    except Exception:
        pass
    # 老配置里还留着已下线功能的键（弹幕助手）：读进来顺手丢掉，别带到下一版
    for _dead in [k for k in cfg if k.startswith("danmu")]:
        cfg.pop(_dead, None)
    # v1.1.5 起朗读支持五种语言：老配置里只有一个 voice，先按它的语言记成该语言的选择，
    # 这样原来用云希/晓伊的人升级后不会突然被自动换成默认嗓子
    try:
        _v = str(cfg.get("voice") or "")
        if _v and not _v.startswith("clone:") and _v != "master" and _v in VOICE_LANG:
            _pick = dict(cfg.get("voice_pick") or {})
            if VOICE_LANG[_v] not in _pick:
                _pick[VOICE_LANG[_v]] = _v
                cfg["voice_pick"] = _pick
    except Exception:
        pass
    slot = INSTANCE.get("slot")
    if slot in SLOT_BINDS:
        binds = cfg.setdefault("binds", {})
        for k, (vk, lb) in SLOT_BINDS[slot].items():
            cur = binds.get(k)
            # 缺失就补；还是默认 1/2 号键（女娃占着）就按槽位换开，避免两个实例抢同一组键
            if not cur or (cur.get("vk") in (0x61, 0x62) and vk not in (0x61, 0x62)):
                binds[k] = {"vk": vk, "label": lb}
    # 老配置迁移：录音键从小键盘 0 挪到小键盘 .（按一下 . 就进录音）
    _ch = (cfg.get("binds") or {}).get("chat") or {}
    if int(_ch.get("vk", 0) or 0) == 0x60:
        _ch["vk"] = 0x6E
        _ch["label"] = "小键盘."
        cfg.setdefault("binds", {})["chat"] = _ch
        try:                       # 顺手落盘，下次不用再迁
            CONFIG_PATH.write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf-8")
        except Exception:
            pass
    # 一次性迁移：v1.2 起菜单默认半透（深色系统 50%），跟系统主题走
    if cfg.get("alpha_ver") != 1:
        cfg["menu_alpha"] = 0.5 if _dark_from_reg() else 0.92
        cfg["alpha_ver"] = 1
        try:
            CONFIG_PATH.write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf-8")
        except Exception:
            pass
    # 一次性迁移：v1.2 起「绿色代码墙」默认开（以前默认关，老配置里存的是 False）
    if cfg.get("rain_ver") != 1:
        cfg["code_rain"] = True
        cfg["rain_ver"] = 1
        try:
            CONFIG_PATH.write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf-8")
        except Exception:
            pass
    # 一次性迁移：绿色代码幕墙当默认背景墙（老配置里存的是 meteor 流星/别的粒子墙）
    if cfg.get("wall_ver") != 1:
        cfg["code_rain"] = True
        cfg["wall_theme"] = ""
        cfg["wall_ver"] = 1
        try:
            CONFIG_PATH.write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf-8")
        except Exception:
            pass
    # 一次性迁移：默认名字统一叫 MOCO（老配置里存的是 佳佳/铃铃/MOCOAI）
    if cfg.get("name_ver") != 1:
        nm = (cfg.get("ai_name") or "").strip()
        if nm in ("", "佳佳", "铃铃", "MOCOAI", "佳佳桌宠"):
            cfg["ai_name"] = "MOCO"
        cfg["name_ver"] = 1
        try:
            CONFIG_PATH.write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf-8")
        except Exception:
            pass
    # 一次性迁移：以前一句只给 120 token（约 80 字），写故事必被腰斩；抬到 700
    if cfg.get("mt_ver") != 1:
        try:
            if int(cfg.get("ai_max_tokens") or 0) <= 120:
                cfg["ai_max_tokens"] = 700
        except Exception:
            cfg["ai_max_tokens"] = 700
        cfg["mt_ver"] = 1
        try:
            CONFIG_PATH.write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf-8")
        except Exception:
            pass
    return cfg


def save_cfg(cfg):
    try:
        CONFIG_PATH.write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf-8")
    except Exception:
        pass


# --------------------------------------------------------------------------- #
# 系统声音回环：采集扬声器输出，算 RMS 音量
# --------------------------------------------------------------------------- #
class LoopbackMeter(threading.Thread):
    def __init__(self):
        super().__init__(daemon=True)
        self.rms = 0.0
        self.ready = False
        self.error = ""
        self.running = True

    def run(self):
        try:
            import warnings
            import soundcard as sc
            import numpy as np

            warnings.filterwarnings("ignore", module="soundcard")
            warnings.filterwarnings("ignore", message=".*data discontinuity.*")
        except Exception as e:  # 缺库
            self.error = f"缺少依赖: {e}"
            return

        while self.running:
            try:
                spk = sc.default_speaker()
                mic = sc.get_microphone(id=str(spk.name), include_loopback=True)
                with mic.recorder(samplerate=48000, channels=1, blocksize=1024) as rec:
                    self.ready = True
                    self.error = ""
                    while self.running:
                        data = rec.record(numframes=1024)
                        if data is None or len(data) == 0:
                            continue
                        r = float(np.sqrt(np.mean(np.square(data))))
                        if r > self.rms:
                            self.rms = self.rms * 0.35 + r * 0.65
                        else:
                            self.rms = self.rms * 0.78 + r * 0.22
            except Exception as e:
                self.ready = False
                self.error = str(e)
                self.rms = 0.0
                time.sleep(2.0)


class MicMeter(threading.Thread):
    """直接听麦克风：主人一说话，它的嘴就跟着开合（不靠扬声器回环）"""

    def __init__(self):
        super().__init__(daemon=True)
        self.rms = 0.0
        self.ready = False
        self.error = ""
        self.running = True
        self.paused = False      # 录音时让出麦克风，别两个客户抢同一个设备
        self.released = True     # 设备是否真的松手了（录音前要等到它为 True，否则会抢崩）
        self.quiet_until = 0.0   # 在这之前收到的声音一律丢掉（主人正在打字，别录他的敲键声）
        # 录音时直接攒这条流的块，不再另开一条录音流：
        # soundcard 在 Windows 上反复开/关采集流，release 阶段会 access violation 直接崩
        self.cap = None
        self.cap_lock = threading.Lock()

    def run(self):
        # 采集改用 sounddevice（PortAudio）：soundcard 的 WASAPI 采集在"一边播放敲键声
        # 一边录音"时会在 _record_chunk 里 access violation，整个进程直接没。
        try:
            import numpy as np
            import sounddevice as sd
        except Exception as e:
            self.error = f"缺少依赖: {e}"
            return

        sr = 16000
        blk = 480
        while self.running:
            if self.paused:
                self.rms = 0.0
                self.released = True
                time.sleep(0.05)
                continue
            self.released = False
            try:
                with sd.InputStream(samplerate=sr, channels=1, blocksize=blk,
                                    dtype="float32", latency="low") as st:
                    self.ready = True
                    self.error = ""
                    dbg("麦克风流就绪（sounddevice / PortAudio）")
                    while self.running and not self.paused:
                        data, _over = st.read(blk)          # 30ms 一块，跟得上嘴
                        if data is None or len(data) == 0:
                            continue
                        blk1 = data.reshape(-1)
                        r = float(np.sqrt(np.mean(np.square(blk1))))
                        if time.time() < self.quiet_until:
                            # 主人正在打字：这块直接扔掉 —— 不进录音缓冲、不抬嘴、不动电平，
                            # 这样敲键声一个字都录不进去（麦克风本身保持常开，避免反复开关崩设备）
                            self.rms = 0.0
                            continue
                        # 正在录音：把这块也留一份，顺便喂电平（静音 2 秒自动发靠它）
                        with self.cap_lock:
                            if self.cap is not None:
                                try:
                                    self.cap.append(blk1.copy())
                                    if len(self.cap) > 6000:      # 最多攒 3 分钟，别吃内存
                                        del self.cap[:2000]
                                    _REC_LV[0] = r
                                    _REC_LV[1] = time.time()
                                except Exception:
                                    pass
                        if r > self.rms:
                            self.rms = self.rms * 0.30 + r * 0.70
                        else:
                            self.rms = self.rms * 0.72 + r * 0.28
            except Exception as e:
                self.ready = False
                self.error = str(e)
                self.rms = 0.0
                dbg("麦克风流失败: %r" % (e,))
                time.sleep(2.0)


# --------------------------------------------------------------------------- #
# 用 Windows MCI 播放音频（wav / mp3 都行，不依赖额外库）
# --------------------------------------------------------------------------- #
def cleanup_tts_files(max_age=3600):
    """扫掉上次留下的临时配音：正常播完就删了，剩下的都是崩溃/强杀残留"""
    n = 0
    try:
        now = time.time()
        for f in VOICE_DIR.glob("tts_*"):
            try:
                if f.is_file() and now - f.stat().st_mtime > max_age:
                    f.unlink()
                    n += 1
            except Exception:
                pass
    except Exception:
        pass
    if n:
        dbg("清掉 %d 个残留临时配音" % n)
    return n


class MciPlayer:
    ALIAS = "petvoice"

    def __init__(self):
        self.winmm = ctypes.WinDLL("winmm")
        self.opened = False
        self.path = ""
        self.tmp_delete = ""     # 播完要删掉的临时音频（tts_*.mp3 / tts_*.wav）
        self.muted = False       # 录音期间置 True：一点声音都不往外放

    def _cmd(self, cmd, want_ret=False):
        if want_ret:
            buf = ctypes.create_unicode_buffer(512)
            err = self.winmm.mciSendStringW(ctypes.c_wchar_p(cmd), buf, 512, None)
            return err, buf.value
        return self.winmm.mciSendStringW(ctypes.c_wchar_p(cmd), None, 0, None), ""

    def _drop_tmp(self):
        """播完/切下一句时把临时音频删掉；删不掉（还被占着）就下次再删"""
        p = self.tmp_delete
        self.tmp_delete = ""
        if not p:
            return
        try:
            f = Path(p)
            if f.exists():
                f.unlink()
        except Exception:
            pass

    def close(self):
        if self.opened:
            self._cmd(f"close {self.ALIAS}")
            self.opened = False
            self.path = ""
        self._drop_tmp()

    def release(self):
        """一句话播完：关掉设备顺手删掉临时文件"""
        self.close()

    def play(self, path, delete_after=False, volume=None):
        if getattr(self, "muted", False):
            if delete_after:
                try:
                    Path(path).unlink(missing_ok=True)
                except Exception:
                    pass
            return False         # 录音中：静音，别一边录一边放
        self.close()
        p = str(Path(path))
        if not Path(p).exists():
            return False
        for typ in ("mpegvideo", "waveaudio"):
            err, _ = self._cmd(f'open "{p}" type {typ} alias {self.ALIAS}')
            if err == 0:
                self.opened = True
                break
        if not self.opened:
            err, _ = self._cmd(f'open "{p}" alias {self.ALIAS}')
            self.opened = err == 0
        if not self.opened:
            return False
        self.path = p
        self.tmp_delete = p if delete_after else ""
        self._cmd(f"set {self.ALIAS} time format milliseconds")
        if volume is not None:
            # 细语音量：MCI 的 volume 是 0~1000
            try:
                self._cmd(f"setaudio {self.ALIAS} volume to {int(max(0, min(1000, volume)))}")
            except Exception:
                pass
        self._cmd(f"play {self.ALIAS}")
        return True

    def mode(self):
        if not self.opened:
            return "stopped"
        _, val = self._cmd(f"status {self.ALIAS} mode", True)
        return val or "stopped"

    def stop(self):
        if self.opened:
            self._cmd(f"stop {self.ALIAS}")
            self._cmd(f"seek {self.ALIAS} to start")


# --------------------------------------------------------------------------- #
# 敲键声：程序内合成几款键盘音，按键即时播放（winsound 异步，不占线程）
# --------------------------------------------------------------------------- #
CLICK_SR = 44100
PIANO_GAIN = 0.30          # 钢琴音整体只按 30% 出：长音比"咔哒"显响，压下来才不炸耳朵
CLICK_NAMES = {
    "off": "关闭",
    "clicky": "机械·青轴（脆响）",
    "linear": "机械·红轴（闷响）",
    "membrane": "薄膜键盘（软）",
    "typewriter": "打字机（金属）",
    "wood": "木质闷响（轻）",
    "piano": "琴声（钢琴，音高跟键走）",
}
CLICK_PROFILES = [k for k in CLICK_NAMES if k != "off"]


def char_note(ch):
    """字符 -> 半音偏移（0 = C4）。琴声用它决定这个键是哪个音，音符特效也按它定调。"""
    if not ch:
        return 0
    c = str(ch)[0]
    if c.isascii() and c.isalpha():
        return (ord(c.lower()) - ord("a")) % 12
    if c.isdigit():
        return int(c) % 12
    return ord(c) % 12


def _env(n, attack, decay):
    t = np.arange(n) / CLICK_SR
    return (1.0 - np.exp(-t / max(attack, 1e-5))) * np.exp(-t / max(decay, 1e-5))


def _band_noise(n, lo, hi, rnd):
    x = rnd.standard_normal(n)
    X = np.fft.rfft(x)
    f = np.fft.rfftfreq(n, 1.0 / CLICK_SR)
    lo = max(lo, 25.0)
    up = 1.0 / (1.0 + np.exp(-(f - lo) / (lo * 0.20 + 1.0)))
    dn = 1.0 / (1.0 + np.exp((f - hi) / (hi * 0.28 + 1.0)))
    y = np.fft.irfft(X * up * dn, n)
    m = float(np.abs(y).max())
    return y / m if m > 1e-9 else y


def _tone(freq, n, decay, harm=0.0):
    t = np.arange(n) / CLICK_SR
    y = np.sin(2 * np.pi * freq * t)
    if harm:
        y = y + harm * np.sin(2 * np.pi * freq * 2.01 * t)
    return y * np.exp(-t / max(decay, 1e-5)) * (1.0 - np.exp(-t / 0.0007))


def _click_wave(profile, rnd, note=0):
    if profile == "piano":
        # 钢琴：基频 + 二三次谐波，高次衰减更快，尾巴留长一点才像琴
        n = int(1.05 * CLICK_SR)
        f0 = 261.63 * (2.0 ** (float(note) / 12.0))     # C4 起，按半音往上爬
        t = np.arange(n) / CLICK_SR
        y = np.zeros(n)
        for h, amp, dk in ((1, 1.00, 0.62), (2, 0.42, 0.40), (3, 0.16, 0.26),
                           (4, 0.06, 0.18), (5.01, 0.025, 0.12)):
            y += amp * np.sin(2 * np.pi * f0 * h * t) * np.exp(-t / dk)
        y *= (1.0 - np.exp(-t / 0.0022))                # 一点点起音，别"啪"
        y += 0.05 * _band_noise(n, 1800, 6000, rnd) * _env(n, 0.0006, 0.010)   # 琴槌的轻击
        out = y
        out = out - out.mean()
        peak = float(np.abs(out).max())
        if peak > 1e-9:
            out = out / peak * 0.88
        return out
    n = int(0.20 * CLICK_SR)
    if profile == "clicky":
        out = (_band_noise(n, 2300, 9500, rnd) * _env(n, 0.0004, 0.011)
               + 0.5 * _tone(3300 * rnd.uniform(0.94, 1.07), n, 0.028, 0.25)
               + 0.45 * _band_noise(n, 110, 900, rnd) * _env(n, 0.0015, 0.020))
    elif profile == "linear":
        out = (_band_noise(n, 85, 750, rnd) * _env(n, 0.0015, 0.026)
               + 0.55 * _tone(105 * rnd.uniform(0.9, 1.12), n, 0.030)
               + 0.22 * _band_noise(n, 2600, 6500, rnd) * _env(n, 0.0003, 0.005))
    elif profile == "membrane":
        out = (0.95 * _band_noise(n, 650, 4000, rnd) * _env(n, 0.0012, 0.015)
               + 0.30 * _band_noise(n, 3000, 8500, rnd) * _env(n, 0.0003, 0.004)
               + 0.25 * _tone(320 * rnd.uniform(0.95, 1.06), n, 0.012))
    elif profile == "typewriter":
        out = (_band_noise(n, 1100, 6800, rnd) * _env(n, 0.0003, 0.013)
               + 0.55 * _tone(2050 * rnd.uniform(0.96, 1.04), n, 0.050, 0.4)
               + 0.28 * _tone(4350 * rnd.uniform(0.95, 1.05), n, 0.026)
               + 0.3 * _band_noise(n, 100, 800, rnd) * _env(n, 0.0015, 0.018))
    elif profile == "wood":
        out = (0.95 * _tone(205 * rnd.uniform(0.92, 1.09), n, 0.045, 0.3)
               + 0.7 * _band_noise(n, 140, 1300, rnd) * _env(n, 0.0025, 0.028))
    else:
        out = _band_noise(n, 800, 5200, rnd) * _env(n, 0.0008, 0.014)
    out = out - out.mean()
    peak = float(np.abs(out).max())
    if peak > 1e-9:
        out = out / peak * 0.88
    return out


def _wav_bytes(samples, vol):
    import io
    import wave
    pcm = (np.clip(samples * float(vol), -1.0, 1.0) * 32767.0).astype("<i2").tobytes()
    buf = io.BytesIO()
    with wave.open(buf, "wb") as fp:
        fp.setnchannels(1)
        fp.setsampwidth(2)
        fp.setframerate(CLICK_SR)
        fp.writeframes(pcm)
    return buf.getvalue()


def _feather_pixmap(pm, fx, fy):
    """给一块 pixmap 的边缘做羽化（alpha 渐隐），叠回原图时看不出接缝"""
    a = _image_to_np(pm.toImage())
    if a is None:
        return pm
    return QPixmap.fromImage(_np_to_image(_feather_np(a, fx, fy)))


def _image_to_np(img):
    """QImage -> (h, w, 4) RGBA uint8 数组（连续内存）"""
    q = img.convertToFormat(QImage.Format_RGBA8888)
    w, h = q.width(), q.height()
    if w <= 0 or h <= 0:
        return None
    buf = q.constBits()
    if buf is None:
        buf = q.bits()
    arr = np.frombuffer(bytes(buf), np.uint8)
    arr = arr.reshape(h, q.bytesPerLine())[:, : w * 4].reshape(h, w, 4)
    return arr.copy()


def _np_to_image(a):
    h, w = a.shape[:2]
    a = np.ascontiguousarray(a, dtype=np.uint8)
    return QImage(a.data, w, h, w * 4, QImage.Format_RGBA8888).copy()


def _lift_np(a, d):
    """整块内容上移 d 像素，底部用镜像像素补（键帽纹理重复，看不出接缝），模拟「手抬起来」"""
    d = max(1, int(d))
    h = a.shape[0]
    if d >= h:
        return a.copy()
    out = a.copy()
    out[: h - d] = a[d:]
    tail = a[h - 1 - min(d, h - 1): h - 1]
    if tail.shape[0] < d:
        fill = np.repeat(a[h - 1: h], d, axis=0)
    else:
        fill = tail[::-1]
    out[h - d:] = fill
    return out


def _feather_np(a, fx, fy):
    """四边羽化 alpha，越靠边越透明"""
    h, w = a.shape[:2]
    out = a.copy()
    xs = np.arange(w, dtype=np.float32)
    ys = np.arange(h, dtype=np.float32)
    fx = max(1.0, float(fx))
    fy = max(1.0, float(fy))
    mx = np.minimum(np.clip(xs / fx, 0, 1), np.clip((w - 1 - xs) / fx, 0, 1))
    my = np.minimum(np.clip(ys / fy, 0, 1), np.clip((h - 1 - ys) / fy, 0, 1))
    m = np.sqrt(mx[None, :] * my[:, None])
    out[:, :, 3] = (out[:, :, 3].astype(np.float32) * m).astype(np.uint8)
    return out


class _WaveOut:
    """自己开一个 waveOut 通道放敲键声。
    为什么不直接用 winsound：朗读走的是 MCI，MCI 占着音频设备时
    winsound.PlaySound 会静默失败（这就是「敲键声突然没了」的原因）。
    用独立的 waveOut 通道，两个声音就能同时响。"""

    WHDR_DONE = 0x00000001

    def __init__(self, samplerate=CLICK_SR):
        self.ok = False
        self.hwo = ctypes.c_void_p()
        self._live = []
        try:
            winmm = ctypes.WinDLL("winmm")

            class WAVEFORMATEX(ctypes.Structure):
                _fields_ = [("wFormatTag", ctypes.c_ushort), ("nChannels", ctypes.c_ushort),
                            ("nSamplesPerSec", ctypes.c_uint), ("nAvgBytesPerSec", ctypes.c_uint),
                            ("nBlockAlign", ctypes.c_ushort), ("wBitsPerSample", ctypes.c_ushort),
                            ("cbSize", ctypes.c_ushort)]

            class WAVEHDR(ctypes.Structure):
                _fields_ = [("lpData", ctypes.c_void_p), ("dwBufferLength", ctypes.c_uint),
                            ("dwBytesRecorded", ctypes.c_uint), ("dwUser", ctypes.c_size_t),
                            ("dwFlags", ctypes.c_uint), ("dwLoops", ctypes.c_uint),
                            ("lpNext", ctypes.c_void_p), ("reserved", ctypes.c_size_t)]

            self._mm, self._HDR = winmm, WAVEHDR
            wf = WAVEFORMATEX(1, 1, int(samplerate), int(samplerate) * 2, 2, 16, 0)
            rc = winmm.waveOutOpen(ctypes.byref(self.hwo), ctypes.c_uint(-1),
                                   ctypes.byref(wf), 0, 0, 0)
            self.ok = (rc == 0)
        except Exception as e:
            print("waveOut 打开失败:", e)

    def play(self, wav_bytes):
        """wav_bytes 是完整的 WAV 文件内容（含 44 字节头）"""
        if not self.ok or not wav_bytes:
            return False
        try:
            raw = wav_bytes[44:]                    # 跳过 RIFF 头，只送 PCM
            self.cleanup()                          # 先收掉已播完的，别在播放时强停（会爆音）
            live_n = len(self._live)
            if live_n >= 3:                         # 立即模式：最多三路同时响，再多才丢（正常打字碰不到）
                return True
            if live_n >= 1:
                # 叠音按 1/(n+1) 归一，多个一起响也不会顶到削波线出杂音
                k = 1.0 / (live_n + 1)
                try:
                    pcm = np.frombuffer(raw, dtype="<i2").astype(np.float32) * k
                    raw = np.clip(pcm, -32768, 32767).astype("<i2").tobytes()
                except Exception:
                    pass
            buf = ctypes.create_string_buffer(raw, len(raw))
            hdr = self._HDR()
            hdr.lpData = ctypes.cast(buf, ctypes.c_void_p)
            hdr.dwBufferLength = len(raw)
            mm = self._mm
            if mm.waveOutPrepareHeader(self.hwo, ctypes.byref(hdr), ctypes.sizeof(hdr)) != 0:
                return False
            if mm.waveOutWrite(self.hwo, ctypes.byref(hdr), ctypes.sizeof(hdr)) != 0:
                mm.waveOutUnprepareHeader(self.hwo, ctypes.byref(hdr), ctypes.sizeof(hdr))
                return False
            self._live.append((hdr, buf, raw))
            return True
        except Exception:
            return False

    def cleanup(self, force_one=False):
        keep = []
        for hdr, buf, raw in self._live:
            done = bool(hdr.dwFlags & self.WHDR_DONE)
            if done or force_one:
                try:
                    self._mm.waveOutUnprepareHeader(self.hwo, ctypes.byref(hdr),
                                                    ctypes.sizeof(hdr))
                except Exception:
                    pass
                force_one = False
            else:
                keep.append((hdr, buf, raw))
        self._live = keep

    def close(self):
        try:
            if self.ok:
                self._mm.waveOutReset(self.hwo)
                self.cleanup(force_one=True)
                self._mm.waveOutClose(self.hwo)
        except Exception:
            pass
        self.ok = False


class ClickPlayer:
    """合成好的几种键盘音，按键时异步播放（低延迟、不阻塞界面）"""

    def __init__(self):
        self._cache = {}
        self._rnd = random.Random(20260101)
        self.out = _WaveOut()
        self._lock = threading.Lock()
        self.muted = False       # 录音期间置 True：一点敲键声都不响
        self.instant = True      # 立即模式：按下就响，不合并、不排队
        self.piano_vol = PIANO_GAIN   # 琴声单独的音量（默认原来的 30%；菜单里可调）

    def variants(self, profile, vol, note=0):
        gain = float(getattr(self, "piano_vol", PIANO_GAIN)) if profile == "piano" else 1.0
        key = (profile, round(float(vol), 2), int(note) if profile == "piano" else 0, round(gain, 2))
        v = self._cache.get(key)
        if v is None:
            rng = np.random.default_rng(abs(hash(key)) % (2 ** 32))
            if profile == "piano":
                # 每个音高只留一份：再随机化会听出"同一个音两个味道"；音量再乘琴声系数
                v = [_wav_bytes(_click_wave(profile, rng, key[2]) * gain, vol)]
            else:
                v = [_wav_bytes(_click_wave(profile, rng), vol) for _ in range(5)]
            self._cache[key] = v
        return v

    def _reopen(self):
        """waveOut 通道被别的程序抢走/设备换了时，重开一条（10 秒最多试一次）"""
        now = time.time()
        if now - getattr(self, "_reopen_t", 0.0) < 10.0:
            return
        self._reopen_t = now
        try:
            self.out.close()
        except Exception:
            pass
        try:
            self.out = _WaveOut()
            dbg("敲键声：waveOut 重开 %s" % ("成功" if self.out.ok else "失败"))
        except Exception as e:
            dbg("敲键声：waveOut 重开异常 %r" % (e,))

    def play(self, profile, vol=0.65, note=0):
        if getattr(self, "muted", False):
            return               # 录音中：完全不响
        if not profile or profile == "off":
            return
        # 立即模式：按下就发声，不做任何排队/延时（噪声靠 _WaveOut 里的并发上限解决）
        now = time.time()
        if not getattr(self, "instant", True):
            if now - getattr(self, "_last_t", 0.0) < 0.06:
                return           # 关掉立即模式后才做 60ms 平滑
        self._last_t = now
        try:
            if not getattr(self.out, "ok", False):
                self._reopen()           # 通道坏了就自己重开，别让敲键声从此没声
            with self._lock:
                data = self._rnd.choice(self.variants(profile, vol, note))
            if self.out.play(data):          # 独立 waveOut 通道，和朗读互不抢
                return
            import winsound                  # 兜底
            winsound.PlaySound(data, winsound.SND_MEMORY | winsound.SND_ASYNC | winsound.SND_NODEFAULT)
        except Exception as e:
            now = time.time()
            if now - getattr(self, "_err_t", 0.0) > 20.0:      # 别把日志刷爆
                self._err_t = now
                dbg("敲键声放不出：%r（%s）" % (e, profile))

    def cleanup(self):
        self.out.cleanup()



# --------------------------------------------------------------------------- #
# TTS：优先 edge-tts（自然音色），失败回退 Windows SAPI
# --------------------------------------------------------------------------- #
def edge_tts_save(text, voice, rate, out_path, timeout=9.0):
    """联网合成；卡住就有超时，绝不把一句回答无限期挂着"""
    import asyncio
    import edge_tts

    async def go():
        comm = edge_tts.Communicate(text, voice, rate=rate)
        await asyncio.wait_for(comm.save(str(out_path)), timeout=timeout)

    try:
        asyncio.run(go())
    except Exception as e:
        dbg("edge-tts 合成失败/超时: %r" % (e,))
        return False
    return Path(out_path).exists() and Path(out_path).stat().st_size > 2000


V_PACK = BASE / "voice_pack"        # 官方音色的离线常用句：没网也照样出声
V_REF = BASE / "voice_local"        # 官方音色的本地参考音：断网时用克隆引擎按同音色念任意文字

# 五语言官方音色：菜单按语言分组，朗读时按「这句话是哪种语言」自动挑嗓子。
# 简体/繁體共用汉字，靠界面语言区分（繁中界面念汉字就用台湾音色）。
# 结构：(语言, 分组标题, ((音色名, 音色说明, edge-tts 音色 ID), …))；说明是翻译键。
VOICE_BOOK = (
    ("zh", "简中", (
        ("晓晓", "女声·温柔", "zh-CN-XiaoxiaoNeural"),
        ("云希", "男声·自然", "zh-CN-YunxiNeural"),
        ("晓伊", "女声·少女", "zh-CN-XiaoyiNeural"),
        ("云健", "男声·沉稳", "zh-CN-YunjianNeural"),
        ("辽宁小北", "女声·东北", "zh-CN-liaoning-XiaobeiNeural"),
    )),
    ("tw", "繁體", (
        ("曉臻", "女声·台湾", "zh-TW-HsiaoChenNeural"),
        ("雲哲", "男声·台湾", "zh-TW-YunJheNeural"),
        ("曉雨", "女声·台湾", "zh-TW-HsiaoYuNeural"),
    )),
    ("en", "English", (
        ("Aria", "女声·美国", "en-US-AriaNeural"),
        ("Guy", "男声·美国", "en-US-GuyNeural"),
        ("Jenny", "女声·美国", "en-US-JennyNeural"),
        ("Ryan", "男声·英国", "en-GB-RyanNeural"),
    )),
    ("ja", "日本語", (
        ("七海", "女声", "ja-JP-NanamiNeural"),
        ("圭太", "男声", "ja-JP-KeitaNeural"),
    )),
    ("ko", "한국어", (
        ("善熙", "女声", "ko-KR-SunHiNeural"),
        ("仁俊", "男声", "ko-KR-InJoonNeural"),
    )),
)
VOICE_LANG = {v: lg for lg, _cn, vs in VOICE_BOOK for _n, _t, v in vs}
VOICE_NAME = {v: n for lg, _cn, vs in VOICE_BOOK for n, _t, v in vs}
VOICE_TAG = {v: t for lg, _cn, vs in VOICE_BOOK for _n, t, v in vs}


def voice_label(v):
    """音色 -> 界面上显示的名字（名字不动，说明按当前语言翻）"""
    if v not in VOICE_NAME:
        return str(v or "")
    tag = VOICE_TAG.get(v)
    return TR(VOICE_NAME[v]) + ("（%s）" % TR(tag) if tag else "")

# 每种语言的默认嗓子（没手动挑过就用这个）
VOICE_DEFAULT = {"zh": "zh-CN-XiaoxiaoNeural", "tw": "zh-TW-HsiaoChenNeural",
                 "en": "en-US-AriaNeural", "ja": "ja-JP-NanamiNeural",
                 "ko": "ko-KR-SunHiNeural"}
LOCAL_VOICES = tuple(VOICE_LANG)     # 老名字留着：本地参考音、语音包都按这一串来


def voice_locale(voice):
    """音色 -> 语言地区前缀（zh-CN / zh-TW / en-GB …），给本机 SAPI 兜底挑嗓子用"""
    v = str(voice or "")
    parts = v.split("-")
    return "-".join(parts[:2]) if len(parts) >= 3 else ""


def text_lang(text, ui_lang=None):
    """这句是什么语言：假名→日，谚文→韩，汉字为主→中（繁体界面走台湾），拉丁为主→英"""
    s = str(text or "")
    kana = sum(1 for c in s if "\u3040" <= c <= "\u30ff")
    hang = sum(1 for c in s if "\uac00" <= c <= "\ud7af")
    han = sum(1 for c in s if "\u4e00" <= c <= "\u9fff")
    lat = sum(1 for c in s if c.isascii() and c.isalpha())
    if kana >= 2 and kana * 2 >= max(han, 1):
        return "ja"
    if hang >= 2:
        return "ko"
    if lat >= 3 and lat > han * 2:
        return "en"
    if han:
        return "tw" if (ui_lang or lang_get()) == "hant" else "zh"
    return None


def voice_for_text(text, cfg):
    """这句最终用哪个音色：克隆/我的声音照旧；自动模式按文字挑，锁定模式照选"""
    v = str((cfg or {}).get("voice") or "")
    picked = dict((cfg or {}).get("voice_pick") or {})
    if v == "master" or v.startswith("clone:"):
        return v
    if not (cfg or {}).get("voice_auto", True):
        return v or VOICE_DEFAULT["zh"]
    tl = text_lang(text) or ("tw" if lang_get() == "hant" else "zh")
    return picked.get(tl) or VOICE_DEFAULT.get(tl) or VOICE_DEFAULT["zh"]


def local_voice_ref(voice):
    """官方音色的本地参考音：返回 (wav 路径, 参考文本)，没有就 (None, "")"""
    v = str(voice or "")
    if not v or v.startswith("clone:") or v == "master":
        return None, ""
    d = V_REF / v
    w = d / "ref.wav"
    if not w.exists():
        return None, ""
    t = d / "ref.txt"
    txt = t.read_text(encoding="utf-8").strip() if t.exists() else ""
    return w, txt


def _pack_key(text):
    import hashlib
    return hashlib.md5(" ".join(str(text or "").split()).encode("utf-8")).hexdigest()[:16]


def voice_pack_hit(text, voice):
    """断网兜底：这句要是预录过，就直接拿本地 mp3 播，音色还是原来那个"""
    try:
        f = V_PACK / str(voice or "") / (_pack_key(text) + ".mp3")
        if f.exists() and f.stat().st_size > 1200:
            return str(f)
    except Exception:
        pass
    return None


def _pack_gc(dirp, keep=1500):
    """一个音色最多留 1500 句（约 45MB），超了删最旧的，别把硬盘吃光"""
    try:
        fs = sorted(dirp.glob("*.mp3"), key=lambda p: p.stat().st_mtime)
        for f in fs[:-keep]:
            try:
                f.unlink()
            except Exception:
                pass
    except Exception:
        pass


def pack_save(text, voice, mp3_path):
    """把刚合成的一句也留进本地语音包：同一句第二次、以及断网时都用原音色播"""
    v = str(voice or "")
    if not v or v == "master" or v.startswith("clone:"):
        return False
    try:
        d = V_PACK / v
        d.mkdir(parents=True, exist_ok=True)
        f = d / (_pack_key(text) + ".mp3")
        if f.exists() and f.stat().st_size > 1200:
            return False
        import shutil
        shutil.copyfile(str(mp3_path), str(f))
        _pack_gc(d)
        return True
    except Exception:
        return False


def _no_window():
    """调用 powershell 之类外部程序时用：完全不弹黑框，也不抢焦点（打游戏时很关键）"""
    if os.name != "nt":
        return {}
    si = subprocess.STARTUPINFO()
    si.dwFlags |= subprocess.STARTF_USESHOWWINDOW
    si.wShowWindow = 0          # SW_HIDE
    return {"startupinfo": si, "creationflags": 0x08000000}   # CREATE_NO_WINDOW


def sapi_save(text, out_wav, lang=""):
    tmp_txt = Path(tempfile.gettempdir()) / f"pet_tts_{int(time.time()*1000)}.txt"
    tmp_ps1 = Path(tempfile.gettempdir()) / f"pet_tts_{int(time.time()*1000)}.ps1"
    tmp_txt.write_text(text, encoding="utf-8")
    script = f"""
Add-Type -AssemblyName System.Speech
$txt = Get-Content -LiteralPath '{tmp_txt}' -Raw -Encoding UTF8
$s = New-Object System.Speech.Synthesis.SpeechSynthesizer
$want = '{lang}'
if ($want) {{
    $hit = $s.GetInstalledVoices() | Where-Object {{ $_.Enabled -and $_.VoiceInfo.Culture.Name -like "$want*" }} | Select-Object -First 1
    if ($hit) {{ $s.SelectVoice($hit.VoiceInfo.Name) }}
}}
$s.Rate = 2
$s.SetOutputToWaveFile('{out_wav}')
$s.Speak($txt)
$s.Dispose()
"""
    tmp_ps1.write_text(script, encoding="utf-8-sig")
    try:
        subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass",
                        "-File", str(tmp_ps1)], capture_output=True, timeout=25, **_no_window())
    finally:
        for f in (tmp_txt, tmp_ps1):
            try:
                f.unlink()
            except Exception:
                pass
    return Path(out_wav).exists() and Path(out_wav).stat().st_size > 2000


# --------------------------------------------------------------------------- #
# 本地 AI 对话：录麦 -> 本机识别（Windows zh-CN）-> 本地大模型 -> 念出来
# --------------------------------------------------------------------------- #
_STT_PS1 = r"""
param([string]$Wav, [string]$Out, [string]$Lang)
Add-Type -AssemblyName System.Speech
try {
    $ci = New-Object System.Globalization.CultureInfo($Lang)
    $rec = New-Object System.Speech.Recognition.SpeechRecognitionEngine($ci)
} catch {
    exit 3
}
$rec.LoadGrammar((New-Object System.Speech.Recognition.DictationGrammar))
$rec.SetInputToWaveFile($Wav)
$sb = New-Object System.Text.StringBuilder
while ($true) {
    $r = $rec.Recognize()
    if ($null -eq $r) { break }
    [void]$sb.Append($r.Text)
}
$rec.Dispose()
[IO.File]::WriteAllText($Out, $sb.ToString(), (New-Object Text.UTF8Encoding $false))
"""


_REC_LV = [0.0, 0.0]      # [电平, 时间戳]：录音时把实时音量喂给嘴型，做到真正跟着我说


def record_wav(seconds=6.0, path=None, on_start=None, stop_event=None):
    """录一段麦克风，存成 16k 单声道 16bit WAV；返回路径（失败/全静音返回 None）"""
    import wave

    import soundcard as sc

    if np is None:
        return None
    path = Path(path or (Path(tempfile.gettempdir()) / f"pet_mic_{int(time.time()*1000)}.wav"))
    mic = sc.default_microphone()
    if mic is None:
        return None
    if on_start:
        try:
            on_start()
        except Exception:
            pass
    frames = []
    rate = 16000
    block = int(rate * 0.1)
    total = max(1, int(seconds * 10))
    with mic.recorder(samplerate=rate, channels=1) as rec:
        for _ in range(total):
            if stop_event is not None and stop_event.is_set():
                break
            blk = rec.record(numframes=block)
            frames.append(blk)
            try:                                   # 边录边把音量报给嘴型
                _REC_LV[0] = float(np.sqrt(np.mean(np.square(blk))))
                _REC_LV[1] = time.time()
            except Exception:
                pass
    _REC_LV[1] = 0.0
    if not frames:
        return None
    data = np.concatenate(frames, axis=0).reshape(-1)
    peak = float(np.max(np.abs(data))) if data.size else 0.0
    if peak > 0:
        data = data * min(3.0, 0.9 / peak)      # 麦克风偏小的话抬一下音量
    pcm = (np.clip(data, -1.0, 1.0) * 32767).astype(np.int16)
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(pcm.tobytes())
    return str(path) if peak > 1e-4 else None   # 全是静音就当没说


def record_wav_from_meter(meter, seconds=6.0, path=None, stop_event=None):
    """复用口型那条常开的麦克风流来录音，不再另开一条。

    soundcard 的 WASAPI 采集流在 release 时会偶发 access violation（整个进程直接没），
    复用常开流就完全绕开了这次开/关。
    """
    import wave

    if np is None or meter is None:
        return None
    path = Path(path or (Path(tempfile.gettempdir()) / f"pet_mic_{int(time.time()*1000)}.wav"))
    t_end = time.time() + max(1.0, float(seconds or 5.0))
    with meter.cap_lock:
        meter.cap = []
    try:
        while time.time() < t_end:
            if stop_event is not None and stop_event.is_set():
                break
            time.sleep(0.05)
    finally:
        with meter.cap_lock:
            frames = list(meter.cap or [])
            meter.cap = None
        _REC_LV[1] = 0.0
    if not frames:
        return None
    data = np.concatenate(frames, axis=0).reshape(-1)
    peak = float(np.max(np.abs(data))) if data.size else 0.0
    if peak > 0:
        data = data * min(3.0, 0.9 / peak)
    pcm = (np.clip(data, -1.0, 1.0) * 32767).astype(np.int16)
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(16000)
        w.writeframes(pcm.tobytes())
    return str(path) if peak > 1e-4 else None


def _read_audio_mono(path):
    """读任意音频 → (float32 单声道, 采样率)。先 soundfile，读不了就让 ffmpeg 解码。"""
    p = Path(path)
    try:
        import soundfile as sf
        d, sr = sf.read(str(p), dtype="float32", always_2d=True)
        if d.size:
            return d.mean(axis=1).astype(np.float32), int(sr)
    except Exception:
        pass
    try:
        r = subprocess.run(["ffmpeg", "-v", "quiet", "-i", str(p), "-f", "f32le",
                            "-ac", "1", "-ar", "24000", "-"],
                           capture_output=True, timeout=120, **_no_window())
        if r.returncode == 0 and len(r.stdout) > 8:
            return np.frombuffer(r.stdout, dtype=np.float32).copy(), 24000
    except Exception:
        pass
    import wave
    with wave.open(str(p), "rb") as w:
        sr = w.getframerate()
        ch = w.getnchannels()
        raw = w.readframes(w.getnframes())
    a = np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0
    if ch > 1:
        a = a.reshape(-1, ch).mean(axis=1)
    return a, int(sr)


def _denoise(a, sr):
    """轻量谱减降噪：只压掉持续的背景底噪，人声不动（过了会发闷，宁可轻一点）"""
    try:
        from scipy import signal as _sg
        nperseg = 1024 if sr >= 16000 else 512
        f, _t, Z = _sg.stft(a, fs=sr, nperseg=nperseg, noverlap=nperseg * 3 // 4)
        mag = np.abs(Z)
        noise = np.percentile(mag, 20, axis=1, keepdims=True)      # 20% 分位当底噪
        gain = np.clip(1.0 - 1.7 * noise / np.maximum(mag, 1e-10), 0.22, 1.0)
        k = np.ones(5) / 5.0                                        # 时间轴上抹平，别出"水声"
        gain = np.apply_along_axis(lambda g: np.convolve(g, k, mode="same"), 1, gain)
        _t2, y = _sg.istft(Z * gain, fs=sr, nperseg=nperseg, noverlap=nperseg * 3 // 4)
        if y.size >= int(a.size * 0.9):
            y = y[: a.size]
            if y.size < a.size:
                y = np.pad(y, (0, a.size - y.size))
            return y.astype(np.float32)
    except Exception:
        pass
    return a


def _best_window(a, sr, rms, hop, target=12.0, longest=15.0):
    """在一段（可能很长的）录音里挑最像"干净朗读"的 window：覆盖率×音量最高，
    边界再往两边挪到能量最低处，避免把字切开。返回 (i0, i1) 采样点下标。"""
    n = rms.size
    if n == 0:
        return 0, a.size
    thr = max(float(rms.max()) * 0.06, 10 ** (-45 / 20.0))
    voice = (rms > thr).astype(np.float32)
    span = int((np.where(voice > 0)[0][-1] - np.where(voice > 0)[0][0]) * hop) if voice.any() else a.size
    if span <= longest * sr:            # 本来就不长：整段（首尾留气口）
        idx = np.where(voice > 0)[0]
        i0 = max(0, int(idx[0] * hop) - int(sr * 0.12))
        i1 = min(a.size, int((idx[-1] + 1) * hop) + int(sr * 0.15))
        return i0, i1
    win = int(target * sr / hop)                       # 以帧为单位
    win = min(win, n)
    k = np.ones(win, dtype=np.float32)
    cover = np.convolve(voice, k, mode="valid") / max(win, 1)
    loud = np.convolve(rms, k, mode="valid") / max(win, 1)
    score = cover * np.minimum(loud / (loud.max() + 1e-9), 1.0)
    best = int(np.argmax(score))
    i0 = best * hop
    i1 = min(a.size, i0 + int(target * sr))
    # 边界微调：附近 0.4 秒里挑能量最低的位置，别切在字中间
    sl = int(0.4 * sr)
    lo = max(0, i0 - sl)
    seg = a[lo:i0 + 1]
    if seg.size > 8:
        i0 = lo + int(np.argmin(np.abs(seg)))
    hi0 = max(0, i1 - sl)
    seg2 = a[hi0:min(a.size, i1 + 1)]
    if seg2.size > 8:
        i1 = hi0 + int(np.argmin(np.abs(seg2)))
    return max(0, i0 - int(sr * 0.1)), min(a.size, i1 + int(sr * 0.12))


def _voice_profile(path):
    """提一小段录音的音色画像：MFCC 均值（去静音）+ 基频中位数。只用来自己跟自己比。"""
    try:
        import librosa
        import numpy as np
        y, sr = librosa.load(str(path), sr=16000, mono=True)
        y, _idx = librosa.effects.trim(y, top_db=30)
        if len(y) < sr * 0.6:
            return None
        mf = librosa.feature.mfcc(y=y, sr=sr, n_mfcc=20)
        rms = librosa.feature.rms(y=y)[0]
        keep = rms > np.percentile(rms, 40)
        mfv = mf[:, :len(keep)][:, keep].mean(axis=1)
        f0, _v, _p = librosa.pyin(y, fmin=60, fmax=420, sr=sr, frame_length=1024)
        f0 = f0[~np.isnan(f0)]
        return {"mfcc": (mfv - mfv.mean()).astype("float32"),
                "f0": float(np.median(f0)) if len(f0) else 0.0, "sec": len(y) / sr}
    except Exception as e:
        dbg("音色画像失败: %r" % (e,))
        return None


def _voice_similarity(a, b):
    """0~1 相似度：MFCC 余弦为主，基频差越大扣得越多（差 12 个半音扣满 0.2）"""
    try:
        import numpy as np
        import math
        if not a or not b:
            return 0.0, 0.0
        va, vb = a["mfcc"], b["mfcc"]
        cos = float(float(va @ vb) / (float(np.linalg.norm(va)) * float(np.linalg.norm(vb)) + 1e-9))
        semis = abs(12.0 * math.log2(b["f0"] / a["f0"])) if a["f0"] > 0 and b["f0"] > 0 else 0.0
        return max(0.0, cos - 0.20 * min(1.0, semis / 12.0)), semis
    except Exception:
        return 0.0, 0.0


def prep_ref_wav(src, dst, max_sec=16.0, target_sr=24000):
    """把一段录音收拾成"能拿去克隆"的参考音，尽量让 F5 学到音色而不是噪音/静音：

    1) 任意格式读出、混成单声道、抗混叠重采样到 24k
    2) 80Hz 高通去轰声 → 轻量谱减降噪（只压持续底噪）
    3) 在长录音里自动挑最干净的 12 秒（覆盖率×音量最高，边界落在能量最低处）
    4) 音量按 RMS 归一到 −20dBFS（再限峰值 −1.5dB），两端 20ms 淡入淡出

    返回 dict：{ok, sec, peak_db, rms_db, snr_db, speech_ratio, clip_ratio}"""
    if np is None:
        return {"ok": False, "sec": 0.0, "peak_db": -99.0, "rms_db": -99.0,
                "snr_db": 0.0, "speech_ratio": 0.0, "clip_ratio": 1.0}
    bad = {"ok": False, "sec": 0.0, "peak_db": -99.0, "rms_db": -99.0,
           "snr_db": 0.0, "speech_ratio": 0.0, "clip_ratio": 1.0}
    try:
        a, sr = _read_audio_mono(src)
        if a is None or a.size == 0 or sr <= 0:
            return bad
        clip = float(np.mean(np.abs(a) > 0.985))
        # 重采样到 24k（多相重采样，抗混叠；linear 会把高频噪音折进来）
        if int(sr) != int(target_sr):
            try:
                from math import gcd
                from scipy.signal import resample_poly
                g = gcd(int(sr), int(target_sr))
                a = resample_poly(a, int(target_sr) // g, int(sr) // g).astype(np.float32)
            except Exception:
                idx = np.linspace(0, a.size - 1, int(a.size * target_sr / sr))
                a = np.interp(idx, np.arange(a.size), a).astype(np.float32)
            sr = int(target_sr)
        # 高通 + 降噪
        try:
            from scipy.signal import butter, sosfiltfilt
            sos = butter(4, 80.0 / (sr / 2.0), btype="highpass", output="sos")
            a = sosfiltfilt(sos, a).astype(np.float32)
        except Exception:
            pass
        a = _denoise(a, sr)
        a = np.nan_to_num(a).astype(np.float32)
        # 20ms 一帧能量
        hop = max(1, int(sr * 0.02))
        n = a.size // hop
        if n < 4:
            return bad
        rms = np.sqrt(np.mean(a[: n * hop].reshape(n, hop) ** 2, axis=1) + 1e-12)
        thr = max(float(rms.max()) * 0.06, 10 ** (-45 / 20.0))
        voice = rms > thr
        if not voice.any():
            return bad
        noise_db = 20 * np.log10(max(float(np.percentile(rms, 10)), 1e-6))
        voice_db = 20 * np.log10(max(float(rms[voice].mean()), 1e-6))
        snr = voice_db - noise_db
        speech_ratio = float(voice.mean())
        # 挑窗口
        i0, i1 = _best_window(a, sr, rms, hop, target=min(12.0, max_sec), longest=min(15.0, max_sec))
        seg = a[i0:i1].copy()
        if seg.size < int(sr * 0.5):
            seg = a.copy()
        # 音量：先按 RMS 提到 −20dB，再把峰值压到 −1.5dB（防削波）
        cur_rms = float(np.sqrt(np.mean(seg ** 2) + 1e-12))
        if cur_rms > 1e-6:
            seg = seg * (10 ** (-20 / 20.0) / cur_rms)
        pk = float(np.max(np.abs(seg))) or 1.0
        ceil = 10 ** (-1.5 / 20.0)
        if pk > ceil:
            seg = seg * (ceil / pk)
        fade = min(int(sr * 0.02), seg.size // 4)
        if fade > 1:
            seg[:fade] *= np.linspace(0, 1, fade)
            seg[-fade:] *= np.linspace(1, 0, fade)
        pcm = (np.clip(seg, -1, 1) * 32767).astype(np.int16)
        import wave
        with wave.open(str(dst), "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(int(sr))
            w.writeframes(pcm.tobytes())
        sec = seg.size / float(sr)
        peak_db = 20 * np.log10(max(float(np.max(np.abs(seg))), 1e-6))
        rms_db = 20 * np.log10(max(float(np.sqrt(np.mean(seg ** 2))), 1e-6))
        # 硬指标：够长、够响、没削波、底噪别盖过说话
        ok = (sec >= 4.0 and peak_db > -32.0 and clip < 0.02 and snr >= 8.0
              and speech_ratio >= 0.25)
        return {"ok": bool(ok), "sec": round(sec, 2), "peak_db": round(float(peak_db), 1),
                "rms_db": round(float(rms_db), 1), "snr_db": round(float(snr), 1),
                "speech_ratio": round(speech_ratio, 2), "clip_ratio": round(clip, 4)}
    except Exception as e:
        dbg("参考音整理失败: %r" % (e,))
        return bad


def _torch_dll():
    """ctranslate2 用 CUDA 要 cublas/cudnn：torch 目录里就有，先挂到 DLL 搜索路径"""
    try:
        import torch
        lib = Path(torch.__file__).parent / "lib"
        if lib.is_dir():
            os.add_dll_directory(str(lib))
            os.environ["PATH"] = str(lib) + os.pathsep + os.environ.get("PATH", "")
            return True
    except Exception:
        pass
    return False


_WHISPER = {"model": None, "dev": "", "busy": False, "t": 0.0}
_WHISPER_LOCK = threading.Lock()


def free_whisper_idle(idle=180):
    """听写模型闲着超过 idle 秒就放掉，把显存还回去（下次说话再懒加载）"""
    if _WHISPER["model"] is None:
        return False
    if time.time() - float(_WHISPER.get("t") or 0) < idle:
        return False
    try:
        _WHISPER["model"] = None
        _WHISPER["dev"] = ""
        release_gpu()
        dbg("whisper 闲置 %d 秒，已从显存释放" % idle)
        return True
    except Exception:
        return False


def whisper_model(cuda=True):
    """懒加载 faster-whisper 模型：有显卡走 cuda(float16)，没有就 cpu(int8)
    自带的 exe 里没打 faster-whisper，那就返回 None，让上层改走 engine 子进程"""
    if _WHISPER["model"] is not None:
        _WHISPER["t"] = time.time()
        return _WHISPER["model"]
    with _WHISPER_LOCK:
        if _WHISPER["model"] is not None:
            return _WHISPER["model"]
        root = BASE / "models" / "whisper"
        root.mkdir(parents=True, exist_ok=True)
        os.environ.setdefault("HF_ENDPOINT", "https://hf-mirror.com")
        os.environ.setdefault("HF_HUB_DISABLE_SYMLINKS_WARNING", "1")
        from faster_whisper import WhisperModel
        if cuda:
            try:
                _torch_dll()
                _WHISPER["model"] = WhisperModel("small", device="cuda", compute_type="float16",
                                                 download_root=str(root))
                _WHISPER["dev"] = "cuda"
                dbg("whisper 就绪：cuda/float16")
                return _WHISPER["model"]
            except Exception as e:
                dbg("whisper cuda 不行(%r)，改 CPU" % (str(e)[:80],))
        _WHISPER["model"] = WhisperModel("small", device="cpu", compute_type="int8",
                                         download_root=str(root))
        _WHISPER["dev"] = "cpu"
        dbg("whisper 就绪：cpu/int8")
        return _WHISPER["model"]


_STT_PROMPT = "以下是普通话的句子，请用简体中文。"
_STT_JUNK = ("简体中文", "普通话的句子", "以下是普通话", "请用简体", "字幕由", "请不吝点赞",
             "订阅", "打赏", "明镜与点点", "amara.org")


def _wav_loud(wav_path):
    """返回 (peak, rms)，范围 0~1；读不出来就给 (1.0, 0.1)，表示别拦它"""
    try:
        import wave
        import array
        with wave.open(str(wav_path), "rb") as w:
            if w.getsampwidth() != 2:
                return 1.0, 0.1
            raw = w.readframes(w.getnframes())
        a = array.array("h")
        a.frombytes(raw)
        if not a:
            return 1.0, 0.1
        peak = max(abs(min(a)), abs(max(a))) / 32768.0
        step = max(1, len(a) // 8000)          # 抽样，长音频也不卡
        s = 0
        n = 0
        for v in a[::step]:
            s += float(v) * float(v)
            n += 1
        rms = (s / max(n, 1)) ** 0.5 / 32768.0
        return peak, rms
    except Exception:
        return 1.0, 0.1


def _engine_python():
    """engine 环境里的 python（安装时联网装出来的那套）；没有就 None"""
    for c in (ENGINE_PY, BASE / ".venv" / "Scripts" / "python.exe"):
        try:
            if not c.exists():
                continue
            d = Path(c).parent
            # 便携 Python 半残（装到一半被关掉）会直接 init_fs_encoding 崩，
            # 这种别拿去跑东西，等 repair_engine_silent 补全
            if d.name.lower() == "engine" and not (d / "python310.zip").exists():
                dbg("engine 缺 python310.zip，先当它不可用")
                continue
            return c
        except Exception:
            pass
    return None


def repair_engine_silent():
    """便携 Python 解压到一半（缺 python310.zip / _pth）就地补齐，返回有没有动过手。
    以前装到一半关掉安装程序，engine 里只剩一堆 dll，python 直接起不来，面板全红。"""
    eng = BASE / "engine"
    zp = BASE / "runtime" / "python-embed.zip"
    try:
        if not (eng / "python.exe").exists() or not zp.exists():
            return False
        if (eng / "python310.zip").exists() and (eng / "python310._pth").exists():
            return False
        import zipfile

        with zipfile.ZipFile(zp) as z:
            z.extractall(eng)
        (eng / "python310._pth").write_text(
            "python310.zip\n.\nLib\\site-packages\nimport site\n", encoding="utf-8")
        (eng / "Lib" / "site-packages").mkdir(parents=True, exist_ok=True)
        dbg("engine 半残，已自动补齐（python310.zip + _pth）")
        return True
    except Exception:
        dbg("engine 自动修复失败：" + traceback.format_exc()[-400:])
        return False


def engine_stt(wav_path, lang="zh-CN"):
    """拿 engine 环境里的 whisper 听写（exe 版专用）：起个子进程，返回文字，失败给空串"""
    py = _engine_python()
    script = BASE / "asr_once.py"
    if not py or not script.exists():
        return ""
    code = "zh" if str(lang).lower().startswith("zh") else "en"
    # 结果让子进程另写一份 UTF-8 文件：便携 python 的 stdout 在管道里常常是 cp936，
    # 之前"我：û◻？jó◻"那种乱码就是这里被按错编码解出来的
    out_json = Path(tempfile.gettempdir()) / f"pet_asr_{int(time.time()*1000)}.json"
    env = dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONUTF8="1", PYTHONUTF8_WARN="0")
    try:
        r = subprocess.run([str(py), str(script), str(wav_path), code, "--out", str(out_json)],
                           capture_output=True, text=True, encoding="utf-8",
                           errors="replace", timeout=240, cwd=str(BASE), env=env, **_no_window())
        lines = []
        try:
            if out_json.exists():
                lines = out_json.read_text(encoding="utf-8").strip().splitlines()
        except Exception:
            lines = []
        if not lines:
            lines = (r.stdout or "").strip().splitlines()
        for line in reversed(lines):
            line = line.strip()
            if not line.startswith("{"):
                continue
            try:
                d = json.loads(line)
            except Exception:
                continue
            if d.get("text"):
                dbg("engine whisper(%s) 听到: %r" % (d.get("device"), d["text"][:40]))
                return str(d["text"]).strip()
            if d.get("error"):
                dbg("engine whisper 失败: %s" % d["error"])
                return ""
    except Exception as e:
        dbg("engine whisper 调用出错: %r" % (str(e)[:100],))
    finally:
        try:
            out_json.unlink()
        except Exception:
            pass
    return ""


def whisper_stt(wav_path, lang="zh-CN"):
    """faster-whisper 听写，快且准；出任何问题返回空串，让调用方退回 SAPI"""
    try:
        # 先看有没有人说话：纯底噪/纯键盘声直接当"没听到"，绝不硬认
        peak, rms = _wav_loud(wav_path)
        if peak < 0.040:
            dbg("whisper 跳过：没有明显人声 peak=%.3f rms=%.4f" % (peak, rms))
            return ""
        try:
            m = whisper_model()
        except Exception as e:
            dbg("whisper 库不在（exe 版正常），改走 engine：%r" % (str(e)[:60],))
            m = None
        if m is None:
            txt = engine_stt(wav_path, lang)
            if txt:
                return txt
            return ""
        code = "zh" if str(lang).lower().startswith("zh") else "en"
        _WHISPER["t"] = time.time()
        segs, info = m.transcribe(
            str(wav_path), language=code, vad_filter=True, beam_size=1,
            initial_prompt=_STT_PROMPT if code == "zh" else None)
        txt = "".join(s.text for s in segs).strip()
        # VAD 说是静音就别硬认了 —— 硬认会把 initial_prompt 当内容复读出来
        # （之前那句"请用简体中文输出。"就是这么来的，还被当成用户的话念了一遍）
        if txt and any(k in txt for k in _STT_JUNK):
            dbg("whisper 命中垃圾串，丢弃: %r" % (txt[:40],))
            txt = ""
        dbg("whisper(%s) 听到: %r" % (_WHISPER.get("dev"), txt[:40]))
        return txt
    except Exception as e:
        dbg("whisper 出错: %r" % (str(e)[:100],))
        return ""


_MOJI_CHARS = set("ÃÂÄÅÆÇÈÉÊËÌÍÎÏÐÑÒÓÔÕÖ×ØÙÚÛÜÝÞßãâäåæçèéêëìíîïðñòóôõö÷øùúûüýþÿ")


def looks_garbled(s):
    """识别/朗读回来的文字被按错编码解过时，会变成 û◻？jó 这种。
    宁可当"没听清"，也别把乱码当成你说的话贴在聊天窗里。"""
    s = (s or "").strip()
    if not s:
        return False
    if "\ufffd" in s:
        return True
    bad = 0
    for ch in s:
        o = ord(ch)
        if (ch in _MOJI_CHARS or 0x80 <= o <= 0x9f or o == 0xfffd
                or ch in "□◻▯￼"):
            bad += 1
    bad += s.count("?")
    return bad >= max(2, int(len(s) * 0.25))


def speech_to_text(wav_path, lang="zh-CN", timeout=60, keep=False):
    """先把录音交给 Whisper 听写（准）；不行再用 Windows 自带识别器"""
    if ENABLE_WHISPER:
        txt = whisper_stt(wav_path, lang)
        if txt and looks_garbled(txt):
            dbg("识别结果像乱码，丢弃: %r" % (txt[:30],))
            txt = ""
        if txt:
            if not keep:
                try:
                    Path(wav_path).unlink()
                except Exception:
                    pass
            return txt
    return _sapi_stt(wav_path, lang, timeout, keep)


def _sapi_stt(wav_path, lang="zh-CN", timeout=60, keep=False):
    """用 Windows 自带的识别器离线认字（powershell 5.1 + System.Speech）"""
    stamp = int(time.time() * 1000)
    tmp_ps1 = Path(tempfile.gettempdir()) / f"pet_stt_{stamp}.ps1"
    out_txt = Path(tempfile.gettempdir()) / f"pet_stt_{stamp}.txt"
    tmp_ps1.write_text(_STT_PS1, encoding="utf-8-sig")
    ps = Path(os.environ.get("SystemRoot", r"C:\Windows")) / "System32" / "WindowsPowerShell" / "v1.0" / "powershell.exe"
    exe = str(ps) if ps.exists() else "powershell"
    try:
        subprocess.run([exe, "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(tmp_ps1),
                        "-Wav", str(wav_path), "-Out", str(out_txt), "-Lang", lang],
                       capture_output=True, timeout=timeout, **_no_window())
        if out_txt.exists():
            t = out_txt.read_text(encoding="utf-8", errors="replace").strip()
            if t and looks_garbled(t):
                dbg("SAPI 识别像乱码，丢弃: %r" % (t[:30],))
                return ""
            return t
        return ""
    except Exception:
        return ""
    finally:
        for f in (tmp_ps1, out_txt):
            try:
                f.unlink()
            except Exception:
                pass
        if not keep:
            try:
                Path(wav_path).unlink()
            except Exception:
                pass


def looks_foreign(text):
    """识别结果是不是外语（中文里混几个英文词不算）"""
    t = (text or "").strip()
    if not t:
        return False
    cn = sum(1 for c in t if "\u4e00" <= c <= "\u9fff")
    en = sum(1 for c in t if c.isalpha() and c.isascii())
    return en >= 3 and cn <= max(1, en // 4)


TRANSLATE_PROMPT = ("你是翻译。把用户这句话翻译成自然口语的中文。"
                    "只输出译文本身，不要解释、不要加引号、不要加“翻译：”这类前缀。")

# 剪贴板翻译：目标语言名（界面语言代码 → 让人话+模型都能懂的写法）
TRANS_LANG_NAME = {"zh": "简体中文", "hant": "繁體中文", "en": "English",
                   "ja": "日本語", "ko": "한국어"}

# 念译文前的短标记：一句话开头点明"下面是译文"，各语言各写一个
TRANS_PREFIX = {"zh": "译：",
                "hant": "譯：",
                "en": "Translation: ",
                "ja": "訳：",
                "ko": "번역: "}


def _lang_of_text(text):
    """粗略判断一段文字是什么语种：zh / ja / ko / en / ru，认不出就返回空串。
    只看字符集比例，不猜"这是不是中文方言"——够用即可。"""
    t = (text or "").strip()
    if len(t) < 2:
        return ""
    han = kana = hangul = latin = cyr = 0
    for c in t:
        o = ord(c)
        if 0x4E00 <= o <= 0x9FFF or 0x3400 <= o <= 0x4DBF:
            han += 1
        elif 0x3040 <= o <= 0x30FF:
            kana += 1
        elif 0xAC00 <= o <= 0xD7AF or 0x1100 <= o <= 0x11FF:
            hangul += 1
        elif ("a" <= c.lower() <= "z") or ("\u00c0" <= c <= "\u024f"):
            latin += 1
        elif 0x0400 <= o <= 0x04FF:
            cyr += 1
    total = han + kana + hangul + latin + cyr
    if total < 2:
        return ""                       # 纯数字/符号：不翻
    if kana >= 2:
        return "ja"                     # 有假名就是日语（汉字再多也算日语）
    if hangul >= 2:
        return "ko"
    if han >= 2 and han >= 0.45 * total:
        return "zh"                     # 简繁不细分：都算中文，跟界面语言比
    if cyr >= 2 and cyr >= 0.4 * total:
        return "ru"
    if latin >= 0.6 * total:
        return "en"
    return ""


class TransWin(QDialog):
    """剪贴板翻译小窗：上面原文，下面译文，可重译/复制。
    不抢焦点、不切前台，翻译请求全在这个窗口自己的后台线程里跑。"""

    sig_ok = Signal(bool, str)

    def __init__(self, pet):
        super().__init__()
        self.pet = pet
        self.setWindowTitle(TR("翻译"))
        self.setWindowFlags(self.windowFlags() | Qt.WindowStaysOnTopHint)
        self.resize(520, 380)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(12, 12, 12, 12)
        lay.setSpacing(6)
        self.lb_src = QLabel(TR("原文"))
        self.src = QPlainTextEdit()
        self.src.setReadOnly(True)
        self.src.setMaximumHeight(120)
        self.lb_dst = QLabel(TR("译文"))
        self.dst = QPlainTextEdit()
        self.dst.setReadOnly(True)
        row = QHBoxLayout()
        self.bt_retry = QPushButton(TR("重新翻译"))
        self.bt_copy = QPushButton(TR("复制译文"))
        self.bt_close = QPushButton(TR("关闭"))
        row.addWidget(self.bt_retry)
        row.addWidget(self.bt_copy)
        row.addStretch(1)
        row.addWidget(self.bt_close)
        lay.addWidget(self.lb_src)
        lay.addWidget(self.src)
        lay.addWidget(self.lb_dst)
        lay.addWidget(self.dst)
        lay.addLayout(row)
        self.bt_close.clicked.connect(self.hide)
        self.bt_copy.clicked.connect(self.copy_out)
        self.bt_retry.clicked.connect(lambda: self.translate(self._text, self._lang))
        self.sig_ok.connect(self.on_result)
        self._text = ""
        self._lang = "zh"

    def show_text(self, text, lang):
        self._text = text
        self._lang = lang
        name = TRANS_LANG_NAME.get(lang, "简体中文")
        self.lb_src.setText(TR("原文（%s）") % (_lang_of_text(text) or "?"))
        self.lb_dst.setText(TR("译文（%s）") % name)
        self.src.setPlainText(text[:4000])
        self.dst.setPlainText(TR("翻译中…"))
        self.show()
        self.raise_()
        self.translate(text, lang)

    def translate(self, text, lang):
        if not text:
            return
        self.dst.setPlainText(TR("翻译中…"))
        name = TRANS_LANG_NAME.get(lang, "简体中文")

        def work():
            try:
                cfg = self.pet.cfg
                use_cloud = (cfg.get("ai_mode", "local") == "cloud"
                             and (cfg.get("ai_cloud_key") or "").strip())
                if not use_cloud:
                    okb, _ = brain_health(1.0)
                    if not okb:
                        self.sig_ok.emit(False, "__loading__")
                        okb, _info = ensure_brain(cfg.get("local_model", "qwen"), wait=45)
                        if not okb:
                            self.sig_ok.emit(False, "__nobrain__")
                            return
                prompt = ("你是翻译。把用户给的这段文字翻译成自然的%s。"
                          "只输出译文本身，不要解释、不要加引号、不要写“译文：”这类前缀。"
                          % name)
                ok, res = self.pet.ai_ask(
                    [{"role": "system", "content": prompt},
                     {"role": "user", "content": text[:4000]}], 1200, 0.2, 120)
            except Exception as e:
                ok, res = False, "翻译失败：%r" % (e,)
            self.sig_ok.emit(bool(ok), (res or "").strip())
        threading.Thread(target=work, daemon=True).start()

    def on_result(self, ok, text):
        if text == "__loading__":
            self.dst.setPlainText("正在打开本地大模型（约 10～20 秒），起来后自动翻…")
            return
        if text == "__nobrain__":
            self.dst.setPlainText("本地大模型没开起来。右键「环境」里检测一下，或把滑块拨到左边「本地」，"
                                  "或在底栏「云端」那一栏点一下，切到云端再试。")
            return
        if ok and text:
            self.dst.setPlainText(text)
        else:
            self.dst.setPlainText("没翻出来：%s"
                                  % (text or "模型没有返回内容（看看本地模型是否在跑 / 云端 Key 是否过期）"))

    def copy_out(self):
        t = self.dst.toPlainText().strip()
        if t and not t.startswith(("翻译中", "没翻出来")):
            QApplication.clipboard().setText(t)
            self.pet.toast(TR("译文已复制"))

NO_THINK_HINT = ("\n【硬性要求】不要写出任何思考过程、分析、计划、复述用户的话，"
                 "也不要出现“好，我现在要…”“用户说…”“我需要…”这类句子。"
                 "程序会直接把你输出的文字读出来，所以只输出能直接说出口的那一句/几句话。")

# 要故事、要清单、要长解释时加这句：别写个开头就收尾，也别在句子中间停
LONG_HINT = ("\n【这一句要写长】用户要的是完整的长内容（故事 / 文章 / 清单 / 步骤 / 方案）："
             "一次写完整，不要只写开头就收尾，不要用“未完待续”“（以下略）”占位；"
             "写不完整宁可分段说清楚，也绝对不要在半句上停住。")

# 思考型模型（R1 蒸馏）爱把思考过程也吐出来，这些前缀一律当碎语剔掉
_THINK_LINE = re.compile(r"^\s*(好[的了]?[，,]|嗯[，,]|那么[，,]|首先[，,]|然后[，,]|接下来[，,]|"
                         r"用户|我需要|我们要|我(?:先|得|要|应该|来)|让我|思考|分析|"
                         r"作为(?:小雪|一个|AI|助手|模型)|可以(?:先|这样|说|用)|"
                         r"最后[，,]|整体(?:控制|上)|确保|注意[，,:：]|这样(?:既|能|就|可)|"
                         r"这句话|这个?问题|回答|回复|翻译|注[:：]|译文[:：]|Assistant|User|"
                         r"Okay|OK\b|Alright|Let me|I need|The user|So\b)", re.I)


def _clip_text_safe():
    """读剪贴板文本。剪贴板被别的程序占着时立刻放弃，绝不在界面线程死等。
    （Qt 的 clipboard().text() 会同步重试，某些截图/剪贴板工具占用时能把界面卡住）"""
    u32 = ctypes.windll.user32
    k32 = ctypes.windll.kernel32
    u32.OpenClipboard.argtypes = [ctypes.c_void_p]
    u32.OpenClipboard.restype = ctypes.c_int
    u32.GetClipboardData.restype = ctypes.c_void_p
    u32.GetClipboardData.argtypes = [ctypes.c_uint]
    k32.GlobalLock.restype = ctypes.c_void_p
    k32.GlobalLock.argtypes = [ctypes.c_void_p]
    k32.GlobalUnlock.argtypes = [ctypes.c_void_p]
    for _ in range(4):
        if not u32.OpenClipboard(None):
            time.sleep(0.03)
            continue
        try:
            h = u32.GetClipboardData(13)          # CF_UNICODETEXT
            if not h:
                return ""
            p = k32.GlobalLock(h)
            if not p:
                return ""
            try:
                return ctypes.wstring_at(p) or ""
            finally:
                k32.GlobalUnlock(h)
        finally:
            u32.CloseClipboard()
    return ""


def clean_reply(text, limit=300, keep_lines=False):
    """把模型回答洗干净：只留能直接念出口的话，去掉思考碎语/标签/引号
    limit：最多留多少字。要说/要播报的走默认 300，聊天窗里的长回答自己传大一点。
    keep_lines：长文章/故事留着分段，别压成一整坨。"""
    t = (text or "").strip()
    if not t:
        return ""
    # 1) 有思考结束标记就只取后面的（不同模型导出用的标记不一样，全认上）
    for mark in ("</think>", "</think >", "</thinking>", "<｜end▁of▁thinking｜>",
                 "<|end_of_thinking|>", "【最终回答】", "最终回答："):
        if mark in t:
            t = t.split(mark)[-1]
    # 2) 漏出来的特殊 token：<｜end▁of▁sentence｜> / <|im_end|> 之类
    t = re.sub(r"<[|｜][^>]{0,40}?[|｜]>", "", t)
    t = t.replace("<|im_end|>", "").replace("<|endoftext|>", "").strip()
    if not t:
        return ""
    # 3) 去掉 markdown 标记与包裹引号
    t = re.sub(r"(?m)^\s*(?:[-*+]|\d+[.、)])\s+", "", t)
    t = t.replace("**", "").replace("`", "")
    t = re.sub(r"^\s*[\"'“”「『]+|[\"'“”」』]+\s*$", "", t.strip())
    if keep_lines:
        t = re.sub(r"[ \t]+", " ", t)
        t = re.sub(r"\n{3,}", "\n\n", t).strip()     # 长文章保留段落
    else:
        t = t.replace("\n", " ").strip()
    # 3) 按句切开，扔掉像思考的句子
    parts = re.split(r"(?<=[。！？!?；;])", t)
    keep = [p for p in parts if p.strip() and not _THINK_LINE.match(p.strip())]
    out = "".join(keep).strip()
    if not out:                      # 全被当成思考了，退一步：只去掉开头那一小段
        out = t
        for _ in range(3):
            m = _THINK_LINE.match(out.strip())
            if not m:
                break
            cut = re.search(r"[。！？!?，,]", out)
            out = out[cut.end():] if cut else out
    if keep_lines:
        out = re.sub(r"[ \t]+", " ", out).strip()
        out = re.sub(r"\n{3,}", "\n\n", out).strip()
    else:
        out = re.sub(r"\s+", " ", out).strip()
    return out[:int(limit)] if limit and int(limit) > 0 else out


_LONG_ASK = re.compile(
    r"(写|编个|编一|生成|起草|来一?篇|作文|故事|小说|文章|散文|诗|总结|整理|"
    r"详细介绍|详细说|展开|说说|列出|列个|列一|清单|名单|步骤|方案|计划|"
    r"分析|对比|翻译|代码|教程|攻略|简历|报告|讲讲|解释一下)")


def wants_long_reply(text):
    """这句是不是在要"长东西"：要长东西就别按一句话的额度回，也别洗成 300 字"""
    t = (text or "").strip()
    if len(t) >= 120:
        return True
    return len(t) >= 2 and bool(_LONG_ASK.search(t))


def wav_seconds(path):
    try:
        import wave
        with wave.open(str(path), "rb") as w:
            return w.getnframes() / float(w.getframerate() or 1)
    except Exception:
        return 0.0


def clone_tts_save(text, timeout=90, port=None, ref=None, ref_text=""):
    """调用本机克隆服务（clone_tts.py --serve），返回生成好的 wav 路径
    ref 指定用哪个音色的参考音，不传就用主人自己的 master_ref.wav"""
    import urllib.request

    port = port or int(os.environ.get("PET_CLONE_PORT", 11435))
    url = f"http://127.0.0.1:{port}/tts"
    payload = {"text": text}
    ref_path = Path(ref) if ref else REF_WAV
    if ref_path.exists():                    # 带上参考音，服务刚起来没认到也没关系
        payload["ref"] = str(ref_path)
        txt = (ref_text or "").strip()
        if not txt and ref_path == REF_WAV and REF_TXT.exists():
            txt = REF_TXT.read_text(encoding="utf-8").strip()
        if txt:
            payload["ref_text"] = txt
    body = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(url, data=body, headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            data = json.loads(r.read().decode("utf-8"))
        p = data.get("path")
        return p if p and Path(p).exists() else None
    except Exception as e:
        print("克隆 TTS 调用失败:", e)
        return None


def ask_local_model(base_url, messages, max_tokens=120, temperature=0.8, timeout=180,
                    api_key=None, model=None):
    """POST 到模型服务（OpenAI 风格 chat/completions）。本地大脑和云模型共用。
    返回 (ok, 回复文本或错误信息)"""
    import urllib.error
    import urllib.request

    url = base_url.rstrip("/")
    if not url.endswith("/chat/completions"):
        if "/api/paas/v4" in url:                      # 智谱：…/api/paas/v4/chat/completions
            url += "/chat/completions"
        elif url.endswith("/v1") or url.endswith("/compatible-mode/v1"):
            url += "/chat/completions"
        else:
            url += "/v1/chat/completions"
    payload = {"messages": messages, "max_tokens": int(max_tokens),
               "temperature": float(temperature), "stream": False}
    if ":11434" in url:
        payload["keep_alive"] = "2h"        # ollama：别 5 分钟不用就把它从显存里卸了
    if model:
        payload["model"] = model
        if str(model).startswith(("glm-4.7", "glm-5")):
            payload["thinking"] = {"type": "disabled"}   # 混合思考模型：关掉思考才会直接给答案
    body = json.dumps(payload).encode("utf-8")
    headers = {"Content-Type": "application/json"}
    if api_key:
        headers["Authorization"] = "Bearer " + api_key.strip()
    req = urllib.request.Request(url, data=body, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            data = json.loads(r.read().decode("utf-8"))
        msg = ((data.get("choices") or [{}])[0].get("message") or {})
        reply = (msg.get("content") or "").strip()
        if not reply:
            # 推理型模型（glm-4.5-flash 等）思考完才给 content，偶尔全塞在 reasoning 里
            reply = (msg.get("reasoning_content") or "").strip()
        return (bool(reply), reply or "（模型没说话）")
    except urllib.error.HTTPError as e:
        detail = ""
        try:
            detail = e.read().decode("utf-8", "ignore")[:160]
        except Exception:
            pass
        return False, f"服务返回 {e.code}：{detail or e.reason}"
    except urllib.error.URLError as e:
        return False, f"连不上模型服务（{base_url}）：{getattr(e, 'reason', e)}"
    except Exception as e:
        return False, f"调用模型出错：{e}"


def _stream_pick(d):
    """流式分片里挑「思考」和「正文」：各家字段名不一样，能认的都认上"""
    if not isinstance(d, dict):
        return "", ""
    think = ""
    for k in ("reasoning_content", "reasoning", "thinking"):
        v = d.get(k)
        if isinstance(v, str) and v:
            think += v
    c = d.get("content")
    return think, (c if isinstance(c, str) else "")


def ask_stream_model(base_url, messages, max_tokens=120, temperature=0.8, timeout=180,
                     api_key=None, model=None, on_delta=None, allow_think=False, _depth=0):
    """流式问模型：边到边把增量交给 on_delta(kind, text)，kind="think"/"say"。

    返回 (ok, 回复文本 或 错误信息, 是否真走到了流)。
    思考型模型（glm-4.5-flash、deepseek-r1 等）的思考会走 "think"，
    调用方拿它去喂代码墙；正文走 "say"。
    """
    import urllib.error
    import urllib.request

    url = base_url.rstrip("/")
    if not url.endswith("/chat/completions"):
        if "/api/paas/v4" in url:
            url += "/chat/completions"
        elif url.endswith("/v1") or url.endswith("/compatible-mode/v1"):
            url += "/chat/completions"
        else:
            url += "/v1/chat/completions"
    payload = {"messages": messages, "max_tokens": int(max_tokens),
               "temperature": float(temperature), "stream": True}
    if ":11434" in url:
        payload["keep_alive"] = "2h"        # ollama：两小时内别把模型卸出显存
    if model:
        payload["model"] = model
        if str(model).startswith(("glm-4.7", "glm-5")):
            # 开着代码墙就让它想，思考的字要上墙；没开就别白烧 token
            payload["thinking"] = {"type": "enabled" if allow_think else "disabled"}
    body = json.dumps(payload).encode("utf-8")
    headers = {"Content-Type": "application/json"}
    if api_key:
        headers["Authorization"] = "Bearer " + api_key.strip()
    req = urllib.request.Request(url, data=body, headers=headers)
    think, say = [], []
    streamed = False
    fin = ""                      # finish_reason：length 就是"被字数上限砍断了"
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            for raw in r:
                line = raw.decode("utf-8", "ignore").strip()
                if not line:
                    continue
                if line.startswith("data:"):
                    chunk = line[5:].strip()
                    if not chunk:
                        continue
                    if chunk == "[DONE]":
                        break
                    try:
                        obj = json.loads(chunk)
                    except Exception:
                        continue
                else:
                    # 有的服务不理 stream 参数，整段 JSON 一次怼回来
                    try:
                        obj = json.loads(line)
                    except Exception:
                        continue
                if isinstance(obj, dict) and obj.get("error"):
                    return False, "模型报错：%s" % str(obj["error"])[:160], streamed
                ch = (obj.get("choices") or [{}])[0] if isinstance(obj, dict) else {}
                if isinstance(ch, dict) and ch.get("finish_reason"):
                    fin = str(ch.get("finish_reason"))
                d = ch.get("delta") or ch.get("message") or {}
                t, c = _stream_pick(d)
                if t:
                    streamed = True
                    think.append(t)
                    if on_delta:
                        try:
                            on_delta("think", t)
                        except Exception:
                            pass
                if c:
                    streamed = True
                    say.append(c)
                    if on_delta:
                        try:
                            on_delta("say", c)
                        except Exception:
                            pass
        text = "".join(say).strip()
        if not text:
            text = "".join(think).strip()      # 偶尔全塞在思考里（推理型模型）
        if not text:
            return False, "（模型没说话）", streamed
        # 碰到字数上限（finish_reason=length）就自己接着说，最多续两轮，
        # 不然长故事、长清单会在半句上戛然而止
        if fin == "length" and _depth < 2 and len(text) < 6000:
            more = list(messages) + [
                {"role": "assistant", "content": text},
                {"role": "user", "content": "接着说，从刚才断开的地方继续往下写；"
                                            "不要重复上面已经写过的内容，"
                                            "不要加「继续：」之类的开场，直接接上。"}]
            ok2, t2, _st2 = ask_stream_model(
                base_url, more, max_tokens, temperature, timeout,
                api_key=api_key, model=model, on_delta=on_delta,
                allow_think=allow_think, _depth=_depth + 1)
            if ok2 and str(t2).strip():
                text = text + "\n" + str(t2).strip()
        return True, text, streamed
    except urllib.error.HTTPError as e:
        detail = ""
        try:
            detail = e.read().decode("utf-8", "ignore")[:160]
        except Exception:
            pass
        return False, f"服务返回 {e.code}：{detail or e.reason}", False
    except urllib.error.URLError as e:
        return False, f"连不上模型服务（{base_url}）：{getattr(e, 'reason', e)}", False
    except Exception as e:
        # 流到一半断掉（超时/服务掐线）：已经吐出来的字别扔，留着还算个半成品
        part = "".join(say).strip()
        if len(part) >= 8:
            return True, part, True
        return False, f"调用模型出错：{e}", False


# ---------------- 天气：大模型本身查不了，这里自己查 ----------------
WMO_CN = {0: "晴", 1: "晴间多云", 2: "多云", 3: "阴", 45: "有雾", 48: "冻雾",
          51: "小毛毛雨", 53: "毛毛雨", 55: "大毛毛雨", 56: "冻毛毛雨", 57: "冻毛毛雨",
          61: "小雨", 63: "中雨", 65: "大雨", 66: "冻雨", 67: "冻雨",
          71: "小雪", 73: "中雪", 75: "大雪", 77: "米雪",
          80: "阵雨", 81: "强阵雨", 82: "暴雨", 85: "阵雪", 86: "强阵雪",
          95: "雷阵雨", 96: "雷阵雨伴冰雹", 99: "强雷暴伴冰雹"}
WEATHER_KEYS = ("天气", "气温", "温度", "下雨", "下雪", "冷不冷", "热不热",
                "带伞", "降温", "升温", "几度", "多少度")


def _http_json(url, timeout=10):
    import urllib.request
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8", "ignore"))


def _geo(name):
    """地名 → (标准名, 纬度, 经度)；中文地名带不带"市"有时搜得到有时搜不到，两头都试"""
    import urllib.parse
    if not name:
        return None
    name = name.strip()
    if name.endswith(("市", "县", "区", "镇")):
        cands = [name, name[:-1]]
    else:
        cands = [name, name + "市", name + "县"]
    seen = set()
    for q in cands:
        if len(q) < 2 or q in seen:
            continue
        seen.add(q)
        try:
            u = ("https://geocoding-api.open-meteo.com/v1/search?name=%s&count=1"
                 "&language=zh&format=json" % urllib.parse.quote(q))
            rs = _http_json(u).get("results") or []
            if rs:
                return rs[0]["name"], float(rs[0]["latitude"]), float(rs[0]["longitude"])
        except Exception:
            continue
    return None


def _pick_city(text, default="广州市"):
    """从"今天天气怎么样，广州"里挑出地名；没写就用配置里的默认城市"""
    t = text or ""
    for w in ("今天", "明天", "后天", "现在", "天气", "气温", "温度", "怎么样", "咋样",
              "多少度", "多少", "会不会", "下雨吗", "下雪吗", "下雨", "下雪", "带伞",
              "冷不冷", "热不热", "冷不", "热不", "吗", "呢", "啊", "呀", "的",
              "？", "?", "，", ",", "。", "！", "!"):
        t = t.replace(w, "")
    cands = re.findall(r"[\u4e00-\u9fa5]{2,6}", t)
    return cands[-1] if cands else (default or "")


def ip_city():
    """按 IP 猜本机在哪个城市（中文名优先），查不到返回空"""
    if not net_on():
        return ""                     # 联网灯关着：不出去查
    tries = ("http://ip-api.com/json/?lang=zh-CN&fields=status,city",
             "https://ipapi.co/json/",
             "https://api.ip.sb/geoip")
    for u in tries:
        try:
            d = _http_json(u, timeout=6)
        except Exception:
            continue
        if not isinstance(d, dict):
            continue
        if str(d.get("status", "")).lower() == "fail" or d.get("error"):
            continue
        c = str(d.get("city") or d.get("cityName") or "").strip()
        if c and len(c) >= 2 and not c.replace("市", "").isdigit():
            return c
    return ""


def _city_candidates(text, default="广州市"):
    """从"明天广州会下雨吗"里挑地名：先整段，再掐掉可能的尾巴（会/要/下）"""
    t = text or ""
    for w in ("今天", "明天", "后天", "现在", "天气", "气温", "温度", "怎么样", "咋样",
              "多少度", "多少", "会不会", "下雨吗", "下雪吗", "下雨", "下雪", "带伞",
              "冷不冷", "热不热", "冷不", "热不", "吗", "呢", "啊", "呀", "的",
              "？", "?", "，", ",", "。", "！", "!"):
        t = t.replace(w, "")
    out = []
    for c in reversed(re.findall(r"[\u4e00-\u9fa5]{2,6}", t)):
        out.append(c)
        if len(c) > 2:
            out.append(c[:-1])
            out.append(c[1:])
        break
    if default:
        out.append(default)
    seen, res = set(), []
    for c in out:
        c = c.strip()
        if len(c) >= 2 and c not in seen:
            seen.add(c)
            res.append(c)
    return res


def weather_data(text="", default_city=""):
    """查一次天气，返回 dict；查不到返回 None（话术和桌面温度计共用这一份）"""
    if not net_on():
        return None                    # 联网灯关着：不查外网天气
    cands = _city_candidates(text, default_city)
    if not cands:                      # 没写地名、配置也没填：按 IP 认一个
        c = ip_city()
        cands = [c] if c else []
    g = None
    for c in cands:
        g = _geo(c)
        if g:
            break
    if not g:
        return None
    name, la, lo = g
    try:
        import urllib.parse
        u = ("https://api.open-meteo.com/v1/forecast?latitude=%.4f&longitude=%.4f"
             "&current=temperature_2m,apparent_temperature,relative_humidity_2m,"
             "weather_code,wind_speed_10m"
             "&daily=temperature_2m_max,temperature_2m_min,precipitation_probability_max,"
             "weather_code"
             "&timezone=%s&forecast_days=3"
             % (la, lo, urllib.parse.quote("Asia/Shanghai")))
        d = _http_json(u)
    except Exception:
        return None
    cur = d.get("current") or {}
    day = d.get("daily") or {}
    if cur.get("temperature_2m") is None:
        return None

    def _at(arr, i):
        return arr[i] if len(arr) > i else None

    hmax = day.get("temperature_2m_max") or []
    hmin = day.get("temperature_2m_min") or []
    ppr = day.get("precipitation_probability_max") or []
    try:
        code = int(cur.get("weather_code"))
    except Exception:
        code = -1
    try:
        code1 = int(_at(day.get("weather_code") or [], 1))
    except Exception:
        code1 = -1
    return {"city": name.replace("市", ""), "lat": la, "lon": lo,
            "temp": float(cur["temperature_2m"]),
            "feels": cur.get("apparent_temperature"),
            "hum": cur.get("relative_humidity_2m"),
            "wind": cur.get("wind_speed_10m"),
            "code": code, "desc": WMO_CN.get(code, ""),
            "code1": code1, "desc1": WMO_CN.get(code1, ""),
            "tmax": _at(hmax, 0), "tmin": _at(hmin, 0), "pp": _at(ppr, 0),
            "tmax1": _at(hmax, 1), "tmin1": _at(hmin, 1), "pp1": _at(ppr, 1),
            "ts": time.time()}


def weather_reply(text, default_city=""):
    """问天气就查真数据，返回一句中文；不是问天气或查不到就返回空"""
    if not any(k in (text or "") for k in WEATHER_KEYS):
        return ""
    w = weather_data(text, default_city)
    if not w:
        return ""
    parts = ["现在 %.0f 度" % w["temp"]]
    if w["feels"] is not None:
        parts[0] += "（体感 %.0f 度）" % w["feels"]
    if w["desc"]:
        parts[0] += "，" + w["desc"]
    # 今天 + 明天都报，明天是预报要看降雨概率
    for label, hi, lo2, pp in (("今天", w["tmax"], w["tmin"], w["pp"]),
                               ("明天", w["tmax1"], w["tmin1"], w["pp1"])):
        if hi is None or lo2 is None:
            continue
        s = "%s %.0f～%.0f 度" % (label, lo2, hi)
        if pp is not None:
            s += "，降雨概率 %d%%" % pp
        parts.append(s)
    return w["city"] + "：" + "；".join(parts) + "。"


def brain_health(timeout=1.5, port=11434):
    """本地 11434 上有人吗？返回 (活着吗, 信息 dict)

    自带大脑有 /health；但 11434 上蹲着的常常是 ollama，它没有 /health（404）。
    以前只认 /health，于是一路当成"大脑没起来"→ 去拉一个根本起不来的进程、
    白等 45 秒，用户就感觉"本地模型特别慢"。这里补认 /api/version。
    """
    import urllib.request
    base = "http://127.0.0.1:%d" % int(port)
    try:
        with urllib.request.urlopen(base + "/health", timeout=timeout) as r:
            return True, json.loads(r.read().decode("utf-8", "ignore"))
    except Exception:
        pass
    try:
        with urllib.request.urlopen(base + "/api/version", timeout=timeout) as r:
            v = json.loads(r.read().decode("utf-8", "ignore"))
            return True, {"backend": "ollama", "version": v.get("version", "")}
    except Exception:
        return False, {}


def brain_python():
    """跑 ai_brain.py / clone_tts.py 用哪个 python：
    全功能版用自带的 engine（便携 Python）；源码版用 .venv；都没有就回落到自己"""
    for c in (ENGINE_PYW, BASE / "engine" / "Scripts" / "pythonw.exe",
              BASE / ".venv" / "Scripts" / "pythonw.exe"):
        try:
            if c.exists():
                return c
        except Exception:
            pass
    return None if FROZEN else Path(sys.executable)


def start_brain(model="qwen", port=11434, manual=False):
    """后台把本地大脑拉起来：完全不弹黑框，不抢焦点（打游戏时也能用）

    两道闸：① 用户手动关过本地模型，就别再自动拉起；② 端上已经有人占着了，
    绝不再拉第二个（ollama 和自带大脑只准有一个活着）。
    """
    if LOCAL_OFF["on"] and not manual:
        dbg("start_brain: 本地模型已被用户关掉，不自动拉起（右键可再打开）")
        return False
    if port_alive(port):
        dbg("start_brain: %d 上已经有服务在跑，不再拉第二个模型" % int(port))
        return False
    if time.time() - float(_BRAIN_START["t"] or 0) < 90:
        dbg("start_brain: 上一个还在加载（90 秒内不重复拉），本地只跑一个")
        return False
    exe = brain_python()
    if not exe:
        dbg("start_brain: 没有可用的 Python 引擎（纯净版），跳过")
        return False
    script = BASE / "ai_brain.py"
    if not script.exists():
        dbg("start_brain: 找不到 ai_brain.py")
        return False
    try:
        p = subprocess.Popen([str(exe), str(script), "--model", str(model), "--port", str(port)],
                             cwd=str(BASE), **_no_window())
        _BRAIN_START["t"] = time.time()
        _STARTED["brain_pid"] = getattr(p, "pid", 0)
        dbg("start_brain: 已拉起 model=%s port=%s pid=%s" % (model, port, _STARTED["brain_pid"]))
        return True
    except Exception as e:
        dbg("start_brain: 失败 %r" % (e,))
        return False


def start_ollama(manual=False):
    """ollama 装了、但 serve 没起：后台拉起来（不弹黑框）"""
    import shutil
    if LOCAL_OFF["on"] and not manual:
        dbg("start_ollama: 本地模型已被用户关掉，不自动拉起 ollama")
        return False
    if OLLAMA_OFF["on"] and not manual:
        dbg("start_ollama: ollama 灯是关的，不拉起")
        return False
    cands = [shutil.which("ollama")]
    la = os.environ.get("LOCALAPPDATA") or ""
    if la:
        cands.append(str(Path(la) / "Programs" / "Ollama" / "ollama.exe"))
    cands.append(r"C:\Program Files\Ollama\ollama.exe")
    for c in cands:
        try:
            if c and Path(c).exists():
                subprocess.Popen([str(c), "serve"], **_no_window())
                _STARTED["ollama"] = True
                dbg("start_ollama: 已拉起 %s serve" % c)
                return True
        except Exception as e:
            dbg("start_ollama: 失败 %r" % (e,))
    return False


def ensure_brain(model="qwen", wait=100, manual=False):
    """确保本地大脑在跑：没跑就开，最多等 wait 秒。返回 (就绪吗, 状态信息)"""
    ok, info = brain_health()
    if ok:
        return True, info
    if LOCAL_OFF["on"] and not manual:
        dbg("ensure_brain: 用户关过本地模型，不强制拉起")
        return False, {}
    started = start_brain(model, manual=manual)
    if not started:
        return False, {}
    t0 = time.time()
    while time.time() - t0 < wait:
        time.sleep(1.5)
        ok, info = brain_health(1.0)
        if ok:
            dbg("ensure_brain: 就绪用时 %.1fs device=%s" % (time.time() - t0, info.get("device")))
            return True, info
    dbg("ensure_brain: 等超时（%.0fs）" % wait)
    return False, {}


# ---------- 本地模型总开关：端口、进程、ollama ----------
def port_alive(port, host="127.0.0.1", timeout=0.6):
    """这个端口有人听着吗"""
    import socket
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    s.settimeout(timeout)
    try:
        return s.connect_ex((host, int(port))) == 0
    except Exception:
        return False
    finally:
        try:
            s.close()
        except Exception:
            pass


def kill_port(port):
    """杀掉监听某端口的进程（连子进程），返回杀了几个"""
    try:
        raw = subprocess.run(["netstat", "-ano"], stdout=subprocess.PIPE,
                             stderr=subprocess.DEVNULL, timeout=12, **_no_window()).stdout or b""
    except Exception:
        return 0
    try:
        txt = raw.decode("gbk", "ignore")      # 中文系统的 netstat 是 GBK
    except Exception:
        txt = raw.decode("utf-8", "ignore")
    pids = []
    for line in txt.splitlines():
        parts = line.split()
        if len(parts) < 5 or "LISTENING" not in line.upper():
            continue
        if not parts[1].endswith(":%d" % int(port)):
            continue
        pid = parts[-1]
        if pid.isdigit() and int(pid) not in pids and int(pid) != os.getpid():
            pids.append(int(pid))
    for pid in pids:
        try:
            subprocess.run(["taskkill", "/PID", str(pid), "/T", "/F"],
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                           timeout=12, **_no_window())
        except Exception:
            pass
    return len(pids)


def kill_image(name):
    """按进程名强杀（ollama.exe 这类），杀到了返回 True"""
    try:
        r = subprocess.run(["taskkill", "/IM", name, "/F"],
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                           timeout=12, **_no_window())
        return r.returncode == 0
    except Exception:
        return False


# ---------- 本地模型：只准起一个、关了就别再拉、退出全清 ----------
LOCAL_OFF = {"on": False}          # 用户手动"关闭本地模型"后为 True：谁都别再自动拉起
OLLAMA_OFF = {"on": False}         # 第二个灯：关了 ollama，就别再起它、也别往里装模型
NET = {"on": True}                 # 第三个灯：False = 这个程序不对外发任何请求
_STARTED = {"brain_pid": 0, "ollama": False}
_BRAIN_START = {"t": 0.0}          # 上次拉大脑的时间：装着的时候别重复拉第二个


def set_local_off(on):
    """记下"用户已经把本地模型关了"，写进 config 的 local_off"""
    LOCAL_OFF["on"] = bool(on)


def local_is_off():
    return bool(LOCAL_OFF["on"])


def set_ollama_off(on):
    OLLAMA_OFF["on"] = bool(on)


def ollama_is_off():
    return bool(OLLAMA_OFF["on"])


def set_net_on(on):
    NET["on"] = bool(on)


def net_on():
    return bool(NET["on"])


def release_gpu():
    """把显存和内存尽量吐干净：ollama 卸模型 → torch 放缓存 → gc"""
    try:
        unload_ollama(wait_free=3)
    except Exception:
        pass
    try:
        import torch
        if torch.cuda.is_available():
            try:
                torch.cuda.empty_cache()
            except Exception:
                pass
            try:
                torch.cuda.ipc_collect()
            except Exception:
                pass
    except Exception:
        pass                      # 纯净版没 torch，正常
    try:
        import gc
        gc.collect()
    except Exception:
        pass


def kill_brain_leftovers():
    """按命令行扫一遍 ai_brain.py 的残留进程（自带大脑起的是 pythonw 子进程，
    端口杀了它有时还赖在显存里）。返回杀掉的个数"""
    ps = ("Get-CimInstance Win32_Process -Filter \"Name='pythonw.exe' or Name='python.exe'\" | "
          "Where-Object { $_.CommandLine -like '*ai_brain.py*' -or $_.CommandLine -like '*clone_tts.py*' } | "
          "ForEach-Object { $_.ProcessId }")
    try:
        r = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command", ps],
                           capture_output=True, text=True, timeout=15, **_no_window())
        pids = [x.strip() for x in (r.stdout or "").splitlines() if x.strip().isdigit()]
    except Exception:
        return 0
    n = 0
    for pid in pids:
        if int(pid) == os.getpid():
            continue
        try:
            subprocess.run(["taskkill", "/PID", pid, "/T", "/F"],
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                           timeout=10, **_no_window())
            n += 1
        except Exception:
            pass
    if n:
        dbg("kill_brain_leftovers: 清掉 %d 个 ai_brain 残留" % n)
    return n


def kill_brain_only():
    """只收自带大脑（ai_brain.py），**不碰** clone_tts —— 切引擎时不能让声音服务跟着死"""
    ps = ("Get-CimInstance Win32_Process -Filter \"Name='pythonw.exe' or Name='python.exe'\" | "
          "Where-Object { $_.CommandLine -like '*ai_brain.py*' } | "
          "ForEach-Object { $_.ProcessId }")
    pids = []
    try:
        r = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command", ps],
                           capture_output=True, text=True, timeout=15, **_no_window())
        pids = [x.strip() for x in (r.stdout or "").splitlines() if x.strip().isdigit()]
    except Exception:
        return 0
    n = 0
    for pid in pids:
        if int(pid) == os.getpid():
            continue
        try:
            subprocess.run(["taskkill", "/PID", pid, "/T", "/F"],
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                           timeout=10, **_no_window())
            n += 1
        except Exception:
            pass
    if n:
        dbg("kill_brain_only: 清掉 %d 个自带大脑进程" % n)
    return n


def stop_local_models(kill_all=True):
    """关掉本地模型，把内存/显存还回去。返回清掉的进程数。

    kill_all=True 连 ollama.exe 一起关（菜单"关闭本地模型"、退出程序都用这个）；
    False 只卸模型、停 11434 上那个服务，不动用户自己的 ollama 客户端。
    """
    n = 0
    try:
        unload_ollama(wait_free=4)          # 先让它自己把模型从显存里卸出来
    except Exception:
        pass
    _pid = _STARTED.get("brain_pid") or 0
    if _pid and _pid != os.getpid():
        try:
            subprocess.run(["taskkill", "/PID", str(_pid), "/T", "/F"],
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                           timeout=10, **_no_window())
        except Exception:
            pass
    if port_alive(11434):
        n += kill_port(11434)               # 自带大脑 / ollama serve
    if kill_all and port_alive(11435):
        n += kill_port(11435)               # 声音克隆的 TTS 服务，也吃显存
    n += kill_brain_leftovers()             # pythonw 子进程也一并收掉
    if kill_all:
        if kill_image("ollama.exe"):
            n += 1
        kill_image("ollama_llama_server.exe")   # 老版 ollama 的 runner
        kill_image("ollama_runner.exe")         # 新版 ollama 的 runner
    _STARTED["brain_pid"] = 0
    _STARTED["ollama"] = False
    try:
        _WHISPER["model"] = None            # 听写模型也放掉，别留着占显存
    except Exception:
        pass
    release_gpu()
    dbg("stop_local_models: 清掉 %d 个进程，显存已释放" % n)
    return n


def ollama_exe():
    """找 ollama.exe：PATH 优先，其次默认安装位置；没有就空串"""
    import shutil
    p = shutil.which("ollama")
    if p:
        return p
    for c in (Path(os.environ.get("LOCALAPPDATA", "")) / "Programs" / "Ollama" / "ollama.exe",
              Path("C:/Program Files/Ollama/ollama.exe")):
        try:
            if c.exists():
                return str(c)
        except Exception:
            pass
    return ""


def ollama_list(timeout=3.0):
    """ollama 里已经下好的模型名（没装 ollama 就空列表）

    这里以前是 subprocess.run(timeout=3)，但 Windows 上 ollama.exe 客户端卡在
    等 serve 回话时，timeout 到了 communicate 仍会挂在读管道上 —— 主线程就死在
    「构造 → build_tray → menu → ollama_list」这条链上，表现正是
    「第一次启动停在启动界面、任务管理器里 ollama 被拉起」。
    现在整个调用丢进后台线程，主线程最多等 timeout 秒，拿不到就用上次的结果。
    """
    now = time.time()
    if _OLLAMA_LIST["v"] and now - _OLLAMA_LIST["t"] < 60:
        return _OLLAMA_LIST["v"]
    exe = ollama_exe()
    if not exe:
        return []
    box = {}

    def job():
        try:
            r = subprocess.run([exe, "list"], capture_output=True, text=True, timeout=8,
                               encoding="utf-8", errors="replace", **_no_window())
            out = []
            for ln in (r.stdout or "").splitlines()[1:]:
                sp = ln.split()
                if sp:
                    out.append(sp[0].strip())
            box["v"] = out
        except Exception:
            box["v"] = None

    th = threading.Thread(target=job, daemon=True)
    th.start()
    th.join(timeout)
    v = box.get("v")
    if v is not None:
        _OLLAMA_LIST["t"] = time.time()
        _OLLAMA_LIST["v"] = v
        return v
    dbg("ollama_list: %.0f 秒没返回，先用上次结果（%d 个）" % (timeout, len(_OLLAMA_LIST["v"])))
    return _OLLAMA_LIST["v"]


def ollama_ps():
    """ollama 现在把哪个模型放在显存里、放了多少（读 /api/ps）"""
    import urllib.request
    try:
        with urllib.request.urlopen("http://127.0.0.1:11434/api/ps", timeout=3) as r:
            return json.loads(r.read().decode("utf-8", "ignore")).get("models") or []
    except Exception:
        return []


def warm_ollama(model, keep="2h", timeout=240):
    """当场把模型加载进显存并常驻（空 prompt 只是让它加载）。
    选完模型就装好，别等第一次提问才慢慢 molasses，也别 5 分钟不用就被卸掉。"""
    import urllib.request
    if not model:
        return False, "没选模型"
    body = json.dumps({"model": str(model), "prompt": "", "stream": False,
                       "keep_alive": str(keep)}, ensure_ascii=False).encode("utf-8")
    req = urllib.request.Request("http://127.0.0.1:11434/api/generate", data=body,
                                 headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            json.loads(r.read().decode("utf-8", "ignore"))
        return True, ""
    except Exception as e:
        return False, str(e)


def unload_ollama(wait_free=6.0):
    """把 ollama 现在占着显存的模型全部卸掉，腾干净了再装新的。
    8G 的卡上塞两个模型会互相挤（还会掉到 CPU 上跑到天荒地老），所以换之前先清场。"""
    import urllib.request
    dropped = []
    for x in ollama_ps():
        nm = x.get("name") or x.get("model") or ""
        if not nm:
            continue
        for url, body in (
                ("/api/generate", {"model": nm, "prompt": "", "keep_alive": 0,
                                   "stream": False}),
                ("/api/chat", {"model": nm, "messages": [], "keep_alive": 0,
                               "stream": False})):
            try:
                req = urllib.request.Request(
                    "http://127.0.0.1:11434" + url,
                    data=json.dumps(body, ensure_ascii=False).encode("utf-8"),
                    headers={"Content-Type": "application/json"})
                with urllib.request.urlopen(req, timeout=30) as r:
                    r.read()
                dropped.append(nm)
                break
            except Exception:
                continue
    # 等 /api/ps 真的空了，再让新的往里装
    t0 = time.time()
    while time.time() - t0 < wait_free:
        if not ollama_ps():
            break
        time.sleep(0.25)
    return dropped

CLOUD_PRESETS = [
    # (键, 显示名, 接口地址(到 /v1 为止), 模型名, 厂商, 注册/拿 Key 的网址)
    ("doubao", "豆包 doubao-seed-1.6-flash（火山方舟·有免费额度）",
     "https://ark.cn-beijing.volces.com/api/v3", "doubao-seed-1-6-flash-250828",
     "火山方舟", "https://console.volcengine.com/ark"),
    ("doubao_lite", "豆包 doubao-lite-4k（火山方舟·便宜）",
     "https://ark.cn-beijing.volces.com/api/v3", "doubao-lite-4k",
     "火山方舟", "https://console.volcengine.com/ark"),
    ("zhipu", "智谱 glm-4-flash-250414（免费·最快）",
     "https://open.bigmodel.cn/api/paas/v4", "glm-4-flash-250414",
     "智谱 AI", "https://open.bigmodel.cn/usercenter/apikeys"),
    ("zhipu45", "智谱 glm-4.7-flash（免费·更聪明，容易限流）",
     "https://open.bigmodel.cn/api/paas/v4", "glm-4.7-flash",
     "智谱 AI", "https://open.bigmodel.cn/usercenter/apikeys"),
    ("zhipu_old", "智谱 glm-4-flash（免费·老名字）",
     "https://open.bigmodel.cn/api/paas/v4", "glm-4-flash",
     "智谱 AI", "https://open.bigmodel.cn/usercenter/apikeys"),
    ("silicon", "硅基流动 Qwen2.5-7B（注册送额度）",
     "https://api.siliconflow.cn/v1", "Qwen/Qwen2.5-7B-Instruct",
     "硅基流动", "https://cloud.siliconflow.cn/account/ak"),
    ("dashscope", "阿里通义 qwen-flash（有免费额度）",
     "https://dashscope.aliyuncs.com/compatible-mode/v1", "qwen-flash",
     "阿里云百炼", "https://bailian.console.aliyun.com/"),
    ("hunyuan", "腾讯混元 hunyuan-lite（免费）",
     "https://api.hunyuan.cloud.tencent.com/v1", "hunyuan-lite",
     "腾讯云", "https://console.cloud.tencent.com/hunyuan/api-key"),
    ("openrouter", "OpenRouter 免费模型（需能连外网）",
     "https://openrouter.ai/api/v1", "deepseek/deepseek-chat-v3-0324:free",
     "OpenRouter", "https://openrouter.ai/keys"),
]


class CloudKeyDialog(QDialog):
    """云端大模型接入：左边选一家，右边直接点链接去官网注册，下面粘 Key。
    没配过 Key 的时候，点菜单或点聊天框的"云端 xxx"都会弹这个。"""

    def __init__(self, parent=None, cfg=None, want_model=""):
        from PySide6.QtCore import Qt
        from PySide6.QtWidgets import QListWidget, QCheckBox
        super().__init__(parent)
        self.cfg = dict(cfg or {})
        self.setWindowTitle(TR("接入云端大模型"))
        self.setMinimumSize(680, 520)
        self.setStyleSheet("""
            QDialog { background:#1e1f24; }
            QLabel { color:#d9dae0; }
            QListWidget { background:#26272e; color:#e6e7ec; border:1px solid #3a3b45;
                          border-radius:8px; font-size:13px; padding:4px; }
            QListWidget::item { padding:9px 10px; border-radius:6px; }
            QListWidget::item:selected { background:#3d2a4d; color:#fff; }
            QLineEdit { background:#26272e; color:#e6e7ec; border:1px solid #3a3b45;
                        border-radius:7px; padding:7px 9px; font-size:13px; }
            QCheckBox { color:#c9cad2; font-size:12px; }
            QPushButton { background:#2f3038; color:#e6e7ec; border:1px solid #464752;
                          border-radius:8px; padding:7px 18px; font-size:13px; }
            QPushButton:hover { background:#3a3b45; }
            QPushButton#ok { background:#7b3fb5; border:1px solid #a45ce0; color:#fff; font-weight:600; }
            QPushButton#ok:hover { background:#8f4bcb; }
        """)
        root = QVBoxLayout(self)
        root.setContentsMargins(16, 14, 16, 14)
        root.setSpacing(10)

        tip = QLabel(TR("① 左边选一家　② 点右边蓝色链接去官网注册、拿 API Key　③ 粘到下面　→　保存并使用"))
        tip.setWordWrap(True)
        tip.setStyleSheet("font-size:13px;color:#b9bcc6;")
        root.addWidget(tip)

        body = QHBoxLayout()
        body.setSpacing(12)
        self.list = QListWidget()
        self.list.setWordWrap(True)
        self.list.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        for p in CLOUD_PRESETS:
            self.list.addItem(TR(p[1]))
        self.list.setMinimumWidth(300)
        body.addWidget(self.list, 5)

        right = QVBoxLayout()
        self.info = QLabel()
        self.info.setWordWrap(True)
        self.info.setOpenExternalLinks(True)
        self.info.setAlignment(Qt.AlignTop | Qt.AlignLeft)
        self.info.setStyleSheet("background:#26272e;border:1px solid #3a3b45;border-radius:8px;padding:12px;")
        self.info.setMinimumWidth(300)
        right.addWidget(self.info, 1)
        body.addLayout(right, 4)
        root.addLayout(body, 1)

        krow = QHBoxLayout()
        krow.addWidget(QLabel("API Key："))
        self.in_key = QLineEdit(self.cfg.get("ai_cloud_key", ""))
        self.in_key.setEchoMode(QLineEdit.Password)
        self.in_key.setPlaceholderText(TR("粘贴 Key（只存在本机 config_girl.json 里，不会上传）"))
        krow.addWidget(self.in_key, 1)
        self.show_key = QCheckBox(TR("显示"))
        self.show_key.toggled.connect(lambda on: self.in_key.setEchoMode(
            QLineEdit.Normal if on else QLineEdit.Password))
        krow.addWidget(self.show_key)
        root.addLayout(krow)

        self.custom = QCheckBox(TR("自定义接口（自己填地址和模型名，比如本地的 one-api / ollama 网关）"))
        self.custom.toggled.connect(self._toggle_custom)
        root.addWidget(self.custom)

        self.box_custom = QWidget()
        cl = QVBoxLayout(self.box_custom)
        cl.setContentsMargins(0, 0, 0, 0)
        cl.setSpacing(6)
        self.in_url = QLineEdit(self.cfg.get("ai_cloud_url", ""))
        self.in_url.setPlaceholderText("https://xxx/v1")
        self.in_model = QLineEdit(self.cfg.get("ai_cloud_model", ""))
        self.in_model.setPlaceholderText(TR("模型名，例如 glm-4-flash"))
        cl.addWidget(self.in_url)
        cl.addWidget(self.in_model)
        self.box_custom.setVisible(False)
        root.addWidget(self.box_custom)

        brow = QHBoxLayout()
        brow.addStretch(1)
        b_cancel = QPushButton(TR("取消"))
        b_cancel.clicked.connect(self.reject)
        b_ok = QPushButton(TR("保存并使用"))
        b_ok.setObjectName("ok")
        b_ok.clicked.connect(self._on_ok)
        brow.addWidget(b_cancel)
        brow.addWidget(b_ok)
        root.addLayout(brow)

        self.list.currentRowChanged.connect(self._show)
        idx = 0
        for i, p in enumerate(CLOUD_PRESETS):
            if want_model and p[3] == want_model:
                idx = i
            elif not want_model and p[0] == self.cfg.get("ai_cloud_provider"):
                idx = i
        if any(p[3] == want_model for p in CLOUD_PRESETS):
            pass
        self.list.setCurrentRow(idx)

    def _show(self, i):
        if i < 0 or i >= len(CLOUD_PRESETS):
            return
        p = CLOUD_PRESETS[i]
        brand = TR(p[4])
        self.info.setText(
            "<div style='line-height:175%%'>"
            "<span style='font-size:16px;font-weight:600;color:#ffffff'>%s</span><br>"
            "<span style='color:#9aa0ae;font-size:12px'>%s</span><br>"
            "<span style='color:#8ee6c8;font-size:13px'>%s</span><br><br>"
            "<span style='color:#9aa0ae;font-size:12px'>%s</span><br>"
            "<span style='color:#c3c6cf;font-size:12px'>%s</span><br><br>"
            "<a href='%s' style='color:#7cc4ff;font-size:14px'>%s</a><br>"
            "<span style='color:#7d8089;font-size:11px'>%s</span>"
            "</div>" % (brand, TR("模型名"), p[3], TR("接口地址"), p[2], p[5],
                        TR("🌐 去 %s 注册 / 拿 API Key") % brand,
                        TR("点一下会用默认浏览器打开")))

    def _toggle_custom(self, on):
        self.box_custom.setVisible(on)
        self.list.setEnabled(not on)
        self.info.setEnabled(not on)

    def _on_ok(self):
        from PySide6.QtWidgets import QMessageBox
        if self.custom.isChecked():
            if not self.in_url.text().strip() or not self.in_model.text().strip():
                QMessageBox.warning(self, TR("还差一点"), TR("自定义接口要把地址和模型名都填上。"))
                return
        elif not self.in_key.text().strip():
            QMessageBox.warning(self, TR("还没有 Key"), TR("先在右边点链接注册，把 Key 粘到下面的框里。"))
            return
        self.accept()

    def data(self):
        k = self.in_key.text().strip()
        if self.custom.isChecked():
            return dict(ai_cloud_provider="custom",
                        ai_cloud_url=self.in_url.text().strip(),
                        ai_cloud_model=self.in_model.text().strip(),
                        ai_cloud_key=k)
        i = self.list.currentRow()
        p = CLOUD_PRESETS[i if 0 <= i < len(CLOUD_PRESETS) else 0]
        return dict(ai_cloud_provider=p[0], ai_cloud_url=p[2],
                    ai_cloud_model=p[3], ai_cloud_key=k)


def _ease(x):
    x = max(0.0, min(1.0, x))
    return x * x * (3 - 2 * x)


def _draw_keyboard(p, cx, cy, angle=0.0, alpha=1.0, pressed=-1, accent="#8B7AC0"):
    """小键盘道具：暗色底板 + 两排键"""
    p.save()
    p.translate(cx, cy)
    p.rotate(angle)
    p.setOpacity(alpha)
    p.setPen(QPen(QColor("#14161C"), 2))
    p.setBrush(QColor("#2B2F3A"))
    p.drawRoundedRect(QRectF(-80, -24, 160, 48), 9, 9)
    p.setPen(Qt.NoPen)
    for row in range(2):
        for col in range(9):
            x = -72 + col * 16.5
            y = -16 + row * 17
            on = (row * 9 + col) == pressed
            p.setBrush(QColor(accent) if on else QColor("#454B5C"))
            p.drawRoundedRect(QRectF(x, y, 12, 12), 3, 3)
    p.setBrush(QColor("#3A3F4E"))
    p.drawRoundedRect(QRectF(-52, 18, 104, 8), 4, 4)
    p.setOpacity(1.0)
    p.restore()


def _draw_particle(p, q):
    age, life = q["age"], q["life"]
    k = max(0.0, min(1.0, 1 - age / life))
    if k <= 0:
        return
    p.save()
    p.setOpacity(k)
    if q["kind"] == "letter":
        p.setOpacity(min(1.0, k * 2.6))     # 先清清楚楚地飘一段，最后才淡出
        f = QFont("Microsoft YaHei", int(q.get("size", 18)), QFont.Bold)
        p.setFont(f)
        p.translate(q["x"], q["y"])
        p.rotate(q.get("rot", 0))
        txt = q["ch"]
        fm = QFontMetricsF(f)
        bx = -fm.horizontalAdvance(txt) / 2.0
        # 先描一圈白边，再压彩色字，小键帽上也能一眼看清（音符描边细一点，别糊成一团）
        p.setPen(QPen(QColor(255, 255, 255, 240), 2.2 if q.get("note") else 3.4, Qt.SolidLine,
                      Qt.RoundCap, Qt.RoundJoin))
        p.drawText(QPointF(bx, 0), txt)
        p.setPen(QPen(QColor(q["color"])))
        p.drawText(QPointF(bx, 0), txt)
    elif q["kind"] == "spark":
        p.translate(q["x"], q["y"])
        p.rotate(q.get("rot", 0))
        col = QColor("#FF9FBB")
        col.setAlphaF(0.85 * k)
        p.setPen(QPen(col, 1.0, Qt.SolidLine, Qt.RoundCap))
        for a in (0, 90, 180, 270):
            p.save()
            p.rotate(a)
            ln = 2.4 * (0.5 + k)
            p.drawLine(QPointF(1.2, 0), QPointF(1.2 + ln, 0))
            p.restore()
    # 以前这里给 "key" 粒子画一个深灰小方块（键帽），在立绘上就是一块"墨块"，
    # 已经去掉。现在只有字母和星光两种粒子，其它 kind 不画东西。
    p.restore()


def draw_character(p, open_, blink, phase, anim=None):
    """内置占位角色：圆头 + 大眼 + 会动的嘴（open_ 0~1 控制张嘴）

    anim: {"name": "typing"/"angry", "t": 已过秒数, "dur": 总时长, "particles": [...]}
    """
    anim = anim or {}
    name = anim.get("name")
    t = float(anim.get("t", 0.0))
    dur = max(0.001, float(anim.get("dur", 1.0)))
    pr = max(0.0, min(1.0, t / dur))
    typing = name == "typing"
    angry = name == "angry"

    bob = math.sin(phase) * 2.2
    if typing:
        bob += math.sin(phase * 9) * 1.1
    if angry:
        bob += math.sin(phase * 26) * 1.0 * _ease((pr - 0.22) / 0.2)
    p.translate(0, bob)

    # 地面阴影
    p.setPen(Qt.NoPen)
    sh = QRadialGradient(QPointF(160, 352), 70)
    sh.setColorAt(0, QColor(30, 20, 40, 90))
    sh.setColorAt(1, QColor(30, 20, 40, 0))
    p.setBrush(QBrush(sh))
    p.drawEllipse(QRectF(90, 330, 140, 34))

    # 后发
    p.setBrush(QColor("#4A3A63"))
    path = QPainterPath()
    path.moveTo(60, 190)
    path.cubicTo(45, 300, 70, 330, 105, 330)
    path.lineTo(215, 330)
    path.cubicTo(250, 330, 275, 300, 260, 190)
    path.closeSubpath()
    p.drawPath(path)

    # 身体（连衣裙）
    grad = QLinearGradient(0, 240, 0, 340)
    grad.setColorAt(0, QColor("#8B7AC0"))
    grad.setColorAt(1, QColor("#6C5AA5"))
    p.setBrush(QBrush(grad))
    body = QPainterPath()
    body.moveTo(160, 232)
    body.cubicTo(118, 240, 96, 286, 90, 330)
    body.lineTo(230, 330)
    body.cubicTo(224, 286, 202, 240, 160, 232)
    body.closeSubpath()
    p.drawPath(body)

    # 手臂 / 手：打字时前伸到键盘上，左右交替敲
    if typing:
        p.setBrush(QColor("#FFDFCB"))
        for side, ang in ((112, 26), (208, -26)):
            p.save()
            p.translate(side, 252)
            p.rotate(ang)
            p.drawRoundedRect(QRectF(-9, 0, 18, 44), 9, 9)
            p.restore()
        tap_l = math.sin(phase * 26) * 4
        tap_r = math.sin(phase * 26 + math.pi) * 4
        p.setBrush(QColor("#FFE6D6"))
        p.drawEllipse(QRectF(116, 282 + tap_l, 20, 18))
        p.drawEllipse(QRectF(184, 282 + tap_r, 20, 18))
    else:
        p.setBrush(QColor("#FFDFCB"))
        p.drawRoundedRect(QRectF(96, 250, 19, 56), 9, 9)
        p.drawRoundedRect(QRectF(205, 250, 19, 56), 9, 9)
        p.setBrush(QColor("#FFE6D6"))
        p.drawEllipse(QRectF(95, 294, 21, 20))
        p.drawEllipse(QRectF(204, 294, 21, 20))

    # 脖子
    p.setBrush(QColor("#F6CBB4"))
    p.drawRoundedRect(QRectF(146, 218, 28, 26), 8, 8)

    # 头
    p.setBrush(QColor("#FFE6D6"))
    p.drawEllipse(QRectF(62, 74, 196, 182))

    # 刘海
    p.setBrush(QColor("#55436F"))
    bangs = QPainterPath()
    bangs.moveTo(58, 158)
    bangs.cubicTo(52, 88, 104, 56, 160, 56)
    bangs.cubicTo(216, 56, 268, 88, 262, 158)
    bangs.cubicTo(246, 120, 228, 104, 214, 118)
    bangs.cubicTo(196, 92, 168, 92, 160, 116)
    bangs.cubicTo(150, 92, 122, 92, 106, 118)
    bangs.cubicTo(92, 104, 74, 122, 58, 158)
    bangs.closeSubpath()
    p.drawPath(bangs)

    # 呆毛：发怒时炸起来抖
    p.setPen(QPen(QColor("#55436F"), 6, Qt.SolidLine, Qt.RoundCap))
    ah = QPainterPath()
    if angry:
        wob = math.sin(phase * 30) * 8
        ah.moveTo(160, 58)
        ah.cubicTo(166 + wob, 26, 198 + wob, 18, 204 + wob, 34)
    else:
        ah.moveTo(160, 58)
        ah.cubicTo(166, 34, 190, 26, 196, 40)
    p.setBrush(Qt.NoBrush)
    p.drawPath(ah)
    p.setPen(Qt.NoPen)

    # 发怒：脸泛红 + 冒气
    anger = _ease((pr - 0.06) / 0.18) if angry else 0.0
    if anger > 0:
        g = QRadialGradient(QPointF(160, 170), 96)
        g.setColorAt(0, QColor(255, 70, 70, int(110 * anger)))
        g.setColorAt(1, QColor(255, 70, 70, 0))
        p.setBrush(QBrush(g))
        p.drawEllipse(QRectF(62, 74, 196, 182))
        for i in range(3):
            k = (pr * 2.2 + i * 0.34) % 1.0
            r = 6 + 13 * k
            a = int(170 * (1 - k) * anger)
            p.setBrush(QColor(255, 255, 255, a))
            p.drawEllipse(QRectF(226 + i * 7 - r / 2, 96 - k * 24 - r / 2, r, r))
            p.drawEllipse(QRectF(94 - i * 7 - r / 2, 96 - k * 24 - r / 2, r, r))

    # 眼睛（打字时看键盘，发怒时眯起来）
    eye_y = 168 + (3 if typing else 0)
    for cx in (124, 196):
        hh = 26 * (1 - blink * 0.92)
        if angry:
            hh *= 0.62
        if hh < 4:
            p.setPen(QPen(QColor("#3B2A4E"), 4, Qt.SolidLine, Qt.RoundCap))
            p.drawLine(QPointF(cx - 15, eye_y), QPointF(cx + 15, eye_y))
            p.setPen(Qt.NoPen)
        else:
            p.setBrush(QColor("#FFFFFF"))
            p.drawEllipse(QRectF(cx - 16, eye_y - hh / 2, 32, hh))
            p.setBrush(QColor("#6A4E8C"))
            p.drawEllipse(QRectF(cx - 11, eye_y - hh / 2 + 3, 22, hh - 6))
            p.setBrush(QColor("#241733"))
            p.drawEllipse(QRectF(cx - 6, eye_y - hh / 2 + 7, 12, hh - 14))
            p.setBrush(QColor(255, 255, 255, 235))
            p.drawEllipse(QRectF(cx - 9, eye_y - hh / 2 + 5, 7, 7))
            p.drawEllipse(QRectF(cx + 3, eye_y + hh / 2 - 12, 4, 4))

    # 眉毛：发怒时往中间压
    p.setPen(QPen(QColor("#5B4A75"), 3.5, Qt.SolidLine, Qt.RoundCap))
    if angry:
        p.drawLine(QPointF(108, 136), QPointF(140, 150))
        p.drawLine(QPointF(212, 136), QPointF(180, 150))
    else:
        p.drawArc(QRectF(108, 138, 32, 16), 20 * 16, 140 * 16)
        p.drawArc(QRectF(180, 138, 32, 16), 20 * 16, 140 * 16)
    p.setPen(Qt.NoPen)

    # 腮红
    p.setBrush(QColor(255, 150, 160, 90))
    p.drawEllipse(QRectF(96, 190, 30, 16))
    p.drawEllipse(QRectF(194, 190, 30, 16))

    # 嘴：开合由音量决定；发怒时大口吼
    o = max(open_, 0.9 * anger)
    if typing and not angry:
        o = max(o, 0.18)
    mw = 16 + 18 * o
    mh = 2.5 + 26 * o
    cx, cy = 160, 208
    p.setBrush(QColor("#B8465E"))
    p.drawEllipse(QRectF(cx - mw / 2, cy - mh / 2, mw, mh))
    if o > 0.25:
        p.setBrush(QColor("#7A2338"))
        inner = mh * 0.55 * o
        p.drawEllipse(QRectF(cx - mw * 0.32, cy + mh / 2 - inner - 1, mw * 0.64, inner))
    # 嘴角小弧，安静时也像个笑脸
    if o < 0.12:
        p.setPen(QPen(QColor("#B8465E"), 3, Qt.SolidLine, Qt.RoundCap))
        p.drawArc(QRectF(cx - 11, cy - 8, 22, 16), 200 * 16, 140 * 16)
        p.setPen(Qt.NoPen)

    # 键盘道具
    if typing:
        pressed = int((t * 11) % 18)
        _draw_keyboard(p, 160, 328, angle=0, pressed=pressed)
    elif angry:
        # 从右下拿起 -> 砸下 -> 再拿起 -> 狠狠砸下（走右侧，不挡脸）
        keys = [(0.00, 175, 384), (0.14, 190, 366), (0.34, 252, 118), (0.42, 200, 318),
                (0.52, 252, 118), (0.60, 188, 324), (0.74, 165, 430)]
        x, y = keys[-1][1], keys[-1][2]
        for i in range(len(keys) - 1):
            x0, xa, y0 = keys[i]
            x1, xb, y1 = keys[i + 1]
            if x0 <= pr <= x1:
                k = (pr - x0) / max(1e-4, (x1 - x0))
                kk = k if (y1 > y0) else _ease(k) ** 0.7
                y = y0 + (y1 - y0) * kk
                x = xa + (xb - xa) * kk
                break
        ang = math.sin(pr * 26) * 10 * (1 if pr < 0.62 else 0.4)
        _draw_keyboard(p, x, y, angle=ang, pressed=int((t * 15) % 18) if pr > 0.3 else -1)

    # 粒子：飘字母 / 飞键帽
    for q in anim.get("particles", []):
        _draw_particle(p, q)

# --------------------------------------------------------------------------- #
# 全局热键
# --------------------------------------------------------------------------- #
class _HotkeyFilter(QAbstractNativeEventFilter):
    WM_HOTKEY = 0x0312

    def __init__(self, callback):
        super().__init__()
        self.callback = callback

    def nativeEventFilter(self, event_type, message):
        try:
            import ctypes.wintypes as wt
            msg = ctypes.cast(int(message), ctypes.POINTER(wt.MSG)).contents
            if msg.message == self.WM_HOTKEY:
                self.callback(int(msg.wParam))
                return True, 0
        except Exception:
            pass
        return False, 0


# --------------------------------------------------------------------------- #
# 真实键盘监听：把按下的键映射成漂浮字母
# --------------------------------------------------------------------------- #
KB_ROWS = ["1234567890-=", "qwertyuiop[]", "asdfghjkl;'", "zxcvbnm,./"]
KB_STAGGER = [0.0, 0.02, 0.05, 0.075]
LEFT_KEYS = set("12345`qwertasdfgzxcvb!@#$%")


# --------------------------------------------------------------------------- #
# 「拖一张 PNG 进来就能用」：自动去背 / 自动找键盘 / 自动裁嘴
# --------------------------------------------------------------------------- #
def _np_from_qimage(q):
    import numpy as np
    q = q.convertToFormat(QImage.Format_ARGB32)
    w, h = q.width(), q.height()
    return np.frombuffer(q.constBits(), np.uint8).reshape(h, q.bytesPerLine() // 4, 4)[:, :w, :].copy()


def _qimage_from_np(a):
    h, w = a.shape[:2]
    return QImage(a.data, w, h, w * 4, QImage.Format_ARGB32).copy()


def _keep_largest(mask):
    """只保留最大连通块（8 邻域），返回布尔掩模"""
    import numpy as np
    ys, xs = np.where(mask)
    pts = set(zip(ys.tolist(), xs.tolist()))
    seen, best = set(), []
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
        if len(comp) > len(best):
            best = comp
    out = np.zeros(mask.shape, bool)
    if best:
        out[np.array([p[0] for p in best]), np.array([p[1] for p in best])] = True
    return out


def _flood_bg(a, tol=26):
    """纯色/近纯色底：从四条边往里灌水，把连通的背景变透明（白底、棋格底、黑底都能吃）"""
    import numpy as np
    h, w = a.shape[:2]
    rgb = a[:, :, :3].astype(np.int16)
    # 用四条边的中位数当背景色，抗住渐变
    border = np.concatenate([rgb[0], rgb[-1], rgb[:, 0], rgb[:, -1]])
    bg = np.median(border, axis=0)
    dist = np.abs(rgb - bg).sum(axis=2)
    cand = dist < tol
    # BFS 从边界出发
    from collections import deque
    dq = deque()
    vis = np.zeros((h, w), bool)
    for x in range(w):
        for y in (0, h - 1):
            if cand[y, x] and not vis[y, x]:
                vis[y, x] = True; dq.append((y, x))
    for y in range(h):
        for x in (0, w - 1):
            if cand[y, x] and not vis[y, x]:
                vis[y, x] = True; dq.append((y, x))
    while dq:
        y, x = dq.popleft()
        for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            ny, nx = y + dy, x + dx
            if 0 <= ny < h and 0 <= nx < w and cand[ny, nx] and not vis[ny, nx]:
                vis[ny, nx] = True
                dq.append((ny, nx))
    return vis


def _prepare_character(qimg):
    """把任意一张立绘整理成「透明底、干净边缘」的 ARGB32；返回 (numpy, 说明)"""
    import numpy as np
    a = _np_from_qimage(qimg)
    a[:, :, :3] = a[:, :, :3][:, :, ::-1]   # ARGB32 在内存里是 BGRA，换成 RGB 便于判断
    h, w = a.shape[:2]
    corners = [a[0, 0, 3], a[0, -1, 3], a[-1, 0, 3], a[-1, -1, 3]]
    note = "原图已带透明底"
    if min(corners) > 250:
        bgm = _flood_bg(a, tol=30)
        a[:, :, 3] = np.where(bgm, 0, 255)
        note = "原图是实心底，已自动去背"
    # 清掉零碎小岛 + 柔一下边缘
    solid = a[:, :, 3] > 16
    keep = _keep_largest(solid)
    a[:, :, 3] = np.where(keep, a[:, :, 3], 0)
    alpha = a[:, :, 3].astype(np.float32)
    for _ in range(2):
        b = alpha.copy()
        b[1:, :] = np.maximum(b[1:, :], alpha[:-1, :] * 0.5)
        b[:-1, :] = np.maximum(b[:-1, :], alpha[1:, :] * 0.5)
        b[:, 1:] = np.maximum(b[:, 1:], alpha[:, :-1] * 0.5)
        b[:, :-1] = np.maximum(b[:, :-1], alpha[:, 1:] * 0.5)
        alpha = b
    a[:, :, 3] = np.clip(alpha, 0, 255).astype(np.uint8)
    a[:, :, :3] = a[:, :, :3][:, :, ::-1]   # 换回 BGRA
    return a, note


def _auto_keyboard_quad(a):
    """在立绘里自动找白色键盘的四角（百分比）。找不到返回 None"""
    import numpy as np
    h, w = a.shape[:2]
    rgb = a[:, :, :3][:, :, ::-1].astype(np.int16)   # a 是 BGRA
    al = a[:, :, 3]
    mx = rgb.max(axis=2); mn = rgb.min(axis=2)
    white = (mn > 185) & ((mx - mn) < 30) & (al > 200)
    white[:int(h * 0.28)] = False
    white[int(h * 0.86):] = False
    # 细白线（描边、鞋带）会被腐蚀掉
    for _ in range(2):
        p2 = white.copy()
        p2[1:, :] &= white[:-1, :]; p2[:-1, :] &= white[1:, :]
        p2[:, 1:] &= white[:, :-1]; p2[:, :-1] &= white[:, 1:]
        white = p2
    if white.sum() < w * h * 0.002:
        return None
    # 下采样后按「像不像键盘」挑连通块：宽扁、靠下半部、宽度占画面一到六成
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
    cy = np.array([p[0] * step for p in best], float)
    cx = np.array([p[1] * step for p in best], float)
    # 主成分拟合平行四边形：长轴＝键盘左右向，短轴＝前后向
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
        X = cx.mean() + uu * e1[0] + vv * e2[0]
        Y = cy.mean() + uu * e1[1] + vv * e2[1]
        corners.append([X / w * 100, Y / h * 100])
    # 按 y 分成后排（上）与前排（下），各自从左到右
    corners.sort(key=lambda c: c[1])
    back = sorted(corners[:2], key=lambda c: c[0])
    front = sorted(corners[2:], key=lambda c: c[0])
    quad = {"bl": [round(back[0][0], 2), round(back[0][1], 2)],
            "br": [round(back[1][0], 2), round(back[1][1], 2)],
            "fl": [round(front[0][0], 2), round(front[0][1], 2)],
            "fr": [round(front[1][0], 2), round(front[1][1], 2)]}
    # 稍微外扩，让最左/最右的键也落在范围内
    padx = (quad["br"][0] - quad["bl"][0]) * 0.03
    pady = (quad["fl"][1] - quad["bl"][1]) * 0.06
    quad["bl"][0] -= padx; quad["bl"][1] -= pady
    quad["br"][0] += padx; quad["br"][1] -= pady
    quad["fl"][0] -= padx; quad["fl"][1] += pady
    quad["fr"][0] += padx; quad["fr"][1] += pady
    quad = {k: [round(v[0], 2), round(v[1], 2)] for k, v in quad.items()}
    if quad["br"][0] <= quad["bl"][0] or quad["fr"][1] <= quad["br"][1]:
        return None
    return quad


def _auto_mouth_rel(a):
    """先用肤色找脸，再在「脸下方正中」这块里找唇色 → 嘴的位置（百分比）。
    找不到脸返回 None；找到脸但唇色不明显就按比例估一个。"""
    import numpy as np
    h, w = a.shape[:2]
    rgb = a[:, :, :3][:, :, ::-1].astype(np.int16)   # a 是 BGRA
    R, G, B = rgb[:, :, 0], rgb[:, :, 1], rgb[:, :, 2]
    al = a[:, :, 3]
    skin = (al > 220) & (R > 238) & (G > 185) & (G < 234) & (B > 170) & (B < 226) \
        & ((R - B) > 12) & ((R - B) < 60)
    skin[int(h * 0.45):] = False
    step = max(1, int(max(w, h) / 420))
    sub = skin[::step, ::step]
    ys, xs = np.where(sub)
    pts = set(zip(ys.tolist(), xs.tolist()))
    seen, best = set(), []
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
        if len(comp) > len(best):
            best = comp
    if len(best) < 200:
        return None
    cy = [p[0] * step for p in best]
    cx = [p[1] * step for p in best]
    fx0, fx1, fy0, fy1 = min(cx), max(cx), min(cy), max(cy)
    fw, fh = float(fx1 - fx0), float(fy1 - fy0)
    if fw < w * 0.06 or fh < h * 0.04:
        return None
    pcx = (fx0 + fx1) / 2.0
    pcy = fy0 + fh * 0.74        # 嘴在脸的下部，不在下巴底下
    wx0 = int(max(0, pcx - fw * 0.20)); wx1 = int(min(w, pcx + fw * 0.20))
    wy0 = int(max(0, pcy - fh * 0.12)); wy1 = int(min(h, pcy + fh * 0.12))
    win = np.zeros((h, w), bool)
    win[wy0:wy1, wx0:wx1] = True
    lip = win & (al > 200) & ((R - G) > 32) & ((R - B) > 18) & (R > 110) & (G < 208)
    if int(lip.sum()) >= 40:
        ys2, xs2 = np.where(lip)
        x0, x1 = np.percentile(xs2, 2), np.percentile(xs2, 98)
        y0, y1 = np.percentile(ys2, 2), np.percentile(ys2, 98)
    else:
        bw, bh = fw * 0.30, fh * 0.11
        x0, x1 = pcx - bw / 2, pcx + bw / 2
        y0, y1 = pcy - bh / 2, pcy + bh / 2
    bw, bh = max(6.0, x1 - x0), max(4.0, y1 - y0)
    ccx, ccy = (x0 + x1) / 2.0, (y0 + y1) / 2.0
    bw *= 1.15; bh *= 1.25
    return {"mx": round(ccx / w * 100, 2), "my": round(ccy / h * 100, 2),
            "mw": round(bw / w * 100, 2), "mh": round(bh / h * 100, 2)}


def _synth_open(a, rel, k=1.5):
    """单张图没有「张口版」时：把嘴这一小块绕上唇纵向拉长，合成一张张口图"""
    import numpy as np
    h, w = a.shape[:2]
    cx = rel["mx"] / 100.0 * w
    cy = rel["my"] / 100.0 * h
    mw = max(6.0, rel["mw"] / 100.0 * w)
    mh = max(4.0, rel["mh"] / 100.0 * h)
    x0 = int(max(0, cx - mw * 0.95)); x1 = int(min(w, cx + mw * 0.95))
    y0 = int(max(0, cy - mh * 1.10)); y1 = int(min(h, cy + mh * 2.10))
    out = a.copy()
    if x1 - x0 < 3 or y1 - y0 < 3:
        return out
    top = cy - mh / 2.0            # 上唇为锚点，往下拉长
    ys = np.arange(y0, y1, dtype=np.float32)
    src_y = np.clip(top + (ys - top) / k, 0, h - 1).astype(int)
    patch = a[np.clip(src_y, 0, h - 1)][:, x0:x1].astype(np.float32)
    xs = np.arange(x0, x1, dtype=np.float32)
    wx = np.clip(1.0 - (np.abs(xs - cx) - mw * 0.60) / (mw * 0.40), 0, 1)
    wy = np.clip(1.0 - (np.abs(ys - cy) - mh * 0.70) / (mh * 0.75), 0, 1)
    wgt = np.outer(wy, wx).astype(np.float32) ** 1.1
    base = a[y0:y1, x0:x1].astype(np.float32)
    W = wgt[:, :, None]
    out[y0:y1, x0:x1, :3] = np.clip(base[:, :, :3] * (1 - W) + patch[:, :, :3] * W,
                                    0, 255).astype(np.uint8)
    out[y0:y1, x0:x1, 3] = np.clip(base[:, :, 3] * (1 - wgt) + patch[:, :, 3] * wgt,
                                   0, 255).astype(np.uint8)
    return out


def _mouth_layer_from_rel(assets_dir, rel, k=1.5):
    """单图模式：直接用认出来的嘴位，把「拉长版嘴」做成口型图层"""
    import numpy as np
    from pathlib import Path
    d = Path(assets_dir)
    qa = QImage(str(d / "character.png"))
    if qa.isNull():
        return False, "没有 character.png"
    A = _np_from_qimage(qa)
    B = _synth_open(A, rel, k)
    h, w = A.shape[:2]
    cx = rel["mx"] / 100.0 * w
    cy = rel["my"] / 100.0 * h
    mw = max(6.0, rel["mw"] / 100.0 * w)
    mh = max(4.0, rel["mh"] / 100.0 * h)
    x0 = int(max(0, cx - mw * 0.95)); x1 = int(min(w, cx + mw * 0.95))
    y0 = int(max(0, cy - mh * 1.10)); y1 = int(min(h, cy + mh * 2.10))
    if x1 - x0 < 4 or y1 - y0 < 4:
        return False, "嘴太小"
    xs = np.arange(x0, x1, dtype=np.float32)
    ys = np.arange(y0, y1, dtype=np.float32)
    wx = np.clip(1.0 - (np.abs(xs - cx) - mw * 0.60) / (mw * 0.40), 0, 1)
    wy = np.clip(1.0 - (np.abs(ys - cy) - mh * 0.70) / (mh * 0.75), 0, 1)
    wgt = (np.outer(wy, wx).astype(np.float32) ** 1.1)
    sub = B[y0:y1, x0:x1].astype(np.float32)
    sub[:, :, 3] = sub[:, :, 3] * wgt
    _qimage_from_np(np.clip(sub, 0, 255).astype(np.uint8)).save(str(d / "mouth_open.png"), "PNG")
    rel2 = {"mx": round((x0 + x1) / 2 / w * 100, 2), "my": round((y0 + y1) / 2 / h * 100, 2),
            "mw": round((x1 - x0) / w * 100, 2), "mh": round((y1 - y0) / h * 100, 2)}
    (d / "mouth.json").write_text(json.dumps(rel2, ensure_ascii=False), encoding="utf-8")
    return True, f"口型已自动对齐（嘴在 {rel['mx']}%、{rel['my']}%）"


def _mouth_alpha(A, B, box):
    """只在「闭嘴 vs 张嘴」真不一样的地方留不透明，就是唇形那一圈"""
    import numpy as np
    x0, y0, x1, y1 = box
    a = A[y0:y1, x0:x1].astype(np.float32)
    b = B[y0:y1, x0:x1].astype(np.float32)
    d = np.abs(b[:, :, :3] - a[:, :, :3]).max(axis=2)
    mx = float(d.max())
    if mx < 2.0:
        return None
    d = np.clip((d - 1.0) / max(3.0, mx * 0.45), 0, 1) ** 0.8
    # 边缘再羽化一圈，免得看出方框
    bw, bh = x1 - x0, y1 - y0
    xs = np.arange(bw, dtype=np.float32)
    ys = np.arange(bh, dtype=np.float32)
    fx = np.clip((np.minimum(xs, bw - 1 - xs) + 1.0) / max(2.0, bw * 0.16), 0, 1)
    fy = np.clip((np.minimum(ys, bh - 1 - ys) + 1.0) / max(2.0, bh * 0.24), 0, 1)
    return (d * np.outer(fy, fx)).astype(np.float32)


def save_mouth_box(assets_dir, rel, k=1.6):
    """按「框」生成 mouth_open.png + mouth.json：框就是图层框，所见即所得"""
    import numpy as np
    d = Path(assets_dir)
    qa = QImage(str(d / "character.png"))
    if qa.isNull():
        return False, "没有 character.png"
    A = _np_from_qimage(qa)
    B = _synth_open(A, rel, k)
    h, w = A.shape[:2]
    x0, y0, x1, y1 = _box_px(rel, w, h)
    if x1 - x0 < 6 or y1 - y0 < 4:
        return False, "框太小了，再拉大一点"
    sub = B[y0:y1, x0:x1].astype(np.float32)
    am = _mouth_alpha(A, B, (x0, y0, x1, y1))
    if am is None:
        return False, "这个框里几乎没变化，把框往上/往下挪挪再试"
    sub[:, :, 3] = sub[:, :, 3] * am
    _qimage_from_np(np.clip(sub, 0, 255).astype(np.uint8)).save(str(d / "mouth_open.png"), "PNG")
    rel2 = {"mx": round((x0 + x1) / 2.0 / w * 100, 2), "my": round((y0 + y1) / 2.0 / h * 100, 2),
            "mw": round(bw / w * 100, 2), "mh": round(bh / h * 100, 2)}
    (d / "mouth.json").write_text(json.dumps(rel2, ensure_ascii=False), encoding="utf-8")
    os.remove(d / "character_open.png") if (d / "character_open.png").exists() else None
    return True, rel2


def _box_px(rel, w, h):
    """百分比框 -> 像素四边（含边界保护）"""
    cx = rel["mx"] / 100.0 * w
    cy = rel["my"] / 100.0 * h
    mw = max(8.0, rel["mw"] / 100.0 * w)
    mh = max(6.0, rel["mh"] / 100.0 * h)
    x0 = int(round(cx - mw / 2.0)); x1 = int(round(cx + mw / 2.0))
    y0 = int(round(cy - mh / 2.0)); y1 = int(round(cy + mh / 2.0))
    x0 = max(0, min(w - 1, x0)); x1 = max(x0 + 2, min(w, x1))
    y0 = max(0, min(h - 1, y0)); y1 = max(y0 + 2, min(h, y1))
    return x0, y0, x1, y1


class MouthCanvas(QWidget):
    """左边这张：立绘 + 可拖的红框 + 半透明张嘴预览"""

    def __init__(self, dlg):
        super().__init__(dlg)
        self.dlg = dlg
        self.setMinimumSize(520, 580)
        self.setCursor(Qt.CrossCursor)
        self.mode = None
        self.p0 = QPointF()
        self.box0 = QRectF()

    def _geom(self):
        img = self.dlg.base
        if img is None or img.isNull():
            return None
        iw, ih = img.width(), img.height()
        w, h = max(50, self.width()), max(50, self.height())
        k = min((w - 26.0) / iw, (h - 26.0) / ih)
        dw, dh = iw * k, ih * k
        return k, (w - dw) / 2.0, (h - dh) / 2.0, dw, dh

    def _wr(self, r):
        g = self._geom()
        return QRectF(g[1] + r.x() * g[0], g[2] + r.y() * g[0], r.width() * g[0], r.height() * g[0])

    def _ip(self, pos):
        g = self._geom()
        return QPointF((pos.x() - g[1]) / g[0], (pos.y() - g[2]) / g[0])

    def paintEvent(self, ev):
        p = QPainter(self)
        p.setRenderHint(QPainter.SmoothPixmapTransform, True)
        p.fillRect(self.rect(), QColor("#232323"))
        g = self._geom()
        if not g:
            p.end(); return
        k, ox, oy, dw, dh = g
        p.drawImage(QRectF(ox, oy, dw, dh), self.dlg.base)
        r = self._wr(self.dlg.box)
        if self.dlg.layer is not None and self.dlg.show_open:
            p.drawImage(r, self.dlg.layer)          # 张嘴那一块盖在框里，看的见效果
        # 框
        p.setBrush(QBrush(QColor(255, 90, 90, 28)))
        p.setPen(QPen(QColor("#ff5a5a"), 2, Qt.DashLine))
        p.drawRect(r)
        p.setPen(QPen(QColor("#ffffff"), 1))
        p.setBrush(QBrush(QColor("#ff5a5a")))
        for cx, cy in ((r.left(), r.top()), (r.right(), r.top()),
                       (r.left(), r.bottom()), (r.right(), r.bottom())):
            p.drawRect(QRectF(cx - 2, cy - 2, 4, 4))
        if r.width() > 42 and r.height() > 26:      # 框够大才画右下抓手
            p.setPen(Qt.NoPen)
            p.setBrush(QBrush(QColor("#ffd166")))
            p.drawRect(QRectF(r.right() - 9, r.bottom() - 9, 9, 9))
        p.setPen(QPen(QColor(255, 255, 255, 200)))
        p.drawText(QRectF(r.left(), r.top() - 19, 160, 17), Qt.AlignLeft,
                   "嘴 %d×%d" % (int(r.width() / k), int(r.height() / k)))
        p.end()

    def mousePressEvent(self, ev):
        if ev.button() != Qt.LeftButton:
            return
        pos = ev.position()
        r = self._wr(self.dlg.box)
        grip = QRectF(r.right() - 18, r.bottom() - 18, 18, 18)
        q = self._ip(pos)
        if grip.contains(pos):
            self.mode = "size"
        elif r.contains(pos):
            self.mode = "move"
        else:
            self.dlg.box.moveCenter(q)          # 点空白：整框挪过去
            self.dlg.clamp(); self.dlg.rebuild_layer(); self.update()
            self.mode = "move"
        self.p0 = q
        self.box0 = QRectF(self.dlg.box)

    def mouseMoveEvent(self, ev):
        pos = ev.position()
        if not self.mode:
            r = self._wr(self.dlg.box)
            grip = QRectF(r.right() - 18, r.bottom() - 18, 18, 18)
            self.setCursor(Qt.SizeFDiagCursor if grip.contains(pos)
                           else (Qt.SizeAllCursor if r.contains(pos) else Qt.CrossCursor))
            return
        q = self._ip(pos)
        dx, dy = q.x() - self.p0.x(), q.y() - self.p0.y()
        b = QRectF(self.box0)
        if self.mode == "move":
            b.moveCenter(QPointF(self.box0.center().x() + dx, self.box0.center().y() + dy))
        else:
            b.setWidth(max(12.0, self.box0.width() + dx))
            b.setHeight(max(8.0, self.box0.height() + dy))
        self.dlg.box = b
        self.dlg.clamp()
        self.dlg.rebuild_layer()
        self.update()

    def mouseReleaseEvent(self, ev):
        self.mode = None

    def wheelEvent(self, ev):
        if not self.dlg.box or self.dlg.base is None:
            return
        f = 1.08 if ev.angleDelta().y() > 0 else 1 / 1.08
        b = QRectF(self.dlg.box)
        b.setWidth(max(10.0, b.width() * f))
        b.setHeight(max(6.0, b.height() * f))
        self.dlg.box = b
        self.dlg.clamp()
        self.dlg.rebuild_layer()
        self.update()


class MouthZoom(QWidget):
    """放大对照：左=闭嘴原样，右=说到这儿张多大（都取自红框那块）"""

    def __init__(self, dlg):
        super().__init__(dlg)
        self.dlg = dlg
        self.setMinimumSize(320, 235)

    def paintEvent(self, ev):
        p = QPainter(self)
        p.setRenderHint(QPainter.SmoothPixmapTransform, True)
        p.fillRect(self.rect(), QColor("#1b1b1b"))
        b = self.dlg.base
        if b is not None and not b.isNull():
            src = QRectF(self.dlg.box).toAlignedRect().intersected(b.rect())
            if src.width() >= 2 and src.height() >= 2:
                cw = (self.width() - 18.0) / 2.0
                ch = self.height() - 36.0
                kk = 1.0
                for i, name in enumerate(("闭嘴", "张嘴")):
                    x = 6.0 + i * (cw + 6.0)
                    area = QRectF(x, 8, cw, ch)
                    kk = min(area.width() / max(1, src.width()),
                             area.height() / max(1, src.height()))
                    dw, dh = src.width() * kk, src.height() * kk
                    dst = QRectF(area.center().x() - dw / 2, area.center().y() - dh / 2, dw, dh)
                    p.drawImage(dst, b, QRectF(src))          # 先把这块皮肤画出来
                    if i and self.dlg.layer is not None and not self.dlg.layer.isNull():
                        p.drawImage(dst, self.dlg.layer, QRectF(self.dlg.layer.rect()))   # 再叠张开的嘴
                    p.setPen(QPen(QColor(255, 160, 160) if i else QColor("#bfbfbf")))
                    p.drawText(QRectF(x, 10 + ch, cw, 22), Qt.AlignCenter,
                               ("张嘴（%d 倍）" % max(1, int(kk))) if i else "闭嘴")
        p.setPen(QPen(QColor("#3a3a3a")))
        p.drawRect(QRectF(0.5, 0.5, self.width() - 1, self.height() - 1))
        p.end()


class MouthCalibDialog(QDialog):
    """修口型（可视化版）：左边拖框圈嘴，右边实时看张嘴后的样子"""

    def __init__(self, parent, assets_dir):
        super().__init__(parent)
        from PySide6.QtWidgets import QCheckBox, QSlider
        self.setWindowTitle(TR("修口型 · 拖框圈住嘴"))
        self.dir = Path(assets_dir)
        self.qa = QImage(str(self.dir / "character.png"))
        self.base = QImage()
        self.layer = None
        self.show_open = True
        self.saved = False
        self.kval = float(parent.cfg.get("mouth_k", 1.8)) if hasattr(parent, "cfg") else 1.8
        if self.qa.isNull():
            QLabel(TR("这个形象里没有 character.png"))
        # 预览缩放
        mw, mh = 460, 600
        if not self.qa.isNull():
            k = min(mw / max(1, self.qa.width()), mh / max(1, self.qa.height()))
            self.base = self.qa.scaled(max(60, int(self.qa.width() * k)),
                                       max(60, int(self.qa.height() * k)),
                                       Qt.KeepAspectRatio, Qt.SmoothTransformation)
        # 初始框：优先 mouth.json
        rel = None
        mj = self.dir / "mouth.json"
        if mj.exists():
            try:
                rel = json.loads(mj.read_text(encoding="utf-8"))
            except Exception:
                rel = None
        if not rel:
            rel = {"mx": 50.0, "my": 40.0, "mw": 20.0, "mh": 12.0}
        bw = self.base.width() or 300
        bh = self.base.height() or 400
        self.box = QRectF(rel["mx"] / 100.0 * bw - rel["mw"] / 100.0 * bw / 2,
                          rel["my"] / 100.0 * bh - rel["mh"] / 100.0 * bh / 2,
                          rel["mw"] / 100.0 * bw, rel["mh"] / 100.0 * bh)

        lay = QHBoxLayout(self)
        self.canvas = MouthCanvas(self)
        lay.addWidget(self.canvas, 1)
        side = QVBoxLayout()
        self.zoom = MouthZoom(self)
        side.addWidget(self.zoom)
        tip = QLabel(TR("① 把红框拖到嘴上（拖框内=移动，拖右下黄角=改大小，滚轮=缩放）\n"
                        "② 点空白处，整框直接挪到那儿\n"
                        "③ 满意了按「保存并生效」"))
        tip.setWordWrap(True)
        side.addWidget(tip)
        cb = QCheckBox(TR("看张嘴效果（半透明叠在框里）"))
        cb.setChecked(True)
        cb.toggled.connect(self._toggle_open)
        side.addWidget(cb)
        side.addWidget(QLabel(TR("张嘴幅度")))
        sl = QSlider(Qt.Horizontal)
        sl.setRange(12, 30)
        sl.setValue(int(self.kval * 10))
        sl.valueChanged.connect(self._set_k)
        side.addWidget(sl)
        self.lbl_info = QLabel("")
        self.lbl_info.setWordWrap(True)
        side.addWidget(self.lbl_info)
        side.addStretch(1)
        b_auto = QPushButton(TR("自动找嘴"))
        b_auto.clicked.connect(self.auto_find)
        side.addWidget(b_auto)
        b_big = QPushButton(TR("框放大一点"))
        b_big.clicked.connect(lambda: self._zoom(1.15))
        side.addWidget(b_big)
        b_small = QPushButton(TR("框缩小一点"))
        b_small.clicked.connect(lambda: self._zoom(1 / 1.15))
        side.addWidget(b_small)
        b_ok = QPushButton(TR("保存并生效"))
        b_ok.setDefault(True)
        b_ok.clicked.connect(self.do_save)
        side.addWidget(b_ok)
        b_no = QPushButton(TR("取消"))
        b_no.clicked.connect(self.reject)
        side.addWidget(b_no)
        lay.addLayout(side, 0)
        self.resize(900, 660)
        self.rebuild_layer()

    # ---- 框 <-> 百分比 ----
    def rel(self):
        bw = max(1, self.base.width())
        bh = max(1, self.base.height())
        return {"mx": round(self.box.center().x() / bw * 100, 2),
                "my": round(self.box.center().y() / bh * 100, 2),
                "mw": round(self.box.width() / bw * 100, 2),
                "mh": round(self.box.height() / bh * 100, 2)}

    def clamp(self):
        bw, bh = float(max(1, self.base.width())), float(max(1, self.base.height()))
        b = QRectF(self.box)
        b.setWidth(min(max(10.0, b.width()), bw))
        b.setHeight(min(max(6.0, b.height()), bh))
        c = b.center()
        c.setX(min(max(b.width() / 2, c.x()), bw - b.width() / 2))
        c.setY(min(max(b.height() / 2, c.y()), bh - b.height() / 2))
        b.moveCenter(c)
        self.box = b
        self.lbl_info.setText(TR("框中心 %.1f%% , %.1f%%　大小 %.1f%% × %.1f%%")
                              % (b.center().x() / bw * 100, b.center().y() / bh * 100,
                                 b.width() / bw * 100, b.height() / bh * 100))

    def rebuild_layer(self):
        self.layer = None
        if self.base.isNull():
            self.clamp()
            return
        try:
            A = _np_from_qimage(self.base)
            B = _synth_open(A, self.rel(), self.kval)
            h, w = A.shape[:2]
            x0, y0, x1, y1 = _box_px(self.rel(), w, h)
            sub = B[y0:y1, x0:x1].astype(np.float32)
            am = _mouth_alpha(A, B, (x0, y0, x1, y1))
            if am is None:
                self.layer = None
            else:
                sub[:, :, 3] = sub[:, :, 3] * am
                self.layer = _qimage_from_np(np.clip(sub, 0, 255).astype(np.uint8))
        except Exception:
            self.layer = None
        self.clamp()
        try:
            self.zoom.update()
        except Exception:
            pass

    def _toggle_open(self, on):
        self.show_open = bool(on)
        self.canvas.update()

    def _set_k(self, v):
        self.kval = max(1.2, v / 10.0)
        self.rebuild_layer()
        self.canvas.update()

    def _zoom(self, f):
        b = QRectF(self.box)
        b.setWidth(b.width() * f); b.setHeight(b.height() * f)
        self.box = b
        self.clamp(); self.rebuild_layer(); self.canvas.update()

    def auto_find(self):
        try:
            A = _np_from_qimage(self.qa)
            r = _auto_mouth_rel(A)
        except Exception as e:
            self.lbl_info.setText(TR("自动找嘴失败：%s") % str(e)[:50])
            return
        if not r:
            self.lbl_info.setText(TR("没认出脸/嘴，手动拖框吧"))
            return
        bw, bh = self.base.width(), self.base.height()
        self.box = QRectF(r["mx"] / 100.0 * bw - r["mw"] / 100.0 * bw / 2,
                          r["my"] / 100.0 * bh - r["mh"] / 100.0 * bh / 2,
                          r["mw"] / 100.0 * bw, r["mh"] / 100.0 * bh)
        self.clamp(); self.rebuild_layer(); self.canvas.update()

    def do_save(self):
        ok, info = save_mouth_box(self.dir, self.rel(), self.kval)
        if not ok:
            self.lbl_info.setText(TR("没保存成：%s") % info)
            return
        self.saved = True
        self.accept()


def build_mouth_layer_files(assets_dir, thr_floor=60.0):
    """从 dir 里的 character.png + character_open.png 算出嘴部小图层；返回 (ok, 说明)"""
    import numpy as np
    from pathlib import Path
    d = Path(assets_dir)
    a_p, b_p = d / "character.png", d / "character_open.png"
    if not (a_p.exists() and b_p.exists()):
        return False, "缺少张口图"
    qa, qb = QImage(str(a_p)), QImage(str(b_p))
    if qa.size() != qb.size():
        return False, "两张图尺寸不一致"
    A = _np_from_qimage(qa).astype(np.int16)
    B = _np_from_qimage(qb).astype(np.int16)
    h, w = A.shape[:2]
    diff = np.abs(B[:, :, :3] - A[:, :, :3]).sum(axis=2) / 3.0
    valid = (A[:, :, 3] > 32) & (B[:, :, 3] > 32)
    if not valid.any():
        return False, "两张图都是全透明的"
    diff[~valid] = 0.0
    thr = float(min(200.0, max(thr_floor, np.percentile(diff[valid], 99.0) * 1.15)))
    mask = diff > thr
    if int(mask.sum()) < 40:
        return False, "两张图几乎一样，没找到嘴"
    ys, xs = np.where(mask)
    pts = set(zip(ys.tolist(), xs.tolist()))
    seen, best = set(), []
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
        if len(comp) > len(best):
            best = comp
    if len(best) < 40:
        return False, "没找到明显的嘴部差异"
    cys = [p[0] for p in best]; cxs = [p[1] for p in best]
    pad = max(14, int(min(w, h) * 0.016))
    x0 = max(0, min(cxs) - pad); x1 = min(w, max(cxs) + 1 + pad)
    y0 = max(0, min(cys) - pad); y1 = min(h, max(cys) + 1 + pad)
    if (x1 - x0) * (y1 - y0) > 0.55 * w * h:
        return False, "差异范围太大，不能只叠嘴"
    in_comp = np.zeros((h, w), bool)
    in_comp[np.array(cys), np.array(cxs)] = True
    sub = in_comp[y0:y1, x0:x1].copy()
    reach = np.zeros_like(sub)
    stack = [(y, x) for y in range(sub.shape[0]) for x in (0, sub.shape[1] - 1)]
    stack += [(y, x) for x in range(sub.shape[1]) for y in (0, sub.shape[0] - 1)]
    while stack:
        y, x = stack.pop()
        if 0 <= y < sub.shape[0] and 0 <= x < sub.shape[1] and not sub[y, x] and not reach[y, x]:
            reach[y, x] = True
            stack += [(y + 1, x), (y - 1, x), (y, x + 1), (y, x - 1)]
    sub = sub | (~reach)
    for _ in range(5):
        p2 = sub.copy()
        p2[1:, :] |= sub[:-1, :]; p2[:-1, :] |= sub[1:, :]
        p2[:, 1:] |= sub[:, :-1]; p2[:, :-1] |= sub[:, 1:]
        sub = p2
    cw, ch = x1 - x0, y1 - y0
    weight = sub[:ch, :cw].astype(np.float32)
    for _ in range(4):
        w2 = weight.copy()
        w2[1:, :] += weight[:-1, :]; w2[:-1, :] += weight[1:, :]
        w2[:, 1:] += weight[:, :-1]; w2[:, :-1] += weight[:, 1:]
        weight = w2 / 5.0
    weight = np.clip(weight * 1.6, 0.0, 1.0)
    rgb_a = A[y0:y1, x0:x1, :3].astype(np.float32)
    rgb_b = B[y0:y1, x0:x1, :3].astype(np.float32)
    rgb = rgb_a * (1 - weight[:, :, None]) + rgb_b * weight[:, :, None]
    alpha = A[y0:y1, x0:x1, 3].astype(np.float32) * weight
    C = np.dstack([rgb, alpha]).clip(0, 255).astype(np.uint8)
    _qimage_from_np(C).save(str(d / "mouth_open.png"), "PNG")
    rel = {"mx": round((x0 + cw / 2) / w * 100, 2), "my": round((y0 + ch / 2) / h * 100, 2),
           "mw": round(cw / w * 100, 2), "mh": round(ch / h * 100, 2)}
    (d / "mouth.json").write_text(json.dumps(rel, ensure_ascii=False), encoding="utf-8")
    return True, f"口型已对齐（嘴在 {rel['mx']}%、{rel['my']}%）"


def safe_char_name(s):
    """图片文件名 → 能当文件夹名的形象名（去掉非法字符，最长 40）"""
    t = re.sub(r'[\\/:*?"<>|\r\n\t]', "_", str(s)).strip(" .")
    t = t.replace(" ", " ")
    return (t[:40] or "新形象")


def import_character_files(assets_dir, paths):
    """拖进来的图 -> 该形象目录里的一整套素材。返回给用户看的说明文字"""
    import numpy as np
    from pathlib import Path
    d = Path(assets_dir)
    d.mkdir(parents=True, exist_ok=True)
    imgs = [p for p in paths if Path(p).suffix.lower() in (".png", ".webp", ".jpg", ".jpeg", ".bmp", ".tif", ".tiff")]
    if not imgs:
        return "没有可用的图片（要 png / webp / jpg）"
    msgs = []
    base = QImage(imgs[0])
    if base.isNull():
        return "这张图读不出来"
    arr, note = _prepare_character(base)
    _qimage_from_np(arr).save(str(d / "character.png"), "PNG")
    msgs.append(note)
    # 换了形象，旧的口型/手指/键盘坐标全部作废
    for f in ("mouth_open.png", "mouth.json", "hands_full.png", "hands_l.png",
              "hands_r.png", "hands.json", "keyboard.json", "character_open.png"):
        try:
            (d / f).unlink()
        except OSError:
            pass
    # 第二张图当张口图
    if len(imgs) > 1:
        op = QImage(imgs[1])
        if not op.isNull():
            arr2, _ = _prepare_character(op)
            _qimage_from_np(arr2).save(str(d / "character_open.png"), "PNG")
            ok, m = build_mouth_layer_files(d)
            msgs.append(m if ok else f"口型没做成：{m}")
        else:
            msgs.append("第二张图读不出来")
    else:
        # 只有一张图：先自己找嘴，把嘴这一小块拉长合成一张「张口版」，再用它算口型图层
        rel = _auto_mouth_rel(arr)
        if rel:
            ok, m = _mouth_layer_from_rel(d, rel)
            if ok:
                msgs.append("只给了一张图，嘴已自动认出来并对好了口型")
            else:
                msgs.append(f"只给了一张图，嘴没认准（{m}）；再拖一张张口的同尺寸图就能精确开合")
        else:
            msgs.append("只给了一张图，也没认出嘴；再拖一张「同样姿势、只是张开嘴」的图就能精确开合")
    # 自动找键盘
    quad = _auto_keyboard_quad(arr)
    if quad:
        (d / "keyboard.json").write_text(json.dumps(quad, ensure_ascii=False), encoding="utf-8")
        msgs.append("键盘位置已自动认出来（字母会从键帽上冒）")
    else:
        msgs.append("没认出键盘，键帽高亮先关掉；想手动调就改 keyboard.json")
    return "；".join(msgs)


# 整个小键盘（0-9 . / * - + 分隔符）：一律不出声、不飘字，专心当快捷键用
NUMPAD_VKS = set(range(0x60, 0x70))


class _KbHook(QObject):
    """全局键盘钩子（低层 WH_KEYBOARD_LL）。"""
    typed = Signal(str)
    hot = Signal(int, bool)      # (vk, 是否按下)：按住说话要听松开
    ask_hit = Signal()           # 物理反斜杠键被按下（\ | 、 都是这个键）
    lip_hit = Signal()           # 小键盘 0：开/关"对口型"（默认不开，麦克风不采）

    def __init__(self):
        super().__init__()
        self._proc = None
        self._hook = None
        self._last = ("", 0.0)
        self.watch_vk = None     # 只转发这一个键的按下/松开，别的键不管
        self.on_char = None      # 按键直达回调（在钩子线程里直接响，绕开 Qt 队列 = 零延迟）
        self._ask_last_vk = 0.0  # 反斜杠键上次上报时间（按住别重复报）

    def start(self):
        if self._hook:
            return True
        try:
            user32 = ctypes.windll.user32

            class KBDLLHOOKSTRUCT(ctypes.Structure):
                _fields_ = [("vkCode", ctypes.c_uint32), ("scanCode", ctypes.c_uint32),
                            ("flags", ctypes.c_uint32), ("time", ctypes.c_uint32),
                            ("dwExtraInfo", ctypes.c_size_t)]

            self._KBD = KBDLLHOOKSTRUCT
            HOOKPROC = ctypes.WINFUNCTYPE(ctypes.c_ssize_t, ctypes.c_int, ctypes.c_size_t, ctypes.c_ssize_t)

            def _cb(nCode, wParam, lParam):
                try:
                    if nCode == 0:
                        kb = ctypes.cast(lParam, ctypes.POINTER(self._KBD)).contents
                        w = self.watch_vk
                        hit = False
                        if w:
                            try:
                                hit = (int(kb.vkCode) in w) if isinstance(w, (set, list, tuple, frozenset)) \
                                    else int(kb.vkCode) == int(w)
                            except Exception:
                                hit = False
                        if hit:
                            try:
                                # NumLock 关掉时小键盘 0/. 会报成 Insert/Delete；主键盘那两个
                                # 键带扩展位标志，这里排掉，免得删文件删字也把桌宠喊起来录音
                                if int(kb.vkCode) in (0x2D, 0x2E) and (int(kb.flags) & 0x01):
                                    hit = False
                            except Exception:
                                pass
                        if hit:
                            if wParam in (0x0100, 0x0104):        # 按下
                                self.hot.emit(int(kb.vkCode), True)
                            elif wParam in (0x0101, 0x0105):      # 松开
                                self.hot.emit(int(kb.vkCode), False)
                            # 这个键整颗吞掉：它只用来呼出聊天窗，
                            # 不能再往后传，否则"."会打进正开着的输入框
                            try:
                                return 1
                            except Exception:
                                pass
                        if wParam in (0x0100, 0x0104) and int(kb.vkCode) == 0x60:
                            # 小键盘 0：开关"对口型"。默认不开，所以麦克风平时一点都不采。
                            now0 = time.time()
                            if now0 - getattr(self, "_lip_last_vk", 0.0) > 0.3:   # 按住别连发
                                self._lip_last_vk = now0
                                try:
                                    self.lip_hit.emit()
                                except Exception:
                                    pass
                            try:
                                return 1          # 不让它打进输入框（NumLock 开着会出 0）
                            except Exception:
                                pass
                        # 小键盘整排 + 录音键本身（含 NumLock 关掉时的孪生键）：
                        # 一律不发声、不飘字、不抬手，免得"按录音键它自己打起字来"
                        _silent = int(kb.vkCode) in NUMPAD_VKS
                        if not _silent:
                            try:
                                w_ = self.watch_vk
                                _silent = (int(kb.vkCode) in w_) if isinstance(w_, (set, list, tuple, frozenset)) \
                                    else (int(kb.vkCode) == int(w_ or -1))
                            except Exception:
                                _silent = False
                        if _silent:
                            try:
                                return user32.CallNextHookEx(None, nCode, wParam, lParam)
                            except Exception:
                                pass
                        if wParam in (0x0100, 0x0104):  # WM_KEYDOWN / WM_SYSKEYDOWN
                            if kb.vkCode == 0xDC:        # 反斜杠键（中文里出顿号、Shift 出竖线）
                                now0 = time.time()
                                if now0 - self._ask_last_vk > 0.12:   # 按住自动重复只算一次
                                    self._ask_last_vk = now0
                                    try:
                                        self.ask_hit.emit()  # 只报"物理按了一下"，主线程数两下
                                    except Exception:
                                        pass
                            ch = self.to_char(kb.vkCode, kb.scanCode)
                            if kb.vkCode == 0xDC:        # 反斜杠键：中文输入法会吐“、”，这里强制纠正
                                ch = "\\"
                            elif kb.vkCode == 0x08:      # 退格：让桌宠能改前线攒下的字
                                ch = "⌫"
                            if ch:
                                now = time.time()
                                if ch != self._last[0] or now - self._last[1] > 0.03:
                                    self._last = (ch, now)
                                    if self.on_char is not None:
                                        self.on_char(ch)     # 先在钩子线程里把声音放掉（零延迟）
                                    self.typed.emit(ch)
                except Exception:
                    pass
                return user32.CallNextHookEx(None, nCode, wParam, lParam)

            self._proc = HOOKPROC(_cb)
            user32.SetWindowsHookExW.argtypes = [ctypes.c_int, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_uint]
            user32.SetWindowsHookExW.restype = ctypes.c_void_p
            user32.CallNextHookEx.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_size_t, ctypes.c_ssize_t]
            user32.CallNextHookEx.restype = ctypes.c_ssize_t
            user32.UnhookWindowsHookEx.argtypes = [ctypes.c_void_p]
            self._hook = user32.SetWindowsHookExW(13, self._proc, None, 0)  # WH_KEYBOARD_LL
        except Exception as e:
            print("键盘钩子安装失败:", e)
            self._hook = None
        return bool(self._hook)

    def stop(self):
        try:
            if self._hook:
                ctypes.windll.user32.UnhookWindowsHookEx(self._hook)
        except Exception:
            pass
        self._hook = None
        self._proc = None

    def refresh(self):
        """Windows 可能在回调超时后静默摘钩；定期重装一次，保证一直在监听"""
        if not self._hook:
            return self.start()
        self.stop()
        return self.start()

    @staticmethod
    def to_char(vk, scan):
        user32 = ctypes.windll.user32
        user32.ToUnicodeEx.argtypes = [ctypes.c_uint, ctypes.c_uint,
                                       ctypes.POINTER(ctypes.c_ubyte), ctypes.c_wchar_p,
                                       ctypes.c_int, ctypes.c_uint, ctypes.c_void_p]
        user32.ToUnicodeEx.restype = ctypes.c_int
        buf = ctypes.create_unicode_buffer(8)
        state = (ctypes.c_ubyte * 256)()
        user32.GetKeyboardState(state)
        n = user32.ToUnicodeEx(vk, scan, state, buf, 8, 0, user32.GetKeyboardLayout(0))
        if n <= 0:
            return ""
        ch = (buf.value or "")[:1]
        if ch in ("\r", "\n"):
            return "⏎"
        if ch == " ":
            return "·"
        if ch == "\t":
            return "⇥"
        if ch.isprintable() or "\u4e00" <= ch <= "\u9fff":
            return ch
        return ""


# --------------------------------------------------------------------------- #
# 鼠标钩子：识别"拖选了一段文字"
# --------------------------------------------------------------------------- #
class _MouseHook(QObject):
    """划词翻译用：只观察左键"按下 → 拖过 8 像素 → 松开"，然后报一次"选完了"。

    以前用 WH_MOUSE_LL 全局钩子：全系统每一次鼠标移动都要先交给这条 Python 线程
    跑一圈回调，GIL 一被主线程的画图占住，整台机器的光标就发飘（CPU 却不高）。
    现在改成主线程定时轮询 GetAsyncKeyState + GetCursorPos：只读两个 API，
    完全不进鼠标输入链路，鼠标不会再被拖慢。
    """
    drag_done = Signal()

    class _PT(ctypes.Structure):
        _fields_ = [("x", ctypes.c_long), ("y", ctypes.c_long)]

    def __init__(self):
        super().__init__()
        self._pt = _MouseHook._PT()
        self._down = None      # (x, y, t)
        self._moved = False
        self._tm = None
        self._user32 = None

    def start(self):
        if self._tm is not None:
            return True
        try:
            self._user32 = ctypes.windll.user32
        except Exception as e:
            dbg("划词翻译：轮询起不来：%r" % (e,))
            return False
        self._tm = QTimer(self)
        self._tm.setInterval(50)
        self._tm.timeout.connect(self._poll)
        self._tm.start()
        return True

    def _poll(self):
        try:
            u = self._user32
            down = bool(u.GetAsyncKeyState(1) & 0x8000)      # VK_LBUTTON
            if down:
                if self._down is None:
                    u.GetCursorPos(ctypes.byref(self._pt))
                    self._down = (self._pt.x, self._pt.y, time.time())
                    self._moved = False
                elif not self._moved:
                    u.GetCursorPos(ctypes.byref(self._pt))
                    if abs(self._pt.x - self._down[0]) > 8 or abs(self._pt.y - self._down[1]) > 8:
                        self._moved = True
            elif self._down is not None:
                if self._moved and time.time() - self._down[2] < 6.0:
                    self.drag_done.emit()                   # 跨线程自动排队回主线程
                self._down = None
                self._moved = False
        except Exception:
            self._down = None
            self._moved = False

    def stop(self):
        try:
            if self._tm is not None:
                self._tm.stop()
                self._tm.deleteLater()
        except Exception:
            pass
        self._tm = None


# --------------------------------------------------------------------------- #
# 改键位对话框
# --------------------------------------------------------------------------- #
class _KeyButton(QPushButton):
    def __init__(self, vk, label, parent=None):
        super().__init__(label or "未绑定", parent)
        self.vk = int(vk) if vk else 0
        self.label = label or "未绑定"
        self.capturing = False
        self.setMinimumWidth(140)
        self.clicked.connect(self.start_capture)

    def start_capture(self):
        self.capturing = True
        self.setText(TR("请按键…"))
        self.setFocus()

    def keyPressEvent(self, e):
        if not self.capturing:
            return super().keyPressEvent(e)
        vk = e.nativeVirtualKey() or 0
        if not vk:
            return
        if vk == 0x1B:  # Esc 取消
            self.capturing = False
            self.setText(self.label)
            return
        self.vk = vk
        self.label = vk_label(vk)
        self.capturing = False
        self.setText(self.label)


class EngineSlider(QWidget):
    """本地大模型的总开关：一枚**竖着的航天器式单联开关**（上=开，下=关）。
    拉开/按下只影响本地那两路，具体跑谁由底栏的本地 / OLLAMA 栏决定。"""

    engine_switch = Signal(str)    # 往上扳：打开哪一路 "local" / "ollama"
    engine_off = Signal()          # 往下扳：两个本地模型全关

    _W, _H = 34, 62

    def __init__(self, parent=None):
        super().__init__(parent)
        self.mode = "local"        # 只用来判开关状态：off 以外都算「开」
        self.health = [None, None]
        self._last_on = "local"    # 上次开的是哪一路，再打开时接着用它
        self.setFixedSize(self._W, self._H)
        self.setCursor(Qt.PointingHandCursor)
        self.setToolTip(TR("本地大模型总开关：往上扳=开，往下扳=关（卸模型、清内存显存）"))
        self.setAttribute(Qt.WA_TransparentForMouseEvents, False)

    def engine(self):
        return self.mode

    def is_on(self):
        return self.mode != "off"

    def set_engine(self, mode, health=None):
        if mode in ("local", "off", "ollama"):
            self.mode = mode
            if mode != "off":
                self._last_on = mode
        if health is not None:
            h = list(health)[:2]
            self.health = (h + self.health[len(h):])[:2]
        h0 = "能用" if self.health[0] is True else ("不可用" if self.health[0] is False else "未检测")
        h1 = "能用" if self.health[1] is True else ("不可用" if self.health[1] is False else "未检测")
        now = (TR("关着（内存显存已放掉）") if self.mode == "off"
               else (TR("OLLAMA 开着") if self.mode == "ollama" else TR("本地大脑开着")))
        self.setToolTip(TR("现在：%s\n往上扳：%s\n本地：%s｜OLLAMA：%s")
                        % (now, TR("关掉并清显存") if self.is_on() else TR("打开"), h0, h1))
        self.update()

    def paintEvent(self, _e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing, True)
        on = self.is_on()
        W, H = float(self._W), float(self._H)

        # 上下的「开 / 关」小字，像航天器面板上的档位标记
        f = p.font()
        f.setPointSizeF(4.8)
        f.setBold(True)
        p.setFont(f)
        p.setPen(QColor(120, 205, 255) if on else QColor(96, 104, 118))
        p.drawText(QRectF(0, -1, W, 9), Qt.AlignCenter, TR("开"))
        p.setPen(QColor(120, 126, 138) if on else QColor(210, 226, 244))
        p.drawText(QRectF(0, H - 9, W, 9), Qt.AlignCenter, TR("关"))

        # 轨道：深灰金属胶囊 + 内凹阴影
        r = QRectF(W / 2 - 8.0, 9.0, 16.0, H - 18.0)
        track = QLinearGradient(r.left(), 0, r.right(), 0)
        track.setColorAt(0.0, QColor(22, 26, 32))
        track.setColorAt(0.5, QColor(38, 44, 53))
        track.setColorAt(1.0, QColor(20, 24, 30))
        p.setPen(QPen(QColor(58, 66, 78), 1))
        p.setBrush(QBrush(track))
        p.drawRoundedRect(r, r.width() / 2, r.width() / 2)
        # 开着时轨道里透一点冷光
        if on:
            g = QLinearGradient(0, r.top(), 0, r.bottom())
            g.setColorAt(0.0, QColor(70, 170, 255, 150))
            g.setColorAt(0.45, QColor(60, 140, 230, 40))
            g.setColorAt(1.0, QColor(60, 140, 230, 0))
            p.setPen(Qt.NoPen)
            p.setBrush(QBrush(g))
            p.drawRoundedRect(r.adjusted(1, 1, -1, -1), r.width() / 2, r.width() / 2)

        # 拉杆：一枚金属圆钮，往上=开、往下=关
        kd = 13.0
        ky = r.top() + 1.5 if on else r.bottom() - kd - 1.5
        kx = r.center().x() - kd / 2
        if on:
            p.setPen(Qt.NoPen)
            halo = QRadialGradient(QPointF(r.center().x(), ky + kd / 2), kd * 1.5)
            halo.setColorAt(0.0, QColor(90, 180, 255, 120))
            halo.setColorAt(1.0, QColor(90, 180, 255, 0))
            p.setBrush(QBrush(halo))
            p.drawEllipse(QPointF(r.center().x(), ky + kd / 2), kd * 1.5, kd * 1.5)
        knob = QRadialGradient(QPointF(kx + kd * 0.36, ky + kd * 0.32), kd * 0.95)
        if on:
            knob.setColorAt(0.0, QColor(198, 232, 255))
            knob.setColorAt(0.55, QColor(84, 158, 236))
            knob.setColorAt(1.0, QColor(38, 92, 160))
        else:
            knob.setColorAt(0.0, QColor(196, 202, 212))
            knob.setColorAt(0.55, QColor(126, 134, 148))
            knob.setColorAt(1.0, QColor(78, 84, 96))
        p.setPen(QPen(QColor(16, 20, 26, 200), 1))
        p.setBrush(QBrush(knob))
        p.drawEllipse(QRectF(kx, ky, kd, kd))
        # 钮上一道细高光，像机加工的金属反光
        p.setPen(QPen(QColor(255, 255, 255, 120 if on else 90), 1.2, Qt.SolidLine, Qt.RoundCap))
        p.drawLine(QPointF(kx + kd * 0.34, ky + kd * 0.30),
                   QPointF(kx + kd * 0.60, ky + kd * 0.22))
        p.end()

    def mousePressEvent(self, e):
        if e.button() != Qt.LeftButton:
            return super().mousePressEvent(e)
        try:
            if self.is_on():
                self.engine_off.emit()
            else:
                self.engine_switch.emit(self._last_on or "local")
        except Exception:
            pass


class MenuGlowItem(QWidget):
    """右键菜单里的一条「会跑马灯」的条目：一圈流动的亮光绕在字外面，点一下就执行。

    用 QWidgetAction 塞进 QMenu 里，所以外观不受菜单样式表影响，自己画。
    """

    clicked = Signal()
    hovered = Signal()        # 鼠标停上来（一级菜单里那些「居中的二级入口」用它自动展开）
    renamed = Signal(str)     # 原地改完名字（editable=True 时才用）

    _H = 27

    def __init__(self, text="", parent=None):
        super().__init__(parent)
        self.text = text
        self.marquee = True      # 要不要跑马灯（静态条目也能用这个类，只是不转）
        self.dot = ""            # "ok"=绿点（能下）、"no"=红点（没传上去）、空=不显示
        self.center_text = False  # True = 文字居中（名字条这种当标题用的）
        self.card = True          # 要不要自己铺一块圆角小卡片（名字条有框了，关掉）
        self.editable = False     # True = 点一下就地变成输入框（不弹对话框）
        self._edit = None
        self._editing = False
        self._hover = False
        self._phase = 0.0
        self._dark = menu_is_dark()
        self._tm = QTimer(self)
        self._tm.setInterval(40)
        self._tm.timeout.connect(self._tick)
        self.setFixedHeight(self._H)
        self.setMouseTracking(True)
        self.setCursor(Qt.PointingHandCursor)
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        f = self.font()
        f.setPointSizeF(8.8)
        self.setFont(f)
        self.setMinimumWidth(self.fontMetrics().horizontalAdvance(text) + 30)
        self._tm.start()

    def _tick(self):
        if not self.marquee:
            return
        self._phase = (self._phase + 0.018) % 1.0
        self.update()

    def sizeHint(self):
        s = super().sizeHint()
        fm = self.fontMetrics()
        extra = 30 + (18 if self.dot else 0)
        return QSize(max(self.minimumWidth(), fm.horizontalAdvance(self.text) + extra), self._H)

    def enterEvent(self, _e):
        self._hover = True
        self.update()
        try:
            self.hovered.emit()          # 停上来就展开（「居中的二级入口」靠它自动开）
        except Exception:
            pass

    def leaveEvent(self, _e):
        self._hover = False
        self.update()

    def mouseReleaseEvent(self, e):
        if e.button() == Qt.LeftButton and self.rect().contains(e.position().toPoint()):
            if self.editable and not self._editing:
                self.begin_edit()        # 能改名的，点一下就地变输入框
                return
            self.clicked.emit()

    # ---- 就地改名：不弹对话框，菜单这一条自己变成输入框 ----
    def _ensure_edit(self):
        if self._edit is None:
            ed = QLineEdit(self)
            ed.setFrame(False)
            ed.setAlignment(Qt.AlignCenter)
            ed.setMaxLength(24)
            ed.setFont(self.font())
            ed.setStyleSheet(
                "QLineEdit{background:%s;color:%s;border:1px solid #6aa8ff;"
                "border-radius:5px;padding:0 4px;"
                "selection-background-color:#3f7fe0;selection-color:#ffffff;}"
                % ("rgba(28,32,40,235)" if self._dark else "rgba(255,255,255,245)",
                   "#eaf0ff" if self._dark else "#2b2b33"))
            ed.returnPressed.connect(self._commit_edit)
            ed.installEventFilter(self)
            self._edit = ed
        return self._edit

    def begin_edit(self):
        ed = self._ensure_edit()
        ed.setText(self.text)
        ed.setGeometry(6, 3, max(40, self.width() - 12), self.height() - 6)
        self._editing = True
        ed.show()
        ed.raise_()
        ed.setFocus(Qt.MouseFocusReason)
        ed.selectAll()                   # 一进来全选中，直接打字覆盖
        self.update()

    def _cancel_edit(self):
        self._editing = False
        if self._edit is not None:
            self._edit.hide()
        self.update()

    def _commit_edit(self):
        if not self._editing:
            return
        txt = self._edit.text().strip()
        self._editing = False
        self._edit.hide()
        if txt and txt != self.text:
            self.text = txt
            self.setMinimumWidth(self.fontMetrics().horizontalAdvance(txt) + 30)
            self.update()
            try:
                self.renamed.emit(txt)
            except Exception:
                pass
        self.update()

    def eventFilter(self, obj, ev):
        if obj is self._edit:
            if ev.type() == QEvent.KeyPress and ev.key() == Qt.Key_Escape:
                self._cancel_edit()       # Esc = 不改了
                return True
            if ev.type() == QEvent.FocusOut:
                QTimer.singleShot(0, self._commit_edit)   # 点到别处 = 就按现在的字存
        return super().eventFilter(obj, ev)

    def paintEvent(self, _e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing, True)
        r = QRectF(self.rect()).adjusted(3.5, 2.0, -3.5, -2.0)
        if self.card:
            # 跑马灯那圈光要压在卡片里，不能比卡片还大一圈
            r = paint_menu_card(p, self.width(), self.height(), self._dark).adjusted(1.5, 1.5, -1.5, -1.5)
        if self._hover:
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(255, 255, 255, 20) if self._dark else QColor(60, 50, 80, 26))
            p.drawRoundedRect(r, 7, 7)
        # 文字：跟菜单深浅走，浅色菜单上用深字
        p.setPen(QColor(228, 232, 238) if self._dark else QColor(58, 54, 66))
        p.setFont(self.font())
        if self._editing:
            tr, align = None, None       # 正在输入：字交给输入框画，别重影
        elif self.center_text:
            # 居中：两边留一样宽，字正好在中间；右边有点就两边一起多让一点，互不压
            pad = 20.0 if self.dot else 6.0
            tr = r.adjusted(pad, 0, -pad, 0)
            align = Qt.AlignHCenter | Qt.AlignVCenter
        else:
            tr = r.adjusted(22, 0, -(26 if self.dot else 10), 0)
            align = Qt.AlignLeft | Qt.AlignVCenter
        if tr is not None:
            if self.center_text:
                # 以这条的正中为轴，明确按字宽画（别让 QRectF 里那点内边距把字顶偏）
                fm = self.fontMetrics()
                tw = fm.horizontalAdvance(self.text)
                cx = r.center().x()
                box = QRectF(cx - tw / 2.0 - 2, r.top(), tw + 4, r.height())
                p.drawText(box, Qt.AlignHCenter | Qt.AlignVCenter, self.text)
            else:
                p.drawText(tr, align, self.text)
        # 右边那颗点：绿 = 服务器上真有包（点得动），红 = 还没传上去（点了也不动）
        if self.dot:
            ok = (self.dot == "ok")
            dx = r.right() - 13.0
            dy = r.center().y()
            core = QColor(78, 214, 116) if ok else QColor(232, 84, 84)
            ring = QColor(226, 255, 232, 210) if ok else QColor(255, 226, 226, 205)
            g = QRadialGradient(QPointF(dx, dy), 7.0)
            g.setColorAt(0.0, QColor(core.red(), core.green(), core.blue(), 190))
            g.setColorAt(1.0, QColor(core.red(), core.green(), core.blue(), 0))
            p.setPen(Qt.NoPen)
            p.setBrush(QBrush(g))
            p.drawEllipse(QPointF(dx, dy), 7.0, 7.0)
            p.setBrush(core)
            p.setPen(QPen(ring, 1.2))
            p.drawEllipse(QPointF(dx, dy), 3.6, 3.6)
        if not self.marquee:
            p.end()
            return
        # 跑马灯：两遍，宽的一遍当柔光
        c = r.center()
        head = QColor(150, 200, 255, 245) if self._dark else QColor(52, 104, 214, 235)
        mid = QColor(122, 172, 255, 170) if self._dark else QColor(66, 124, 226, 165)
        soft = QColor(170, 215, 255, 190) if self._dark else QColor(96, 148, 236, 185)
        g = QConicalGradient(c, -(self._phase * 360.0))
        g.setColorAt(0.00, head)
        g.setColorAt(0.10, mid)
        g.setColorAt(0.22, QColor(mid.red(), mid.green(), mid.blue(), 0))
        g.setColorAt(0.76, QColor(mid.red(), mid.green(), mid.blue(), 0))
        g.setColorAt(0.90, soft)
        g.setColorAt(1.00, head)
        p.save()
        p.setOpacity(0.32)
        pen = QPen(QBrush(g), 5.0)
        pen.setCapStyle(Qt.RoundCap)
        p.setPen(pen)
        p.setBrush(Qt.NoBrush)
        p.drawRoundedRect(r, 7, 7)
        p.restore()
        pen = QPen(QBrush(g), 2.0)
        pen.setCapStyle(Qt.RoundCap)
        p.setPen(pen)
        p.setBrush(Qt.NoBrush)      # restore() 把圆点的笔刷带回来了，不清掉整条会被填成实心
        p.drawRoundedRect(r, 7, 7)
        p.end()


class MenuLangItem(QWidget):
    """菜单里的「语言」一行：不分二级，左边 ◀ 右边 ▶，当前语言在正中间，
    它左右各露两个语言，点箭头转一格，点两边的字直接切过去。"""

    picked = Signal(str)

    _H = 27

    def __init__(self, langs=None, current="zh", parent=None):
        super().__init__(parent)
        self.langs = list(langs or [("zh", "中文")])
        self._idx = 0
        for i, (c, _l) in enumerate(self.langs):
            if c == current:
                self._idx = i
                break
        self._hover = 0          # -1 左箭头 / 1 右箭头 / 0 无
        self._hits = []          # [(QRectF, code)] 两边语言文字的点击区
        self._left = QRectF()
        self._right = QRectF()
        self._phase = 0.0
        self._dark = menu_is_dark()
        self.setFixedHeight(self._H)
        self.setMouseTracking(True)
        self.setCursor(Qt.PointingHandCursor)
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        f = self.font()
        f.setPointSizeF(8.8)
        self.setFont(f)
        self._tm = QTimer(self)
        self._tm.setInterval(40)
        self._tm.timeout.connect(self._tick)
        self._tm.start()

    # ---- 字体：中间那个大一点，两边小一点（省地方又不挤）----
    def _f_big(self):
        f = QFont(self.font())
        f.setPointSizeF(9.3)
        f.setBold(True)
        return f

    def _f_sml(self):
        f = QFont(self.font())
        f.setPointSizeF(7.8)
        f.setBold(False)
        return f

    def _window(self):
        """要显示的五格：左2 左1 现在 右1 右2（两头环绕）"""
        n = len(self.langs)
        out = []
        for k in (-2, -1, 0, 1, 2):
            out.append(self.langs[(self._idx + k) % n])
        return out

    def _measure(self):
        """量一遍：总宽多少、每块在哪儿（画和点都用这一份）"""
        fb, fs = self._f_big(), self._f_sml()
        mb, ms = QFontMetricsF(fb), QFontMetricsF(fs)
        cells = self._window()
        widths = []
        for i, (_c, lab) in enumerate(cells):
            widths.append((mb if i == 2 else ms).horizontalAdvance(lab))
        gap = 8.0
        aw = 9.0                                     # 箭头三角的宽
        total = aw * 2 + gap * 6 + sum(widths)
        x = max(10.0, (self.width() - total) / 2.0)   # 左右各留一点，别贴边
        self._left = QRectF(x - 2, 0, aw + 6, self._H)
        x += aw + gap
        self._hits = []
        for i, ((code, lab), w) in enumerate(zip(cells, widths)):
            r = QRectF(x, 0, w, self._H)
            self._hits.append((r, code))
            x += w + gap
        self._right = QRectF(x - gap + 2, 0, aw + 6, self._H)
        return total, widths

    def sizeHint(self):
        self._measure()
        return QSize(int(self._left.width() + self._right.width() + sum(
            r.width() for r, _c in self._hits) + 6 * 8 + 26), self._H)

    def _tick(self):
        self._phase = (self._phase + 0.02) % 1.0
        if self._hover:
            self.update()

    def enterEvent(self, _e):
        self.update()

    def leaveEvent(self, _e):
        self._hover = 0
        self.update()

    def mouseMoveEvent(self, e):
        p = e.position()
        h = -1 if self._left.contains(p) else (1 if self._right.contains(p) else 0)
        for r, _c in self._hits:
            if r.contains(p):
                h = 0
                break
        if h != self._hover:
            self._hover = h
            self.update()

    def mouseReleaseEvent(self, e):
        if e.button() != Qt.LeftButton:
            return
        p = e.position()
        if self._left.contains(p):
            self._step(-1)
            return
        if self._right.contains(p):
            self._step(1)
            return
        for r, code in self._hits:                   # 直接点边上的字也能切
            if r.contains(p):
                if code != self.langs[self._idx][0]:
                    self.picked.emit(code)
                return

    def _step(self, d):
        n = len(self.langs)
        self._idx = (self._idx + (1 if d > 0 else -1)) % n
        self.update()
        self.picked.emit(self.langs[self._idx][0])

    # ---- 画 ----
    def _tri(self, p, cx, cy, w, h, right, col):
        path = QPainterPath()
        if right:
            path.moveTo(cx - w / 2, cy - h / 2)
            path.lineTo(cx + w / 2, cy)
            path.lineTo(cx - w / 2, cy + h / 2)
        else:
            path.moveTo(cx + w / 2, cy - h / 2)
            path.lineTo(cx - w / 2, cy)
            path.lineTo(cx + w / 2, cy + h / 2)
        path.closeSubpath()
        p.setPen(Qt.NoPen)
        p.setBrush(col)
        p.drawPath(path)

    def paintEvent(self, _e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing, True)
        paint_menu_card(p, self.width(), self.height(), self._dark)
        self._measure()
        cy = self._H / 2.0
        acc = QColor(150, 196, 255) if self._dark else QColor(46, 96, 196)
        dim = QColor(126, 133, 146) if self._dark else QColor(122, 126, 138)
        # 中间那条淡淡的底，标出「现在用的是这个」
        if len(self._hits) >= 3:
            r0 = self._hits[2][0].adjusted(-7, 3, 7, -3)
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(120, 170, 255, 30) if self._dark else QColor(80, 130, 230, 26))
            p.drawRoundedRect(r0, 6, 6)
        # 左右箭头
        bright = QColor(190, 220, 255) if self._dark else QColor(30, 80, 180)
        self._tri(p, self._left.center().x(), cy, 7.0, 9.0, False,
                  bright if self._hover == -1 else acc)
        self._tri(p, self._right.center().x(), cy, 7.0, 9.0, True,
                  bright if self._hover == 1 else acc)
        fb, fs = self._f_big(), self._f_sml()
        for i, (r, _code) in enumerate(self._hits):
            cur = (i == 2)
            p.setFont(fb if cur else fs)
            p.setPen(acc if cur else dim)
            p.drawText(r, Qt.AlignHCenter | Qt.AlignVCenter,
                       self._window()[i][1])
        p.end()


MENU_SKINS = [
    ("system", "跟随系统"),
    ("frost", "磨砂玻璃"),
    ("ink", "墨夜"),
    ("deepsea", "深海"),
    ("aurora", "极光"),
    ("sakura", "樱粉"),
    ("amber", "琥珀"),
    ("jade", "青玉"),
    ("carbon", "碳纤维"),
    ("dusk", "暮光"),
    ("neon", "霓虹"),
]


def qcolor_from_css(txt, alpha_mul=1.0):
    """把样式表里那串 rgba(...) / #hex 变成 QColor（QColor 自己只认 #hex）"""
    try:
        m = re.match(r"\s*rgba?\(([^)]+)\)", str(txt))
        if m:
            parts = [x.strip() for x in m.group(1).split(",")]
            r, g, b = [int(float(x)) for x in parts[:3]]
            al = float(parts[3]) if len(parts) > 3 else 1.0
            return QColor(r, g, b, max(0, min(255, int(al * 255 * float(alpha_mul)))))
        c = QColor(str(txt))
        if c.isValid():
            return QColor(c.red(), c.green(), c.blue(),
                          max(0, min(255, int(c.alpha() * float(alpha_mul)))))
    except Exception:
        pass
    return QColor(126, 132, 144, 180)


_MENU_CARD = None        # 每条卡片自己的底色（面板底图撤了，卡片得自己立住）
_MENU_CARD_BD = None     # 卡片那一圈细边


def menu_card_qcolor(alpha_mul=1.0):
    """当前皮肤 → 卡片底色。没设过就按深色玻璃给个默认，保证不会画成"什么都没" """
    c = _MENU_CARD
    if c is None:
        c = QColor(24, 27, 34, 200)
    else:
        c = QColor(c)
    if alpha_mul != 1.0:
        c.setAlpha(max(0, min(255, int(c.alpha() * float(alpha_mul)))))
    return c


def paint_menu_card(p, w, h, dark, alpha=None):
    """菜单里自绘的那几条：先铺一块圆角小卡片当底。

    面板底图已经撤掉了，每条自己就是一块浮在空中的小卡片：
    上下各让出一点（上 2 下 3），跟样式表里 QMenu::item 的 5px 空档对上。
    """
    r = QRectF(2.0, 2.0, max(4.0, w - 4.0), max(4.0, h - 5.0))
    p.setPen(Qt.NoPen)
    p.setBrush(menu_card_qcolor())
    p.drawRoundedRect(r, 9, 9)
    bd = _MENU_CARD_BD
    if bd is not None:
        p.setBrush(Qt.NoBrush)
        p.setPen(QPen(QColor(bd), 1.0))
        p.drawRoundedRect(r.adjusted(0.5, 0.5, -0.5, -0.5), 9, 9)
    return r


_MENU_DARK = None        # None=跟随系统；True/False=按当前菜单皮肤定（浅色皮肤要黑字）


def menu_is_dark():
    """菜单里那些自绘小控件该用浅字还是深字：按当前皮肤来，不是死跟系统"""
    if _MENU_DARK is not None:
        return bool(_MENU_DARK)
    try:
        return bool(sys_is_dark())
    except Exception:
        return True


def menu_skin_palette(key, alpha):
    """菜单皮肤 → 一套颜色（背景可能是渐变串）。

    透明度只改「面和线」，字色跟着皮肤走，保证黑底白字、白底黑字，不会糊成一片。
    """
    a = max(0.10, min(0.90, float(alpha)))
    al = int(a * 255)
    k = (key or "system")
    if k == "system":
        try:
            k = "ink" if sys_is_dark() else "paper"
        except Exception:
            k = "ink"

    def rgba(r, g, b, mul=1.0):
        return "rgba(%d,%d,%d,%d)" % (r, g, b, max(0, min(255, int(al * mul))))

    if k == "frost":
        # 磨砂玻璃：烟灰色半透玻璃，上面一道冷白高光、四边一条白细线，
        # 底子压得够深，浅字压在玻璃上照样清楚
        return dict(
            bg="qlineargradient(x1:0,y1:0,x2:0.35,y2:1,stop:0 %s,stop:0.55 %s,stop:1 %s)"
               % (rgba(96, 110, 132, 0.92), rgba(58, 68, 84, 1.0), rgba(30, 36, 46, 1.0)),
            bd=rgba(255, 255, 255, 0.46),
            fg="#eef4fc",
            sel_bg=rgba(126, 180, 255, 0.60),
            sel_fg="#061321",
            dis=rgba(158, 168, 182, 0.95),
            sep=rgba(150, 166, 186, 0.45),
        )
    if k == "dusk":
        return dict(
            bg="qlineargradient(x1:0,y1:0,x2:1,y2:1,stop:0 %s,stop:1 %s)"
               % (rgba(70, 52, 78), rgba(34, 30, 46)),
            bd=rgba(146, 116, 158), fg="#f0e7f4",
            sel_bg=rgba(196, 146, 216, 0.85), sel_fg="#1b0f21",
            dis=rgba(154, 142, 162, 0.9), sep=rgba(108, 88, 120, 0.8))
    if k == "neon":
        return dict(bg=rgba(12, 14, 18), bd=rgba(0, 214, 198), fg="#d8fffb",
                    sel_bg=rgba(0, 230, 202, 0.80), sel_fg="#00120f",
                    dis=rgba(112, 138, 138, 0.9), sep=rgba(0, 140, 132, 0.5))
    if k == "deepsea":
        return dict(bg=rgba(16, 40, 62), bd=rgba(60, 118, 166), fg="#dbeaf8",
                    sel_bg=rgba(56, 154, 222, 0.90), sel_fg="#04121d",
                    dis=rgba(120, 140, 158, 0.9), sep=rgba(60, 100, 132, 0.8))
    if k == "aurora":
        return dict(
            bg="qlineargradient(x1:0,y1:0,x2:1,y2:1,stop:0 %s,stop:1 %s)"
               % (rgba(48, 28, 78), rgba(16, 52, 60)),
            bd=rgba(118, 88, 180), fg="#eadff9",
            sel_bg=rgba(154, 118, 236, 0.90), sel_fg="#120a24",
            dis=rgba(140, 128, 158, 0.9), sep=rgba(96, 78, 140, 0.8))
    if k == "sakura":
        return dict(bg=rgba(60, 34, 44), bd=rgba(176, 108, 142), fg="#fbe7ef",
                    sel_bg=rgba(242, 154, 190, 0.90), sel_fg="#2b1119",
                    dis=rgba(150, 126, 136, 0.9), sep=rgba(126, 78, 98, 0.8))
    if k == "amber":
        return dict(bg=rgba(52, 38, 22), bd=rgba(170, 128, 72), fg="#f8ecd8",
                    sel_bg=rgba(234, 172, 84, 0.92), sel_fg="#241503",
                    dis=rgba(150, 132, 108, 0.9), sep=rgba(118, 88, 48, 0.8))
    if k == "jade":
        return dict(bg=rgba(20, 46, 42), bd=rgba(74, 142, 130), fg="#dcf2ec",
                    sel_bg=rgba(74, 202, 176, 0.90), sel_fg="#04201b",
                    dis=rgba(120, 140, 134, 0.9), sep=rgba(52, 96, 88, 0.8))
    if k == "carbon":
        return dict(bg=rgba(32, 32, 35), bd=rgba(94, 94, 100), fg="#e6e7ea",
                    sel_bg=rgba(206, 208, 216, 0.92), sel_fg="#141416",
                    dis=rgba(132, 132, 138, 0.9), sep=rgba(64, 64, 70, 0.85))
    # 墨夜 / system 深色
    return dict(bg=rgba(18, 19, 23), bd=rgba(92, 97, 108), fg="#e9ecf4",
                sel_bg=rgba(34, 224, 114, 0.72), sel_fg="#06130b",
                dis=rgba(150, 156, 170, 0.85), sep=rgba(110, 116, 130, 0.8))


def menu_skin_tint(key):
    """菜单皮肤的主色（给菜单里那块人物图铺底，别让它是一块死黑）"""
    k = (key or "system")
    if k == "system":
        try:
            k = "ink" if sys_is_dark() else "ink"
        except Exception:
            k = "ink"
    tab = {
        "ink": (26, 28, 33), "frost": (46, 54, 68), "deepsea": (16, 34, 52),
        "aurora": (30, 22, 48), "sakura": (42, 26, 34), "amber": (34, 28, 20),
        "jade": (18, 34, 32), "carbon": (26, 26, 28), "dusk": (36, 30, 40),
        "neon": (12, 13, 16),
    }
    r, g, b = tab.get(k, tab["ink"])
    return QColor(r, g, b)


class MenuWallItem(QWidget):
    """一级菜单第二行：背景墙。

    左边 ◀ 右边 ▶ 换主题（两头环绕，转到「关」就是不用背景墙），
    中间那块按住左右拖＝墙的透明度（10%～90%，松手才存）。
    整条钉在名字下面，不参与拖动排序，免得一拖就找不着。
    """

    theme_changed = Signal(str)          # 换到哪个主题（""＝关）
    alpha_preview = Signal(float)        # 拖的时候：只画，不存
    alpha_done = Signal(float)           # 松手：这次存下来

    _H = 32
    A_MIN = 0.10
    A_MAX = 0.90

    def __init__(self, themes=None, current="", alpha=0.8, parent=None,
                 off_label="不用背景墙"):
        super().__init__(parent)
        # themes: [(key, label)]，off_label 给了就在末尾补一条「关」（菜单皮肤不要这一条）
        # 名字在这里就按当前语言翻好（菜单每次弹出都新建一条，切语言后自然跟上）
        self.themes = [(k, TR(l)) for k, l in (themes or [("snow", "雪花")])]
        if off_label:
            self.themes = self.themes + [("", TR(off_label))]
        self._idx = 0
        for i, (k, _l) in enumerate(self.themes):
            if k == (current or ""):
                self._idx = i
                break
        self.alpha = max(self.A_MIN, min(self.A_MAX, float(alpha or 0.8)))
        self.fixed = True                # DragMenu 认这个标记：不许拖
        self._hover = 0                  # -1 左箭头 / 1 右箭头 / 2 中间 / 0 无
        self._left = QRectF()
        self._right = QRectF()
        self._mid = QRectF()
        self._track = QRectF()
        self._drag = False
        self._dark = menu_is_dark()
        self.setFixedHeight(self._H)
        self.setMouseTracking(True)
        self.setCursor(Qt.PointingHandCursor)
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        f = self.font()
        f.setPointSizeF(8.6)
        self.setFont(f)
        self._phase = 0.0
        self._tm = QTimer(self)
        self._tm.setInterval(60)
        self._tm.timeout.connect(self._tick)
        self._tm.start()

    # ---- 现在的主题 ----
    def current_key(self):
        return self.themes[self._idx][0]

    def set_current(self, key):
        for i, (k, _l) in enumerate(self.themes):
            if k == (key or ""):
                self._idx = i
                self.update()
                return

    def set_alpha(self, v, save=False):
        v = max(self.A_MIN, min(self.A_MAX, float(v)))
        if abs(v - self.alpha) < 0.001:
            return
        self.alpha = v
        self.update()
        self.alpha_preview.emit(v)
        if save:
            self.alpha_done.emit(v)

    # ---- 量尺寸：箭头、中间、滑轨在哪儿（画和点都用这一份）----
    def _measure(self):
        w, h = self.width(), self._H
        aw = 22.0
        self._left = QRectF(4, 0, aw, h)
        self._right = QRectF(w - aw - 4, 0, aw, h)
        self._mid = QRectF(self._left.right() + 2, 0, max(10.0, self._right.left() - self._left.right() - 4), h)
        self._track = QRectF(self._mid.left() + 8, h - 8.0, max(10.0, self._mid.width() - 16), 4.0)
        return self._mid

    def sizeHint(self):
        return QSize(300, self._H)

    def _tick(self):
        self._phase = (self._phase + 0.02) % 1.0
        if self._hover == 2 or self._drag:
            self.update()

    # ---- 鼠标 ----
    def enterEvent(self, _e):
        self.update()

    def leaveEvent(self, _e):
        self._hover = 0
        self.update()

    def mousePressEvent(self, e):
        if e.button() != Qt.LeftButton:
            return
        self._measure()
        p = e.position()
        if self._mid.contains(p):
            self._drag = True
            self._set_by_x(p.x(), save=False)
            return
        super().mousePressEvent(e)

    def mouseMoveEvent(self, e):
        self._measure()
        p = e.position()
        if self._drag:
            self._set_by_x(p.x(), save=False)
            return
        if self._left.contains(p):
            hv = -1
        elif self._right.contains(p):
            hv = 1
        elif self._mid.contains(p):
            hv = 2
        else:
            hv = 0
        if hv != self._hover:
            self._hover = hv
            self.update()

    def mouseReleaseEvent(self, e):
        if e.button() != Qt.LeftButton:
            return
        self._measure()
        p = e.position()
        if self._drag:
            self._drag = False
            self.alpha_done.emit(self.alpha)
            return
        if self._left.contains(p):
            self._step(-1)
            return
        if self._right.contains(p):
            self._step(1)
            return

    def _set_by_x(self, x, save=False):
        t = self._track
        k = (x - t.left()) / max(1.0, t.width())
        self.set_alpha(self.A_MIN + (self.A_MAX - self.A_MIN) * max(0.0, min(1.0, k)), save=save)

    def _step(self, d):
        n = len(self.themes)
        self._idx = (self._idx + (1 if d > 0 else -1)) % n
        self.update()
        self.theme_changed.emit(self.themes[self._idx][0])

    # ---- 画 ----
    def _tri(self, p, cx, cy, w, h, right, col):
        path = QPainterPath()
        if right:
            path.moveTo(cx - w / 2, cy - h / 2)
            path.lineTo(cx + w / 2, cy)
            path.lineTo(cx - w / 2, cy + h / 2)
        else:
            path.moveTo(cx + w / 2, cy - h / 2)
            path.lineTo(cx - w / 2, cy)
            path.lineTo(cx + w / 2, cy + h / 2)
        path.closeSubpath()
        p.setPen(Qt.NoPen)
        p.setBrush(col)
        p.drawPath(path)

    def paintEvent(self, _e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing, True)
        self._measure()
        dark = self._dark
        acc = QColor(150, 196, 255) if dark else QColor(46, 96, 196)
        dim = QColor(126, 133, 146) if dark else QColor(122, 126, 138)
        bright = QColor(196, 224, 255) if dark else QColor(30, 80, 180)
        key, label = self.themes[self._idx]
        on = bool(key)

        # 面板底图撤掉后：这一条自己也要有一块浮动卡片，不然字和滑轨是"飘"的
        paint_menu_card(p, self.width(), self._H, dark)

        # 中间：淡淡的底 + 主题名 + 右边百分比 + 底下一条滑轨
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(120, 170, 255, 26) if dark else QColor(80, 130, 230, 22))
        p.drawRoundedRect(self._mid.adjusted(1, 2, -1, -1), 7, 7)

        f = QFont(self.font())
        f.setPointSizeF(9.0)
        f.setBold(True)
        p.setFont(f)
        p.setPen(acc if on else dim)
        p.drawText(QRectF(self._mid.left() + 8, 1, self._mid.width() - 46, 18),
                   Qt.AlignHCenter | Qt.AlignVCenter, label)

        fs = QFont(self.font())
        fs.setPointSizeF(7.6)
        p.setFont(fs)
        p.setPen(dim)
        p.drawText(QRectF(self._mid.right() - 40, 1, 34, 18),
                   Qt.AlignHCenter | Qt.AlignVCenter, "%d%%" % int(round(self.alpha * 100)))

        # 滑轨：底灰 + 已选段 + 圆钮（中间悬停时微微发亮，像跑马灯）
        t = self._track
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(90, 98, 112) if dark else QColor(196, 200, 208))
        p.drawRoundedRect(t, 2, 2)
        kx = t.left() + t.width() * ((self.alpha - self.A_MIN) / (self.A_MAX - self.A_MIN))
        if on:
            p.setBrush(QColor(120, 178, 255, 210))
            p.drawRoundedRect(QRectF(t.left(), t.top(), max(2.0, kx - t.left()), t.height()), 2, 2)
        glow = 40 + int(50 * abs(math.sin(self._phase * math.pi * 2)))
        p.setBrush(QColor(170, 210, 255, glow) if (self._hover == 2 or self._drag) else QColor(0, 0, 0, 0))
        p.drawEllipse(QPointF(kx, t.center().y()), 6.6, 6.6)
        p.setBrush(bright if (self._hover == 2 or self._drag) else (acc if on else dim))
        p.drawEllipse(QPointF(kx, t.center().y()), 4.4, 4.4)

        # 左右箭头
        cy = 11.0
        self._tri(p, self._left.center().x(), cy, 7.0, 9.0, False,
                  bright if self._hover == -1 else acc)
        self._tri(p, self._right.center().x(), cy, 7.0, 9.0, True,
                  bright if self._hover == 1 else acc)
        p.end()


class MenuPortraitItem(QWidget):
    """菜单里那一行「她自己的图」＝造型切换器。

    中间那张最大（当前造型），左右各 60%，最外各 30%；点旁边的小图就换成它，
    中间那张按住左右拖＝搬整张菜单，滚滚轮＝这张行放大看特写（只看头脸）。
    """

    _H = 112
    _cache = {}          # {(路径, mtime, 宽, 高, 倍数): QPixmap}
    _SCALES = ((-2, 0.30), (-1, 0.60), (0, 1.0), (1, 0.60), (2, 0.30))

    def __init__(self, path=None, parent=None, tint=None, zoom=None, zoom_cb=None,
                 chars=None, cur="", char_cb=None, folder_cb=None):
        super().__init__(parent)
        self.tint = QColor(tint) if tint is not None else None
        self.path = str(path) if path else ""
        try:
            self.zoom = max(0.7, min(3.0, float(zoom if zoom is not None else 1.0)))
        except Exception:
            self.zoom = 1.0
        self.zoom_cb = zoom_cb            # 滚完通知外面把倍数存进配置
        self.chars = list(chars or [])    # 形象库里的名字：五张图围着中间转
        self.cur = str(cur or "")
        self.char_cb = char_cb            # 换形象：外面真去换，换完回调 set_char
        self.folder_cb = folder_cb        # 左下角那个小文件夹：点一下开形象目录
        self._hover_dir = False           # 鼠标压在左下角那块上
        self._hover_off = None            # 鼠标压在哪一张上（-2..2）
        self.fixed = True                 # 跟名字、背景墙那行一样：不许拖
        self.setFixedHeight(self._H)
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setCursor(Qt.ArrowCursor)
        self._dark = menu_is_dark()
        self._gp = None                   # 按下去的全局坐标（判断是点在拖还是点一下）
        self._moved = False
        self._refresh_tip()

    def _refresh_tip(self):
        who = self.cur or TR("现在的形象")
        self.setToolTip(TR("%s（一共 %d 个造型）\n"
                           "点中间旁边那两张小图：换上一个／下一个造型\n"
                           "停在图上滚滚轮：这张放大看特写（现在 %d%%）\n"
                           "按住中间那张左右拖：整张菜单跟着手走\n"
                           "点这张图左下角的小文件夹：直接开形象目录（%d 个造型都在这儿）")
                        % (who, max(1, len(self.chars)), int(round(self.zoom * 100)),
                           max(1, len(self.chars))))

    # ---- 五张图各自的框：中间最大，旁边 60%，最外 30%（画和点共用这一份）----
    def _slots(self):
        w, h = self.width(), self._H
        r = QRectF(2, 2, w - 4, h - 5)
        mid_w = min(r.width() * 0.38, 122.0)
        mid_h = r.height() - 4
        cx, cy = r.center().x(), r.center().y()
        dx1 = mid_w * 0.66
        dx2 = mid_w * 1.12
        out = []
        for off, k in self._SCALES:
            sw, sh = mid_w * k, mid_h * k
            dx = 0.0 if off == 0 else (dx1 if abs(off) == 1 else dx2)
            x = cx + (dx if off > 0 else -dx) - sw / 2
            out.append((off, QRectF(x, cy - sh / 2, sw, sh)))
        return r, out

    def _dir_rect(self):
        """这张图左下角那块：点一下＝打开形象目录（存放造型的地方）"""
        w, h = self.width(), self._H
        r = QRectF(2, 2, w - 4, h - 5)
        bw, bh = 26.0, 20.0
        return QRectF(r.left() + 6, r.bottom() - bh - 5, bw, bh)

    def _over_dir(self, pos):
        return bool(self.folder_cb) and self._dir_rect().contains(pos)

    def _open_dir(self):
        cb = self.folder_cb
        if cb is None:
            return
        try:
            cb()
        except Exception:
            pass

    def _over_slot(self, pos):
        _r, slots = self._slots()
        for off in (0, -1, 1, -2, 2):
            for o, rc in slots:
                if o == off and rc.contains(pos):
                    return off
        return None

    def _step_char(self, delta):
        cb = self.char_cb
        if cb is None:
            return
        try:
            cb(int(delta))
        except Exception:
            pass

    def set_char(self, path, name):
        """换完造型：换成新图、底下的名字跟着写新名字"""
        self.path = str(path or "")
        self.cur = str(name or "")
        self._refresh_tip()
        self.update()

    def _idx(self):
        try:
            return self.chars.index(self.cur)
        except Exception:
            return 0

    def _name_at(self, off):
        if not self.chars:
            return self.cur
        return self.chars[(self._idx() + off) % len(self.chars)]

    # ---- 每张图的小封面：按需读一次，裁出头顶那一段，缓存住 ----
    def _pix_for(self, name, w, h):
        if w < 6 or h < 6:
            return None
        try:
            path = str(CHAR_LIB / name / "character.png") if name else self.path
        except Exception:
            path = self.path
        if not path or not os.path.exists(path):
            return None
        try:
            key = (path, round(os.path.getmtime(path), 1), int(w), int(h), round(self.zoom, 2))
            hit = self._cache.get(key)
            if hit is not None:
                return hit
            pm = QPixmap(path)
            if pm.isNull():
                return None
            # 滚轮变焦＝数字变焦：格子不变大，只看她更近一点的脸
            k = 2.30 * (1.0 + (self.zoom - 1.0) * 0.35)
            scaled = pm.scaledToHeight(max(8, int(h * k)), Qt.SmoothTransformation)
            y0 = max(0, min(int(scaled.height() * 0.02), scaled.height() - int(h)))
            ch = min(int(h), scaled.height() - y0)
            if scaled.width() > w:
                x0 = int((scaled.width() - w) / 2)
                crop = scaled.copy(x0, y0, int(w), ch)
            else:
                x0 = int((w - scaled.width()) / 2)
                crop = scaled.copy(0, y0, scaled.width(), ch)
            if len(self._cache) > 60:
                self._cache.clear()
            self._cache[key] = crop
            return crop
        except Exception:
            return None

    def enterEvent(self, _e):
        self.update()

    def leaveEvent(self, _e):
        if self._hover_off is not None or self._hover_dir:
            self._hover_off = None
            self._hover_dir = False
            self.setCursor(Qt.ArrowCursor)
            self.update()

    def wheelEvent(self, e):
        """停在这行上滚滚轮：把图放大看特写（倍数记进配置，下次右键照样）"""
        d = int(e.angleDelta().y() or 0)
        if not d:
            e.ignore()
            return
        old = self.zoom
        self.zoom = max(0.7, min(3.0, self.zoom * (1.12 if d > 0 else (1.0 / 1.12))))
        if abs(self.zoom - old) > 1e-4:
            self._refresh_tip()
            self.update()
            cb = self.zoom_cb
            if cb is not None:
                try:
                    cb(self.zoom)
                except Exception:
                    pass
        e.accept()

    # ---- 这张行兼当「菜单的抓手」：按中间那张拖，整张菜单跟着鼠标走 ----
    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton:
            if self._over_dir(e.position()):      # 左下角小文件夹：开目录
                self._open_dir()
                e.accept()
                return
            off = self._over_slot(e.position())
            if off:                        # 点旁边的小图：换造型，别当抓手
                self._step_char(off)
                e.accept()
                return
            self._gp = e.globalPosition().toPoint()
            self._moved = False
            self.setCursor(Qt.SizeAllCursor)
        super().mousePressEvent(e)

    def mouseMoveEvent(self, e):
        if not e.buttons():
            hd = self._over_dir(e.position())
            if hd != self._hover_dir:
                self._hover_dir = hd
                self.update()
            if hd:
                self._hover_off = None
                self.setCursor(Qt.PointingHandCursor)
            else:
                off = self._over_slot(e.position())
                if off != self._hover_off:
                    self._hover_off = off
                    self.setCursor(Qt.PointingHandCursor if off else Qt.ArrowCursor)
                    self.update()
        if (e.buttons() & Qt.LeftButton) and self._gp is not None:
            gp = e.globalPosition().toPoint()
            m = self._owner_menu()
            if not self._moved and (gp - self._gp).manhattanLength() > 4:
                self._moved = True
                if hasattr(m, "begin_move"):
                    m.begin_move(self._gp)
            if self._moved and hasattr(m, "drag_move_to"):
                m.drag_move_to(gp)
                return
        super().mouseMoveEvent(e)

    def mouseReleaseEvent(self, e):
        m = self._owner_menu()
        if self._moved and hasattr(m, "end_move"):
            m.end_move()
        self._moved = False
        self._gp = None
        self.setCursor(Qt.PointingHandCursor if self._hover_off else Qt.ArrowCursor)
        super().mouseReleaseEvent(e)

    def _owner_menu(self):
        par = self.parentWidget()
        while par is not None and not isinstance(par, QMenu):
            par = par.parentWidget()
        return par if isinstance(par, QMenu) else None

    def sizeHint(self):
        return QSize(240, self._H)

    def minimumSizeHint(self):
        return QSize(120, self._H)

    # ---- 画：五张一排，中间大、两边小，底下一行小字写现在是谁 ----
    def paintEvent(self, _e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing, True)
        p.setRenderHint(QPainter.SmoothPixmapTransform, True)
        w, h = self.width(), self._H
        r, slots = self._slots()
        bgc = self.tint if self.tint is not None else menu_card_qcolor()
        card = QPainterPath()
        card.addRoundedRect(r, 9, 9)
        p.save()
        p.setClipPath(card)
        p.fillRect(r, bgc)
        # 远的先画，中间那张压在最上面
        for off, rc in sorted(slots, key=lambda t: -abs(t[0])):
            k = abs(off)
            rad = 10.0 - 2.0 * k
            clip = QPainterPath()
            clip.addRoundedRect(rc.adjusted(0, 0, 0, 0), rad, rad)
            p.save()
            p.setClipPath(clip, Qt.IntersectClip)
            p.fillRect(rc, QColor(bgc.red(), bgc.green(), bgc.blue(), 255))
            nm = self._name_at(off)
            pm = self._pix_for(nm, rc.width(), rc.height())
            if pm is not None:
                p.drawPixmap(int(rc.left() + (rc.width() - pm.width()) / 2),
                             int(rc.top() + (rc.height() - pm.height()) / 2), pm)
            else:
                p.setPen(QColor(126, 133, 146, 180))
                f = QFont(self.font())
                f.setPointSizeF(7.0)
                p.setFont(f)
                p.drawText(rc, Qt.AlignCenter, "无图")
            if k:                                   # 两侧压一层暗，让中间跳出来
                dim = 82 if k == 1 else 112
                p.fillRect(rc, QColor(8, 10, 16, dim))
            hl = (self._hover_off == off)
            p.setBrush(Qt.NoBrush)
            p.setPen(QPen(QColor(150, 196, 255, 235 if hl else (70 if k else 120)),
                          1.6 if hl else 1.0))
            p.drawRoundedRect(rc.adjusted(0.6, 0.6, -0.6, -0.6), rad, rad)
            p.restore()
        # 最外两张上各挂一颗小箭头：还有更多
        for sgn, x in ((-1, r.left() + 7.0), (1, r.right() - 7.0)):
            cy = r.center().y()
            pen = QPen(QColor(228, 238, 255, 225), 1.6, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin)
            p.setPen(pen)
            p.setBrush(Qt.NoBrush)
            p.drawLine(QPointF(x - 2.4 * sgn, cy - 4.6), QPointF(x + 2.0 * sgn, cy))
            p.drawLine(QPointF(x + 2.0 * sgn, cy), QPointF(x - 2.4 * sgn, cy + 4.6))
        # 底边渐隐：图轻轻化进菜单底色
        g = QLinearGradient(QPointF(r.left(), r.bottom() - r.height() * 0.16),
                            QPointF(r.left(), r.bottom()))
        g.setColorAt(0.0, QColor(bgc.red(), bgc.green(), bgc.blue(), 0))
        g.setColorAt(1.0, QColor(bgc.red(), bgc.green(), bgc.blue(), 175))
        p.setPen(Qt.NoPen)
        p.setBrush(QBrush(g))
        p.drawRect(QRectF(r.left(), r.bottom() - r.height() * 0.16, r.width(), r.height() * 0.16))
        # 现在是谁：第几个 / 一共几个
        if self.cur:
            cf = QFont(self.font())
            cf.setPointSizeF(7.6)
            p.setFont(cf)
            fm = QFontMetricsF(cf)
            txt = "%s  %d/%d" % (self.cur, self._idx() + 1, max(1, len(self.chars))) \
                if self.chars else self.cur
            tw = fm.horizontalAdvance(txt) + 6
            box = QRectF(r.center().x() - tw / 2 - 9, r.bottom() - fm.height() - 8,
                         tw + 18, fm.height() + 4)
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(10, 13, 20, 175) if self._dark else QColor(255, 255, 255, 195))
            p.drawRoundedRect(box, box.height() / 2, box.height() / 2)
            p.setPen(QColor(226, 236, 255, 240) if self._dark else QColor(28, 42, 70, 235))
            p.drawText(box, Qt.AlignCenter, txt)
        # 左下角那个小文件夹：点一下＝开形象目录（造型都存那儿）
        if self.folder_cb:
            dr = self._dir_rect()
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(10, 13, 20, 168) if self._dark else QColor(255, 255, 255, 200))
            p.drawRoundedRect(dr, 6, 6)
            if self._hover_dir:
                p.setBrush(Qt.NoBrush)
                p.setPen(QPen(QColor(150, 196, 255, 230), 1.3))
                p.drawRoundedRect(dr.adjusted(0.4, 0.4, -0.4, -0.4), 6, 6)
            ic = (QColor(168, 208, 255, 250) if self._hover_dir else QColor(150, 196, 255, 195)) \
                if self._dark else (QColor(52, 104, 190, 245) if self._hover_dir
                                    else QColor(70, 120, 200, 195))
            p.setPen(QPen(ic, 1.4, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
            p.setBrush(Qt.NoBrush)
            fx, fy = dr.left() + 6.0, dr.top() + 5.0
            fw, fh = dr.width() - 12.0, dr.height() - 10.0
            tabw = fw * 0.42
            p.drawRoundedRect(QRectF(fx, fy + 3.4, fw, fh - 3.4), 1.8, 1.8)
            p.drawLine(QPointF(fx + 0.8, fy + 3.4), QPointF(fx + 0.8, fy + 2.0))
            p.drawLine(QPointF(fx + 0.8, fy + 2.0), QPointF(fx + tabw, fy + 2.0))
            p.drawLine(QPointF(fx + tabw, fy + 2.0), QPointF(fx + tabw + 1.8, fy + 3.4))
        p.restore()
        # 卡片细边
        p.setPen(QPen(QColor(120, 170, 255, 70) if self._dark else QColor(90, 130, 210, 70), 1.0))
        p.setBrush(Qt.NoBrush)
        p.drawRoundedRect(r, 9, 9)
        p.end()


class DragMenu(QMenu):
    """可以拖着排序的菜单：按住某一项上下拖，拖到谁身上就跟谁换位置，
    松手就把这一层的顺序存进配置（menu_order），下次右键照新顺序排。

    只在菜单自己这一层动手，子菜单各自管各自的顺序。
    """

    orderChanged = Signal(str, list)      # (菜单路径, 新顺序的 key 列表)
    shown = Signal()                      # 弹出来了（用来放「怎么拖」的演示）

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._press_pos = None
        self._press_gpos = None
        self._drag_act = None
        self._dragging = False
        self._moving = False              # 正在搬整张菜单（不是搬某一项）
        self._move_off = None
        self._popup_pos = None            # 松手要弹回的那个原位
        self._back_anim = None

    def showEvent(self, e):
        super().showEvent(e)
        if not isinstance(self.parentWidget(), DragMenu):
            self._popup_pos = QPoint(self.pos())
        self._moving = False
        self._move_off = None
        try:
            localize_menu_tree(self)      # 二/三级菜单由 QMenu 自己弹，这里兜住
        except Exception:
            pass
        try:
            self.fit_on_screen()          # 桌宠常蹲屏幕右边：别把菜单弹出屏幕外
        except Exception:
            pass
        try:
            self.shown.emit()
        except Exception:
            pass

    def fit_on_screen(self):
        """刚弹出来时把整张菜单挪回屏幕里（右下角那条最容易跑出去）。

        桌宠默认蹲屏幕右边，菜单按光标右下角弹，宽高常常超出去，
        外面那半截就被屏幕切掉了，看着像「点了没反应」。
        """
        scr = self.screen() or QApplication.primaryScreen()
        if scr is None:
            return
        g = scr.availableGeometry()
        w = max(self.sizeHint().width(), self.width())
        h = max(self.sizeHint().height(), self.height())
        x, y = self.x(), self.y()
        if x + w > g.right() + 1:
            x = max(g.left(), g.right() - w - 4)
        if y + h > g.bottom() + 1:
            y = max(g.top(), g.bottom() - h - 4)
        if (x, y) != (self.x(), self.y()):
            self.move(x, y)
            if not isinstance(self.parentWidget(), DragMenu):
                self._popup_pos = QPoint(x, y)

    # ---- 整张菜单跟着手走（左右也能拖） ----
    def _clamp_pos(self, p):
        """别让菜单被拖到屏幕外面去"""
        scr = self.screen() or QApplication.primaryScreen()
        if scr is None:
            return p
        g = scr.availableGeometry()
        x = max(g.left() - 6, min(p.x(), g.right() - self.width() + 6))
        y = max(g.top(), min(p.y(), g.bottom() - 24))
        return QPoint(x, y)

    def begin_move(self, gp):
        self._moving = True
        self._move_off = gp - self.pos()
        self.setCursor(Qt.SizeAllCursor)

    def drag_move_to(self, gp):
        if self._moving and self._move_off is not None:
            self.move(self._clamp_pos(gp - self._move_off))

    def end_move(self):
        if not self._moving:
            return
        self._moving = False
        self._move_off = None
        self.unsetCursor()
        self.snap_back()

    def snap_back(self):
        """松手弹回原位：拖的时候跟着手走，一放手就自己滑回原来弹出的地方。
        拖出去太远（离原位超过半屏）就不弹了，免得看着像飞回来。"""
        if self._popup_pos is None:
            return
        cur = QPoint(self.pos())
        if cur == self._popup_pos:
            return
        if (cur - self._popup_pos).manhattanLength() > 900:
            self.move(self._popup_pos)
            return
        try:
            if self._back_anim is not None:
                self._back_anim.stop()
            self._back_anim = QPropertyAnimation(self, b"pos", self)
            self._back_anim.setDuration(200)
            self._back_anim.setStartValue(cur)
            self._back_anim.setEndValue(self._popup_pos)
            self._back_anim.setEasingCurve(QEasingCurve.OutCubic)
            self._back_anim.start()
        except Exception:
            self.move(self._popup_pos)

    # ---- 身份：一路往上的标题拼成路径，用来存/取顺序 ----
    def key_path(self):
        parts = []
        m = self
        guard = 0
        while isinstance(m, DragMenu) and guard < 12:
            guard += 1
            k = str(m.property("mkey") or "").strip()
            if k:
                parts.append(k)
            par = m.parentWidget()
            m = par if isinstance(par, DragMenu) else None
        return "/".join(reversed(parts))

    def _movable(self):
        return [a for a in self.actions() if not a.isSeparator()]

    @staticmethod
    def _locked(action):
        """这条不许拖：版本那条是固定的（发现新版会变 ▲ 跑马灯，位置不能动）"""
        if action is None:
            return False
        try:
            if bool(action.property("fixed")):
                return True
            w = action.defaultWidget() if isinstance(action, QWidgetAction) else None
            if w is not None and bool(getattr(w, "fixed", False)):
                return True
        except Exception:
            pass
        return False

    def _keys(self):
        return [str(a.property("mkey") or a.text() or "") for a in self._movable()
                if not self._locked(a)]

    # ---- 拖动排序 ----
    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton:
            self._press_pos = e.position().toPoint()
            self._press_gpos = e.globalPosition().toPoint()
            act = self.actionAt(self._press_pos)
            movable = (act is not None and not act.isSeparator() and not self._locked(act))
            self._drag_act = act if movable else None
            self._dragging = False
            self._moving = False
            # 兜底：点在「聊天助手」那一条上就直接算（按下即响应，不等松手）
            try:
                _w = act.defaultWidget() if isinstance(act, QWidgetAction) else None
                if isinstance(_w, MenuSplitItem):
                    _x = int(self._press_pos.x() - _w.x())
                    if time.monotonic() - float(getattr(_w, "_last_click", 0.0)) > 0.4:
                        dbg("菜单兜底按下：%s x=%d" % (_w.text, _x))
                        _w.handle_click(_x)
                        self._drag_act = None
                        e.accept()
                        return
            except Exception:
                pass
        super().mousePressEvent(e)

    def _act_at_y(self, y):
        """按纵坐标找这一行（横向拖出去了也还算在这一行上）"""
        for a in self.actions():
            r = self.actionGeometry(a)
            if r.top() <= y <= r.bottom():
                return a
        return None

    def mouseMoveEvent(self, e):
        if e.buttons() & Qt.LeftButton:
            p = e.position().toPoint()
            gp = e.globalPosition().toPoint()
            # 按在空白/分隔线上拖 = 搬整张菜单，鼠标往左往右它都跟
            if self._drag_act is None and not self._dragging:
                if not self._moving and self._press_gpos is not None \
                        and (gp - self._press_gpos).manhattanLength() > 4:
                    self.begin_move(self._press_gpos)
                if self._moving:
                    self.drag_move_to(gp)
                    return
            if self._drag_act is not None:
                if not self._dragging and self._press_pos is not None \
                        and (p - self._press_pos).manhattanLength() > 8:
                    self._dragging = True
                    self.setCursor(Qt.ClosedHandCursor)
                if self._dragging:
                    tgt = self._act_at_y(p.y())          # 只看上下，左右甩也不脱手
                    if (tgt is not None and tgt is not self._drag_act
                            and not tgt.isSeparator() and not self._locked(tgt)):
                        self.removeAction(self._drag_act)
                        self.insertAction(tgt, self._drag_act)
                    self.update()
                    return              # 拖的时候别让 Qt 顺手去展开子菜单
        super().mouseMoveEvent(e)

    def mouseReleaseEvent(self, e):
        if self._moving:
            self.end_move()
            self._press_pos = None
            self._press_gpos = None
            e.accept()
            return                  # 搬完这一下不当成"点了这一项"
        if self._dragging:
            self._dragging = False
            self.unsetCursor()
            self._drag_act = None
            self._press_pos = None
            e.accept()
            try:
                self.orderChanged.emit(self.key_path(), self._keys())
            except Exception:
                pass
            return                  # 拖完这一下不当成"点了这一项"
        self._drag_act = None
        self._press_pos = None
        self._press_gpos = None
        # 兜底：点在「聊天助手」那一条的两半上就算数，别因为子控件没收到事件而毫无反应
        try:
            if e.button() == Qt.LeftButton:
                p = e.position().toPoint()
                _act = self.actionAt(p)
                _w = _act.defaultWidget() if isinstance(_act, QWidgetAction) else None
                if isinstance(_w, MenuSplitItem):
                    if time.monotonic() - float(getattr(_w, "_last_click", 0.0)) > 0.4:
                        dbg("菜单兜底点击：%s x=%d" % (_w.text, p.x() - _w.x()))
                        _w.handle_click(p.x() - _w.x())
                    e.accept()
                    return
        except Exception:
            pass
        super().mouseReleaseEvent(e)

    def apply_order(self, order):
        """按存下来的顺序重排这一层（分隔线、锁定项原地不动）"""
        order = [str(x) for x in (order or [])]
        if not order:
            return
        acts = list(self.actions())
        mov = [a for a in acts if not a.isSeparator() and not self._locked(a)]
        if not mov:
            return
        rank = {k: i for i, k in enumerate(order)}
        ordered = sorted(mov, key=lambda a: rank.get(str(a.property("mkey") or a.text() or ""), 9999))
        if [id(x) for x in ordered] == [id(x) for x in mov]:
            return                  # 已经一样，不用动
        it = iter(ordered)
        seq = []
        for a in acts:
            if a.isSeparator() or self._locked(a):
                seq.append(a)       # 分隔线和「版本」这种固定项不参与换位
            else:
                seq.append(next(it))
        for a in acts:
            self.removeAction(a)
        for a in seq:
            self.addAction(a)


class MenuSwitchItem(QWidget):
    """菜单里的「开关」条目：开着的时候边框跑马灯 + 左边实心圆点，关着就灰掉。

    点一下立刻翻转（不等外面的逻辑跑完），状态由外面回填。
    """

    toggled = Signal(bool)

    _H = 27

    def __init__(self, text="", on=True, parent=None):
        super().__init__(parent)
        self.text = text
        self._on = bool(on)
        self.state_text = ""      # 非空就替掉「开 / 关」两个字（切的过程中写「起…」）
        self.center_text = False  # True = 这几个字在这条里居中（右边照样留着「开 / 关」）
        self._hover = False
        self._phase = 0.0
        self._dark = menu_is_dark()
        self._tm = QTimer(self)
        self._tm.setInterval(40)
        self._tm.timeout.connect(self._tick)
        self.setFixedHeight(self._H)
        self.setMouseTracking(True)
        self.setCursor(Qt.PointingHandCursor)
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        f = self.font()
        f.setPointSizeF(8.8)
        self.setFont(f)
        self.setMinimumWidth(self.fontMetrics().horizontalAdvance(text) + 64)
        self._sync_timer()

    def set_on(self, on):
        """外面把真实状态回填回来（比如开关被别处改了）"""
        on = bool(on)
        if on == self._on:
            return
        self._on = on
        self._sync_timer()
        self.update()

    def _sync_timer(self):
        if self._on and not self._tm.isActive():
            self._tm.start()
        elif not self._on and self._tm.isActive():
            self._tm.stop()
            self._phase = 0.0

    def set_text(self, txt):
        """改左边那几个字（比如把「本地」写成「本地（ollama）」），宽度跟着重算"""
        txt = str(txt or "")
        if txt == self.text:
            return
        self.text = txt
        self.setMinimumWidth(self.fontMetrics().horizontalAdvance(txt) + 64)
        self.update()

    def set_state_text(self, txt, warn=False):
        """切到一半的时候把右边的「开 / 关」换成「起…」「关…」，切完再换回来；
        warn=True 用琥珀色（「确认？」这种要先问一句的）"""
        txt = str(txt or "")
        if txt == self.state_text and bool(warn) == bool(getattr(self, "_state_warn", False)):
            return
        self.state_text = txt
        self._state_warn = bool(warn)
        self.update()

    def _tick(self):
        self._phase = (self._phase + 0.018) % 1.0
        self.update()

    def sizeHint(self):
        fm = self.fontMetrics()
        return QSize(max(self.minimumWidth(), fm.horizontalAdvance(self.text) + 64), self._H)

    def enterEvent(self, _e):
        self._hover = True
        self.update()

    def leaveEvent(self, _e):
        self._hover = False
        self.update()

    def mouseReleaseEvent(self, e):
        if e.button() == Qt.LeftButton and self.rect().contains(e.position().toPoint()):
            self._on = not self._on          # 立刻翻转，不等业务层
            self._sync_timer()
            self.update()
            self.toggled.emit(self._on)

    def paintEvent(self, _e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing, True)
        r = QRectF(self.rect()).adjusted(3.5, 2.0, -3.5, -2.0)
        r = paint_menu_card(p, self.width(), self.height(), self._dark).adjusted(1.5, 1.5, -1.5, -1.5)
        if self._hover:
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(255, 255, 255, 20) if self._dark else QColor(60, 50, 80, 26))
            p.drawRoundedRect(r, 7, 7)
        # 不打勾、不画圆点：开没开一眼看边框跑马灯和右边那个「开 / 关」
        # 文字
        col = ((QColor(228, 232, 238) if self._on else QColor(150, 156, 168)) if self._dark
               else (QColor(40, 44, 54) if self._on else QColor(140, 136, 150)))
        p.setPen(col)
        p.setFont(self.font())
        if self.center_text:
            p.drawText(r.adjusted(0, 0, 0, 0), Qt.AlignHCenter | Qt.AlignVCenter, self.text)
        else:
            p.drawText(r.adjusted(19, 0, -40, 0), Qt.AlignLeft | Qt.AlignVCenter, self.text)
        # 右边「开 / 关」（切的过程中可以换成「起…」「关…」，防误触时是琥珀色「确认？」）
        tag = self.state_text or (TR("开") if self._on else TR("关"))
        if self.state_text and getattr(self, "_state_warn", False):
            p.setPen(QColor(255, 186, 96))
        else:
            p.setPen(QColor(122, 172, 255) if self._on else col)
        p.drawText(r.adjusted(0, 0, -10, 0), Qt.AlignRight | Qt.AlignVCenter, tag)
        # 开着才有跑马灯
        if self._on:
            c = r.center()
            head = QColor(150, 200, 255, 245) if self._dark else QColor(52, 104, 214, 235)
            mid = QColor(122, 172, 255, 170) if self._dark else QColor(66, 124, 226, 165)
            soft = QColor(170, 215, 255, 190) if self._dark else QColor(96, 148, 236, 185)
            g = QConicalGradient(c, -(self._phase * 360.0))
            g.setColorAt(0.00, head)
            g.setColorAt(0.10, mid)
            g.setColorAt(0.22, QColor(mid.red(), mid.green(), mid.blue(), 0))
            g.setColorAt(0.76, QColor(mid.red(), mid.green(), mid.blue(), 0))
            g.setColorAt(0.90, soft)
            g.setColorAt(1.00, head)
            p.save()
            p.setOpacity(0.32)
            pen = QPen(QBrush(g), 5.0)
            pen.setCapStyle(Qt.RoundCap)
            p.setPen(pen)
            p.setBrush(Qt.NoBrush)
            p.drawRoundedRect(r, 7, 7)
            p.restore()
            pen = QPen(QBrush(g), 2.0)
            pen.setCapStyle(Qt.RoundCap)
            p.setPen(pen)
            p.setBrush(Qt.NoBrush)
            p.drawRoundedRect(r, 7, 7)
        p.end()


class MenuSplitItem(QWidget):
    """一条「一半一半」的入口：左半边是开关，右半边是进二级菜单的「设置 ›」。

    现在用在「聊天助手」（2026-12-16 用户要求：一条里切两半，上面那条单独的开关删掉）：
    左半边点一下就开 / 关，开着才跑马灯；关着的时候右半边进不去（光标直接变禁止，
    点了只提示一句），里面那些功能项也会一并归零。
    """

    toggled = Signal(bool)
    opened = Signal()       # 点了右半边
    hovered = Signal()      # 鼠标停在右半边 0.25 秒也自动开（不用一个个点）
    blocked = Signal()      # 关着还去点右半边

    _H = 27

    def __init__(self, text="", on=False, rtext="设置", parent=None):
        super().__init__(parent)
        self.text, self.rtext = str(text), str(rtext)
        self._on = bool(on)
        self._hover = 0              # -1 左半 / 1 右半 / 0 都没指到
        self._phase = 0.0
        self._dark = menu_is_dark()
        self.setFixedHeight(self._H)
        self.setMouseTracking(True)
        self.setCursor(Qt.PointingHandCursor)
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        f = self.font()
        f.setPointSizeF(8.8)
        self.setFont(f)
        self.setMinimumWidth(300)
        self._hvw = QTimer(self)      # 停在右半边不点也开
        self._hvw.setSingleShot(True)
        self._hvw.setInterval(250)
        self._hvw.timeout.connect(self._hover_open)
        self._hover_armed = False
        self._last_click = 0.0        # 自己刚处理过点击的时间戳（防止菜单再兜底重复处理）
        self._tm = QTimer(self)
        self._tm.setInterval(40)
        self._tm.timeout.connect(self._tick)
        self._sync_timer()

    def set_on(self, on):
        on = bool(on)
        if on == self._on:
            return
        self._on = on
        self._sync_timer()
        self.update()

    def _hover_open(self):
        """停够 250ms：当成「我要进右边那一层」，自动开一次"""
        if self._on and self._hover_armed and not getattr(self, "_opened_once", False):
            self._opened_once = True
            self.hovered.emit()
            QTimer.singleShot(600, lambda: setattr(self, "_opened_once", False))

    def _sync_timer(self):
        if self._on and not self._tm.isActive():
            self._tm.start()
        elif not self._on and self._tm.isActive():
            self._tm.stop()
            self._phase = 0.0

    def _tick(self):
        self._phase = (self._phase + 0.018) % 1.0
        self.update()

    def sizeHint(self):
        fm = self.fontMetrics()
        return QSize(max(self.minimumWidth(), fm.horizontalAdvance(self.text) + 128), self._H)

    def _cells(self):
        # 左边占 62%（字 + 开/关），右边 38% 是「设置 ›」——右边留宽一点，好点中
        r = QRectF(self.rect()).adjusted(5.0, 3.5, -5.0, -4.5)
        sx = r.left() + r.width() * 0.62
        left = QRectF(r.left(), r.top(), sx - r.left() - 0.5, r.height())
        right = QRectF(sx + 0.5, r.top(), r.right() - sx - 0.5, r.height())
        return r, left, right

    def enterEvent(self, _e):
        self.update()

    def leaveEvent(self, _e):
        self._hover = 0
        self.setCursor(Qt.PointingHandCursor)
        self.update()

    def mouseMoveEvent(self, e):
        _r, left, right = self._cells()
        p = e.position()
        h = -1 if left.contains(p) else (1 if right.contains(p) else 0)
        if h != self._hover:
            self._hover = h
            self.update()
        self.setCursor(Qt.PointingHandCursor)   # 关着也能点进右半边（里面全灰）
        # 开着才自动开；关着也能点进去看（只是里面全灰），免得像「打不开」
        if h == 1 and self._on:
            if not self._hvw.isActive():
                self._hover_armed = True
                self._hvw.start()
        else:
            self._hvw.stop()
            self._hover_armed = False

    def mousePressEvent(self, e):
        """按下就响应，不等松手。

        2026-12-16：用户反复反馈「点右半边完全没反应」。菜单在松开那一下
        会被收掉/挪走，release 有时压根送不到这一行；按下先办事就不会丢。
        """
        if e.button() == Qt.LeftButton:
            dbg("聊天助手行按下 x=%d / 宽 %d" % (e.position().x(), self.width()))
            self.handle_click(e.position().x())
            e.accept()
            return
        super().mousePressEvent(e)

    def mouseReleaseEvent(self, e):
        if e.button() == Qt.LeftButton:
            e.accept()          # 按下那一下已经处理完，松手别再触发一次
            return
        super().mouseReleaseEvent(e)

    def handle_click(self, x):
        """按横坐标走一次点击。菜单那边点不中时会兜底调这里（2026-12-16：
        用户反馈右半边点了完全没反应，多一条路总不会更差）。"""
        _r, left, _right = self._cells()
        self._last_click = time.monotonic()
        if x < self.width() * 0.60:
            self._on = not self._on
            self._sync_timer()
            self.update()
            self.toggled.emit(self._on)
        else:
            # 左半边关着也让进（里面全灰），不然用户会以为「打不开了」
            self.opened.emit()
        return True

    def paintEvent(self, _e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing, True)
        r, left, right = self._cells()
        paint_menu_card(p, self.width(), self.height(), self._dark).adjusted(1.5, 1.5, -1.5, -1.5)
        dim = QColor(150, 156, 168) if self._dark else QColor(140, 136, 150)
        base_bg = QColor(255, 255, 255, 10) if self._dark else QColor(0, 0, 0, 9)
        hov_bg = QColor(255, 255, 255, 22) if self._dark else QColor(60, 50, 80, 28)
        for box, hov in ((left, -1), (right, 1)):
            p.setPen(Qt.NoPen)
            if hov == self._hover:
                p.setBrush(hov_bg)
            else:
                p.setBrush(base_bg)
            p.drawRoundedRect(box, 5.5, 5.5)
        # 中间那道竖线：把一条切成两半
        p.setPen(QPen(QColor(255, 255, 255, 26) if self._dark else QColor(30, 30, 40, 30), 1.0))
        _sx = r.left() + r.width() * 0.62
        p.drawLine(QPointF(_sx, r.top() + 3.0), QPointF(_sx, r.bottom() - 3.0))
        # 左半边：开关（开着跑马灯 + 「开」，关着灰掉 + 「关」）
        if self._on:
            c = left.center()
            head = QColor(150, 200, 255, 245) if self._dark else QColor(52, 104, 214, 235)
            mid = QColor(122, 172, 255, 170) if self._dark else QColor(66, 124, 226, 165)
            soft = QColor(170, 215, 255, 190) if self._dark else QColor(96, 148, 236, 185)
            g = QConicalGradient(c, -(self._phase * 360.0))
            g.setColorAt(0.00, head)
            g.setColorAt(0.10, mid)
            g.setColorAt(0.22, QColor(mid.red(), mid.green(), mid.blue(), 0))
            g.setColorAt(0.76, QColor(mid.red(), mid.green(), mid.blue(), 0))
            g.setColorAt(0.90, soft)
            g.setColorAt(1.00, head)
            ring = left.adjusted(0.8, 1.0, -0.8, -1.0)
            p.save()
            p.setOpacity(0.30)
            pen = QPen(QBrush(g), 4.4)
            pen.setCapStyle(Qt.RoundCap)
            p.setPen(pen)
            p.setBrush(Qt.NoBrush)
            p.drawRoundedRect(ring, 5.5, 5.5)
            p.restore()
            pen = QPen(QBrush(g), 1.7)
            pen.setCapStyle(Qt.RoundCap)
            p.setPen(pen)
            p.setBrush(Qt.NoBrush)
            p.drawRoundedRect(ring, 5.5, 5.5)
        p.setFont(self.font())
        p.setPen((QColor(232, 236, 244) if self._dark else QColor(38, 42, 52)) if self._on else dim)
        txt = self.fontMetrics().elidedText(self.text, Qt.ElideRight,
                                            max(24, int(left.width()) - 52))
        p.drawText(left.adjusted(13, 0, -36, 0), Qt.AlignLeft | Qt.AlignVCenter, txt)
        p.setPen(QColor(122, 172, 255) if self._on else dim)
        p.drawText(left.adjusted(0, 0, -9, 0), Qt.AlignRight | Qt.AlignVCenter,
                   TR("开") if self._on else TR("关"))
        # 右半边：「设置 ›」，关着的时候整块灰掉（进不去）
        rcol = QColor(226, 232, 242) if (self._on and self._dark) else (
            QColor(38, 42, 52) if self._on else dim)
        p.setPen(rcol)
        rt = self.fontMetrics().elidedText(self.rtext, Qt.ElideRight,
                                           max(20, int(right.width()) - 34))
        p.drawText(right.adjusted(11, 0, -22, 0), Qt.AlignLeft | Qt.AlignVCenter, rt)
        p.setPen(QColor(150, 156, 168) if self._on else dim)
        p.drawText(right.adjusted(0, 0, -8, 0), Qt.AlignRight | Qt.AlignVCenter, "›")
        p.end()


class MenuDualSwitchItem(QWidget):
    """一级菜单里一条「一半一半」的双开关：左半边「本地」，右半边「OLLAMA」。

    两半各点各的、各显示各的「开 / 关」（互不干扰：点本地只管本机大脑，
    点 OLLAMA 只管 ollama），开着的那一半单独跑马灯。
    """

    toggled = Signal(str, bool)      # ("left"/"right", 新的开关状态)
    all_off = Signal()               # 中间小方块：两边一起关

    _H = 27

    def __init__(self, ltext="本地", l_on=False, rtext="OLLAMA", r_on=False, parent=None):
        super().__init__(parent)
        self.ltext, self.rtext = ltext, rtext
        self.l_on, self.r_on = bool(l_on), bool(r_on)
        self.l_state = ""            # 「起…」「关…」这种临时字
        self.r_state = ""
        self._hover = 0              # -1 左半 / 1 右半 / 2 中间方块 / 0 无
        self._phase = 0.0
        self._dark = menu_is_dark()
        self.setFixedHeight(self._H)
        self.setMouseTracking(True)
        self.setCursor(Qt.PointingHandCursor)
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        f = self.font()
        f.setPointSizeF(8.8)
        self.setFont(f)
        self.setMinimumWidth(210)
        self._tm = QTimer(self)
        self._tm.setInterval(40)
        self._tm.timeout.connect(self._tick)
        self._tm.start()

    # ---- 状态回填 ----
    def set_states(self, l_on=None, r_on=None, l_state=None, r_state=None):
        if l_on is not None:
            self.l_on = bool(l_on)
        if r_on is not None:
            self.r_on = bool(r_on)
        if l_state is not None:
            self.l_state = str(l_state or "")
        if r_state is not None:
            self.r_state = str(r_state or "")
        self.update()

    def _tick(self):
        self._phase = (self._phase + 0.018) % 1.0
        if self.l_on or self.r_on or self._hover:
            self.update()

    def _cells(self):
        """其实分三块：左「本地」｜中间总闸｜右「OLLAMA」

        上下各让一点（上 2 下 3），跟别的条目一样留出 5px 空档。
        """
        r = QRectF(self.rect()).adjusted(3.5, 2.0, -3.5, -3.0)
        cw = 21.0                                   # 中间总闸那一格的宽度
        cx = r.center().x()
        mid = QRectF(cx - cw / 2.0, r.top(), cw, r.height())
        left = QRectF(r.left(), r.top(), mid.left() - 1 - r.left(), r.height())
        right = QRectF(mid.right() + 1, r.top(), r.right() - mid.right() - 1, r.height())
        return r, left, mid, right

    def _halves(self):
        r, left, _mid, right = self._cells()
        return r, left, right

    def _mid_box(self):
        """中间那一格里的方块：两边一起关的总闸"""
        _r, _l, mid, _rt = self._cells()
        s = 11.0
        c = mid.center()
        return QRectF(c.x() - s / 2.0, c.y() - s / 2.0, s, s)

    def _mid_hit(self):
        return self._mid_box().adjusted(-5, 0, 5, 0)

    def enterEvent(self, _e):
        self.update()

    def leaveEvent(self, _e):
        self._hover = 0
        self.update()

    def mouseMoveEvent(self, e):
        _r, left, mid, right = self._cells()
        p = e.position()
        if mid.contains(p):
            h = 2
        elif left.contains(p):
            h = -1
        elif right.contains(p):
            h = 1
        else:
            h = 0
        if h != self._hover:
            self._hover = h
            self.update()

    def mouseReleaseEvent(self, e):
        if e.button() != Qt.LeftButton:
            return
        _r, left, mid, right = self._cells()
        p = e.position()
        if mid.contains(p):
            if self.l_on or self.r_on:
                self.l_on = self.r_on = False        # 立刻归零，业务层再回填
                self.l_state, self.r_state = "关…", "关…"
                self.update()
                self.all_off.emit()
            return
        if left.contains(p):
            self.l_on = not self.l_on           # 立刻翻转，业务层再回填
            self.update()
            self.toggled.emit("left", self.l_on)
        elif right.contains(p):
            self.r_on = not self.r_on
            self.update()
            self.toggled.emit("right", self.r_on)

    # ---- 画 ----
    def _ring(self, p, r, phase_off=0.0):
        c = r.center()
        head = QColor(150, 200, 255, 245) if self._dark else QColor(52, 104, 214, 235)
        mid = QColor(122, 172, 255, 170) if self._dark else QColor(66, 124, 226, 165)
        soft = QColor(170, 215, 255, 190) if self._dark else QColor(96, 148, 236, 185)
        g = QConicalGradient(c, -((self._phase + phase_off) * 360.0))
        g.setColorAt(0.00, head)
        g.setColorAt(0.10, mid)
        g.setColorAt(0.22, QColor(mid.red(), mid.green(), mid.blue(), 0))
        g.setColorAt(0.76, QColor(mid.red(), mid.green(), mid.blue(), 0))
        g.setColorAt(0.90, soft)
        g.setColorAt(1.00, head)
        p.save()
        p.setOpacity(0.30)
        pen = QPen(QBrush(g), 4.6)
        pen.setCapStyle(Qt.RoundCap)
        p.setPen(pen)
        p.setBrush(Qt.NoBrush)
        p.drawRoundedRect(r, 6.5, 6.5)
        p.restore()
        pen = QPen(QBrush(g), 1.7)
        pen.setCapStyle(Qt.RoundCap)
        p.setPen(pen)
        p.setBrush(Qt.NoBrush)
        p.drawRoundedRect(r, 6.5, 6.5)

    def paintEvent(self, _e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing, True)
        r, left, mid, right = self._cells()
        dim = QColor(150, 156, 168) if self._dark else QColor(140, 136, 150)
        # 三块底色：左「本地」｜中间总闸｜右「OLLAMA」，格与格之间留一道缝
        base_bg = QColor(255, 255, 255, 10) if self._dark else QColor(0, 0, 0, 9)
        for box, hov in ((left, -1), (mid, 2), (right, 1)):
            p.setPen(Qt.NoPen)
            if hov == self._hover:
                p.setBrush(QColor(255, 255, 255, 22) if self._dark else QColor(60, 50, 80, 28))
            else:
                p.setBrush(base_bg)
            p.drawRoundedRect(box, 5.5, 5.5)
        # 中间那格里的方块总闸：任一边亮着 = 亮红（点一下两边一起关）；全关 = 暗灰（点它没用）
        mb = self._mid_box()
        any_on = bool(self.l_on or self.r_on)
        p.save()
        if self._hover == 2 and any_on:
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(255, 120, 110, 46))
            p.drawRoundedRect(mb.adjusted(-4.0, -4.0, 4.0, 4.0), 5.5, 5.5)
        if any_on:
            fg = QColor(255, 138, 126) if self._dark else QColor(214, 74, 66)
            bg = QColor(255, 138, 126, 60) if self._dark else QColor(214, 74, 66, 46)
        else:
            fg = QColor(118, 124, 136)
            bg = QColor(118, 124, 136, 40)
        p.setBrush(bg)
        p.setPen(QPen(fg, 1.2))
        p.drawRoundedRect(mb, 2.8, 2.8)
        # 方块里一道竖杠，读作「总闸 / 断电」
        p.setPen(QPen(fg, 1.6))
        p.drawLine(QPointF(mb.center().x(), mb.top() + 2.6),
                   QPointF(mb.center().x(), mb.bottom() - 2.6))
        p.restore()
        for box, txt, on, state, hov, off in ((left, self.ltext, self.l_on, self.l_state, -1, 0.0),
                                              (right, self.rtext, self.r_on, self.r_state, 1, 0.5)):
            if on:
                self._ring(p, box.adjusted(0.8, 1.2, -0.8, -1.2), off)
            p.setFont(self.font())
            p.setPen((QColor(232, 236, 244) if self._dark else QColor(38, 42, 52)) if on else dim)
            p.drawText(box.adjusted(14, 0, -34, 0), Qt.AlignLeft | Qt.AlignVCenter, txt)
            tag = state or (TR("开") if on else TR("关"))
            if state:
                p.setPen(QColor(255, 186, 96))
            else:
                p.setPen(QColor(122, 172, 255) if on else dim)
            p.drawText(box.adjusted(0, 0, -10, 0), Qt.AlignRight | Qt.AlignVCenter, tag)
        p.end()


class MenuDragHint(QWidget):
    """第一次/第二次右键时的「怎么排序」演示：一条小菜单里，中间那项被拖着往上换位，
    旁边有小鼠标指针跟着走，配一句话。播三轮自动淡出，点一下也能关。"""

    _W, _H = 302, 132

    def __init__(self):
        super().__init__(None)
        self.setWindowFlags(Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool
                            | Qt.WindowDoesNotAcceptFocus)
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WA_ShowWithoutActivating, True)
        self.setCursor(Qt.PointingHandCursor)
        self.setToolTip(TR("菜单项按住上下拖，就能换位置"))
        self.setFixedSize(self._W, self._H)
        self.setWindowTitle(TR("拖动排序提示"))
        self._dark = sys_is_dark()
        self._t = 0.0          # 累计秒
        self._cycle = 0        # 播了几轮
        self._fade = 1.0
        self._tm = QTimer(self)
        self._tm.setInterval(40)
        self._tm.timeout.connect(self._tick)
        self._shot = None
        self._fade_anim = None

    # ---- 动 ----
    def start(self):
        self._t = 0.0
        self._cycle = 0
        self._fade = 1.0
        self.setWindowOpacity(1.0)
        self._tm.start()
        self.show()
        self.raise_()

    def _tick(self):
        self._t += 0.033
        # 一轮 1.5 秒：往前拖 0.9s，停 0.25s，回位 0.35s
        cyc = self._t % 1.5
        if cyc < 0.03:
            self._cycle += 1
            if self._cycle > 3:
                self._dismiss()
                return
        self.update()

    def _dismiss(self):
        if self._tm.isActive():
            self._tm.stop()
        if self._fade_anim is not None:
            return
        self._fade_anim = QPropertyAnimation(self, b"windowOpacity", self)
        self._fade_anim.setDuration(320)
        self._fade_anim.setStartValue(max(0.05, self.windowOpacity()))
        self._fade_anim.setEndValue(0.0)
        self._fade_anim.finished.connect(self.close)
        self._fade_anim.start()

    def mousePressEvent(self, _e):
        self._dismiss()

    # ---- 画 ----
    def paintEvent(self, _e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing, True)
        r = QRectF(self.rect()).adjusted(1.5, 1.5, -1.5, -1.5)
        bg = QColor(24, 27, 34, 246) if self._dark else QColor(252, 252, 255, 248)
        p.setPen(QPen(QColor(122, 172, 255, 200), 1.6))
        p.setBrush(bg)
        p.drawRoundedRect(r, 13, 13)
        # 标题
        f = self.font()
        f.setPointSizeF(9.4)
        f.setBold(True)
        p.setFont(f)
        p.setPen(QColor(226, 232, 244) if self._dark else QColor(38, 42, 52))
        p.drawText(QRectF(16, 10, 270, 22), Qt.AlignLeft | Qt.AlignVCenter,
                   "菜单项按住上下拖，就能换位置")
        # 副标题
        f2 = self.font()
        f2.setPointSizeF(8.2)
        f2.setBold(False)
        p.setFont(f2)
        p.setPen(QColor(146, 154, 170) if self._dark else QColor(120, 118, 132))
        p.drawText(QRectF(16, 31, 270, 18), Qt.AlignLeft | Qt.AlignVCenter,
                   "拖到哪一项上，就和它换个位置")
        # 演示：左边一条迷你菜单（三项），中间那项上下挪
        cyc = self._t % 1.5
        if cyc < 0.9:
            k = 0.5 - 0.5 * math.cos(math.pi * min(1.0, cyc / 0.9))
        elif cyc < 1.15:
            k = 1.0
        else:
            k = 1.0 - (0.5 - 0.5 * math.cos(math.pi * min(1.0, (cyc - 1.15) / 0.35)))
        top_y, mid_y, gap = 52.0, 78.0, 26.0
        x0, bw, bh = 20.0, 96.0, 18.0
        move_y = mid_y - (mid_y - top_y) * k           # 被拖的那项
        other_y = top_y + (mid_y - top_y) * k          # 让位的那项
        p.setPen(Qt.NoPen)
        # 让位项
        p.setBrush(QColor(96, 102, 116, 120) if self._dark else QColor(196, 196, 206, 150))
        p.drawRoundedRect(QRectF(x0, other_y, bw, bh), 5, 5)
        # 第三项
        p.drawRoundedRect(QRectF(x0, top_y + gap * 2, bw, bh), 5, 5)
        # 被拖项：蓝 + 光（拿起来的时候往右挪一点、下面落个影子）
        c = QColor(122, 172, 255)
        lift = 5.0 * (k if k > 0.02 else 0.0)
        mx = x0 + lift
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(0, 0, 0, 70) if self._dark else QColor(90, 90, 110, 60))
        p.drawRoundedRect(QRectF(mx + 1, move_y + 4, bw, bh), 5, 5)
        g = QRadialGradient(QPointF(mx + bw / 2, move_y + bh / 2), bw * 0.72)
        g.setColorAt(0.0, QColor(c.red(), c.green(), c.blue(), 85))
        g.setColorAt(1.0, QColor(c.red(), c.green(), c.blue(), 0))
        p.setBrush(QBrush(g))
        p.drawRoundedRect(QRectF(mx - 10, move_y - 10, bw + 20, bh + 20), 8, 8)
        p.setBrush(QColor(70, 118, 214) if self._dark else QColor(96, 148, 236))
        p.drawRoundedRect(QRectF(mx, move_y, bw, bh), 5, 5)
        p.setPen(QPen(QColor(255, 255, 255, 210), 1.6))
        p.drawLine(QPointF(mx + 8, move_y + bh / 2), QPointF(mx + bw - 8, move_y + bh / 2))
        p.setPen(Qt.NoPen)
        # 指针：贴在拖动项右边缘，跟着上下走
        px, py = mx + bw - 4, move_y + bh - 2
        p.setBrush(QColor(255, 255, 255) if self._dark else QColor(30, 32, 40))
        p.setPen(QPen(QColor(20, 22, 28) if self._dark else QColor(255, 255, 255), 1.4))
        ptr = QPolygonF([QPointF(px, py), QPointF(px + 11, py + 6),
                         QPointF(px + 5, py + 8), QPointF(px + 3, py + 14)])
        p.drawPolygon(ptr)
        # 上升下降的两颗小箭头
        p.setPen(QPen(QColor(122, 172, 255, 190), 1.8, Qt.SolidLine, Qt.RoundCap))
        ar_x = x0 + bw + 16
        for d in (-1, 1):
            yy = move_y + bh / 2 + d * 9
            p.drawLine(QPointF(ar_x, yy), QPointF(ar_x, yy - d * 6))
            p.drawLine(QPointF(ar_x - 3, yy - d * 3), QPointF(ar_x, yy - d * 6))
            p.drawLine(QPointF(ar_x + 3, yy - d * 3), QPointF(ar_x, yy - d * 6))
        p.end()


class WheelHint(QWidget):
    """鼠标在她身上停半秒就冒出来的小提示：左边一只鼠标（滚轮在转），
    右边那个「人物」跟着一胀一缩，配一句「前推变大、后滚变小」。
    播三轮自动淡出，点一下也能关。"""

    _W, _H = 300, 126
    PERIOD = 2.2               # 一轮胀缩多长（秒）

    def __init__(self):
        super().__init__(None)
        self.setWindowFlags(Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool
                            | Qt.WindowDoesNotAcceptFocus)
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WA_ShowWithoutActivating, True)
        self.setCursor(Qt.PointingHandCursor)
        self.setToolTip(TR("鼠标停在她身上，滚轮往前推＝变大，往回滚＝变小"))
        self.setFixedSize(self._W, self._H)
        self.setWindowTitle(TR("缩放提示"))
        self._dark = sys_is_dark()
        self._t = 0.0
        self._cycle = 0
        self._tm = QTimer(self)
        self._tm.setInterval(40)
        self._tm.timeout.connect(self._tick)
        self._fade_anim = None
        self._shown_at = 0.0

    def start(self):
        self._t = 0.0
        self._cycle = 0
        self._fade_anim = None
        self.setWindowOpacity(1.0)
        self._tm.start()
        self.show()
        self.raise_()

    def _tick(self):
        self._t += 0.033
        if int(self._t / self.PERIOD) >= 3:      # 三轮够看明白了
            self._dismiss()
            return
        self.update()

    def _dismiss(self):
        if self._tm.isActive():
            self._tm.stop()
        if self._fade_anim is not None:
            return
        self._fade_anim = QPropertyAnimation(self, b"windowOpacity", self)
        self._fade_anim.setDuration(300)
        self._fade_anim.setStartValue(max(0.05, self.windowOpacity()))
        self._fade_anim.setEndValue(0.0)
        self._fade_anim.finished.connect(self.close)
        self._fade_anim.start()

    def mousePressEvent(self, _e):
        self._dismiss()

    # ---- 画 ----
    def paintEvent(self, _e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing, True)
        dark = self._dark
        r = QRectF(self.rect()).adjusted(1.5, 1.5, -1.5, -1.5)
        p.setPen(QPen(QColor(122, 172, 255, 200), 1.6))
        p.setBrush(QColor(24, 27, 34, 246) if dark else QColor(252, 252, 255, 248))
        p.drawRoundedRect(r, 13, 13)

        f = self.font()
        f.setPointSizeF(9.4)
        f.setBold(True)
        p.setFont(f)
        p.setPen(QColor(226, 232, 244) if dark else QColor(38, 42, 52))
        p.drawText(QRectF(16, 10, 268, 22), Qt.AlignLeft | Qt.AlignVCenter,
                   "滚轮能把她放大 / 缩小")

        f2 = self.font()
        f2.setPointSizeF(8.2)
        f2.setBold(False)
        p.setFont(f2)
        p.setPen(QColor(146, 154, 170) if dark else QColor(120, 118, 132))
        p.drawText(QRectF(16, 31, 268, 18), Qt.AlignLeft | Qt.AlignVCenter,
                   "鼠标停在她身上：前推变大，往回滚变小")

        # 大圆胀缩：0→1→0
        k = 0.5 - 0.5 * math.cos(math.tau * (self._t % self.PERIOD) / self.PERIOD)
        acc = QColor(122, 172, 255)

        # 左边：鼠标 + 转着的滚轮 + 上下小箭头
        mx, my, mw, mh = 34.0, 58.0, 24.0, 40.0
        p.setPen(QPen(QColor(196, 204, 220) if dark else QColor(120, 124, 138), 1.5))
        p.setBrush(QColor(46, 50, 60) if dark else QColor(236, 238, 244))
        p.drawRoundedRect(QRectF(mx, my, mw, mh), 10, 10)
        p.drawLine(QPointF(mx + mw / 2, my + 3), QPointF(mx + mw / 2, my + 12))
        # 滚轮：跟着胀缩上下滚
        wy = my + 16 - 4.0 * (k - 0.5) * 2
        p.setPen(Qt.NoPen)
        p.setBrush(acc)
        p.drawRoundedRect(QRectF(mx + mw / 2 - 3, wy, 6, 9), 3, 3)
        # 上下箭头（往上亮一点＝变大）
        p.setPen(QPen(QColor(122, 172, 255, int(120 + 120 * k)), 1.8, Qt.SolidLine, Qt.RoundCap))
        ax = mx + mw + 8
        up_a = int(120 + 130 * k)
        p.setPen(QPen(QColor(122, 222, 168, up_a), 1.8, Qt.SolidLine, Qt.RoundCap))
        p.drawLine(QPointF(ax, my + 8), QPointF(ax, my - 4))
        p.drawLine(QPointF(ax - 3, my - 1), QPointF(ax, my - 4))
        p.drawLine(QPointF(ax + 3, my - 1), QPointF(ax, my - 4))
        p.setPen(QPen(QColor(150, 158, 172, int(120 + 100 * (1 - k))), 1.8, Qt.SolidLine, Qt.RoundCap))
        p.drawLine(QPointF(ax, my + mh - 6), QPointF(ax, my + mh + 6))
        p.drawLine(QPointF(ax - 3, my + mh + 3), QPointF(ax, my + mh + 6))
        p.drawLine(QPointF(ax + 3, my + mh + 3), QPointF(ax, my + mh + 6))

        # 右边：那个「人物」跟着胀缩
        cx, cy = 205.0, 88.0
        s = 0.70 + 0.58 * k
        bw, bh = 44.0 * s, 60.0 * s
        g = QRadialGradient(QPointF(cx, cy), max(bw, bh) * 1.1)
        g.setColorAt(0.0, QColor(acc.red(), acc.green(), acc.blue(), 70))
        g.setColorAt(1.0, QColor(acc.red(), acc.green(), acc.blue(), 0))
        p.setPen(Qt.NoPen)
        p.setBrush(QBrush(g))
        p.drawEllipse(QPointF(cx, cy), max(bw, bh) * 1.1, max(bw, bh) * 1.1)
        p.setPen(QPen(acc, 1.6))
        p.setBrush(QColor(58, 78, 118) if dark else QColor(219, 232, 255))
        p.drawRoundedRect(QRectF(cx - bw / 2, cy - bh / 2, bw, bh), 7, 7)
        # 一点点小人和帽子，看着像「她」
        p.setPen(QPen(QColor(226, 236, 252) if dark else QColor(90, 110, 150), 1.4))
        p.setBrush(QColor(226, 236, 252) if dark else QColor(90, 110, 150))
        head_r = max(3.0, bw * 0.17)
        p.drawEllipse(QPointF(cx, cy - bh * 0.24), head_r, head_r)
        p.drawEllipse(QPointF(cx, cy + bh * 0.14), bw * 0.27, bh * 0.20)
        p.drawRoundedRect(QRectF(cx - bw * 0.20, cy + bh * 0.30, bw * 0.40, bh * 0.16), 3, 3)
        # 百分比：挪到右上角，不压在那个小人身上
        f3 = self.font()
        f3.setPointSizeF(8.0)
        f3.setBold(True)
        p.setFont(f3)
        p.setPen(QColor(150, 196, 255) if dark else QColor(46, 96, 196))
        p.drawText(QRectF(self._W - 74, 31, 56, 18), Qt.AlignRight | Qt.AlignVCenter,
                   "%d%%" % int(round(s * 100)))
        # 胀缩两边的双向箭头
        p.setPen(QPen(QColor(122, 172, 255, 150), 1.5, Qt.SolidLine, Qt.RoundCap))
        for dx in (-1, 1):
            x0 = cx + dx * (bw / 2 + 8)
            x1 = cx + dx * (bw / 2 + 20)
            p.drawLine(QPointF(x0, cy), QPointF(x1, cy))
            p.drawLine(QPointF(x0, cy), QPointF(x0 + dx * 4, cy - 3))
            p.drawLine(QPointF(x0, cy), QPointF(x0 + dx * 4, cy + 3))
        p.end()


class PickBar(QWidget):
    """一行三栏之一：◁ 标题 名字 ▷。
    - 能切（本栏算"在用"、而且不止一个候选）时画彩色箭头和亮字
    - 断开/用不上时整栏发灰，箭头不画（唯一一个候选也不画箭头）
    """

    changed = Signal(str)
    body = Signal(str)          # 点中间那块（不是箭头）：拿来做"点云栏就填 Key"
    _H = 26

    def __init__(self, title="", width=160, parent=None):
        super().__init__(parent)
        self.title = title
        self.items = []          # [(key, label)]
        self.key = ""
        self.active = True       # 彩色 = 这一栏通着（本地加载着 / 云端有 Key 有网）
        self.answering = True    # 跑马灯 = 现在真正在答话的这一路
        self.usable = True       # 箭头能不能点（灰色 + 没连上时不给点）
        self.allow_body = False  # 断开时点中间能不能点（云栏用：点一下就去填 Key）
        self.body_tip = ""       # 点中间那块的提示，跟着栏的意思变
        self._w = int(width)
        self._phase = 0.0        # 跑马灯转到的角度（0~1），只有 active 时才转
        self._tm = QTimer(self)
        self._tm.setInterval(40)
        self._tm.timeout.connect(self._tick_marquee)
        self.setFixedHeight(self._H)
        self.setMinimumWidth(self._w)
        self.setMaximumWidth(self._w)
        self.setCursor(Qt.PointingHandCursor)
        self.setAttribute(Qt.WA_TransparentForMouseEvents, False)
        self.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Fixed)

    def set_items(self, items, key="", active=True, usable=None, answering=None):
        self.items = list(items or [])
        self.active = bool(active)
        self.usable = bool(active if usable is None else usable)
        self.answering = bool(self.active if answering is None else answering)
        keys = [k for k, _l in self.items]
        self.key = key if key in keys else (keys[0] if keys else "")
        self._refresh_tip()
        self._sync_marquee()
        self.update()

    def _sync_marquee(self):
        """只有"现在在答话"的那一路转跑马灯，其它栏不白烧 CPU"""
        want = bool(self.answering)
        if want and not self._tm.isActive():
            self._phase = 0.0
            self._tm.start()
        elif not want and self._tm.isActive():
            self._tm.stop()
            self._phase = 0.0

    def _tick_marquee(self):
        self._phase = (self._phase + 0.018) % 1.0
        self.update()

    def _label(self):
        for k, l in self.items:
            if k == self.key:
                return l
        return TR("无") if not self.items else ""

    def _text(self):
        lab = self._label()
        if not lab:
            return self.title + TR("：无")
        return lab if lab.startswith(self.title) else (self.title + " " + lab)

    def _refresh_tip(self):
        if len(self.items) <= 1:
            tip = TR("%s：%s\n只有一个，没得选") % (self.title, self._label() or TR("无"))
        else:
            tip = TR("%s：%s（点 ◁ ▷ 换，共 %d 个）") % (self.title, self._label(), len(self.items))
        if not self.active:
            tip += (TR("\n这一路现在没在用（点这一栏切过去）") if self.usable
                    else TR("\n这一栏现在是断的（本地没加载 / 云端没网或没填 Key）"))
        elif not self.answering:
            tip += TR("\n这一路没通（没加载 / 没网）")
        if self.allow_body:
            tip += "\n" + TR(self.body_tip or "点这一栏：填 / 换云端 Key")
        self.setToolTip(tip)

    def paintEvent(self, _e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing, True)
        r = QRectF(self.rect()).adjusted(0.5, 1.5, -0.5, -1.5)
        # 底：
        p.setPen(QPen(QColor(58, 61, 66) if self.active else QColor(48, 50, 54), 1))
        p.setBrush(QColor(42, 44, 48) if (self.active or self.usable) else QColor(34, 36, 39))
        p.drawRoundedRect(r, 8, 8)
        # 灰着也能点的一栏：鼠标上来给一圈淡蓝，别让人以为是一块死板子
        if (self.allow_body or (self.usable and not self.active)) and self.underMouse():
            p.setBrush(Qt.NoBrush)
            p.setPen(QPen(QColor(110, 165, 240, 120), 1.2))
            p.drawRoundedRect(r.adjusted(0.6, 0.6, -0.6, -0.6), 8, 8)

        arrow = bool(self.items) and len(self.items) > 1 and self.usable
        col = (QColor(122, 172, 255) if self.active
               else (QColor(132, 138, 150) if self.usable else QColor(106, 111, 120)))
        p.setPen(Qt.NoPen)
        p.setBrush(col)
        w = self.width()
        cy = r.center().y()
        if arrow:
            # 左右三角
            p.drawPolygon(QPolygonF([QPointF(9, cy - 4.5), QPointF(9, cy + 4.5), QPointF(4, cy)]))
            p.drawPolygon(QPolygonF([QPointF(w - 9, cy - 4.5), QPointF(w - 9, cy + 4.5), QPointF(w - 4, cy)]))

        f = p.font()
        f.setPointSizeF(8.4)
        f.setBold(self.active)
        p.setFont(f)
        p.setPen(QPen(col))
        pad = 14 if arrow else 8
        tr = QRectF(r.x() + pad, r.y(), r.width() - 2 * pad, r.height())
        fm = p.fontMetrics()
        txt = fm.elidedText(self._text(), Qt.ElideMiddle, int(tr.width()))
        p.drawText(tr, Qt.AlignCenter, txt)

        # 正在答话的这一路：边框跑马灯（一圈绕着的亮光）
        if self.answering:
            c = r.center()
            ang = self._phase * 360.0
            g = QConicalGradient(c, -ang)          # 亮头逆时针绕
            g.setColorAt(0.00, QColor(150, 200, 255, 245))
            g.setColorAt(0.10, QColor(122, 172, 255, 170))
            g.setColorAt(0.22, QColor(122, 172, 255, 0))
            g.setColorAt(0.76, QColor(122, 172, 255, 0))
            g.setColorAt(0.90, QColor(170, 215, 255, 190))
            g.setColorAt(1.00, QColor(150, 200, 255, 245))
            # 先铺一层宽的柔光，再压一条细亮线，远看更明显
            p.save()
            p.setOpacity(0.34)
            pen = QPen(QBrush(g), 5.2)
            pen.setCapStyle(Qt.RoundCap)
            p.setPen(pen)
            p.setBrush(Qt.NoBrush)
            p.drawRoundedRect(r.adjusted(0.6, 0.6, -0.6, -0.6), 8, 8)
            p.restore()
            pen = QPen(QBrush(g), 2.1)
            pen.setCapStyle(Qt.RoundCap)
            p.setPen(pen)
            p.setBrush(Qt.NoBrush)
            p.drawRoundedRect(r.adjusted(0.4, 0.4, -0.4, -0.4), 8, 8)
        p.end()

    def _step(self, d):
        keys = [k for k, _l in self.items]
        if len(keys) <= 1 or not self.usable:
            return
        i = keys.index(self.key) if self.key in keys else 0
        nk = keys[(i + d) % len(keys)]
        if nk == self.key:
            return
        self.key = nk
        self._refresh_tip()
        self.update()
        try:
            self.changed.emit(nk)
        except Exception:
            pass

    def wheelEvent(self, e):
        self._step(1 if e.angleDelta().y() < 0 else -1)
        e.accept()

    def enterEvent(self, e):
        self.update()
        super().enterEvent(e)

    def leaveEvent(self, e):
        self.update()
        super().leaveEvent(e)

    def mousePressEvent(self, e):
        pos = e.position().toPoint()
        if len(self.items) > 1 and self.usable:
            if pos.x() <= 16:
                self._step(-1)
                return
            if pos.x() >= self.width() - 16:
                self._step(1)
                return
        if self.allow_body or self.usable:
            try:
                self.body.emit(self.key)
            except Exception:
                pass
            return
        return super().mousePressEvent(e)


class NetSwitch(QWidget):
    """底栏「云模块」旁边那颗小开关：一格小灯 + 两个字。

    关着的时候点第一下只是「上膛」（灯变琥珀、字变「再点一下」），再点一次才真的开——
    联网等于往外发东西，别一碰就开。开着的时候点一下就关（关是安全方向，不用确认）。"""

    clicked = Signal()
    _H = 26

    def __init__(self, parent=None, width=92):
        super().__init__(parent)
        self._on = False
        self._armed = False
        self._phase = 0.0
        self._w = int(width)
        self.setFixedHeight(self._H)
        self.setMinimumWidth(self._w)
        self.setMaximumWidth(self._w)
        self.setCursor(Qt.PointingHandCursor)
        self.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Fixed)
        self._tm = QTimer(self)
        self._tm.setInterval(40)
        self._tm.timeout.connect(self._tick)
        self._off_tm = QTimer(self)
        self._off_tm.setSingleShot(True)
        self._off_tm.timeout.connect(self.disarm)
        self._refresh_tip()

    # ---- 状态 ----
    def is_on(self):
        return bool(self._on)

    def is_armed(self):
        return bool(self._armed)

    def set_on(self, on):
        on = bool(on)
        if on == self._on:
            return
        self._on = on
        if on:
            self.disarm()
        self._refresh_tip()
        self.update()

    def arm(self, sec=3.0):
        """上膛：等着点第二下。3 秒不点就自己熄掉，免得一直亮着"""
        if self._on:
            return
        self._armed = True
        self._off_tm.start(int(max(1.0, sec) * 1000))
        if not self._tm.isActive():
            self._tm.start()
        self._refresh_tip()
        self.update()

    def disarm(self):
        if not self._armed:
            return
        self._armed = False
        self._off_tm.stop()
        self._tm.stop()
        self._refresh_tip()
        self.update()

    def _tick(self):
        self._phase = (self._phase + 0.03) % 1.0
        self.update()

    def _refresh_tip(self):
        if self._on:
            tip = "现在：联网（云端、在线语音都能用）\n点一下 = 断网，全部走本地"
        else:
            tip = "现在：断网（一个包都不往外发）\n点一下 = 准备打开联网（还要再点一下才生效）"
        if self._armed:
            tip = "再点一下 = 打开联网（3 秒内不点就取消）"
        self.setToolTip(tip)

    def paintEvent(self, _e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing, True)
        r = QRectF(self.rect()).adjusted(0.5, 1.5, -0.5, -1.5)
        k = 0.5 + 0.5 * math.sin(self._phase * math.tau)
        if self._armed:
            bord = QColor(240, 182, 100, 235)
            bgc = QColor(54, 47, 36)
        elif self._on:
            bord = QColor(96, 178, 132, 220)
            bgc = QColor(35, 47, 42)
        else:
            bord = QColor(60, 63, 68)
            bgc = QColor(34, 36, 39)
        p.setPen(QPen(bord, 1.2))
        p.setBrush(bgc)
        p.drawRoundedRect(r, 8, 8)
        if not self._on and not self._armed and self.underMouse():
            p.setPen(QPen(QColor(110, 165, 240, 110), 1.2))
            p.setBrush(Qt.NoBrush)
            p.drawRoundedRect(r.adjusted(0.6, 0.6, -0.6, -0.6), 8, 8)

        cy = r.center().y()
        lx = r.left() + 13.0
        if self._on:
            lamp = QColor(96, 214, 148)
        elif self._armed:
            lamp = QColor(255, 196, 104, int(150 + 100 * k))
        else:
            lamp = QColor(126, 92, 92)
        if self._on or self._armed:
            g = QRadialGradient(QPointF(lx, cy), 13.0)
            g.setColorAt(0.0, QColor(lamp.red(), lamp.green(), lamp.blue(), 110))
            g.setColorAt(1.0, QColor(lamp.red(), lamp.green(), lamp.blue(), 0))
            p.setPen(Qt.NoPen)
            p.setBrush(QBrush(g))
            p.drawEllipse(QPointF(lx, cy), 13.0, 13.0)
        p.setPen(Qt.NoPen)
        p.setBrush(lamp)
        p.drawEllipse(QPointF(lx, cy), 4.3, 4.3)

        f = p.font()
        f.setPointSizeF(8.4)
        f.setBold(self._on or self._armed)
        p.setFont(f)
        p.setPen(QColor(214, 240, 226) if self._on else
                 (QColor(255, 224, 176) if self._armed else QColor(196, 148, 148)))
        tr = QRectF(lx + 9.0, r.top(), r.right() - lx - 12.0, r.height())
        fm = p.fontMetrics()
        txt = TR("再点一下") if self._armed else (TR("联网") if self._on else TR("断网"))
        p.drawText(tr, Qt.AlignLeft | Qt.AlignVCenter,
                   fm.elidedText(txt, Qt.ElideRight, int(tr.width())))
        if self._armed:
            p.setPen(QPen(QColor(255, 200, 120, int(80 + 130 * k)), 1.6))
            p.setBrush(Qt.NoBrush)
            p.drawRoundedRect(r.adjusted(0.7, 0.7, -0.7, -0.7), 8, 8)
        p.end()

    def enterEvent(self, e):
        self.update()
        super().enterEvent(e)

    def leaveEvent(self, e):
        self.update()
        super().leaveEvent(e)

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton:
            try:
                self.clicked.emit()
            except Exception:
                pass
            e.accept()
            return
        super().mousePressEvent(e)


def dlg_flags():
    """聊天窗 / 各种面板统一用这个：带最小化 + 最大化按钮。
    Qt.Dialog 在 Windows 上只给一个 ✕，所以才要显式申请那两个按钮。"""
    return (Qt.Window | Qt.WindowTitleHint | Qt.WindowSystemMenuHint
            | Qt.WindowMinimizeButtonHint | Qt.WindowMaximizeButtonHint
            | Qt.WindowCloseButtonHint)


class AskDialog(QDialog):
    """常驻聊天窗：历史一直留着，回车连发；Esc / 关闭只是收起来，内容不会丢"""

    submitted = Signal(str)
    model_pick = Signal(str)     # 聊天框里换大模型：本地/云端
    engine_pick = Signal(str)    # 开关要切到哪边：local / ollama
    engine_alloff = Signal()     # 开关右键：两个本地模型都关
    cloud_key = Signal()         # 点「云端」那一栏：进填 Key 的界面
    net_set = Signal(bool)       # 底栏那颗「联网」：再点一下才真的发出这个信号
    model_open = Signal(str)     # 点本地 / OLLAMA 栏的模型名：直接把这个模型打开（加载进来）
    hidden = Signal()            # 收起来了（关掉 / 隐藏），让人物右边那颗图标重新转跑马灯

    def hideEvent(self, e):
        super().hideEvent(e)
        try:
            self.hidden.emit()
        except Exception:
            pass

    def _abort_shrink(self):
        """半路又要打开：把缩回动画掐掉，尺寸和透明都恢复原样"""
        try:
            a = self._shrink_anim
            if a is not None and str(a.state()).endswith("Running"):
                a.stop()
        except Exception:
            pass
        if getattr(self, "_shrinking", False):
            self._shrinking = False
            try:
                self.setMinimumSize(760, 560)
                self.setMaximumSize(16777215, 16777215)
                self.setWindowOpacity(1.0)
            except Exception:
                pass

    def hide(self):
        """收起来：整块一边缩一边淡，缩成人物头上那颗图标里的一个小点，然后才真收"""
        if getattr(self, "_shrinking", False):
            return
        if not self.isVisible():
            return super().hide()
        pet = self.parent()
        orb = None
        try:
            orb = pet._orb_center_global()
        except Exception:
            orb = None
        if orb is None:
            return super().hide()
        end = QRect(self.geometry())
        minw, minh = self.minimumWidth(), self.minimumHeight()
        try:                                   # 先把原位记进配置：动画会把窗口缩没
            pet._remember_chat_geom()
        except Exception:
            pass
        try:                                   # 展开动画还没走完就收：停掉它
            g = getattr(pet, "_chat_grow", None)
            if g is not None and str(g.state()).endswith("Running"):
                g.stop()
        except Exception:
            pass
        try:
            op0 = float(self.windowOpacity())
        except Exception:
            op0 = 1.0
        start = QRect(0, 0, 150, 112)
        start.moveCenter(QPoint(int(orb.x()), int(orb.y())))
        self._shrinking = True
        try:
            self.setMinimumSize(120, 90)
            self.setMaximumSize(16777215, 16777215)
        except Exception:
            pass
        a = QVariantAnimation(self)
        a.setDuration(210 if op0 > 0.6 else 150)
        a.setStartValue(0.0)
        a.setEndValue(1.0)
        a.setEasingCurve(QEasingCurve.InCubic)

        def _step(v):
            try:
                k = float(v)                   # 0 → 1 越缩越快，像被吸进去
                w = int(end.width() + (start.width() - end.width()) * k)
                h = int(end.height() + (start.height() - end.height()) * k)
                x = int(end.x() + (start.x() - end.x()) * k)
                y = int(end.y() + (start.y() - end.y()) * k)
                self.setFixedSize(max(120, w), max(90, h))
                self.move(x, y)
                self.setWindowOpacity(max(0.0, min(1.0, op0 * (1.0 - k))))
            except Exception:
                pass

        def _done():
            self._shrinking = False
            try:
                QDialog.hide(self)
            except Exception:
                pass
            try:                               # 先把尺寸限制放开，再放回原位（顺序反了会被夹住）
                self.setMaximumSize(16777215, 16777215)
                self.setMinimumSize(minw, minh)
                self.setGeometry(end)          # 缩回用的坐标别留给下次
                self.setWindowOpacity(1.0)
            except Exception:
                pass

        try:
            a.valueChanged.connect(_step)
            a.finished.connect(_done)
            self._shrink_anim = a
            a.start()
        except Exception:
            self._shrinking = False
            try:
                super().hide()
            except Exception:
                pass

    def __init__(self, parent, name="MOCO"):
        super().__init__(parent)
        self.setWindowFlags(dlg_flags())      # 最小化 + 最大化 + 关闭
        self.name = name
        self.setWindowTitle(TR("跟%s聊天") % name)
        self.setModal(False)
        self._shrinking = False            # 正在往图标里缩
        self._shrink_anim = None
        self.setMinimumSize(760, 560)      # 紧凑尺寸：别占半个屏幕
        lay = QVBoxLayout(self)
        lay.setContentsMargins(14, 12, 14, 12)
        lay.setSpacing(8)

        self.view = QTextEdit()
        try:
            self.view.document().setMaximumBlockCount(800)   # 聊天记录别无限堆，内存不再往上长
        except Exception:
            pass
        self.view.setReadOnly(True)
        self.view.setStyleSheet("QTextEdit{font-size:15px;padding:8px;}")
        lay.addWidget(self.view, 1)

        self.ed = QPlainTextEdit()
        self.ed.setPlaceholderText(TR("想说什么就打字…（回车发送，Shift+回车换行）"))
        self.ed.setFixedHeight(66)
        self.ed.setStyleSheet("QPlainTextEdit{font-size:16px;padding:6px;}")
        self.ed.setFocusPolicy(Qt.StrongFocus)
        self.ed.installEventFilter(self)     # 回车在输入框里就得拦住，不然它只会换行
        lay.addWidget(self.ed)

        row = QHBoxLayout()
        # 底栏：◁ 本地模型 ▷  三联滑块  ◁ OLLAMA模型 ▷  ◁ 云模型 ▷  发送
        # 每条栏自己就是开关：点名字 = 开/关这一路（联网开关在右键菜单里）
        self.b_local = PickBar(TR("本地"), width=152, parent=self)
        self.b_ollama = PickBar("OLLAMA", width=152, parent=self)
        self.b_cloud = PickBar(TR("云端"), width=186, parent=self)
        self.b_net = NetSwitch(self, width=92)   # 里面的「联网」二字自己走 TR      # 云模块旁边：「联网」小开关（点两下才开）
        self.slider = EngineSlider(self)
        self.b_net.clicked.connect(self._net_click)

        self.slider.engine_switch.connect(lambda s: self.engine_pick.emit(s))
        self.slider.engine_off.connect(lambda: self.engine_alloff.emit())
        self.b_local.changed.connect(lambda k: self.model_pick.emit(k))
        self.b_ollama.changed.connect(lambda k: self.model_pick.emit(k))
        self.b_cloud.changed.connect(lambda k: self.model_pick.emit(k))
        self.b_cloud.allow_body = True                    # 云栏断开也点得进去
        self.b_cloud.body.connect(self._cloud_body)
        self.b_cloud.body_tip = "点这一栏：点开/点关云端（没 Key 才去填）"
        self.b_cloud.setToolTip(TR("点这一栏：点开/点关云端（没 Key 才去填）"))
        # 本地 / OLLAMA 栏：点模型名 = 开关这一路（开着就关掉清显存，关着就打开并加载）
        for bar, tip in ((self.b_local, "点这一栏：关着就打开这个本地模型，开着就关掉清显存"),
                         (self.b_ollama, "点这一栏：关着就打开这个 OLLAMA 模型，开着就关掉清显存")):
            bar.allow_body = True
            bar.body_tip = tip
            bar.body.connect(lambda _k, b=bar: self.model_open.emit(b.key))
            bar._refresh_tip()

        for w in (self.b_local, self.slider, self.b_ollama, self.b_cloud, self.b_net):
            row.addWidget(w)
            row.addSpacing(8)
        row.addStretch(1)
        b_send = QPushButton(TR("发送"))
        self.b_send = b_send
        b_send.setMinimumWidth(94)
        b_send.setStyleSheet("QPushButton{padding:6px 18px;font-size:14px;}")
        b_send.clicked.connect(self._send)
        row.addWidget(b_send)
        lay.addLayout(row)

        self._all_items = []
        self._cur_key = ""
        self._engine = "local"
        self._net = True
        self._has_key = False

        # 正在想事情：聊天的消息区四周绕一圈跑马灯（只在真的等回答时转）
        self._think = False
        self._think_phase = 0.0
        self._think_tm = QTimer(self)
        self._think_tm.setInterval(40)
        self._think_tm.timeout.connect(self._tick_think)

        self._center()
        self.ed.setFocus()

    def retranslate(self):
        """切语言后：标题 / 输入提示 / 底栏名字 / 发送按钮 一起换"""
        try:
            self.setWindowTitle(TR("跟%s聊天") % self.name)
            self.ed.setPlaceholderText(TR("想说什么就打字…（回车发送，Shift+回车换行）"))
            self.b_local.title = TR("本地")
            self.b_cloud.title = TR("云端")
            self.b_send.setText(TR("发送"))
            for bar in (self.b_local, self.b_ollama, self.b_cloud):
                try:
                    bar._refresh_tip()
                except Exception:
                    pass
        except Exception:
            pass

    # ---------- 思考中：聊天框跑马灯 ----------
    def set_thinking(self, on=True):
        """AI 在想 → 消息区四周转一圈流光；答完 / 出错 → 灭掉"""
        on = bool(on)
        if on == self._think and (not on or self._think_tm.isActive()):
            return
        self._think = on
        if on:
            if self.isVisible() and not self._think_tm.isActive():
                self._think_phase = 0.0
                self._think_tm.start()
        else:
            self._think_tm.stop()
            self._think_phase = 0.0
        self.update()

    def is_thinking(self):
        return bool(self._think)

    def _tick_think(self):
        if not self.isVisible() or not self._think:
            self._think_tm.stop()
            return
        self._think_phase = (self._think_phase + 0.016) % 1.0
        self.update()

    def showEvent(self, e):
        super().showEvent(e)
        if self._think and not self._think_tm.isActive():
            self._think_tm.start()

    def paintEvent(self, e):
        super().paintEvent(e)
        if not self._think:
            return
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing, True)
        try:
            v = self.view.geometry()
        except Exception:
            p.end()
            return
        ring = QRectF(v).adjusted(-5.5, -5.5, 4.5, 4.5)
        # 底子：一圈很淡的冷色，扫过之后也知道"这儿在等"
        p.setBrush(Qt.NoBrush)
        p.setPen(QPen(QColor(88, 156, 230, 58), 1.6))
        p.drawRoundedRect(ring, 9, 9)
        c = ring.center()
        g = QConicalGradient(c, -(self._think_phase * 360.0))
        g.setColorAt(0.00, QColor(206, 236, 255, 250))
        g.setColorAt(0.10, QColor(122, 186, 255, 175))
        g.setColorAt(0.24, QColor(110, 160, 250, 0))
        g.setColorAt(0.76, QColor(110, 160, 250, 0))
        g.setColorAt(0.90, QColor(150, 205, 255, 170))
        g.setColorAt(1.00, QColor(206, 236, 255, 250))
        p.save()
        p.setOpacity(0.32)
        pen = QPen(QBrush(g), 6.0)
        pen.setCapStyle(Qt.RoundCap)
        p.setPen(pen)
        p.drawRoundedRect(ring.adjusted(0.8, 0.8, -0.8, -0.8), 9, 9)
        p.restore()
        pen = QPen(QBrush(g), 2.2)
        pen.setCapStyle(Qt.RoundCap)
        p.setPen(pen)
        p.drawRoundedRect(ring.adjusted(0.5, 0.5, -0.5, -0.5), 9, 9)
        p.end()

    # ---------- 底栏三栏 ----------
    def _net_click(self):
        """底栏「联网」：关着点第一下只上膛，第二下才真的开；开着点一下就关"""
        if self.b_net.is_on():
            self.b_net.disarm()
            self.net_set.emit(False)
            return
        if not self.b_net.is_armed():
            self.b_net.arm(3.0)                  # 第一下：灯变琥珀、字变「再点一下」
            return
        self.b_net.disarm()
        self.net_set.emit(True)                  # 第二下：真的开

    def nudge_net(self, sec=6.0):
        """没网却点了云端：不弹框，直接把「联网」开关点着等第二下"""
        if self.b_net.is_on():
            return False
        self.b_net.arm(sec)
        return True

    def _cloud_body(self):
        """点云栏名字：已经填过 Key 就直接把云端点亮（切过去用），没 Key 才弹填 Key 的窗"""
        k = self.b_cloud.key or ""
        model = k.split(":", 1)[1] if ":" in k else "glm-4-flash"
        if getattr(self, "_has_key", False):
            self.model_open.emit("cloud:" + model)
        else:
            self.cloud_key.emit()

    def set_engines(self, engine=None, net=None, cfg=None):
        """哪一栏算"在用"：滑块左边亮本地、右边亮 OLLAMA；云端要联网灯开着且填了 Key"""
        if engine in ("local", "off", "ollama"):
            self._engine = engine
        if net is not None:
            self._net = bool(net)
        c = cfg if isinstance(cfg, dict) else {}
        has_key = bool((c.get("ai_cloud_key") or "").strip())
        self._has_key = has_key          # 点云栏时用：有 Key 直接点亮，没 Key 才去填
        cloud_up = has_key and self._net
        cloud_on = cloud_up and (str(c.get("ai_mode") or "local").strip().lower() == "cloud")
        # 云端和本地能同时活着：彩色 = 这一路通着（本地加载着 / 云端有 Key 又有网）
        # 跑马灯跟着"通着"的那几路转（本地和 OLLAMA 只会有一路，云端可以同时亮）
        try:
            self.b_net.set_on(self._net)
        except Exception:
            pass
        self.b_local.active = self._engine == "local"
        self.b_local.usable = self._engine == "local"
        self.b_local.answering = self.b_local.active
        self.b_ollama.active = self._engine == "ollama"
        self.b_ollama.usable = self._engine == "ollama"
        self.b_ollama.answering = self.b_ollama.active
        # 云端栏：彩色 = 现在真在用它；只是"能用但没开"就保持灰底、点一下才切过去
        self.b_cloud.active = cloud_on
        self.b_cloud.usable = cloud_up
        self.b_cloud.answering = cloud_on
        self.b_cloud.body_tip = ("点这一栏：关掉云端，回到本地" if cloud_on
                                 else ("点这一栏：切到云端（Key 已经填好了）" if cloud_up
                                       else "点这一栏：填 / 换云端 Key"))
        self.b_cloud._refresh_tip()
        self.slider.set_engine(self._engine)
        self._redraw_picks()

    def _redraw_picks(self):
        """按当前缓存重画三栏（彩色=在用，灰色=没在用；没装的模型不进栏，底栏不管安装）"""
        loc, ola, cld = [], [], []
        for key, label, ready in self._all_items:
            if not ready:                       # 未安装的不显示：这排只挑能用的
                continue
            if key.startswith("ollama:"):
                ola.append((key, label.replace("ollama ", "")))
            elif key.startswith("cloud:"):
                cld.append((key, label.replace("云端 ", "")))
            elif key in ("panel:env",):
                continue
            else:
                loc.append((key, label.replace("本地 ", "")))
        cur = self._cur_key
        self.b_local.set_items(loc, cur if not cur.startswith(("ollama:", "cloud:")) else "",
                               self.b_local.active, self.b_local.usable, self.b_local.answering)
        self.b_ollama.set_items(ola, cur if cur.startswith("ollama:") else "",
                                self.b_ollama.active, self.b_ollama.usable,
                                self.b_ollama.answering)
        self.b_cloud.set_items(cld, cur if cur.startswith("cloud:") else "",
                               self.b_cloud.active, self.b_cloud.usable,
                               self.b_cloud.answering)

    def fill_models(self, choices, current=""):
        """底栏三栏的数据源：本地 / OLLAMA / 云端各取自己那撮"""
        self._all_items = [(c[0], c[1], c[2] if len(c) > 2 else True) for c in (choices or [])]
        self._cur_key = current or ""
        self._redraw_picks()

    def append(self, who, text):
        """往历史区加一条"""
        who = (who or "").strip()
        text = (text or "").strip()
        if not text:
            return
        import html as _html
        color = "#4a6fa8" if who == "我" else "#c0577f"
        self.view.append(
            '<div style="margin:6px 0;color:%s;"><b>%s：</b>%s</div>'
            % (color, _html.escape(who), _html.escape(text).replace("\n", "<br>")))
        sb = self.view.verticalScrollBar()
        sb.setValue(sb.maximum())

    def _send(self):
        t = self.ed.toPlainText().strip()
        if not t:
            return
        self.ed.clear()
        self.submitted.emit(t)

    def _center(self):
        """屏幕正中（跟着桌宠所在那块屏）"""
        scr = None
        try:
            p = self.parent()
            if p is not None:
                scr = p.screen()
        except Exception:
            scr = None
        if scr is None:
            scr = QGuiApplication.primaryScreen()
        g = scr.availableGeometry()
        self.resize(760, 560)
        self.move(g.center().x() - self.width() // 2, g.center().y() - self.height() // 2)

    def _screen_rect(self):
        scr = None
        try:
            p = self.parent()
            if p is not None:
                scr = p.screen()
        except Exception:
            scr = None
        if scr is None:
            scr = QGuiApplication.primaryScreen()
        return scr.availableGeometry()

    def showEvent(self, e):
        super().showEvent(e)
        if not getattr(self, "_placed", False):
            self._placed = True
            QTimer.singleShot(0, self._recenter_frame)   # 等标题栏算进去再对一次

    def _recenter_frame(self):
        """按含标题栏的整框居中，视觉上才真正在屏幕中间"""
        try:
            g = self._screen_rect()
            fg = self.frameGeometry()
            self.move(self.x() + (g.center().x() - fg.center().x()),
                      self.y() + (g.center().y() - fg.center().y()))
        except Exception:
            pass

    def keyPressEvent(self, e):
        if e.key() == Qt.Key_Escape:
            self.hide()            # 只收起来，不销毁：记录全留着，下次打开还在
            return
        super().keyPressEvent(e)

    def eventFilter(self, obj, ev):
        if obj is self.ed and ev.type() == QEvent.KeyPress:
            k = ev.key()
            if k in (Qt.Key_Return, Qt.Key_Enter) and not (ev.modifiers() & Qt.ShiftModifier):
                self._send()           # 回车 = 直接发出去，窗口不关
                return True
        return super().eventFilter(obj, ev)

    def text(self):
        return self.ed.toPlainText()


class BindDialog(QDialog):
    def __init__(self, binds, parent=None):
        super().__init__(parent)
        self.setWindowTitle(TR("改键位"))
        self.setMinimumWidth(300)
        lay = QVBoxLayout(self)
        lay.addWidget(QLabel(TR("点一下按钮，再按下你想用的键（Esc 放弃这次录入）。\n"
                              "建议用小键盘数字或 F 键，免得和日常打字抢键。")))
        self.btns = {}
        for act, title in ANIM_NAMES.items():
            if act in ("typing", "angry"):
                continue       # 这两个动作下线了，改键位里也不再列
            b = binds.get(act, {})
            row = QHBoxLayout()
            row.addWidget(QLabel(title))
            row.addStretch(1)
            btn = _KeyButton(int(b.get("vk", 0)), b.get("label", "未绑定"))
            row.addWidget(btn)
            self.btns[act] = btn
            lay.addLayout(row)
        btns = QHBoxLayout()
        ok = QPushButton(TR("保存"))
        cancel = QPushButton(TR("取消"))
        ok.clicked.connect(self.accept)
        cancel.clicked.connect(self.reject)
        btns.addStretch(1)
        btns.addWidget(ok)
        btns.addWidget(cancel)
        lay.addLayout(btns)

    def result_binds(self):
        out = {}
        for act, btn in self.btns.items():
            if btn.vk:
                out[act] = {"vk": btn.vk, "label": btn.label}
        return out


# --------------------------------------------------------------------------- #
# 屏幕区域框选：聊天识别区这类「拖一个框」的操作共用
# --------------------------------------------------------------------------- #
class RegionPicker(QWidget):
    """全屏半透明，拖一个框选识别区域"""

    def __init__(self):
        super().__init__()
        self.setWindowFlags(Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool)
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setCursor(Qt.CrossCursor)
        self.screen = QGuiApplication.screenAt(QCursor.pos()) or QGuiApplication.primaryScreen()
        self.setGeometry(self.screen.geometry())
        self.p1 = None
        self.p2 = None
        self.rect_global = None

    def paintEvent(self, ev):
        p = QPainter(self)
        p.fillRect(self.rect(), QColor(0, 0, 0, 110))
        p.setPen(QColor("#FF8FB1"))
        p.setFont(QFont("Microsoft YaHei", 13))
        p.drawText(self.rect().adjusted(0, 60, 0, 0), Qt.AlignHCenter | Qt.AlignTop,
                   "拖一个框，框住要识别的区域（Esc 取消）")
        if self.p1 and self.p2:
            r = QRectF(self.p1, self.p2).normalized()
            p.setCompositionMode(QPainter.CompositionMode_Clear)
            p.fillRect(r, Qt.transparent)
            p.setCompositionMode(QPainter.CompositionMode_SourceOver)
            p.setPen(QPen(QColor("#FF8FB1"), 2))
            p.setBrush(Qt.NoBrush)
            p.drawRect(r)

    def mousePressEvent(self, e):
        self.p1 = e.position()
        self.p2 = e.position()
        self.update()

    def mouseMoveEvent(self, e):
        if self.p1:
            self.p2 = e.position()
            self.update()

    def mouseReleaseEvent(self, e):
        if self.p1:
            self.p2 = e.position()
            r = QRectF(self.p1, self.p2).normalized().toRect()
            if r.width() > 20 and r.height() > 20:
                o = self.screen.geometry().topLeft()
                self.rect_global = [r.x() + o.x(), r.y() + o.y(), r.width(), r.height()]
            self.close()

    def keyPressEvent(self, e):
        if e.key() == Qt.Key_Escape:
            self.close()


class ChatBoxView(QWidget):
    """常驻的高亮框：一眼看到 AI 正在识别哪一块（不挡鼠标、不抢焦点）"""

    def __init__(self):
        super().__init__(None, Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint
                         | Qt.Tool | Qt.WindowTransparentForInput)
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        self.setAttribute(Qt.WA_ShowWithoutActivating, True)
        self._on = False
        self._box = None
        self.hide()

    def set_box(self, box):
        if box and len(box) == 4:
            # 配置里存的是物理像素（Win32 坐标），Qt 画框要用逻辑像素
            try:
                d = float(QGuiApplication.primaryScreen().devicePixelRatio() or 1.0)
            except Exception:
                d = 1.0
            self._box = [int(box[0]), int(box[1]), int(box[2]), int(box[3])]
            self.setGeometry(int(box[0] / d), int(box[1] / d),
                             max(40, int(box[2] / d)), max(40, int(box[3] / d)))
            self.show()
            self.raise_()
        else:
            self._box = None
            self.hide()
        self.update()

    def paintEvent(self, _ev):
        if self.width() < 20 or self.height() < 20:
            return
        p = QPainter(self)
        r = self.rect().adjusted(1, 1, -2, -2)
        p.setPen(QPen(QColor(0, 220, 160), 2))
        p.setBrush(Qt.NoBrush)
        p.drawRect(r)
        tag = QRect(r.left(), r.top() + 2, 84, 18)
        p.fillRect(tag, QColor(0, 220, 160, 210))
        p.setPen(QColor(10, 40, 30))
        p.setFont(QFont("Microsoft YaHei", 9))
        p.drawText(tag, Qt.AlignCenter, "AI 看这里")


class MatrixRain:
    """人物身后的绿色代码雨。

    不另开窗口——直接画在人物自己的窗口里，而且「先画字、后画人物」，
    所以字永远在人物后面，也不会在桌面上多占一块地方。
    字不是瞎编的：是程序真在跑的时候打出来的日志（RUN_LOG）里的字符；
    程序闲着就把字一点点收掉、停住，不再吐字。
    """

    CW = 11                      # 一列的宽度（逻辑像素）
    IDLE_GAP = 1.6               # 多久没新日志就算「没在跑」
    KEEP = set("0123456789abcdefghijklmnopqrstuvwxyz"
               "ABCDEFGHIJKLMNOPQRSTUVWXYZ{}[]()<>=+-*/;:._#@$%&|!?λΣ∆※"
               "，。！？；：、“”‘’（）《》—…·「」【】")
    # 中文能不能落：大模型的思考是汉字，墙上要念得出来
    CJK = re.compile(r"[\u3400-\u4dbf\u4e00-\u9fff\u3000-\u303f\uff00-\uffef]")

    def __init__(self):
        self._drops = []          # 每列：落点 y / 速度 / 这一列挂着的字
        self._pool = collections.deque()   # 待下落的字符（来自真实日志）
        self._last = 0.0                   # 最后一次「有东西在跑」的时刻
        self._cols = 0

    # ---------- 外部 ----------
    def feed(self, text, prio=False):
        """喂一行真实运行日志：里面能落下来的字符排进队列。

        prio=True 表示「正在发生」的实时信息（下载百分比、安装进度），
        直接插到队头先落地，比普通日志优先往下掉。
        """
        self._last = time.time()
        s = "".join(c for c in str(text) if c in self.KEEP or self.CJK.match(c))
        if not s:
            return
        if prio:
            for c in reversed(s):              # 插队：保持原顺序落到队头
                self._pool.appendleft(c)
            while len(self._pool) > 800:
                self._pool.pop()               # 挤掉最老的普通字
        else:
            self._pool.extend(s)
            while len(self._pool) > 800:
                self._pool.popleft()

    def is_running(self):
        return (time.time() - self._last) < self.IDLE_GAP

    def reset(self):
        self._drops = []
        self._pool.clear()
        self._cols = 0

    def _fit(self, w, h):
        cols = max(1, w // self.CW)
        rows = max(1, h // 15)
        if cols != self._cols:
            self._cols = cols
            self._drops = [{"y": random.randint(-rows, 0),
                            "v": random.choice((1, 1, 2)),
                            "n": random.randint(rows // 3, rows),
                            "chars": ""} for _ in range(cols)]
        return rows

    def step(self, w, h):
        rows = self._fit(w, h)
        running = self.is_running()
        for d in self._drops:
            if running and len(d["chars"]) < d["n"] and self._pool:
                d["chars"] = (self._pool.popleft() + d["chars"])[:d["n"]]
            elif not running and d["chars"]:
                d["chars"] = d["chars"][:-1]                 # 闲着：尾一个字一个字收掉
            d["y"] += d["v"]
            if d["y"] > rows + 4:
                if running:
                    d["y"] = random.randint(-6, 0)
                    d["v"] = random.choice((1, 1, 2))
                    d["chars"] = ""
                else:
                    d["y"] = rows + 4
                    d["chars"] = ""

    def paint(self, p, w, h):
        """画字（由人物窗口先调它，再画人物 → 自然被人物挡住）。"""
        if w < 30 or h < 30 or not self._drops:
            return
        p.save()
        f_en = QFont("Consolas", 8)
        f_cn = QFont("Microsoft YaHei", 7)          # 汉字用雅黑小一号：11px 一格刚好塞下
        cur_f = None
        p.setFont(f_en)
        cur_f = f_en
        for i, d in enumerate(self._drops):
            x = i * self.CW + 1
            for k, ch in enumerate(d["chars"]):
                py = (d["y"] - k) * 15
                if py < -15 or py > h:
                    continue
                if k == 0:
                    p.setPen(QColor(215, 255, 228, 235))          # 头部：淡白发亮
                else:
                    p.setPen(QColor(30, 240, 110, max(0, 205 - k * 20)))   # 越往上越暗
                want = f_cn if self.CJK.match(ch) else f_en
                if want is not cur_f:
                    p.setFont(want)
                    cur_f = want
                align = Qt.AlignCenter if want is f_cn else (Qt.AlignLeft | Qt.AlignVCenter)
                p.drawText(QRect(x, py, self.CW, 15), align, ch)
        p.restore()


class BackWallWindow(QWidget):
    """人物身后那片「背景墙」的底座：比人物大一圈、压在人物下面、鼠标穿透。

    代码雨和雪花墙都住在这样的窗口里，位置和层级用的是同一套规矩，
    只有里面画的东西不一样（子类改 _step / _paint 就行）。
    """

    TITLE = "背景墙"
    MS = 70                      # 刷新间隔（毫秒）

    def __init__(self):
        super().__init__(None, Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint
                         | Qt.Tool | Qt.WindowTransparentForInput | Qt.NoDropShadowWindowHint)
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        self.setAttribute(Qt.WA_ShowWithoutActivating, True)
        self.setWindowTitle(self.TITLE)
        self._t = QTimer(self)
        self._t.timeout.connect(self._tick)
        self.hide()

    def start(self):
        if not self._t.isActive():
            self._t.start(self.MS)
        self.show()

    def stop(self):
        self._t.stop()
        self.hide()

    def lower_under(self, other):
        """把本窗口压到 other（人物）下面。"""
        try:
            import ctypes
            u = ctypes.windll.user32
            u.SetWindowPos(int(self.winId()), int(other.winId()), 0, 0, 0, 0,
                           0x0001 | 0x0002 | 0x0010)      # NOSIZE | NOMOVE | NOACTIVATE
        except Exception:
            try:
                self.lower()
            except Exception:
                pass

    def _tick(self):
        self._step(self.width(), self.height())
        self.update()

    def _step(self, w, h):
        pass

    def _paint(self, p, w, h):
        pass

    def paintEvent(self, _e):
        w, h = self.width(), self.height()
        if w < 30 or h < 30:
            return
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing, True)
        self._paint(p, w, h)
        p.end()


class RainWindow(BackWallWindow):
    """代码雨窗口：比人物大一圈，从人物背后铺开，字一定在人物背后。"""

    TITLE = "代码雨"
    MS = 70

    def __init__(self):
        super().__init__()
        self.rain = MatrixRain()
        self._lines = []

    def feed(self, line, prio=False):
        self.rain.feed(line, prio)

    def _step(self, w, h):
        self.rain.step(w, h)
        self._lines = [str(x) for x in list(RUN_LOG)[-2:]]

    def _paint(self, p, w, h):
        self.rain.paint(p, w, h)


class ParticleWall:
    """人物身后那片背景墙的「粒子」底座（雪花、梅花、炉火、孔明灯、冰晶都住这套里）。

    统一节奏：约 2.6 秒一拍，一拍里风大、动得快、也密，落拍后又疏又慢。
    各主题只管三件事：怎么生（_new）、怎么动（_move，返回 False 就换一片新的）、怎么画（_draw）。
    """

    BEAT = 2.6                 # 一拍多长（秒）
    MAXN = 130                 # 最多多少个（再多就费 CPU）

    def __init__(self):
        self.items = []
        self.t0 = time.time()

    # ---- 节奏 ----
    def _beat(self):
        t = time.time() - self.t0
        beat = 0.5 - 0.5 * math.cos(t * math.tau / self.BEAT)   # 0→1→0，一拍
        gust = 0.55 + 1.15 * beat                               # 一拍里动得快一倍
        wind = math.sin(t * 0.7) * 5.0 + beat * 4.0             # 顺带刮点风
        return beat, gust, wind

    def _count(self, beat, w, h):
        """一屏放多少个：跟着拍子呼吸；墙小了就少放点，别糊成一片"""
        n = int((36 + 80 * (0.22 + 0.78 * beat))
                * min(1.0, max(0.45, (w * h) / (360.0 * 430.0))))
        return max(12, min(self.MAXN, n))

    # ---- 子类实现 ----
    def _new(self, w, h, spread=False):
        raise NotImplementedError

    def _move(self, it, w, h, gust, wind):
        raise NotImplementedError

    def _draw(self, p, it):
        pass

    # ---- 公共循环 ----
    def step(self, w, h):
        if w < 40 or h < 40:
            return
        beat, gust, wind = self._beat()
        n = self._count(beat, w, h)
        if not self.items:                        # 刚开墙：一屏先铺满，别让人以为没开
            self.items = [self._new(w, h, spread=True) for _ in range(n)]
        while len(self.items) < n:
            self.items.append(self._new(w, h))
        while len(self.items) > n + 8:
            self.items.pop()
        for it in self.items:
            if not self._move(it, w, h, gust, wind):
                it.update(self._new(w, h))

    def paint(self, p, w, h):
        if not self.items:
            return
        p.save()
        for it in self.items:
            self._draw(p, it)
        p.restore()


class SnowWall(ParticleWall):
    """雪花：小片是点，大片是带小枝的六角雪，冷白偏蓝。"""

    def _new(self, w, h, spread=False):
        big = random.random() > 0.82
        s = random.uniform(2.2, 3.4) if big else random.uniform(0.9, 2.0)
        return {
            "x": random.uniform(-20, w + 20),
            "y": (random.uniform(-30, h) if spread else random.uniform(-24, -2)),
            "s": s,
            "v": random.uniform(0.5, 1.5) * (0.65 + 0.5 * big),
            "ph": random.uniform(0, math.tau),
            "rot": random.uniform(0, math.tau),
            "rv": random.uniform(-0.03, 0.03),
            "a": random.randint(170, 246),
            "sw": random.uniform(4.0, 14.0),
        }

    def _move(self, it, w, h, gust, wind):
        it["ph"] += 0.02
        it["rot"] += it["rv"] * (0.6 + gust)
        it["y"] += it["v"] * gust
        it["x"] += math.sin(it["ph"]) * 0.06 * it["sw"] + wind * 0.012 * it["s"]
        return not (it["y"] > h + 8 or it["x"] < -30 or it["x"] > w + 30)

    def _draw(self, p, it):
        x, y, s, a = it["x"], it["y"], it["s"], it["a"]
        col = QColor(186, 214, 246, a)               # 冷白偏蓝：深色桌面发亮，浅色桌面也看得见
        if s < 1.6:                                  # 远的小雪：一个亮点
            p.setPen(Qt.NoPen)
            p.setBrush(col)
            p.drawEllipse(QPointF(x, y), 0.85, 0.85)
            return
        p.setPen(QPen(col, 0.9 + s * 0.22))
        for k in range(3):                           # 六角：三根过圆心的线
            ang = it["rot"] + k * math.pi / 3.0
            dx, dy = math.cos(ang) * s, math.sin(ang) * s
            p.drawLine(QPointF(x - dx, y - dy), QPointF(x + dx, y + dy))
        if s > 2.4:                                  # 大团补小枝，才像雪花
            p.setPen(QPen(QColor(186, 214, 246, int(a * 0.65)), 0.9))
            for k in range(3):
                ang = it["rot"] + k * math.pi / 3.0
                for sg in (-1.0, 1.0):
                    bx = x + math.cos(ang) * s * 0.6 * sg
                    by = y + math.sin(ang) * s * 0.6 * sg
                    for d in (-0.7, 0.7):
                        p.drawLine(QPointF(bx, by),
                                   QPointF(bx + math.cos(ang + d) * s * 0.42,
                                           by + math.sin(ang + d) * s * 0.42))


class PlumWall(ParticleWall):
    """梅花：花瓣打着旋往下飘，粉白、胭脂红都有；一拍里飘得急，落拍就慢悠悠。"""

    def _new(self, w, h, spread=False):
        warm = random.random() > 0.60
        return {
            "x": random.uniform(-16, w + 16),
            "y": (random.uniform(-30, h) if spread else random.uniform(-26, -4)),
            "s": random.uniform(2.2, 4.4),
            "v": random.uniform(0.35, 0.95),
            "ph": random.uniform(0, math.tau),
            "rot": random.uniform(0, math.tau),
            "rv": random.uniform(-0.05, 0.05),
            "a": random.randint(180, 242),
            "c": (QColor(226, 106, 118) if warm else QColor(255, 202, 212)),
            "sw": random.uniform(6.0, 18.0),
        }

    def _move(self, it, w, h, gust, wind):
        it["ph"] += 0.024
        it["rot"] += it["rv"] * (0.7 + gust)
        it["y"] += it["v"] * (0.6 + gust * 0.7)
        it["x"] += math.sin(it["ph"]) * 0.09 * it["sw"] + wind * 0.02
        return not (it["y"] > h + 10 or it["x"] < -24 or it["x"] > w + 24)

    def _draw(self, p, it):
        x, y, s, a = it["x"], it["y"], it["s"], it["a"]
        c = it["c"]
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(c.red(), c.green(), c.blue(), a))
        if s < 2.8:                                  # 太小的就一颗点，省事也像瓣
            p.drawEllipse(QPointF(x, y), s * 0.62, s * 0.50)
            return
        for k in range(5):                           # 五瓣围一圈
            ang = it["rot"] + k * math.tau / 5.0
            p.drawEllipse(QPointF(x + math.cos(ang) * s * 0.52,
                                  y + math.sin(ang) * s * 0.52), s * 0.40, s * 0.34)
        p.setBrush(QColor(255, 236, 240, int(a * 0.9)))
        p.drawEllipse(QPointF(x, y), s * 0.26, s * 0.26)


class EmberWall(ParticleWall):
    """炉火飞星：从底边窜起来的小火星，忽明忽暗；一拍里窜得又高又急。"""

    def _new(self, w, h, spread=False):
        return {
            "x": random.uniform(-6, w + 6),
            "y": (random.uniform(0, h) if spread else h + random.uniform(2, 26)),
            "s": random.uniform(0.8, 2.1),
            "v": random.uniform(0.30, 1.15),
            "ph": random.uniform(0, math.tau),
            "a": random.randint(120, 235),
            "k": random.random(),
        }

    def _count(self, beat, w, h):
        return max(10, int(super()._count(beat, w, h) * 0.7))

    def _move(self, it, w, h, gust, wind):
        it["ph"] += 0.05
        it["y"] -= it["v"] * (0.5 + gust)
        it["x"] += math.sin(it["ph"]) * 0.5 + wind * 0.02
        return it["y"] > -12 and -20 < it["x"] < w + 20

    def _draw(self, p, it):
        x, y, s, a, k = it["x"], it["y"], it["s"], it["a"], it["k"]
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(255, 210, 140, int(a * 0.30)))
        p.drawEllipse(QPointF(x, y), s * 2.1, s * 2.1)          # 光晕
        p.setBrush(QColor(255, int(150 + 70 * k), int(60 + 40 * k), a))
        p.drawEllipse(QPointF(x, y), s, s)


class LanternWall(ParticleWall):
    """孔明灯：只放几盏，暖黄一团一团往上升，一拍里升得快点；飘出顶就换一盏。"""

    MAXN = 6

    def _count(self, beat, w, h):
        return 2 + int(round(3.2 * beat))

    def _new(self, w, h, spread=False):
        s = random.uniform(7.0, 13.0)
        return {
            "x": random.uniform(w * 0.12, w * 0.88),
            "y": (random.uniform(0, h) if spread else h + random.uniform(6, 40)),
            "s": s,
            "v": random.uniform(0.16, 0.42),
            "ph": random.uniform(0, math.tau),
            "a": random.randint(170, 235),
        }

    def _move(self, it, w, h, gust, wind):
        it["ph"] += 0.02
        it["y"] -= it["v"] * (0.7 + 0.6 * gust)
        it["x"] += math.sin(it["ph"]) * 0.28 + wind * 0.01
        return it["y"] > -it["s"] * 3.2

    def _draw(self, p, it):
        x, y, s, a = it["x"], it["y"], it["s"], it["a"]
        p.setPen(Qt.NoPen)
        # 暖光
        g = QRadialGradient(QPointF(x, y), s * 2.6)
        g.setColorAt(0.0, QColor(255, 206, 128, int(a * 0.55)))
        g.setColorAt(1.0, QColor(255, 186, 96, 0))
        p.setBrush(QBrush(g))
        p.drawEllipse(QPointF(x, y), s * 2.6, s * 2.6)
        # 灯身（上窄下圆的灯笼形）
        body = QPainterPath()
        body.moveTo(x, y - s * 1.25)
        body.cubicTo(x + s * 0.86, y - s * 0.75, x + s * 0.78, y + s * 0.62, x, y + s * 0.95)
        body.cubicTo(x - s * 0.78, y + s * 0.62, x - s * 0.86, y - s * 0.75, x, y - s * 1.25)
        p.setBrush(QColor(255, 186, 108, int(a * 0.92)))
        p.setPen(QPen(QColor(214, 128, 52, int(a * 0.85)), 0.9))
        p.drawPath(body)
        # 灯口的小火
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(255, 240, 190, a))
        p.drawEllipse(QPointF(x, y + s * 0.72), s * 0.17, s * 0.26)


class FrostWall(ParticleWall):
    """雾凇冰晶：满屏很细的亮点，一闪一闪慢慢往下沉，一拍里闪得密。"""

    def _new(self, w, h, spread=False):
        return {
            "x": random.uniform(0, w),
            "y": (random.uniform(0, h) if spread else random.uniform(-16, -2)),
            "s": random.uniform(0.9, 1.9),
            "v": random.uniform(0.06, 0.30),
            "ph": random.uniform(0, math.tau),
            "tw": random.uniform(0.04, 0.10),
        }

    def _move(self, it, w, h, gust, wind):
        it["ph"] += it["tw"] * (0.7 + gust * 0.5)
        it["y"] += it["v"] * (0.4 + gust * 0.8)
        it["x"] += math.sin(it["ph"]) * 0.14 + wind * 0.01
        return it["y"] < h + 6

    def _draw(self, p, it):
        x, y, s = it["x"], it["y"], it["s"]
        a = int(90 + 150 * (0.5 + 0.5 * math.sin(it["ph"])))     # 一闪一闪
        p.setPen(QPen(QColor(206, 230, 252, a), 0.9))
        p.drawLine(QPointF(x - s, y), QPointF(x + s, y))
        p.drawLine(QPointF(x, y - s), QPointF(x, y + s))
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(240, 250, 255, min(255, a + 30)))
        p.drawEllipse(QPointF(x, y), 0.6, 0.6)


class SakuraWall(ParticleWall):
    """樱花：比梅花大一圈的粉白花瓣，翻着面往下飘，慢悠悠的。"""

    def _new(self, w, h, spread=False):
        light = random.random() > 0.42
        return {
            "x": random.uniform(-20, w + 20),
            "y": (random.uniform(-30, h) if spread else random.uniform(-26, -4)),
            "s": random.uniform(3.0, 5.6),
            "v": random.uniform(0.28, 0.78),
            "ph": random.uniform(0, math.tau),
            "rot": random.uniform(0, math.tau),
            "rv": random.uniform(-0.06, 0.06),
            "a": random.randint(170, 236),
            "c": (QColor(255, 224, 232) if light else QColor(255, 184, 202)),
            "sw": random.uniform(8.0, 20.0),
        }

    def _move(self, it, w, h, gust, wind):
        it["ph"] += 0.02
        it["rot"] += it["rv"] * (0.6 + gust * 0.8)
        it["y"] += it["v"] * (0.55 + gust * 0.75)
        it["x"] += math.sin(it["ph"]) * 0.10 * it["sw"] + wind * 0.018
        return not (it["y"] > h + 10 or it["x"] < -28 or it["x"] > w + 28)

    def _draw(self, p, it):
        c = it["c"]
        p.save()
        p.translate(it["x"], it["y"])
        p.rotate(math.degrees(it["rot"]))
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(c.red(), c.green(), c.blue(), it["a"]))
        s = it["s"]
        # 花瓣：一头圆一头收，中间压一道浅脉
        path = QPainterPath()
        path.moveTo(-s, 0)
        path.cubicTo(-s * 0.5, -s * 0.72, s * 0.62, -s * 0.62, s, 0)
        path.cubicTo(s * 0.62, s * 0.62, -s * 0.5, s * 0.72, -s, 0)
        p.drawPath(path)
        p.setPen(QPen(QColor(255, 255, 255, int(it["a"] * 0.40)), 0.8))
        p.drawLine(QPointF(-s * 0.82, 0), QPointF(s * 0.55, 0))
        p.restore()


class GinkgoWall(ParticleWall):
    """银杏：金黄的扇形小叶，左一下右一下打着晃落下来。"""

    def _new(self, w, h, spread=False):
        warm = random.random() > 0.5
        return {
            "x": random.uniform(-18, w + 18),
            "y": (random.uniform(-30, h) if spread else random.uniform(-26, -4)),
            "s": random.uniform(4.4, 7.4),
            "v": random.uniform(0.32, 0.85),
            "ph": random.uniform(0, math.tau),
            "rot": random.uniform(0, math.tau),
            "rv": random.uniform(-0.07, 0.07),
            "a": random.randint(170, 235),
            "c": (QColor(246, 196, 86) if warm else QColor(250, 222, 138)),
            "sw": random.uniform(8.0, 18.0),
        }

    def _move(self, it, w, h, gust, wind):
        it["ph"] += 0.022
        it["rot"] += it["rv"] * (0.7 + gust)
        it["y"] += it["v"] * (0.5 + gust * 0.8)
        it["x"] += math.sin(it["ph"]) * 0.12 * it["sw"] + wind * 0.02
        return not (it["y"] > h + 10 or it["x"] < -26 or it["x"] > w + 26)

    def _draw(self, p, it):
        c, s = it["c"], it["s"]
        p.save()
        p.translate(it["x"], it["y"])
        p.rotate(math.degrees(it["rot"]))
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(c.red(), c.green(), c.blue(), it["a"]))
        p.drawPie(QRectF(-s, -s, s * 2, s * 2), 32 * 16, 116 * 16)     # 扇面（从圆心张开那片）
        p.setPen(QPen(QColor(200, 150, 60, int(it["a"] * 0.75)), 0.9))
        p.drawLine(QPointF(0, 0), QPointF(0, s * 0.9))                  # 叶柄
        p.restore()


class FireflyWall(ParticleWall):
    """萤火：一小团一小团黄绿的光，慢慢飘、一明一暗，落到低处又缓缓升起来。"""

    def _new(self, w, h, spread=False):
        return {
            "x": random.uniform(0, w),
            "y": (random.uniform(0, h) if spread else h + random.uniform(4, 40)),
            "s": random.uniform(1.4, 2.4),
            "v": random.uniform(0.10, 0.30),
            "ph": random.uniform(0, math.tau),
            "tw": random.uniform(0.03, 0.08),
        }

    def _count(self, beat, w, h):
        return max(8, int(super()._count(beat, w, h) * 0.55))

    def _move(self, it, w, h, gust, wind):
        it["ph"] += it["tw"] * (0.6 + gust * 0.6)
        it["y"] -= it["v"] * (0.5 + gust * 0.7)
        it["x"] += math.sin(it["ph"] * 2.3) * 0.55 + wind * 0.015
        return it["y"] > -14 and -16 < it["x"] < w + 16

    def _draw(self, p, it):
        x, y, s = it["x"], it["y"], it["s"]
        k = 0.30 + 0.70 * abs(math.sin(it["ph"]))          # 一明一暗
        a = int(60 + 170 * k)
        R = s * 5.2
        g = QRadialGradient(QPointF(x, y), R)              # 软光晕：渐隐到透明，不是一块硬圆
        g.setColorAt(0.0, QColor(238, 255, 176, min(255, a + 30)))
        g.setColorAt(0.32, QColor(206, 240, 142, int(a * 0.42)))
        g.setColorAt(1.0, QColor(180, 230, 120, 0))
        p.setPen(Qt.NoPen)
        p.setBrush(QBrush(g))
        p.drawEllipse(QPointF(x, y), R, R)
        p.setBrush(QColor(242, 255, 196, min(255, a + 40)))
        p.drawEllipse(QPointF(x, y), s * 0.72, s * 0.72)


class MeteorWall(ParticleWall):
    """流星：只放一两三道，斜着划下来，尾巴比头亮得慢；划出去再补一道。"""

    MAXN = 5

    def _count(self, beat, w, h):
        return 2 + int(round(3.0 * beat))

    def _new(self, w, h, spread=False):
        ang = math.radians(random.uniform(24, 44))
        return {
            "x": random.uniform(-w * 0.25, w * 0.9),
            "y": (random.uniform(-h * 0.35, h * 0.55) if spread else random.uniform(-h * 0.3, h * 0.10)),
            "s": random.uniform(1.0, 1.8),
            "v": random.uniform(3.2, 6.0),
            "dx": math.cos(ang),
            "dy": math.sin(ang),
            "len": random.uniform(22.0, 52.0),
            "a": random.randint(150, 225),
        }

    def _move(self, it, w, h, gust, wind):
        it["x"] += it["dx"] * it["v"] * (0.6 + gust * 0.7)
        it["y"] += it["dy"] * it["v"] * (0.6 + gust * 0.7)
        return not (it["y"] > h + 20 or it["x"] > w + 30 or it["x"] < -w * 0.4)

    def _draw(self, p, it):
        x, y, ln = it["x"], it["y"], it["len"]
        tx, ty = x - it["dx"] * ln, y - it["dy"] * ln
        g = QLinearGradient(QPointF(tx, ty), QPointF(x, y))
        g.setColorAt(0.0, QColor(190, 220, 255, 0))
        g.setColorAt(1.0, QColor(214, 236, 255, it["a"]))
        p.setPen(QPen(QBrush(g), it["s"]))
        p.drawLine(QPointF(tx, ty), QPointF(x, y))
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(240, 250, 255, it["a"]))
        p.drawEllipse(QPointF(x, y), it["s"] * 0.9, it["s"] * 0.9)


class RainWall(ParticleWall):
    """细雨：细细的雨丝斜着落，密但不吵，冷灰蓝。"""

    def _new(self, w, h, spread=False):
        return {
            "x": random.uniform(-20, w + 20),
            "y": (random.uniform(-20, h) if spread else random.uniform(-18, -4)),
            "v": random.uniform(6.0, 11.0),
            "ln": random.uniform(6.0, 14.0),
            "a": random.randint(55, 135),
        }

    def _move(self, it, w, h, gust, wind):
        it["y"] += it["v"] * (0.7 + gust * 0.5)
        it["x"] += it["v"] * 0.16 + wind * 0.05
        return it["y"] < h + 16 and it["x"] < w + 24

    def _draw(self, p, it):
        x, y, ln = it["x"], it["y"], it["ln"]
        p.setPen(QPen(QColor(158, 196, 232, it["a"]), 1.0))
        p.drawLine(QPointF(x, y), QPointF(x - ln * 0.16, y - ln))


# 背景墙主题：键名写进配置（wall_theme），菜单按这个顺序列
WALL_THEMES = {
    "matrix": (None, "绿码幕墙"),      # 默认：绿色代码幕墙（走 code_rain 那面墙，没有粒子）
    "snow": (SnowWall, "雪花"),
    "plum": (PlumWall, "梅花"),
    "sakura": (SakuraWall, "樱花"),
    "ginkgo": (GinkgoWall, "银杏"),
    "ember": (EmberWall, "炉火飞星"),
    "lantern": (LanternWall, "孔明灯"),
    "firefly": (FireflyWall, "萤火"),
    "meteor": (MeteorWall, "流星"),
    "frost": (FrostWall, "雾凇冰晶"),
    "rain": (RainWall, "细雨"),
    "frost": (FrostWall, "雾凇冰晶"),
}


class WallWindow(BackWallWindow):
    """背景墙窗口：位置、层级跟代码墙一模一样（压在人物下面、鼠标穿透），画什么由主题定。"""

    TITLE = "背景墙"
    MS = 40                    # 25 帧够顺了，CPU 比 70ms 那面代码墙还低

    def __init__(self, theme="snow", alpha=0.8):
        super().__init__()
        self.wall = None
        self.theme = ""
        self.alpha = max(0.1, min(0.9, float(alpha or 0.8)))
        self.set_theme(theme)

    def set_theme(self, theme):
        if theme not in WALL_THEMES or WALL_THEMES[theme][0] is None:
            theme = "snow"          # matrix（绿码幕墙）不是粒子墙，别丢给这里
        self.theme = theme
        self.wall = WALL_THEMES[theme][0]()

    def _step(self, w, h):
        if self.wall is not None:
            self.wall.step(w, h)

    def _paint(self, p, w, h):
        if self.wall is None:
            return
        a = max(0.1, min(0.9, float(self.alpha)))
        if a < 0.995:
            p.setOpacity(a)                  # 透明度只在画粒子的这一下用，窗口其它地方不受影响
        self.wall.paint(p, w, h)
        p.setOpacity(1.0)


class SpeechBubble(QWidget):
    """嘴边的对话气泡：圆角白底、粉色描边，字一个一个打出来"""

    TAIL = 14          # 尾巴高度
    PADX, PADY = 14, 10

    def __init__(self, accent="#f08bb0"):
        super().__init__(None, Qt.ToolTip | Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint
                         | Qt.WindowTransparentForInput | Qt.NoDropShadowWindowHint)
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WA_ShowWithoutActivating, True)
        self.accent = QColor(accent)
        self._text = ""
        self._shown = ""
        self._tail_left = True
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._type_tick)
        self._hold = QTimer(self)
        self._hold.setSingleShot(True)
        self._hold.timeout.connect(self.hide)

    # ---- 文字逐字打出来 ----
    def show_text(self, text, ms_hold=6500, cps=26, tail_left=True):
        text = (text or "").strip()
        if not text:
            return
        self._text = text
        self._shown = ""
        self._tail_left = tail_left
        self._layout_now()
        self.show()
        self.raise_()
        self._timer.start(max(12, int(1000 / max(1, cps))))
        self._hold.stop()
        self._hold.start(ms_hold + len(text) * int(1000 / max(1, cps)))

    def _type_tick(self):
        if len(self._shown) >= len(self._text):
            self._timer.stop()
            return
        step = 1 if len(self._text) < 60 else 2
        self._shown = self._text[:len(self._shown) + step]
        self._layout_now()
        self.update()

    def _font(self):
        f = self.font()
        f.setPointSizeF(10.5)
        f.setBold(False)
        return f

    def _layout_now(self):
        fm = QFontMetrics(self._font())
        body = self._text or "…"
        w = min(300, max(90, fm.horizontalAdvance(body[:60]) + self.PADX * 2))
        rect = fm.boundingRect(QRect(0, 0, w - self.PADX * 2, 400),
                               Qt.TextWordWrap | Qt.AlignLeft, body)
        w = max(w, rect.width() + self.PADX * 2)
        h = rect.height() + self.PADY * 2 + self.TAIL
        self.setFixedSize(int(w) + 40, int(h) + 40)     # 留点余量给描边

    def paintEvent(self, ev):
        if not self._shown:
            return
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing, True)
        f = self._font()
        p.setFont(f)
        band = self.TAIL
        rect = QRectF(20, 20, self.width() - 40, self.height() - 40 - band)
        path = QPainterPath()
        path.addRoundedRect(rect, 14, 14)
        # 小尾巴
        tx = rect.left() + 34 if self._tail_left else rect.right() - 34
        tail = QPainterPath()
        tail.moveTo(tx - 9, rect.bottom() - 2)
        tail.lineTo(tx, rect.bottom() + band - 2)
        tail.lineTo(tx + 9, rect.bottom() - 2)
        tail.closeSubpath()
        path = path.united(tail)
        p.setPen(QPen(self.accent, 2))
        p.setBrush(QColor(255, 255, 255, 242))
        p.drawPath(path)
        p.setPen(QColor(70, 62, 74))
        p.drawText(QRectF(rect.left() + self.PADX, rect.top() + self.PADY,
                          rect.width() - self.PADX * 2, rect.height() - self.PADY * 2),
                   Qt.TextWordWrap | Qt.AlignLeft | Qt.AlignVCenter, self._shown)

    def place_near(self, pet_rect, prefer_left=False):
        """气泡贴在桌宠嘴边：默认放头顶偏上，出屏就放下面；左右按 slot 错开防重叠"""
        scr = (QGuiApplication.screenAt(pet_rect.center()) or QGuiApplication.primaryScreen()).availableGeometry()
        w, h = self.width(), self.height()
        x = pet_rect.center().x() - w // 2
        if prefer_left:
            x -= int(pet_rect.width() * 0.35)
        else:
            x += int(pet_rect.width() * 0.15)
        y = pet_rect.top() - h + 26
        if y < scr.top() + 6:
            y = pet_rect.bottom() - 26
        x = max(scr.left() + 6, min(x, scr.right() - w - 6))
        y = max(scr.top() + 6, min(y, scr.bottom() - h - 6))
        self.move(int(x), int(y))


CHAT_APPS = {"wechat": "微信", "qq": "QQ", "dingtalk": "钉钉",
             "feishu": "飞书", "telegram": "Telegram", "whatsapp": "WhatsApp"}

CHAT_PERSONA = (
    "你是「MOCO」，正在替主人在聊天软件里跟人聊天。"
    "先看懂对方这句话在说什么、在问什么，再像主人本人那样自然地把话接回去。"
    "要求：口语、简短，一到两句；不自我介绍、不说“我是AI”、不复述对方原话。"
    "对方问问题就直接给答案；对方打招呼就轻松接一句。"
)

AI_DECLARE = "\n（主人不在，这段是 AI 自动回复的～主人回来看你的留言会亲自回你）"

# 聊天区里这些行是时间/系统提示，不算新消息
_CHAT_JUNK = ("撤回了一条消息", "以下为新消息", "以上是历史消息", "查看更多消息",
              "对方正在输入", "消息已发出", "已读", "未读", "今天", "昨天", "星期",
              "上午", "下午", "凌晨", "晚上", "中午", "查看更多历史消息")


def chat_line_ok(t):
    t = (t or "").strip()
    if len(t) < 2:
        return False
    if any(j in t for j in _CHAT_JUNK):
        return False
    if re.fullmatch(r"[\d\s:/：\-年月日]+", t):
        return False
    # OCR 经常把滚动条、图标读成「X<」「<」「·」这类东西，别当成消息
    zh = len(re.findall(r"[\u4e00-\u9fff]", t))
    en = len(re.findall(r"[A-Za-z]", t))
    if zh == 0 and en < 3:
        return False
    if re.fullmatch(r"[Xx×<>〈〉《》\-—·•\.。,，、\s]+", t):
        return False
    return True


class ReplyDialog(QWidget):
    """来消息了：弹一个卡片在屏幕中间偏下，草稿可以改，点发送才真的发出去"""

    def __init__(self, title, incoming, draft, on_send, on_auto, on_skip):
        super().__init__(None, Qt.Tool | Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint)
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self._send, self._auto, self._skip = on_send, on_auto, on_skip
        w, h = 520, 260
        self.setFixedSize(w, h)

        card = QWidget(self)
        card.setGeometry(0, 0, w, h)
        card.setStyleSheet("""
            QWidget#card { background: #ffffff; border: 2px solid #f0a8c2;
                           border-radius: 16px; }
            QLabel { color: #4a4450; font-size: 13px; }
            QLabel#t { font-weight: 600; font-size: 14px; color: #d9679b; }
            QTextEdit { border: 1px solid #e6dfe8; border-radius: 10px;
                        padding: 8px; font-size: 14px; background: #fdfbff; }
            QPushButton { border-radius: 10px; padding: 8px 18px; font-size: 13px; }
            QPushButton#ok { background: #f08bb0; color: white; font-weight: 600; }
            QPushButton#ok:hover { background: #e8749e; }
            QPushButton#auto { background: #eef2ff; color: #5a6bb5; }
            QPushButton#skip { background: #f4f2f6; color: #77707d; }
        """)
        card.setObjectName("card")
        lay = QVBoxLayout(card)
        lay.setContentsMargins(18, 14, 18, 14)
        lay.setSpacing(8)
        lb_t = QLabel(f"{title}"); lb_t.setObjectName("t")
        lb_in = QLabel(TR("对方：") + (incoming or "")[:150]); lb_in.setWordWrap(True)
        lb_in.setStyleSheet("color:#7d7583;")
        self.edit = QTextEdit(draft or "")
        self.edit.setFixedHeight(78)
        row = QHBoxLayout()
        b_ok = QPushButton(TR("发送")); b_ok.setObjectName("ok")
        b_auto = QPushButton(TR("自动回复这个窗口")); b_auto.setObjectName("auto")
        b_skip = QPushButton(TR("忽略")); b_skip.setObjectName("skip")
        b_ok.clicked.connect(lambda: self._done(True))
        b_auto.clicked.connect(lambda: self._done("auto"))
        b_skip.clicked.connect(lambda: self._done(False))
        row.addWidget(b_skip); row.addStretch(1); row.addWidget(b_auto); row.addWidget(b_ok)
        lay.addWidget(lb_t); lay.addWidget(lb_in); lay.addWidget(self.edit); lay.addLayout(row)
        self.edit.setFocus()

    def _done(self, which):
        txt = self.edit.toPlainText().strip()
        if which is True and txt:
            self._send(txt)
        elif which == "auto":
            self._auto()
        else:
            self._skip()
        self.close()

    def popup(self, offset=0):
        scr = QGuiApplication.primaryScreen().availableGeometry()
        x = scr.center().x() - self.width() // 2 + offset
        y = scr.top() + int(scr.height() * 0.62) - self.height() // 2
        self.move(max(scr.left() + 8, x), max(scr.top() + 8, y))
        self.show()
        self.raise_()
        self.activateWindow()


class BoxPicker(QDialog):
    """在形象图上拖个框把嘴圈住，返回 (中心x, 中心y, 宽, 高)，都是 0~1"""

    def __init__(self, image_path, tip="用鼠标把嘴巴框住（拖一个小方块），点「确定」", parent=None):
        super().__init__(parent)
        self.setWindowTitle(TR("框住嘴巴"))
        self.setModal(True)
        self.setFixedSize(640, 800)
        self.img = QImage(str(image_path))
        self.res = None
        self._draw = None
        self._p0 = None
        self._p1 = None
        self.tip = tip

        self.b_re = QPushButton(TR("重来"), self)
        self.b_re.setGeometry(250, 742, 110, 40)
        self.b_re.setStyleSheet("font-size:15px;")
        self.b_re.clicked.connect(self._reset)
        self.b_ok = QPushButton(TR("确定"), self)
        self.b_ok.setGeometry(374, 742, 110, 40)
        self.b_ok.setDefault(True)
        self.b_ok.setStyleSheet("font-size:15px;")

        self.b_ok.clicked.connect(self._confirm)

    def paintEvent(self, ev):
        p = QPainter(self)
        p.setRenderHint(QPainter.SmoothPixmapTransform, True)
        p.fillRect(self.rect(), QColor(250, 248, 252))
        if self.img.isNull():
            return
        box = QRectF(10, 10, self.width() - 20, 700)
        sc = min(box.width() / self.img.width(), box.height() / self.img.height())
        w, h = self.img.width() * sc, self.img.height() * sc
        self._draw = QRectF(box.x() + (box.width() - w) / 2,
                            box.y() + (box.height() - h) / 2, w, h)
        p.drawImage(self._draw, self.img)
        r = self._rect()
        if r is not None:
            p.setPen(QPen(QColor(255, 70, 120), 2))
            p.setBrush(QColor(255, 70, 120, 55))
            p.drawRect(r)
        p.setPen(QColor(110, 104, 126))
        p.drawText(QRectF(10, self.height() - 62, self.width() - 20, 26),
                   Qt.AlignCenter, self.tip)

    def _rect(self):
        if self._p0 is None or self._p1 is None:
            return None
        return QRectF(self._p0, self._p1).normalized()

    def mousePressEvent(self, e):
        if self._draw is not None and self._draw.contains(e.position()):
            self._p0 = e.position()
            self._p1 = e.position()
            self.update()

    def mouseMoveEvent(self, e):
        if self._p0 is not None:
            self._p1 = e.position()
            self.update()

    def mouseReleaseEvent(self, e):
        if self._p0 is not None:
            self._p1 = e.position()
            self.update()

    def _reset(self):
        self._p0 = self._p1 = None
        self.tip = "用鼠标把嘴巴框住（拖一个小方块），点「确定」"
        self.update()

    def keyPressEvent(self, e):
        if e.key() in (Qt.Key_Return, Qt.Key_Enter):
            self._confirm()
            return
        if e.key() == Qt.Key_Escape:
            self.reject()
            return
        super().keyPressEvent(e)

    def _confirm(self):
        r = self._rect()
        d = self._draw
        if r is None or d is None or r.width() < 6 or r.height() < 4:
            self.tip = "还没框呢 —— 鼠标按住拖一个能把嘴包住的小方块"
            self.update()
            return
        self.res = (min(1.0, max(0.0, (r.center().x() - d.x()) / d.width())),
                    min(1.0, max(0.0, (r.center().y() - d.y()) / d.height())),
                    min(1.0, r.width() / d.width()),
                    min(1.0, r.height() / d.height()))
        self.accept()


class PointPicker(QDialog):
    """显示一张图，让用户点一个位置，返回相对坐标（0~1）"""

    def __init__(self, image_path, tip="点一下嘴巴的正中间", parent=None):
        super().__init__(parent)
        self.setWindowTitle(TR("点一下位置"))
        self.setModal(True)
        self.setFixedSize(560, 660)
        self.img = QImage(str(image_path))
        self.res = None
        self._hit = None
        self._draw = None
        self.tip = tip

    def paintEvent(self, ev):
        p = QPainter(self)
        p.setRenderHint(QPainter.SmoothPixmapTransform, True)
        p.fillRect(self.rect(), QColor(250, 248, 252))
        if self.img.isNull():
            return
        box = QRectF(10, 10, self.width() - 20, self.height() - 62)
        sc = min(box.width() / self.img.width(), box.height() / self.img.height())
        w, h = self.img.width() * sc, self.img.height() * sc
        self._draw = QRectF(box.x() + (box.width() - w) / 2,
                            box.y() + (box.height() - h) / 2, w, h)
        p.drawImage(self._draw, self.img)
        p.setPen(QColor(120, 112, 140))
        p.drawText(QRectF(0, self.height() - 44, self.width(), 32),
                   Qt.AlignCenter, self.tip)
        if self._hit is not None:
            p.setPen(QPen(QColor(255, 70, 120), 2))
            p.setBrush(QColor(255, 70, 120, 90))
            p.drawEllipse(self._hit, 7, 7)

    def mousePressEvent(self, e):
        if self._draw is None:
            return
        pt = e.position()
        if self._draw.contains(pt):
            rx = (pt.x() - self._draw.x()) / self._draw.width()
            ry = (pt.y() - self._draw.y()) / self._draw.height()
            self._hit = pt
            self.res = (rx, ry)
            self.update()
            QTimer.singleShot(160, self.accept)


# --------------------------------------------------------------------------- #
# 主窗口
# --------------------------------------------------------------------------- #
class ThermoWidget(QWidget):
    """桌面温度计：竖着一根管，按刻度显示现在的温度；顶上挂天气图标
    晴挂太阳、多云太阳加云、阴天挂云、下雨云下面挂雨滴、下雪挂雪、雷挂闪电"""

    sig_done = Signal()
    hover_hint = Signal()        # 鼠标在温度计上停够 0.5 秒：叫引导图出来
    hover_out = Signal()         # 鼠标走开了：引导图收走

    def __init__(self, cfg, owner=None):
        super().__init__()
        self.cfg = cfg
        self.owner = owner            # 桌宠窗口，绑角时问它坐标
        self.data = None
        self.err = "正在查…"
        self.stale = False            # True = 现在是断网，用的是断网前缓存的数据
        # 兜底值：任何时候都有个能画的东西。断网、缓存坏了、接口抽风，都不会因此崩
        self.data = {"code": -1, "temp": None, "tmax": None, "tmin": None, "city": ""}
        self.clear_bg = bool(cfg.get("thermo_clear", False))   # 透明底：只留温度计本身
        self.setWindowFlags(Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool)
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.zoom = float(self.cfg.get("thermo_zoom", 0.4) or 0.4)
        # 固定形态：跟 wifi / 芯片 那两个灯一样，54×54 方卡、排成一竖列，不能切形态也不能拖
        self.square = True
        self.setFixedSize(54, 54)
        self.setWindowTitle(TR("温度计"))
        self.setCursor(QCursor(Qt.PointingHandCursor))   # 手型 = 能点
        self._drag = None
        self._flash = 0.0                                 # 单点刷新时闪一下，让人知道点到了
        self._click_timer = QTimer(self)                  # 单击/双击区分：等 220ms 没第二次单击才算刷新
        self._click_timer.setSingleShot(True)
        self._click_timer.setInterval(220)
        self._click_timer.timeout.connect(self._single_click)
        self._flash_timer = QTimer(self)
        self._flash_timer.timeout.connect(self._flash_step)
        self.sig_done.connect(self.update)
        # 停在温度计上 0.5 秒才把引导图叫出来（平时不打扰）
        self._hover_timer = QTimer(self)
        self._hover_timer.setSingleShot(True)
        self._hover_timer.setInterval(500)
        self._hover_timer.timeout.connect(self.hover_hint.emit)
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.refresh)
        self.timer.start(10 * 60 * 1000)     # 10 分钟自己更新一次
        QTimer.singleShot(2000, self.refresh)

    # ---------- 取数 ----------
    def refresh(self):
        threading.Thread(target=self._fetch, daemon=True).start()

    # ---------- 离线缓存（断网时一直用断网前那次的数据顶着，右下角亮橙点） ----------
    # 以前是 2 天就丢，结果断网几天后既没数值又隐藏窗口；现在改成长期保留：
    # 有网就换新值，没网就一直显示最后一个稳定值，绝不因为缺数据崩掉或消失
    _CACHE_DAYS = 3650.0

    def _cache_path(self):
        return str(BASE / "thermo_cache.json")

    def _save_cache(self, d):
        try:
            with open(self._cache_path(), "w", encoding="utf-8") as f:
                json.dump({"saved": time.time(), "data": d}, f, ensure_ascii=False)
        except Exception:
            pass

    def _model(self, d):
        """把任何来源的数据（在线接口 / 旧缓存 / 手写的）洗成统一形状：
        temp/tmax/tmin 一定是 float 或 None，code 一定是 int，city 一定是 str。
        这样绘制那边永远不会因为缺键、字符串数字、None 而炸。"""
        out = {"code": -1, "temp": None, "tmax": None, "tmin": None, "city": ""}
        if not isinstance(d, dict):
            return out

        def _f(v):
            try:
                if v is None or v == "":
                    return None
                return float(v)
            except Exception:
                return None

        out["temp"] = _f(d.get("temp"))
        out["tmax"] = _f(d.get("tmax"))
        out["tmin"] = _f(d.get("tmin"))
        try:
            out["code"] = int(d.get("code"))
        except Exception:
            out["code"] = -1
        out["city"] = str(d.get("city") or "")
        return out

    def _load_cache(self):
        """返回缓存里的天气；超过 2 天直接当没有（顺带把过期文件删了）"""
        try:
            with open(self._cache_path(), "r", encoding="utf-8") as f:
                blob = json.load(f)
            age = time.time() - float(blob.get("saved") or 0)
            if age > self._CACHE_DAYS * 86400:
                try:
                    os.remove(self._cache_path())
                except Exception:
                    pass
                return None
            d = self._model(blob.get("data"))
            return d if d.get("temp") is not None else None
        except Exception:
            return None

    def _fetch(self):
        try:
            d = self._model(weather_data("", self.cfg.get("city") or ""))
        except Exception:
            d = self._model(None)
        if d.get("temp") is not None:
            # 有网：换新值，同时留一份缓存给断网时用
            self.data = d
            self.err = ""
            self.stale = False
            self._save_cache(d)
            try:
                # 再往配置里记一份「最后一次成功的值」：缓存文件被删/写坏也还有底
                self.cfg["thermo_last"] = {k: d.get(k) for k in ("code", "temp", "tmax", "tmin", "city")}
                save_cfg(self.cfg)
            except Exception:
                pass
            try:
                if not self.isVisible() and self.cfg.get("thermo_on", True):
                    self.show()            # 之前藏起来了，现在有网再露出来
                    self.raise_()
            except Exception:
                pass
        else:
            # 没网 / 接口抽风：先顶上断网前的缓存；连缓存都没有也不藏，
            # 就挂一个「离线」的空壳（数值留白），等联网了自己换回来
            self.stale = True
            cd = self._load_cache()
            if cd:
                self.data = cd
                self.err = ""
            else:
                # 缓存文件也没了：退一步用配置里记着的最后值（写死在 config_girl.json 里，
                # 不会因为断网、清缓存、换目录就丢），再不行才挂「离线」空壳
                last = self._model(self.cfg.get("thermo_last"))
                if last.get("temp") is not None:
                    self.data = last
                    self.err = ""
                    dbg("温度计：断网且没缓存文件，用配置里的最后值 %.1f° 顶着" % float(last["temp"]))
                else:
                    self.data = {"code": -1, "temp": None, "tmax": None,
                                 "tmin": None, "city": str(self.cfg.get("city") or "")}
                    self.err = "离线"
                    dbg("温度计：没网也没可用缓存，先显示「离线」（不隐藏、不报错）")
        # 断网时更勤快地问一句（1 分钟一次），一连上就立刻换回真值
        try:
            self.timer.start(60 * 1000 if self.stale else 10 * 60 * 1000)
        except Exception:
            pass
        self.sig_done.emit()

    # ---------- 画 ----------
    def _paint_square(self):
        """方形小卡 54×54：左边一支迷你温度计，右上天气图标 + 当前温度，右下地名"""
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing, True)
        W = float(self.width())
        H = float(self.height())
        p.setPen(Qt.NoPen)
        if not self.clear_bg:
            p.setBrush(QColor(16, 18, 24, 236))
            p.drawRoundedRect(QRectF(0, 0, W, H), 12, 12)
            p.setBrush(Qt.NoBrush)
            p.setPen(QPen(QColor(255, 255, 255, 26), 1))
            p.drawRoundedRect(QRectF(0.5, 0.5, W - 1, H - 1), 12, 12)
            p.setPen(Qt.NoPen)
        if getattr(self, "_flash", 0) > 0:
            # 单点刷新：边框亮一下再淡掉
            p.setBrush(Qt.NoBrush)
            p.setPen(QPen(QColor(120, 190, 255, int(215 * self._flash)), 1.8))
            p.drawRoundedRect(QRectF(1.0, 1.0, W - 2, H - 2), 11, 11)
            p.setPen(Qt.NoPen)

        d = self.data if isinstance(self.data, dict) else None
        t_now = d.get("temp") if d else None
        # 左上：天气图标
        self._icon(p, int(d.get("code") if d else -1), 13.0, 13.0, 7.5)

        # 左下：迷你温度计（管 + 球 + 水银）
        tmin_s, tmax_s = -20.0, 45.0
        cx = 13.0
        top_y, bot_y = 26.0, 40.0
        tube_w, ball_r = 6.0, 4.6
        ball_cy = bot_y + 2.0
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(255, 255, 255, 26))
        p.drawRoundedRect(QRectF(cx - tube_w / 2, top_y, tube_w, bot_y - top_y), 3, 3)
        p.drawEllipse(QPointF(cx, ball_cy), ball_r, ball_r)
        t = t_now if t_now is not None else tmin_s
        try:
            t = float(t)
        except Exception:
            t = tmin_s
        t = max(tmin_s, min(tmax_s, t))
        if t < 10:
            c1, c2 = QColor(80, 170, 255), QColor(140, 210, 255)
        elif t < 28:
            c1, c2 = QColor(255, 150, 60), QColor(255, 195, 110)
        else:
            c1, c2 = QColor(255, 80, 80), QColor(255, 140, 120)
        grad = QLinearGradient(0, ball_cy, 0, top_y)
        grad.setColorAt(0, c1)
        grad.setColorAt(1, c2)
        p.setBrush(QBrush(grad))
        p.drawEllipse(QPointF(cx, ball_cy), max(1.6, ball_r - 1.8), max(1.6, ball_r - 1.8))
        if t_now is not None:
            span = bot_y - top_y - 2
            fill_y = bot_y - (t - tmin_s) / (tmax_s - tmin_s) * span
            p.drawRoundedRect(QRectF(cx - (tube_w - 2.4) / 2, fill_y,
                                     tube_w - 2.4, ball_cy - fill_y + 2), 1.6, 1.6)

        # 右侧：温度大数字
        if t_now is not None:
            p.setPen(QColor(255, 255, 255, 240))
            p.setFont(QFont("Microsoft YaHei", 8, QFont.Bold))
            p.drawText(QRectF(20, 5, W - 22, 16), Qt.AlignLeft | Qt.AlignVCenter,
                       "%.0f°" % t)
            p.setPen(QColor(255, 255, 255, 150))
            p.setFont(QFont("Microsoft YaHei", 4.6))
            city = str(d.get("city") or "")
            fm = p.fontMetrics()
            while city and fm.horizontalAdvance(city) > W - 24:
                city = city[:-1]
            p.drawText(QRectF(20, 22, W - 22, 10), Qt.AlignLeft | Qt.AlignVCenter, city)
            if d.get("tmax") is not None and d.get("tmin") is not None:
                p.setPen(QColor(255, 255, 255, 120))
                p.setFont(QFont("Microsoft YaHei", 4.4))
                p.drawText(QRectF(20, 33, W - 22, 9), Qt.AlignLeft | Qt.AlignVCenter,
                           "%.0f~%.0f" % (d["tmin"], d["tmax"]))
            if getattr(self, "stale", False):
                p.setPen(Qt.NoPen)
                p.setBrush(QColor(255, 176, 90, 230))
                p.drawEllipse(QPointF(W - 7.0, H - 7.0), 2.6, 2.6)   # 右下橙点 = 离线旧数据
        else:
            p.setPen(QColor(255, 255, 255, 150))
            p.setFont(QFont("Microsoft YaHei", 5))
            p.drawText(QRectF(20, 10, W - 22, H - 20),
                       Qt.AlignLeft | Qt.AlignVCenter, self.err or "查…")
        p.end()

    def paintEvent(self, _e):
        if self.square:
            try:
                self._paint_square()
            except Exception:
                # 画崩了也不能让整个程序倒：退回「离线」空壳，再画一行占位字
                dbg("温度计绘制异常：" + traceback.format_exc()[-300:])
                self.data = {"code": -1, "temp": None, "tmax": None,
                             "tmin": None, "city": ""}
                self.err = "离线"
                try:
                    p = QPainter(self)
                    p.setPen(QColor(255, 255, 255, 160))
                    p.setFont(QFont("Microsoft YaHei", 5))
                    p.drawText(self.rect(), Qt.AlignCenter, "温度计")
                    p.end()
                except Exception:
                    pass
            return
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing, True)
        p.scale(2.0 * self.zoom, 2.0 * self.zoom)
        W, H = 88.0, 216.0
        mini = self.zoom <= 0.32          # 迷你档：只留图标、温度计和大数字

        p.setPen(Qt.NoPen)
        if not self.clear_bg:
            p.setBrush(QColor(16, 18, 24, 238))
            p.drawRoundedRect(QRectF(0, 0, W, H), 14, 14)
            p.setBrush(Qt.NoBrush)
            p.setPen(QPen(QColor(255, 255, 255, 24), 1))
            p.drawRoundedRect(QRectF(0.5, 0.5, W - 1, H - 1), 14, 14)
            p.setPen(Qt.NoPen)

        d = self.data
        code = d["code"] if d else -1
        self._icon(p, code, W / 2.0, 30.0, 18.0 if mini else 16.0)

        tmin_s, tmax_s = -20.0, 45.0
        cx = 30.0
        top_y, bot_y = 56.0, 152.0
        ball_r, tube_w = 12.5, 13.0
        ball_cy = bot_y + ball_r - 3

        p.setPen(Qt.NoPen)
        p.setBrush(QColor(255, 255, 255, 24))
        p.drawRoundedRect(QRectF(cx - tube_w / 2, top_y, tube_w, bot_y - top_y), 6.5, 6.5)
        p.drawEllipse(QPointF(cx, ball_cy), ball_r, ball_r)

        t = d["temp"] if d else tmin_s
        t = max(tmin_s, min(tmax_s, t))
        span = bot_y - top_y - 5
        fill_y = bot_y - (t - tmin_s) / (tmax_s - tmin_s) * span
        if t < 10:
            c1, c2 = QColor(80, 170, 255), QColor(140, 210, 255)
        elif t < 28:
            c1, c2 = QColor(255, 150, 60), QColor(255, 195, 110)
        else:
            c1, c2 = QColor(255, 80, 80), QColor(255, 140, 120)
        grad = QLinearGradient(0, ball_cy, 0, top_y)
        grad.setColorAt(0, c1)
        grad.setColorAt(1, c2)
        p.setPen(Qt.NoPen)
        p.setBrush(QBrush(grad))
        p.drawEllipse(QPointF(cx, ball_cy), ball_r - 3, ball_r - 3)
        if d:
            p.drawRoundedRect(QRectF(cx - (tube_w - 5) / 2, fill_y,
                                     tube_w - 5, ball_cy - fill_y + 4), 4, 4)
        p.setBrush(QColor(255, 255, 255, 40))
        p.drawRoundedRect(QRectF(cx - tube_w / 2 + 2.4, top_y + 6, 2.4, bot_y - top_y - 16), 1.2, 1.2)

        # 刻度（迷你档只留短线，数字省了才看得清）
        p.setFont(QFont("Microsoft YaHei", 5))
        for v in range(-20, 50, 10):
            yy = bot_y - (v - tmin_s) / (tmax_s - tmin_s) * span
            p.setPen(QPen(QColor(255, 255, 255, 110), 1))
            p.drawLine(QPointF(cx - tube_w / 2 - 5, yy), QPointF(cx - tube_w / 2 - 1, yy))
            if not mini:
                p.setPen(QColor(255, 255, 255, 145))
                p.drawText(QRectF(0, yy - 6, cx - tube_w / 2 - 6, 12),
                           Qt.AlignRight | Qt.AlignVCenter, str(v))

        if d:
            if mini:
                # 迷你：当前温度 + 明天的小图标
                p.setPen(QColor(255, 255, 255, 240))
                p.setFont(QFont("Microsoft YaHei", 15, QFont.Bold))
                p.drawText(QRectF(43, 42, 46, 32), Qt.AlignLeft | Qt.AlignVCenter,
                           "%.0f°" % d["temp"])
                self._icon(p, d.get("code1", -1), 76.0, 158.0, 11.0)
                if getattr(self, "stale", False):
                    p.setPen(QColor(255, 196, 120, 220))
                    p.setFont(QFont("Microsoft YaHei", 5, QFont.Bold))
                    p.drawText(QRectF(40, 60, 46, 10), Qt.AlignLeft | Qt.AlignVCenter, "离线·旧数据")
            else:
                p.setPen(QColor(255, 255, 255, 236))
                p.setFont(QFont("Microsoft YaHei", 13, QFont.Bold))
                p.drawText(QRectF(46, 46, 40, 26), Qt.AlignLeft | Qt.AlignVCenter,
                           "%.0f°" % d["temp"])
                p.setPen(QColor(255, 255, 255, 155))
                p.setFont(QFont("Microsoft YaHei", 6))
                p.drawText(QRectF(46, 72, 40, 12), Qt.AlignLeft | Qt.AlignVCenter, d["city"])
                if d["tmax"] is not None and d["tmin"] is not None:
                    p.setPen(QColor(255, 255, 255, 120))
                    p.drawText(QRectF(46, 84, 40, 12), Qt.AlignLeft | Qt.AlignVCenter,
                               "%.0f~%.0f" % (d["tmin"], d["tmax"]))
                if d.get("tmax1") is not None and d.get("tmin1") is not None:
                    self._icon(p, d.get("code1", -1), 8.0, 181.0, 7.5)
                    p.setPen(QColor(255, 255, 255, 150))
                    p.setFont(QFont("Microsoft YaHei", 5))
                    s1 = "明天 %.0f~%.0f°" % (d["tmin1"], d["tmax1"])
                    if d.get("pp1") is not None:
                        s1 += " %d%%" % d["pp1"]
                    p.drawText(QRectF(17, 175, W - 21, 12), Qt.AlignLeft | Qt.AlignVCenter, s1)
                p.setPen(QColor(255, 255, 255, 62))
                p.setFont(QFont("Microsoft YaHei", 5))
                stamp = time.strftime("%H:%M 更新", time.localtime(d["ts"]))
                if getattr(self, "stale", False):
                    stamp += " · 离线"
                p.drawText(QRectF(6, 197, W - 12, 12), Qt.AlignHCenter | Qt.AlignVCenter, stamp)
        else:
            p.setPen(QColor(255, 255, 255, 145))
            p.setFont(QFont("Microsoft YaHei", 6))
            p.drawText(QRectF(0, 90, W, 20), Qt.AlignCenter, self.err or "正在查…")

    def _icon(self, p, code, cx, cy, r):
        p.setPen(Qt.NoPen)
        if code < 0:
            p.setPen(QPen(QColor(165, 165, 165), 2))
            p.setBrush(Qt.NoBrush)
            p.drawEllipse(QPointF(cx, cy - 4), r * 0.7, r * 0.7)
            return
        if code in (0, 1):
            self._sun(p, cx - (r * 0.22 if code == 1 else 0), cy - (r * 0.18 if code == 1 else 0),
                      r * (0.78 if code == 1 else 1.0))
            if code == 1:
                self._cloud(p, cx + r * 0.5, cy + r * 0.44, r * 0.62, True)
        elif code == 2:
            self._sun(p, cx - r * 0.42, cy - r * 0.42, r * 0.66)
            self._cloud(p, cx + r * 0.12, cy + r * 0.32, r * 0.86, True)
        elif code == 3:
            self._cloud(p, cx, cy, r, False)
        elif code in (45, 48):
            self._cloud(p, cx, cy - r * 0.24, r * 0.86, False)
            p.setPen(QPen(QColor(200, 206, 218, 210), 2.2))
            for i in range(3):
                yy = cy + r * (0.26 + i * 0.2)
                p.drawLine(QPointF(cx - r * 0.72, yy), QPointF(cx + r * 0.72, yy))
        elif code in (51, 53, 55, 56, 57, 61, 63, 65, 66, 67, 80, 81, 82):
            self._cloud(p, cx, cy - r * 0.28, r * 0.86, False)
            self._rain(p, cx, cy + r * 0.14, r, 3)
        elif code in (71, 73, 75, 77, 85, 86):
            self._cloud(p, cx, cy - r * 0.28, r * 0.86, True)
            self._snow(p, cx, cy + r * 0.16, r, 3)
        elif code in (95, 96, 99):
            self._cloud(p, cx, cy - r * 0.3, r * 0.86, False)
            self._bolt(p, cx, cy + r * 0.12, r)
        else:
            self._cloud(p, cx, cy, r, True)

    def _sun(self, p, cx, cy, r):
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(255, 198, 74))
        p.drawEllipse(QPointF(cx, cy), r * 0.5, r * 0.5)
        p.setPen(QPen(QColor(255, 208, 96, 230), 2.4))
        for i in range(8):
            a = math.pi / 4 * i
            r1, r2 = r * 0.66, r * 0.92
            p.drawLine(QPointF(cx + math.cos(a) * r1, cy + math.sin(a) * r1),
                       QPointF(cx + math.cos(a) * r2, cy + math.sin(a) * r2))

    def _cloud(self, p, cx, cy, r, bright=True):
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(228, 234, 242, 240) if bright else QColor(152, 160, 172, 238))
        p.drawEllipse(QPointF(cx - r * 0.42, cy + r * 0.06), r * 0.40, r * 0.34)
        p.drawEllipse(QPointF(cx + r * 0.06, cy - r * 0.16), r * 0.52, r * 0.46)
        p.drawEllipse(QPointF(cx + r * 0.48, cy + r * 0.10), r * 0.38, r * 0.32)
        p.drawRoundedRect(QRectF(cx - r * 0.78, cy + r * 0.10, r * 1.56, r * 0.34),
                          r * 0.17, r * 0.17)

    def _rain(self, p, cx, cy, r, n):
        p.setPen(QPen(QColor(96, 176, 255), 2.6))
        for i in range(n):
            x = cx + (i - (n - 1) / 2.0) * r * 0.42
            p.drawLine(QPointF(x + r * 0.09, cy), QPointF(x - r * 0.09, cy + r * 0.32))

    def _snow(self, p, cx, cy, r, n):
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(230, 242, 255))
        for i in range(n):
            x = cx + (i - (n - 1) / 2.0) * r * 0.42
            p.drawEllipse(QPointF(x, cy + r * 0.14), r * 0.08, r * 0.08)

    def _bolt(self, p, cx, cy, r):
        path = QPainterPath()
        path.moveTo(cx + r * 0.06, cy - r * 0.04)
        path.lineTo(cx - r * 0.24, cy + r * 0.34)
        path.lineTo(cx - r * 0.02, cy + r * 0.34)
        path.lineTo(cx - r * 0.16, cy + r * 0.66)
        path.lineTo(cx + r * 0.26, cy + r * 0.24)
        path.lineTo(cx + r * 0.02, cy + r * 0.24)
        path.closeSubpath()
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(255, 216, 74))
        p.drawPath(path)

    # ---------- 拖动 / 菜单 ----------
    def export_png(self, path, clear=None):
        """把当前样子导出成一张 PNG；clear=True 时不要底板，直接透明底"""
        old = self.clear_bg
        if clear is not None:
            self.clear_bg = bool(clear)
        try:
            pm = QPixmap(self.size())
            pm.fill(Qt.transparent)
            self.render(pm)
            ok = pm.save(path)
            return ok
        finally:
            self.clear_bg = old

    def set_shape(self, shape=None):
        """形态固定了：永远 54×54 方卡，跟 wifi / 芯片 排一列（老的调用留着不炸）"""
        self.square = True
        if self.width() != 54 or self.height() != 54:
            self.setFixedSize(54, 54)
            if self.owner is not None:
                try:
                    self.owner.thermo_follow()
                except Exception:
                    pass
        self.update()

    def set_zoom(self, v=None):
        """大小也固定了：方卡就是 54×54，不再跟着滚轮变"""
        return

    def mousePressEvent(self, e):
        # 单点一下 = 刷新天气；点两下 = 设置城市（右键还有个小菜单）
        self._hover_timer.stop()
        if e.button() == Qt.RightButton:
            m = QMenu(self)
            m.addAction(TR("刷新天气（点一下）"), self.refresh)
            m.addAction(TR("设置城市…（点两下）"), self._pick_city)
            m.addSeparator()
            m.addAction(TR("隐藏温度计"), self._hide_me)
            m.exec(e.globalPosition().toPoint())
        else:
            e.accept()

    def mouseReleaseEvent(self, e):
        if e.button() == Qt.LeftButton:
            self._click_timer.start()        # 先别动，等 220ms 看有没有第二下
        super().mouseReleaseEvent(e)

    def mouseDoubleClickEvent(self, e):
        self._click_timer.stop()             # 是双击：取消刷新，改成开城市设置
        self._pick_city()

    def mouseMoveEvent(self, e):
        super().mouseMoveEvent(e)            # 固定位置，不跟手

    def enterEvent(self, e):
        self._hover_timer.start()            # 开始计时：停够 0.5 秒才弹引导
        super().enterEvent(e)

    def leaveEvent(self, e):
        self._hover_timer.stop()
        try:
            self.hover_out.emit()            # 走开就把引导收走
        except Exception:
            pass
        super().leaveEvent(e)

    # ---- 单击刷新 ----
    def _single_click(self):
        self._flash = 1.0
        self._flash_timer.start(60)
        self.refresh()

    def _flash_step(self):
        self._flash -= 0.12
        if self._flash <= 0:
            self._flash = 0.0
            self._flash_timer.stop()
        self.update()

    def _hide_me(self):
        self.cfg["thermo_on"] = False
        save_cfg(self.cfg)
        self.hide()

    def _pick_city(self):
        """点温度计就进这儿：改报哪个地方。认不出来就当场告诉一声，别静默失败。"""
        name, ok = QInputDialog.getText(self, TR("温度计 · 设置城市"),
                                        "报哪个地方（市 / 区 / 县都行）：",
                                        text=self.cfg.get("city") or "")
        if not ok or not (name or "").strip():
            return
        g = _geo(name.strip())
        if not g:
            dbg("温度计：地名 %r 没找到" % name)
            QMessageBox.information(self, "温度计", "“%s”没认出来，换个写法试试（比如：贺州市）。"
                                    % name.strip())
            return
        nm = g[0] if g[0].endswith(("市", "县", "区")) else g[0] + "市"
        self.cfg["city"] = nm
        self.cfg["city_manual"] = True
        self.cfg["thermo_on"] = True
        save_cfg(self.cfg)
        self.show()
        self.refresh()
        dbg("温度计：城市改成 %s" % nm)


class ThermoHint(QWidget):
    """温度计的用法引导：左边一张迷你卡，一指点下去冒水波——
    第一行“点一下 = 刷新天气”，第二行“点两下 = 设置城市”。播两轮自动淡出，点一下能关。"""

    _W, _H = 306, 148
    _CYCLE = 2.4

    def __init__(self):
        super().__init__(None)
        self.setWindowFlags(Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool
                            | Qt.WindowDoesNotAcceptFocus)
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WA_ShowWithoutActivating, True)
        self.setCursor(Qt.PointingHandCursor)
        self.setFixedSize(self._W, self._H)
        self.setWindowTitle(TR("温度计用法"))
        self._dark = sys_is_dark()
        self._t = 0.0
        self._cycle = 0
        self._tm = QTimer(self)
        self._tm.setInterval(40)
        self._tm.timeout.connect(self._tick)
        self._fade_anim = None

    def start(self):
        self._t = 0.0
        self._cycle = 0
        self._fade_anim = None
        self.setWindowOpacity(1.0)
        self._tm.start()
        self.show()
        self.raise_()

    def leaveEvent(self, e):
        """鼠标从卡片上走开：过一会儿自己收，不用等它播完"""
        def later():
            try:
                if not self.underMouse():
                    self._dismiss()
            except Exception:
                pass
        QTimer.singleShot(500, later)
        super().leaveEvent(e)

    def _tick(self):
        self._t += 0.033
        if self._t // self._CYCLE >= self._cycle:
            self._cycle = int(self._t // self._CYCLE)
            if self._cycle > 2:
                self._dismiss()
                return
        self.update()

    def _dismiss(self):
        if self._tm.isActive():
            self._tm.stop()
        if self._fade_anim is not None:
            return
        self._fade_anim = QPropertyAnimation(self, b"windowOpacity", self)
        self._fade_anim.setDuration(300)
        self._fade_anim.setStartValue(max(0.05, self.windowOpacity()))
        self._fade_anim.setEndValue(0.0)
        self._fade_anim.finished.connect(self.close)
        self._fade_anim.start()

    def mousePressEvent(self, _e):
        self._dismiss()

    # ---- 小卡 + 水波 ----
    def _mini_card(self, p, x, y, s, label_tone):
        p.setPen(QPen(QColor(255, 255, 255, 40), 1))
        p.setBrush(QColor(16, 18, 24, 236))
        p.drawRoundedRect(QRectF(x, y, s, s), s * 0.22, s * 0.22)
        p.setPen(Qt.NoPen)
        # 迷你温度计（管 + 球）
        cx = x + s * 0.26
        top, bot = y + s * 0.46, y + s * 0.72
        p.setBrush(QColor(255, 255, 255, 30))
        p.drawRoundedRect(QRectF(cx - s * 0.055, top, s * 0.11, bot - top), s * 0.055, s * 0.055)
        p.setBrush(QColor(255, 166, 80))
        p.drawEllipse(QPointF(cx, bot + s * 0.045), s * 0.09, s * 0.09)
        p.drawRoundedRect(QRectF(cx - s * 0.028, bot - s * 0.2, s * 0.056,
                                 s * 0.24), s * 0.028, s * 0.028)
        # 温度字 + 地名
        p.setPen(QColor(255, 255, 255, 238))
        f = QFont("Microsoft YaHei", max(5.0, s * 0.19), QFont.Bold)
        p.setFont(f)
        p.drawText(QRectF(x + s * 0.46, y + s * 0.14, s * 0.5, s * 0.42),
                   Qt.AlignLeft | Qt.AlignVCenter, "16°")
        p.setPen(QColor(255, 255, 255, 140))
        p.setFont(QFont("Microsoft YaHei", max(4.0, s * 0.115)))
        p.drawText(QRectF(x + s * 0.46, y + s * 0.56, s * 0.52, s * 0.3),
                   Qt.AlignLeft | Qt.AlignVCenter, "贺州")

    def _ripple(self, p, cx, cy, k, base=14.0):
        """k: 0→1 的水波扩散；过了 1 就不画"""
        if k <= 0 or k > 1:
            return
        r = base * (0.35 + 0.9 * k)
        a = int(190 * (1.0 - k) ** 1.6)
        if a <= 2:
            return
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(122, 172, 255, int(a * 0.35)))
        p.drawEllipse(QPointF(cx, cy), r, r)
        p.setBrush(Qt.NoBrush)
        p.setPen(QPen(QColor(150, 195, 255, a), 1.6))
        p.drawEllipse(QPointF(cx, cy), r, r)
        p.setPen(Qt.NoPen)

    def paintEvent(self, _e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing, True)
        r = QRectF(self.rect()).adjusted(1.5, 1.5, -1.5, -1.5)
        bg = QColor(24, 27, 34, 246) if self._dark else QColor(252, 252, 255, 248)
        p.setPen(QPen(QColor(122, 172, 255, 200), 1.6))
        p.setBrush(bg)
        p.drawRoundedRect(r, 13, 13)

        t = self._t % self._CYCLE
        # 标题
        f = self.font()
        f.setPointSizeF(9.2)
        f.setBold(True)
        p.setFont(f)
        p.setPen(QColor(226, 232, 244) if self._dark else QColor(38, 42, 52))
        p.drawText(QRectF(16, 9, 280, 20), Qt.AlignLeft | Qt.AlignVCenter, "温度计怎么点")

        # 第一行：点一下 = 刷新
        c1y = 38.0
        self._mini_card(p, 16.0, c1y, 46.0, True)
        # 水波：单击一下，一次
        self._ripple(p, 16 + 46 * 0.26, c1y + 46 * 0.76, min(1.0, max(0.0, (t - 0.15) / 0.55)), 15.0)
        f2 = self.font()
        f2.setPointSizeF(8.4)
        f2.setBold(False)
        p.setFont(f2)
        p.setPen(QColor(210, 218, 232) if self._dark else QColor(62, 66, 78))
        p.drawText(QRectF(76, c1y + 2, 210, 18), Qt.AlignLeft | Qt.AlignVCenter, "点一下 = 刷新天气")
        p.setPen(QColor(146, 154, 170) if self._dark else QColor(120, 118, 132))
        p.setFont(QFont("Microsoft YaHei", 7.4))
        p.drawText(QRectF(76, c1y + 22, 214, 18), Qt.AlignLeft | Qt.AlignVCenter,
                   "重新查一次天气")

        # 第二行：点两下 = 设置城市
        c2y = 94.0
        self._mini_card(p, 16.0, c2y, 40.0, True)
        k1 = min(1.0, max(0.0, (t - 1.25) / 0.45))
        k2 = min(1.0, max(0.0, (t - 1.48) / 0.45))
        self._ripple(p, 16 + 40 * 0.26, c2y + 40 * 0.76, k1, 13.0)
        self._ripple(p, 16 + 40 * 0.26, c2y + 40 * 0.76, k2, 13.0)
        p.setFont(f2)
        p.setPen(QColor(210, 218, 232) if self._dark else QColor(62, 66, 78))
        p.drawText(QRectF(76, c2y - 2, 210, 18), Qt.AlignLeft | Qt.AlignVCenter, "点两下 = 设置城市")
        p.setPen(QColor(146, 154, 170) if self._dark else QColor(120, 118, 132))
        p.setFont(QFont("Microsoft YaHei", 7.4))
        p.drawText(QRectF(76, c2y + 18, 214, 16), Qt.AlignLeft | Qt.AlignVCenter,
                   "填个地名就换过去")
        p.end()


class StatusBadges(QWidget):
    """人物右边的两个小状态图标：上面 wifi（联网）、下面芯片（本地大模型）
    - 亮起=这一路活着（联网有网 / 本地模型加载着），颜色是彩的、外面套一圈柔光
    - 断开=灰掉 + 一道红斜杠，跟"划掉"一个意思
    不吃鼠标（点穿过去），只是显示。"""

    _W, _H = 54, 100
    _ON_NET = QColor(58, 205, 133)      # 联网：绿
    _ON_LOC = QColor(126, 168, 255)     # 本地：蓝
    _OFF = QColor(112, 118, 128)        # 断开：灰
    _CUT = QColor(226, 74, 78)          # 划掉那道杠：红

    def __init__(self, owner=None):
        super().__init__(None)
        self.owner = owner
        self.net = True
        self.local = False
        self.setWindowFlags(Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool
                            | Qt.WindowTransparentForInput)
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        self.setAttribute(Qt.WA_ShowWithoutActivating, True)
        self.setFixedSize(self._W, self._H)
        self.setWindowTitle(TR("联网 / 本地"))

    def set_states(self, net=None, local=None):
        ch = False
        if net is not None and bool(net) != self.net:
            self.net = bool(net)
            ch = True
        if local is not None and bool(local) != self.local:
            self.local = bool(local)
            ch = True
        if ch:
            self.update()

    def follow(self):
        """贴着人物右边竖着摆，别挡脸、也别出屏幕"""
        o = self.owner
        if o is None:
            return
        try:
            x = o.x() + o.width() - 4
            y = o.y() + int(o.height() * 0.30)
            scr = (o.screen() or QGuiApplication.primaryScreen()).availableGeometry()
            x = max(scr.left(), min(x, scr.right() - self.width()))
            y = max(scr.top(), min(y, scr.bottom() - self.height()))
            self.move(int(x), int(y))
        except Exception:
            pass

    # ---------- 画 ----------
    def paintEvent(self, _e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing, True)
        box = 42
        for i, (on, col, kind) in enumerate(((self.net, self._ON_NET, "wifi"),
                                             (self.local, self._ON_LOC, "chip"))):
            r = QRectF((self.width() - box) / 2.0, 4 + i * 50, box, box)
            c = col if on else self._OFF
            if on:                       # 亮着：外面一圈柔光
                g = QRadialGradient(r.center(), box * 0.62)
                g.setColorAt(0.0, QColor(c.red(), c.green(), c.blue(), 70))
                g.setColorAt(1.0, QColor(c.red(), c.green(), c.blue(), 0))
                p.setPen(Qt.NoPen)
                p.setBrush(QBrush(g))
                p.drawEllipse(r.adjusted(-6, -6, 6, 6))
            if kind == "wifi":
                self._draw_wifi(p, r, c)
            else:
                self._draw_chip(p, r, c)
            if not on:                    # 断开：一道红斜杠横过去
                p.setPen(QPen(self._CUT, 2.6, Qt.SolidLine, Qt.RoundCap))
                p.drawLine(QPointF(r.left() + 6, r.bottom() - 6),
                           QPointF(r.right() - 6, r.top() + 6))
            p.setPen(Qt.NoPen)

    def _draw_wifi(self, p, r, c):
        pen = QPen(c, 3.0, Qt.SolidLine, Qt.RoundCap)
        p.setPen(pen)
        p.setBrush(Qt.NoBrush)
        cx = r.center().x()
        base = r.bottom() - 10.0
        for i, rad in enumerate((6.0, 12.0, 18.0)):
            rr = QRectF(cx - rad, base - rad, rad * 2, rad * 2)
            p.drawArc(rr, 35 * 16, 110 * 16)      # 往上开的三道弧
        p.setPen(Qt.NoPen)
        p.setBrush(c)
        p.drawEllipse(QPointF(cx, base - 3.0), 2.6, 2.6)
        p.setBrush(Qt.NoBrush)

    def _draw_chip(self, p, r, c):
        pen = QPen(c, 2.4, Qt.SolidLine, Qt.RoundCap)
        p.setPen(pen)
        p.setBrush(Qt.NoBrush)
        sq = QRectF(r.center().x() - 10.5, r.center().y() - 10.5, 21, 21)
        p.drawRoundedRect(sq, 4, 4)
        p.drawRoundedRect(sq.adjusted(5, 5, -5, -5), 2, 2)   # 中间那颗"芯"
        cy = sq.center().y()
        for k in (-7.0, -2.5, 2.0, 6.5):                      # 左右各四条引脚
            p.drawLine(QPointF(sq.left() - 4.0, cy + k), QPointF(sq.left(), cy + k))
            p.drawLine(QPointF(sq.right(), cy + k), QPointF(sq.right() + 4.0, cy + k))


def _win_cursor():
    """Win32 的光标位置（跟窗口同一个坐标系）"""
    try:
        import ctypes
        from ctypes import wintypes
        pt = wintypes.POINT()
        if not ctypes.windll.user32.GetCursorPos(ctypes.byref(pt)):
            return None
        return (pt.x, pt.y)
    except Exception:
        return None


def _win_rect(hwnd):
    """某个窗口的屏幕矩形（左, 上, 右, 下）"""
    try:
        import ctypes
        from ctypes import wintypes
        r = wintypes.RECT()
        if not ctypes.windll.user32.GetWindowRect(int(hwnd), ctypes.byref(r)):
            return None
        return (r.left, r.top, r.right, r.bottom)
    except Exception:
        return None


class UsageBars(QWidget):
    """人物右边那列图标最上面一格：GPU / 显存 / 内存 三根小竖条（2026-12-15）。

    - 形状照用户给的那张「一格格叠起来的小柱」：六格，从下往上亮，暗格是同一色的 1/10
    - 三根从左到右：G＝GPU 占用（青绿）、V＝显存占用（蓝）、M＝内存占用（琥珀）
    - 没数据（比如没有 N 卡 / 驱动没装）就整根灰着，顶上不打点
    - 鼠标停上去有 tooltip 报具体数字（点一下就点在那块上，别的都不挡）
    数值每 2 秒采一次，nvidia-smi 放到后台线程里跑，绝不卡画面。
    """

    sig_data = Signal(object)

    _W, _H = 54, 62
    _SEG = 6
    _COLS = ((96, 226, 196), (122, 176, 255), (255, 188, 104))
    _TAGS = ("G", "V", "M")
    _NAME = ("GPU", "显存", "内存")

    def __init__(self, owner=None, cfg=None):
        super().__init__(None)
        self.owner = owner
        self.cfg = cfg if isinstance(cfg, dict) else {}
        self.vals = [None, None, None]      # 0.0~1.0；None＝没数据
        self._detail = ["—", "—", "—"]
        self._th = None
        self._lock = threading.Lock()
        # 这一块不收键盘焦点、也不抢激活；但要能吃到鼠标，鼠标停上去才有数字可看
        self.setWindowFlags(Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool
                            | Qt.WindowDoesNotAcceptFocus)
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WA_ShowWithoutActivating, True)
        self.setFixedSize(self._W, self._H)
        self.setMouseTracking(True)               # 不用按下，移过去就知道停在哪根上了
        self._hover = -1                          # 现在鼠标压在哪一根（0=G 1=V 2=M）
        self.setWindowTitle(TR("占用（GPU/显存/内存）"))
        self.setToolTip(TR("GPU / 显存 / 内存 占用"))
        # 说明用自己画的小气泡，不靠系统 tooltip（她本人那张窗有时压在上面，鼠标就进不来）
        self._tip = QLabel(None)
        self._tip.setWindowFlags(Qt.ToolTip | Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint
                                 | Qt.WindowTransparentForInput | Qt.WindowDoesNotAcceptFocus)
        self._tip.setAttribute(Qt.WA_ShowWithoutActivating, True)
        self._tip.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        self._tip.setStyleSheet("QLabel{background:rgba(16,19,26,238);color:#dfe7ee;"
                                "border:1px solid rgba(122,176,255,110);border-radius:8px;"
                                "padding:5px 9px;font-size:9pt;}")
        self._tip.hide()
        self._poll_tm = QTimer(self)
        self._poll_tm.setInterval(120)
        self._poll_tm.timeout.connect(self._poll_cursor)
        self._poll_tm.start()
        self.sig_data.connect(self._apply)
        self._tm = QTimer(self)
        self._tm.setInterval(6000)
        self._tm.timeout.connect(self._kick)
        self._tm.start()
        QTimer.singleShot(1500, self._kick)

    # ---------- 采数 ----------
    @staticmethod
    def _no_win():
        return getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000)

    @classmethod
    def _gpu_pair(cls):
        """返回 (GPU占用, 显存占用, GPU说明, 显存说明)；没有 N 卡就全 None / 空串"""
        for exe in ("nvidia-smi", r"C:\Windows\System32\nvidia-smi.exe",
                    r"C:\Program Files\NVIDIA Corporation\NVSMI\nvidia-smi.exe"):
            try:
                out = subprocess.run(
                    [exe, "--query-gpu=utilization.gpu,memory.used,memory.total",
                     "--format=csv,noheader,nounits"],
                    capture_output=True, text=True, timeout=4,
                    creationflags=cls._no_win())
                txt = (out.stdout or "").strip().splitlines()
                if not txt:
                    continue
                parts = [x.strip() for x in txt[0].split(",")]
                if len(parts) < 3:
                    continue
                u = float(parts[0]); used = float(parts[1]); tot = float(parts[2])
                vram = (used / tot) if tot > 0 else None
                return (max(0.0, min(1.0, u / 100.0)), vram,
                        "%.0f%%" % u,
                        "%.1f/%.0f GB" % (used / 1024.0, tot / 1024.0))
            except Exception:
                continue
        return (None, None, "", "")

    @staticmethod
    def _ram():
        """内存占用：GlobalMemoryStatusEx，纯 ctypes，不用装 psutil"""
        try:
            class _MS(ctypes.Structure):
                _fields_ = [("dwLength", ctypes.c_ulong),
                            ("dwMemoryLoad", ctypes.c_ulong),
                            ("ullTotalPhys", ctypes.c_ulonglong),
                            ("ullAvailPhys", ctypes.c_ulonglong),
                            ("ullTotalPageFile", ctypes.c_ulonglong),
                            ("ullAvailPageFile", ctypes.c_ulonglong),
                            ("ullTotalVirtual", ctypes.c_ulonglong),
                            ("ullAvailVirtual", ctypes.c_ulonglong),
                            ("ullAvailExtendedVirtual", ctypes.c_ulonglong)]
            m = _MS()
            m.dwLength = ctypes.sizeof(_MS)
            if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m)) and m.ullTotalPhys:
                ratio = (m.ullTotalPhys - m.ullAvailPhys) / float(m.ullTotalPhys)
                used_gb = (m.ullTotalPhys - m.ullAvailPhys) / (1024.0 ** 3)
                tot_gb = m.ullTotalPhys / (1024.0 ** 3)
                return (max(0.0, min(1.0, ratio)),
                        "%.1f/%.0f GB" % (used_gb, tot_gb))
        except Exception:
            pass
        return (None, "")

    def _sample(self):
        gu, gv, gutil, gmem = self._gpu_pair()
        ru, rd = self._ram()
        self.sig_data.emit(((gu, gv, ru), (gutil, gmem, rd)))

    def _kick(self):
        if self._th is not None and self._th.is_alive():
            return
        self._th = threading.Thread(target=self._sample, daemon=True)
        self._th.start()

    def _apply(self, payload):
        try:
            vals, detail = payload
        except Exception:
            return
        ch = False
        for i in range(3):
            v = vals[i] if i < len(vals) else None
            if v != self.vals[i]:
                self.vals[i] = v
                ch = True
        self._detail = list(detail) if detail else self._detail
        tips = []
        for i, nm in enumerate(self._NAME):
            v = self.vals[i]
            tips.append("%s %s" % (nm, self._detail[i] if v is not None else "没数据"))
        self.setToolTip(self._tip_for(self._hover) if self._hover >= 0 else " · ".join(tips))
        if ch:
            self.update()

    # ---------- 摆位：贴在 wifi 上面一格（没有 wifi 就按人物算） ----------
    def follow(self):
        o = self.owner
        if o is None:
            return
        try:
            scr = (o.screen() or QGuiApplication.primaryScreen()).availableGeometry()
            b = getattr(o, "badges", None)
            if b is not None and b.isVisible():
                x, y = b.x(), b.y() - self.height() - 6
            else:
                x = o.x() + o.width() - 4
                y = o.y() + int(o.height() * 0.30) - self.height() - 6
            x = max(scr.left(), min(x, scr.right() - self.width()))
            y = max(scr.top(), min(y, scr.bottom() - self.height()))
            self.move(int(x), int(y))
        except Exception:
            pass

    # ---------- 每根条的位置（画和“停在谁上面”共用这一份） ----------
    def _bar_geom(self):
        W, H = float(self.width()), float(self.height())
        gap = 4.0
        bw = (W - gap * 2 - 8.0) / 3.0
        top = 4.0
        bar_h = H - 16.0
        out = []
        for i in range(3):
            out.append(QRectF(4.0 + i * (bw + gap), top, bw, bar_h))
        return out, bar_h, gap, bw

    def _bar_at(self, pos):
        """鼠标压在哪一根上？压在哪根都不算就 -1"""
        try:
            rects, _bh, _gap, _bw = self._bar_geom()
            for i, r in enumerate(rects):
                if QRectF(r.left() - 2, 0, r.width() + 4, self.height()).contains(pos):
                    return i
        except Exception:
            pass
        return -1

    def _tip_for(self, i):
        v = self.vals[i]
        nm = self._NAME[i]
        d = self._detail[i] if i < len(self._detail) else ""
        if v is None:
            return ("%s：这台机器没读到（没有 N 卡 / 驱动没装好），这根一直灰着" % nm
                    if i < 2 else "%s：没读到" % nm)
        pct = int(round(v * 100))
        if i == 0:
            return "GPU 占用 %d%%（显卡算力这一会儿被用掉多少）" % pct
        if i == 1:
            return "显存占用 %d%%（%s）" % (pct, d or "—")
        return "内存占用 %d%%（%s）" % (pct, d or "—")

    def _tip_all(self):
        return " · ".join("%s %s" % (self._NAME[i], self._detail[i] if self.vals[i] is not None else "没数据")
                          for i in range(3))

    def _pop_tip(self, i):
        """在光标旁边把这一根的说明摆出来"""
        if i < 0:
            self._tip.hide()
            return
        self._tip.setText(self._tip_for(i))
        self._tip.adjustSize()
        scr = QGuiApplication.screenAt(self.frameGeometry().center()) or QGuiApplication.primaryScreen()
        a = scr.availableGeometry()
        x = self.x() + self.width() + 8          # 贴在这块右边，别盖住条子
        y = self.y() + 6
        if x + self._tip.width() > a.right():    # 右边放不下就往左摆
            x = self.x() - self._tip.width() - 8
        if y + self._tip.height() > a.bottom():
            y = a.bottom() - self._tip.height() - 6
        self._tip.move(x, y)
        self._tip.show()
        self._tip.raise_()

    def _poll_cursor(self):
        try:
            if not self.isVisible():
                if self._hover != -1:
                    self._hover = -1
                    self._tip.hide()
                return
            # 这台机器是 2 倍缩放，QCursor 跟窗口坐标差着倍率，别猜——
            # 直接用 Win32 问「光标在哪、这块窗口在哪」，按比例折算成这块自己的坐标，几倍缩放都对
            pt, rc = _win_cursor(), _win_rect(int(self.winId()))
            if pt is None or rc is None:
                return
            w = max(1, rc[2] - rc[0]); h = max(1, rc[3] - rc[1])
            lx = (pt[0] - rc[0]) * self.width() / float(w)
            ly = (pt[1] - rc[1]) * self.height() / float(h)
            i = self._bar_at(QPointF(lx, ly))
            if i != self._hover:
                self._hover = i
                self.update()
                self._pop_tip(i)
        except Exception:
            pass

    def mouseMoveEvent(self, e):
        i = self._bar_at(e.position())
        self._pop_tip(i)
        if i != self._hover:
            self._hover = i
            self.setToolTip(self._tip_for(i) if i >= 0 else self._tip_all())
            self.setCursor(Qt.WhatsThisCursor if i >= 0 else Qt.ArrowCursor)
            self.update()

    def leaveEvent(self, _e):
        if self._hover != -1:
            self._hover = -1
            self.setToolTip(self._tip_all())
            try:
                self._tip.hide()
            except Exception:
                pass
            self.update()

    # ---------- 画 ----------
    def paintEvent(self, _e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing, True)
        W, H = float(self.width()), float(self.height())
        gap = 4.0
        bw = (W - gap * 2 - 8.0) / 3.0          # 三根条的宽
        top = 4.0
        bar_h = H - 16.0                         # 底下留 12px 写 G / V / M
        seg_h = (bar_h - (self._SEG - 1) * 2.0) / self._SEG
        for i in range(3):
            col = QColor(*self._COLS[i])
            x = 4.0 + i * (bw + gap)
            v = self.vals[i]
            # 亮几格：0.01 也算一格，100% 满格
            lit = 0 if v is None else max(1, int(round(v * self._SEG)))
            if v is not None and v <= 0.0:
                lit = 0
            for k in range(self._SEG):        # 从下往上数第 k 格
                y = top + bar_h - (k + 1) * seg_h - k * 2.0
                r = QRectF(x, y, bw, seg_h)
                on = k < lit
                if on:
                    c = QColor(col)
                    c.setAlpha(255)
                    # 底下那几格更亮一点，像图里那样往上渐暗
                    a = 255 if k == 0 else int(255 - 40 * (k / float(max(1, self._SEG - 1))))
                    c.setAlpha(max(120, a))
                    g = QRadialGradient(r.center(), bw * 1.05)
                    g.setColorAt(0.0, QColor(c.red(), c.green(), c.blue(), 46))
                    g.setColorAt(1.0, QColor(c.red(), c.green(), c.blue(), 0))
                    p.setPen(Qt.NoPen)
                    p.setBrush(QBrush(g))
                    p.drawEllipse(r.adjusted(-2, -1, 2, 1))
                    p.setBrush(c)
                    p.drawRoundedRect(r, 1.6, 1.6)
                else:
                    c = QColor(col)
                    c.setAlpha(26 if v is not None else 14)
                    p.setPen(Qt.NoPen)
                    p.setBrush(c)
                    p.drawRoundedRect(r, 1.6, 1.6)
            if self._hover == i:              # 鼠标停在这根上：外面套一圈亮边
                p.setBrush(Qt.NoBrush)
                p.setPen(QPen(QColor(col.red(), col.green(), col.blue(), 150), 1.0))
                p.drawRoundedRect(QRectF(x - 2.0, top - 2.0, bw + 4.0, bar_h + 4.0), 4.0, 4.0)
                p.setPen(Qt.NoPen)
            # 底部小字：G / V / M
            f = QFont(self.font())
            f.setPointSizeF(6.6)
            p.setFont(f)
            tc = QColor(col)
            tc.setAlpha(215 if v is not None else 90)
            p.setPen(tc)
            p.drawText(QRectF(x, top + bar_h + 1.0, bw, 12.0),
                       Qt.AlignHCenter | Qt.AlignVCenter, self._TAGS[i])
        p.end()


class ChatOrb(QWidget):
    """人物右边那颗「聊天」小图标：点一下，聊天窗从这个位置长出来。
    自己画的气泡（不依赖图片），带一点呼吸光，hover 变亮。"""

    clicked = Signal()

    _S = 46

    def __init__(self, owner=None):
        super().__init__(None)
        self.owner = owner
        self._hover = False
        self._phase = 0.0
        self._open = False          # 聊天窗开着吗（开着就不转跑马灯）
        self.setWindowFlags(Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool
                            | Qt.WindowDoesNotAcceptFocus)
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WA_ShowWithoutActivating, True)
        self.setFixedSize(self._S, self._S)
        self.setCursor(Qt.PointingHandCursor)
        self.setToolTip(TR("点我聊天 / 再点一下收起（小键盘 .）"))
        self.setWindowTitle(TR("AI聊天窗"))
        self._tm = QTimer(self)
        self._tm.setInterval(40)
        self._tm.timeout.connect(self._tick)
        self._tm.start()

    def set_open(self, on):
        """聊天窗开了：跑马灯停下；收起了：跑马灯转起来（提示可以点）"""
        on = bool(on)
        if on == self._open:
            return
        self._open = on
        self.update()

    def _tick(self):
        self._phase = (self._phase + 0.02) % 1.0
        self.update()

    def follow(self):
        """贴在人物头右上方（wifi / 芯片那两个灯在上面一点的位置）"""
        o = self.owner
        if o is None:
            return
        try:
            x = o.x() + o.width() - 10
            y = o.y() + max(2, int(o.height() * 0.02))
            scr = (o.screen() or QGuiApplication.primaryScreen()).availableGeometry()
            x = max(scr.left(), min(x, scr.right() - self.width()))
            y = max(scr.top(), min(y, scr.bottom() - self.height()))
            self.move(int(x), int(y))
        except Exception:
            pass

    def center_global(self):
        return self.mapToGlobal(self.rect().center())

    def enterEvent(self, _e):
        self._hover = True
        self.update()

    def leaveEvent(self, _e):
        self._hover = False
        self.update()

    def mouseReleaseEvent(self, e):
        if e.button() == Qt.LeftButton and self.rect().contains(e.position().toPoint()):
            self.clicked.emit()

    def paintEvent(self, _e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing, True)
        r = QRectF(self.rect()).adjusted(3, 3, -3, -3)
        cx, cy = r.center().x(), r.center().y()
        # 呼吸光
        glow = 0.30 + 0.30 * (0.5 + 0.5 * math.sin(self._phase * math.tau))
        base = QColor(122, 172, 255)
        g = QRadialGradient(QPointF(cx, cy), r.width() * 0.62)
        g.setColorAt(0.0, QColor(base.red(), base.green(), base.blue(), int(90 * glow + 40)))
        g.setColorAt(1.0, QColor(base.red(), base.green(), base.blue(), 0))
        p.setPen(Qt.NoPen)
        p.setBrush(QBrush(g))
        p.drawEllipse(r.adjusted(-4, -4, 4, 4))
        # 圆底
        bg = QColor(28, 34, 48, 240) if sys_is_dark() else QColor(255, 255, 255, 245)
        p.setBrush(bg)
        p.setPen(QPen(QColor(base.red(), base.green(), base.blue(),
                             255 if self._hover else 190), 1.8))
        p.drawEllipse(r)
        # 气泡：圆角框 + 小尾巴 + 三个点
        col = QColor(126, 178, 255) if sys_is_dark() else QColor(56, 108, 216)
        p.setPen(QPen(col, 2.0, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
        p.setBrush(Qt.NoBrush)
        bw, bh = 22.0, 16.0
        box = QRectF(cx - bw / 2, cy - bh / 2 - 1.5, bw, bh)
        p.drawRoundedRect(box, 5.0, 5.0)
        p.drawLine(QPointF(cx - 4.0, box.bottom()),
                   QPointF(cx - 6.5, box.bottom() + 4.0))      # 尾巴
        p.drawLine(QPointF(cx - 6.5, box.bottom() + 4.0),
                   QPointF(cx - 0.5, box.bottom()))
        p.setPen(Qt.NoPen)
        p.setBrush(col)
        for k in (-5.0, 0.0, 5.0):
            p.drawEllipse(QPointF(cx + k, box.center().y()), 1.5, 1.5)
        # 聊天窗收起来的时候：外圈转跑马灯，提示「点我」
        if not self._open:
            ring = r.adjusted(-1.6, -1.6, 1.6, 1.6)
            head = QColor(176, 216, 255, 250) if sys_is_dark() else QColor(52, 104, 214, 240)
            mid = QColor(122, 172, 255, 190) if sys_is_dark() else QColor(66, 124, 226, 175)
            gg = QConicalGradient(ring.center(), -(self._phase * 360.0))
            gg.setColorAt(0.00, head)
            gg.setColorAt(0.10, mid)
            gg.setColorAt(0.24, QColor(mid.red(), mid.green(), mid.blue(), 0))
            gg.setColorAt(0.76, QColor(mid.red(), mid.green(), mid.blue(), 0))
            gg.setColorAt(0.90, mid)
            gg.setColorAt(1.00, head)
            p.save()
            p.setOpacity(0.34)
            pen = QPen(QBrush(gg), 5.4)
            pen.setCapStyle(Qt.RoundCap)
            p.setPen(pen)
            p.setBrush(Qt.NoBrush)
            p.drawEllipse(ring)
            p.restore()
            pen = QPen(QBrush(gg), 2.1)
            pen.setCapStyle(Qt.RoundCap)
            p.setPen(pen)
            p.setBrush(Qt.NoBrush)
            p.drawEllipse(ring)
        p.end()


class ScalePanel(QWidget):
    """萌宠大小的无级调整条：拖一下滑块，萌宠实时变大变小"""

    def __init__(self, pet):
        super().__init__(None)
        from PySide6.QtWidgets import QSlider
        self.pet = pet
        self.setWindowFlags(Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool)
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setFixedSize(320, 96)
        self.setWindowTitle(TR("萌宠大小"))
        lay = QVBoxLayout(self)
        lay.setContentsMargins(18, 12, 18, 12)
        lay.setSpacing(8)
        self.lab = QLabel("")
        self.lab.setStyleSheet("color:%s;font-size:12px;"
                               % ("#e8edf7" if sys_is_dark() else "#2b2733"))
        self.sld = QSlider(Qt.Horizontal)
        self.sld.setRange(10, 190)          # 10% ~ 190%，滑块正中间正好是 100%
        self.sld.setValue(max(10, min(190, int(round(pet.scale * 100)))))
        self.sld.valueChanged.connect(self._moved)
        lay.addWidget(self.lab)
        lay.addWidget(self.sld)
        self._moved(self.sld.value())

    def _moved(self, v):
        self.pet.apply_scale(v / 100.0)
        tag = "（中间 100%）" if abs(v - 100) <= 2 else ""
        self.lab.setText(TR("萌宠大小 %d%%%s　拖完双击关掉") % (v, tag))

    def paintEvent(self, _e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing, True)
        p.setPen(Qt.NoPen)
        if sys_is_dark():
            p.setBrush(QColor(18, 19, 23, 235))            # 深色系统：黑底
            edge = QColor(255, 255, 255, 26)
        else:
            p.setBrush(QColor(252, 250, 255, 240))         # 浅色系统：白底
            edge = QColor(0, 0, 0, 28)
        p.drawRoundedRect(QRectF(0, 0, self.width(), self.height()), 14, 14)
        p.setBrush(Qt.NoBrush)
        p.setPen(QPen(edge, 1))
        p.drawRoundedRect(QRectF(0.5, 0.5, self.width() - 1, self.height() - 1), 14, 14)

    def mouseDoubleClickEvent(self, e):
        save_cfg(self.pet.cfg)
        self.close()



class AlphaPanel(QWidget):
    """菜单透明的无级调整条：拖一下，右键菜单立刻变透 / 变实"""

    def __init__(self, pet):
        super().__init__(None)
        from PySide6.QtWidgets import QSlider
        self.pet = pet
        self.setWindowFlags(Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool)
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setFixedSize(320, 96)
        self.setWindowTitle(TR("菜单透明度"))
        lay = QVBoxLayout(self)
        lay.setContentsMargins(18, 12, 18, 12)
        lay.setSpacing(8)
        self.lab = QLabel("")
        self.lab.setStyleSheet("color:#e8edf7;font-size:12px;")
        self.sld = QSlider(Qt.Horizontal)
        self.sld.setRange(30, 100)          # 30% 很透，100% 实心
        self.sld.setValue(int(round(pet.menu_alpha() * 100)))
        self.sld.valueChanged.connect(self._moved)
        lay.addWidget(self.lab)
        lay.addWidget(self.sld)
        self._t = QTimer(self)
        self._t.setSingleShot(True)
        self._t.setInterval(60)
        self._t.timeout.connect(lambda: self.pet.apply_menu_alpha())
        self._moved(self.sld.value())
        try:
            g = pet.frameGeometry()
            self.move(g.x() - 336, g.y() + 60)
        except Exception:
            pass

    def _moved(self, v):
        self.pet.cfg["menu_alpha"] = v / 100.0
        self.pet.apply_menu_alpha(v / 100.0)
        self._t.start()
        tag = "（越往左越透，能看见桌面）" if v < 100 else ""
        self.lab.setText(TR("菜单透明度 %d%%%s　拖完双击关掉") % (v, tag))

    def paintEvent(self, _e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing, True)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(22, 24, 32, 242))
        p.drawRoundedRect(QRectF(0, 0, self.width(), self.height()), 14, 14)
        p.setBrush(Qt.NoBrush)
        p.setPen(QPen(QColor(255, 255, 255, 26), 1))
        p.drawRoundedRect(QRectF(0.5, 0.5, self.width() - 1, self.height() - 1), 14, 14)

    def mouseDoubleClickEvent(self, e):
        save_cfg(self.pet.cfg)
        self.close()


class RatePanel(QWidget):
    """说话快慢的无级调整条：拖一下滑块，下一句就是新语速"""

    def __init__(self, pet):
        super().__init__(None)
        from PySide6.QtWidgets import QSlider
        self.pet = pet
        self.setWindowFlags(Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool)
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setFixedSize(320, 96)
        self.setWindowTitle(TR("语速"))
        lay = QVBoxLayout(self)
        lay.setContentsMargins(18, 12, 18, 12)
        lay.setSpacing(8)
        self.lab = QLabel("")
        self.lab.setStyleSheet("color:%s;font-size:12px;"
                               % ("#e8edf7" if sys_is_dark() else "#2b2733"))
        self.sld = QSlider(Qt.Horizontal)
        self.sld.setRange(-50, 80)          # -50% 很慢，+80% 很快
        self.sld.setValue(max(-50, min(80, pet.rate_pct())))
        self.sld.valueChanged.connect(self._moved)
        lay.addWidget(self.lab)
        lay.addWidget(self.sld)
        self._moved(self.sld.value())

    def _moved(self, v):
        self.pet.cfg["rate"] = "%+d%%" % v
        shown = "0%" if v == 0 else "%+d%%" % v
        tag = "（默认值）" if v == 8 else ("（正常语速）" if v == 0 else "")
        self.lab.setText(TR("语速 %s%s　拖完双击关掉") % (shown, tag))

    def paintEvent(self, _e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing, True)
        p.setPen(Qt.NoPen)
        if sys_is_dark():
            p.setBrush(QColor(18, 19, 23, 235))
            edge = QColor(255, 255, 255, 26)
        else:
            p.setBrush(QColor(252, 250, 255, 240))
            edge = QColor(0, 0, 0, 28)
        p.drawRoundedRect(QRectF(0, 0, self.width(), self.height()), 14, 14)
        p.setBrush(Qt.NoBrush)
        p.setPen(QPen(edge, 1))
        p.drawRoundedRect(QRectF(0.5, 0.5, self.width() - 1, self.height() - 1), 14, 14)

    def mouseDoubleClickEvent(self, e):
        save_cfg(self.pet.cfg)
        dbg("语速改为 %s" % self.pet.cfg.get("rate"))
        self.close()


# 现场录音的朗读稿：常用音素都覆盖到，没有生僻字和数字，正常语速念一遍 10 秒左右
CLONE_SCRIPT = "你好呀，我是MOCO。今天天气不错，风不大，正好坐下来聊聊天。你慢慢说，我一直在听。"


class RecordDialog(QDialog):
    """现场录参考音：给稿子、倒计时、录完认一遍核对念得准不准"""

    sig_finish = Signal(object)

    def __init__(self, parent, on_done, default_name="我的声音"):
        super().__init__(parent)
        self.on_done = on_done
        self.name = default_name
        self._sec = 15.0
        self._timer = None
        self._t0 = 0.0
        self._busy = False
        self.setWindowTitle(TR("现场录一段（照着念）"))
        self.setStyleSheet(
            "QDialog{background:#1b1d24;} QLabel{color:#e8edf7;font-size:13px;}"
            "QLineEdit{background:#22252e;color:#fff;border:1px solid #3b4050;"
            "border-radius:6px;padding:5px 8px;font-size:13px;}"
            "QPushButton{background:#2d3140;color:#e7e9f0;border:1px solid #3b4050;"
            "border-radius:7px;padding:6px 16px;font-size:13px;}"
            "QPushButton:hover{background:#3a4054;}"
            "QPushButton#go{background:#b0436f;border-color:#c95584;font-weight:600;}"
            "QProgressBar{background:#22252e;border:1px solid #3b4050;border-radius:6px;"
            "height:10px;text-align:center;color:#cfd3de;}"
            "QProgressBar::chunk{background:#b0436f;border-radius:5px;}")
        self.resize(430, 330)

        lay = QVBoxLayout(self)
        lay.setContentsMargins(16, 14, 16, 14)
        lay.setSpacing(10)

        row = QHBoxLayout()
        row.addWidget(QLabel(TR("名字")))
        self.ed = QLineEdit(default_name)
        row.addWidget(self.ed, 1)
        lay.addLayout(row)

        lay.addWidget(QLabel(TR("照着下面这段念一遍，别抢、别念错字：")))
        self.txt = QLabel(CLONE_SCRIPT)
        self.txt.setWordWrap(True)
        self.txt.setTextInteractionFlags(Qt.TextSelectableByMouse)
        self.txt.setStyleSheet(
            "background:#22252e;color:#fff;border:1px solid #3b4050;border-radius:8px;"
            "padding:12px;font-size:17px;line-height:150%;")
        lay.addWidget(self.txt)

        self.status = QLabel(TR("点「开始录音」，3 秒后开口，慢慢念完这段（约 15 秒）"))
        self.status.setStyleSheet("color:#9aa3b8;font-size:12px;")
        lay.addWidget(self.status)

        self.bar = QProgressBar()
        self.bar.setRange(0, 100)
        self.bar.setValue(0)
        lay.addWidget(self.bar)

        btns = QHBoxLayout()
        btns.addStretch(1)
        self.b_cancel = QPushButton(TR("取消"))
        self.b_go = QPushButton(TR("开始录音"))
        self.b_go.setObjectName("go")
        self.b_go.setMinimumWidth(110)
        btns.addWidget(self.b_cancel)
        btns.addWidget(self.b_go)
        lay.addLayout(btns)

        self.b_cancel.clicked.connect(self.reject)
        self.b_go.clicked.connect(self._start)
        self.sig_finish.connect(self._finished)

    def _start(self):
        name = (self.ed.text() or "").strip().replace("\\", "").replace("/", "")
        if not name:
            self.status.setText(TR("先给它起个名字"))
            return
        if self._busy:
            return
        self.name = name
        self._busy = True
        self.b_go.setEnabled(False)
        self.b_cancel.setText(TR("放弃这次"))
        self.bar.setValue(0)
        self._t0 = time.time()
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._tick)
        self._timer.start(150)
        threading.Thread(target=self._work, daemon=True).start()

    def _tick(self):
        el = time.time() - self._t0
        if el < 3:
            self.status.setText(TR("准备… %d") % max(1, int(3 - el + 0.99)))
            return
        rec = el - 3
        self.bar.setValue(int(min(1.0, rec / self._sec) * 100))
        if rec < self._sec:
            self.status.setText(TR("正在录… 还剩 %d 秒") % max(0, int(self._sec - rec + 0.99)))
        else:
            self.status.setText(TR("录制结束，正在核对…"))

    def _work(self):
        time.sleep(3.0)
        tmp = Path(tempfile.gettempdir()) / ("clone_rec_%d.wav" % int(time.time()))
        try:
            p = record_wav(self._sec, tmp)
        except Exception as e:
            self.sig_finish.emit(("err", "录音失败：%s" % e))
            return
        if not p or not Path(p).exists():
            self.sig_finish.emit(("err", "没录上，看看麦克风有没有被别的程序占着"))
            return
        # 先收拾录音：去静音/轰声、归音量、转 24k——F5 吃这种参考音最像
        clean = Path(tempfile.gettempdir()) / ("clone_ref_%d.wav" % int(time.time()))
        info = prep_ref_wav(p, clean)
        use = str(clean) if info.get("ok") else str(p)
        got = ""
        try:
            m = whisper_model()
            segs, _info = m.transcribe(use, language="zh", vad_filter=True)
            got = "".join(s.text for s in segs).strip()
        except Exception:
            pass
        self.sig_finish.emit(("ok", (self.name, use, got, info)))

    @staticmethod
    def _norm(s):
        return re.sub(r"[\s，。！？、,.!?;；:：\"“”'‘’]", "", s or "")

    def _finished(self, payload):
        kind, data = payload
        if self._timer:
            self._timer.stop()
            self._timer = None
        if kind == "err":
            self._busy = False
            self.b_go.setEnabled(True)
            self.b_cancel.setText(TR("取消"))
            self.status.setText(str(data))
            return
        name, wav, got, info = data
        import difflib
        ratio = difflib.SequenceMatcher(None, self._norm(got), self._norm(CLONE_SCRIPT)).ratio() if got else 0.0
        pct = int(round(ratio * 100))
        # 参考文本要跟音频对得上：念得准就用原稿（最干净），差一点就用听写结果（更贴音频）
        ref_text = CLONE_SCRIPT if (not got or pct >= 88) else got
        tips = []
        if not info.get("ok"):
            tips.append("这段不太适合克隆：人声 %.1f 秒、%0.fdB、信噪比 %.0fdB"
                        % (info.get("sec") or 0, info.get("peak_db") or -99, info.get("snr_db") or 0))
        if got and pct < 75:
            tips.append("念得不太准（对上 %d%%）" % pct)
        if tips:
            self.status.setText("；".join(tips) + "，最好重录一遍（已存的也能用，但没那么像）")
        else:
            self.status.setText(TR("录好了（人声 %.1f 秒%s）") % (
                info.get("sec") or 0, "，对上 %d%%" % pct if got else ""))
        self.bar.setValue(100)
        try:
            self.on_done(name, wav, ref_text, info)
        except Exception as e:
            dbg("录制回调失败 %r" % (e,))
        self.accept()

    def reject(self):
        if self._timer:
            self._timer.stop()
            self._timer = None
        super().reject()


class UpdateDownloader(QDialog):
    """在线更新：先问 GitHub 要真地址（直连/代理轮着试），再流着下到临时目录，
    下完把文件交给主窗口去装。窗口只管进度和取消。"""

    sig_prog = Signal(int, str)        # (百分比, 状态字)
    sig_done = Signal(bool, str)       # (成没成, 文件路径 或 失败原因)

    def __init__(self, parent, ver):
        super().__init__(parent)
        self.ver = str(ver or APP_VERSION).strip().lstrip("vV")
        self._cancel = False
        self._dest = ""
        self.setWindowTitle(TR("更新到 v%s") % self.ver)
        self.setMinimumWidth(460)
        self.setStyleSheet(
            "QDialog{background:#1b1d24;} QLabel{color:#e8edf7;font-size:13px;}"
            "QPushButton{background:#2d3140;color:#e7e9f0;border:1px solid #3b4050;"
            "border-radius:7px;padding:6px 16px;font-size:13px;}"
            "QPushButton:hover{background:#3a4054;}"
            "QProgressBar{background:#22252e;border:1px solid #3b4050;border-radius:6px;"
            "height:12px;text-align:center;color:#cfd3de;}"
            "QProgressBar::chunk{background:#3d7bd6;border-radius:5px;}")
        lay = QVBoxLayout(self)
        lay.setContentsMargins(16, 14, 16, 14)
        lay.setSpacing(10)
        self.title = QLabel(TR("正在找 v%s 的安装包…") % self.ver)
        self.title.setStyleSheet("font-size:14px;font-weight:600;")
        lay.addWidget(self.title)
        self.sub = QLabel(TR("安装包大约一百多兆，网慢就多等一会儿；随时可以取消。"))
        self.sub.setWordWrap(True)
        self.sub.setStyleSheet("color:#9aa3b8;font-size:12px;")
        lay.addWidget(self.sub)
        self.bar = QProgressBar()
        self.bar.setRange(0, 100)
        self.bar.setValue(0)
        lay.addWidget(self.bar)
        self.status = QLabel(TR("准备…"))
        self.status.setStyleSheet("color:#9aa3b8;font-size:12px;")
        lay.addWidget(self.status)
        row = QHBoxLayout()
        row.addStretch(1)
        self.b_cancel = QPushButton(TR("取消"))
        row.addWidget(self.b_cancel)
        lay.addLayout(row)
        self.b_cancel.clicked.connect(self._on_cancel)
        self.sig_prog.connect(self._on_prog)
        self.sig_done.connect(self._on_done)

    def start(self):
        self._cancel = False
        threading.Thread(target=self._work, daemon=True).start()

    def _on_cancel(self):
        self._cancel = True
        self.status.setText(TR("正在停…"))
        self.b_cancel.setEnabled(False)

    def _on_prog(self, pct, text):
        self.bar.setValue(int(pct))
        self.status.setText(text)

    def _on_done(self, ok, info):
        if ok:
            self.bar.setValue(100)
            self.status.setText(TR("下载完了，马上装"))
            QTimer.singleShot(300, self.accept)
        else:
            self.status.setText(info)
            self.b_cancel.setText(TR("关掉"))
            self.b_cancel.setEnabled(True)
            try:
                self.b_cancel.clicked.disconnect()
            except Exception:
                pass
            self.b_cancel.clicked.connect(self.reject)
        self.sig_finish_note = (ok, info)

    def _work(self):
        import urllib.request
        import hashlib
        info = release_asset(self.ver)
        name = info.get("name") or ("MOCOAI_v%s.exe" % self.ver)
        dest = str(Path(tempfile.gettempdir()) / name)
        self._dest = dest
        size = int(info.get("size") or 0)
        digest = str(info.get("digest") or "")
        urls = mirror_urls(info.get("url") or update_exe_url(self.ver))
        last = "没找到下载地址"
        for i, url in enumerate(urls):
            if self._cancel:
                break
            host = url.split("://")[-1].split("/")[0]
            self.sig_prog.emit(0, "连 %s …（第 %d/%d 个地址）" % (host, i + 1, len(urls)))
            try:
                req = urllib.request.Request(url, headers={"User-Agent": "MOCO/%s" % APP_VERSION})
                with urllib.request.urlopen(req, timeout=20) as r:
                    total = int(r.headers.get("Content-Length") or size or 0)
                    tmp = dest + ".part"
                    got = 0
                    t0 = time.time()
                    h = hashlib.sha256()
                    self.sig_prog.emit(0, "开始下载 %s（%.0f MB）" % (name, (total or size) / 1048576.0))
                    with open(tmp, "wb") as f:
                        while True:
                            if self._cancel:
                                raise RuntimeError("用户取消")
                            chunk = r.read(65536)
                            if not chunk:
                                break
                            f.write(chunk)
                            h.update(chunk)
                            got += len(chunk)
                            el = max(0.3, time.time() - t0)
                            spd = got / el / 1048576.0
                            pct = int(got * 100.0 / total) if total else 0
                            self.sig_prog.emit(
                                pct, "%.1f / %.1f MB · %.1f MB/s · 剩约 %s"
                                % (got / 1048576.0, (total or size) / 1048576.0, spd,
                                   self._eta(total, got, spd)))
                    if self._cancel:
                        raise RuntimeError("用户取消")
                    if total and got < total:
                        raise IOError("只下到 %.1f/%.1f MB" % (got / 1048576.0, total / 1048576.0))
                    if digest.startswith("sha256:"):
                        want = digest.split(":", 1)[1].strip().lower()
                        if want and h.hexdigest().lower() != want:
                            raise IOError("文件校验不对（下坏了）")
                    try:
                        os.replace(tmp, dest)
                    except Exception:
                        pass
                    self.sig_done.emit(True, dest)
                    return
            except Exception as e:
                last = str(e) or e.__class__.__name__
                try:
                    os.remove(dest + ".part")
                except Exception:
                    pass
                continue
        self.sig_done.emit(False, "取消下载" if self._cancel else ("下载失败：%s" % last))

    @staticmethod
    def _eta(total, got, spd):
        if not total or spd <= 0:
            return "…"
        left = max(0.0, (total - got) / 1048576.0 / spd)
        if left > 90:
            return "%d 分" % int(left / 60 + 0.5)
        return "%d 秒" % max(1, int(left + 0.5))


class DlgKeeper(QObject):
    """所有弹出的对话框统一避让萌宠：不许压在它身上，挪到旁边的空处"""

    def __init__(self, pet):
        super().__init__(pet)
        self.pet = pet

    def eventFilter(self, obj, ev):
        try:
            if ev.type() == QEvent.Show and isinstance(obj, QDialog):
                if obj is not self.pet and not obj.property("pet_placed"):
                    obj.setProperty("pet_placed", True)
                    QTimer.singleShot(0, lambda o=obj: self.pet.place_dialog(o))
        except Exception:
            pass
        return False


class PetWindow(QWidget):
    sig_play = Signal(str)
    sig_murmur = Signal(str)        # 细语合成好了：回主线程小声放
    sig_murmur_off = Signal()       # 后台线程要正式说话：让主线程把细语掐掉
    sig_toast = Signal(str)
    sig_cloud_key = Signal(str)     # 后台线程要弹「填云端 Key」窗时，转给主线程
    sig_ime = Signal(str)        # 输入框里真正出现的新字（输入法提交后的中文）
    sig_ime_state = Signal(bool)  # 最近有没有读到输入框
    sig_say = Signal(str)        # 后台线程要让萌宠开口（气泡+念），必须排队回主线程
    sig_chat = Signal(str, str)  # (谁, 说了什么)：把对话同步到常驻聊天窗
    sig_send = Signal(object, str)  # 后台线程要求"真的发一条消息"——切前台/点鼠标必须在主线程做
    sig_refresh_models = Signal()   # 模型下载完了：把下拉重刷一遍
    sig_ensure_wall = Signal()      # 模型要思考了：代码墙没开就先拉起来（建窗口必须在主线程）
    sig_lamps = Signal(object)      # 三个通道的体检结果：回主线程点亮那三盏灯
    sig_engine_flip = Signal(str)   # 切引擎失败：把开关翻回另一边
    sig_eng_done = Signal()         # 切换动作跑完了（成功或失败）：菜单那一条回填真实状态
    sig_clone_ready = Signal(str)   # 现场录完一段：回主线程切成这个克隆音色
    sig_update = Signal(str)        # 后台问完 GitHub：拿到最新版本号（拿不到就是空串）
    sig_open_url = Signal(str)      # 后台找到了安装包地址：回主线程交给浏览器
    sig_asset = Signal(str, str)    # 后台嗅完：这个版本的安装包在不在（版本号, "1"/"0"）
    sig_assets = Signal(str)        # 后台批量嗅完：一段 JSON（scanned / ok / newest）

    def __init__(self, cfg, preview=False):
        super().__init__()
        _t_build = time.time()
        self.preview = preview
        self.tray = None
        self.chat_sw = None             # 一级菜单里「聊天助手」那条半开关半分栏（菜单建好才填上）
        self._chat_menu = None          # 「聊天助手 设置…」那张菜单（点右半边弹它）
        self.clip_sw = None             # 「AI 对话 → AI剪切板」那条半开关半分栏
        self._root_menu = None         # 固定住的一级菜单面板
        self._r_open = False
        self.cfg = cfg
        # 版本 / 更新：上一次问到的最新版本、有没有正在查、这次是不是用户主动查的
        self._latest_ver = str(cfg.get("latest_ver") or "")
        # 嗅探：一次问一串版本（默认「下一个」往后 4 个），记住哪几版真有包
        self.ASSET_SPAN = 4              # 1.1.3 → 1.1.6 这样连看四个
        self.ASSET_TTL = 600             # 十分钟内不重复嗅，别把 GitHub 敲烦
        self._assets = {}                # {版本: {name,url,size}} 真有包的那些
        self._assets_test = {}           # {版本: {...}} 同版本测试包（MOCOAI_v<版本>_test.exe）
        # 上次探到的结果落盘：这一轮就算 API 被限流 / 断一下网，绿点也还亮着
        try:
            _cache = self.cfg.get("assets_cache") or {}
            if isinstance(_cache, dict) and (time.time() - float(_cache.get("at") or 0) < 7 * 86400):
                for _k, _v in (_cache.get("ok") or {}).items():
                    if isinstance(_v, dict):
                        self._assets[str(_k)] = _v
                for _k, _v in (_cache.get("test") or {}).items():
                    if isinstance(_v, dict):
                        self._assets_test[str(_k)] = _v
        except Exception:
            pass
        self._assets_at = 0.0            # 上次嗅完的时间戳
        self._assets_scanned = []        # 上次扫过哪几个版本
        self._asset_checking = False
        self._update_checking = False
        self._update_asking = False
        try:
            self.sig_update.connect(self._on_update_result)
            self.sig_open_url.connect(self._open_url)
            self.sig_assets.connect(self._on_assets_result)
        except Exception:
            pass
        # 上次是不是手动把本地模型关了？关了这轮就不再自动拉起
        try:
            set_local_off(cfg.get("local_off", False))
            set_ollama_off(cfg.get("ollama_off", False))
            set_net_on(cfg.get("net_allowed", True))
            if LOCAL_OFF["on"]:
                dbg("启动：本地模型处于「已关闭」状态，不会自动拉起")
            if OLLAMA_OFF["on"]:
                dbg("启动：ollama 处于「已关闭」状态")
            if not net_on():
                dbg("启动：联网灯是关的，不发任何外网请求")
        except Exception:
            pass
        self.base_w, self.base_h = 320, 380
        self.scale = float(cfg.get("scale") or 1.0)
        self.sensitivity = float(cfg.get("sensitivity") or 1.0)

        self.open_ = 0.0          # 当前嘴张开 0~1
        self.blink = 0.0          # 0 睁眼 ~ 1 闭眼
        self._blink_t = time.time() + random.uniform(2, 5)
        self._phase = 0.0
        # 嘴型信号来源：麦克风（主人说话嘴动）或扬声器回环（电脑出声嘴动）
        # 只跑一个音频客户，两条一起开很容易在 MediaFoundation 里打架把进程搞崩
        self.mic_meter = None
        if cfg.get("mouth_mic", True):
            self.meter = MicMeter()
        else:
            self.meter = LoopbackMeter()
        # 对口型默认关（config 的 lip_on）：不开就不启动采集，麦克风一点数据都不收。
        # 扬声器回环那条不走麦克风，照常跑。
        _lip = bool(cfg.get("lip_on", False)) or not bool(cfg.get("mouth_mic", True))
        if not preview and _lip:
            self.meter.start()
        self._meter_on = bool(not preview and _lip)
        # 克隆声音时用来核对台词的听写模型：闲置 3 分钟就放掉，别常占显存
        if not preview:
            try:
                self._whisper_timer = QTimer(self)
                self._whisper_timer.timeout.connect(lambda: free_whisper_idle(180))
                self._whisper_timer.start(60000)
            except Exception:
                pass
        # 剪贴板翻译：出现跟界面语言不同的外语就弹小窗去翻
        self.trans_win = None
        self._last_clip = ""
        self._clip_t = 0.0
        if not preview:
            try:
                QApplication.clipboard().dataChanged.connect(self.on_clip_changed)
            except Exception as e:
                dbg("剪贴板监听没挂上：%r" % (e,))

        self.player = MciPlayer()
        self.click = ClickPlayer()
        self.click.piano_vol = float(cfg.get("piano_vol", PIANO_GAIN))   # 琴声只按这个比例出
        self.click.instant = bool(cfg.get("kb_instant", True))           # 立即模式：按下就响
        QTimer.singleShot(1200, self.warm_click)
        # 上次崩掉留下的临时配音：超过 1 小时的一并扫掉，目录不留垃圾
        if not preview:
            threading.Thread(target=lambda: cleanup_tts_files(3600), daemon=True).start()
        self.talking = False
        self._drag_off = None
        self._tmp_files = []
        self.bubble = None            # 嘴边的对话气泡（说话时才建）
        self.bubble_on = bool(cfg.get("bubble_on", True))
        self.type_buf = ""            # 打字攒的句子，句尾敲 \ 或 、 或 | 交给 AI
        self.ime_t = 0.0              # 最近一次读到输入框文字的时间
        self._ask_at = 0.0            # 定时触发时刻（0=没有待发的话）
        self._ask_key_t = 0.0         # 上一次敲触发符的时间（0.9s 内再敲=连敲两下）
        self._ask_fired_t = 0.0       # 上一次真触发的时间（去重同一次按键）
        self._ask_pending = ""        # 待发的那段话
        self._ask_timer = None        # 静默判定用的轮询定时器
        self.watcher = None           # 输入法真实文字监听
        self.sig_ime.connect(self.on_ime_text)
        self.sig_ime_state.connect(self.on_ime_state)

        # 动作状态
        self.anim = None
        self.anim_t0 = 0.0
        self.anim_dur = 1.0
        self.particles = []
        self.shake = 0.0
        self._shake_phase = 0.0
        self._letter_accum = 0.0
        self._tap_flip = False
        self._slam_done = [False, False]
        self._last = time.time()
        self._resizing = False
        self._resize_from = None
        self._hotkey_ids = {}
        self._hotkey_filter = None
        self.kb = None
        self.recent_chars = []
        self.kb_quad = None
        self.key_flashes = []
        self.bob_t0 = -9.0
        self.ft0 = -9.0
        self.hand_patch = None
        self._tap_side = "l"

        # 本地 AI 对话状态
        self.ai_busy = False
        self.ai_hist = []
        self._chat_mode = "chat"

        # 聊天助手状态
        self.chat_seen = set()          # 聊天窗口已看过的行
        self._chat_close_at = {}        # hwnd -> 计划关闭时间

        self.img = None
        self.img_open = None
        self.reload_image()

        self.setWindowFlags(Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool)
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setWindowTitle(SLOT_TITLES.get(INSTANCE.get("slot"), "桌面形象"))
        self.setMouseTracking(True)
        self.apply_scale(self.scale)
        self.restore_pos()

        self.sig_play.connect(self._do_play)
        self.sig_murmur.connect(self._mur_add)
        self.sig_murmur_off.connect(self.stop_murmur)
        self.sig_say.connect(self.speak)      # 后台线程要说话：排队回主线程再张口气泡
        self.sig_toast.connect(lambda m: self.tray.showMessage(self.windowTitle(), m, QSystemTrayIcon.Information, 2500)
                               if self.tray else None)
        self.sig_chat.connect(self._chat_log_append)
        self.sig_send.connect(self._run_send_hook)   # 后台线程要发消息：排队回主线程再动鼠标键盘
        self.sig_refresh_models.connect(self.refresh_model_combo)
        self.sig_ensure_wall.connect(self._ensure_wall)
        self.sig_lamps.connect(self._apply_lamps)
        self.sig_engine_flip.connect(self._engine_flip_back)
        self.sig_eng_done.connect(self._on_eng_done)
        self.sig_clone_ready.connect(self.set_clone_voice)
        self.sig_clone_ready.connect(self._autocheck_later)   # 新音色先问候一句，再自检
        self.sig_cloud_key.connect(self.ask_cloud)   # 后台线程请求弹 Key 窗 → 回主线程弹
        # 所有对话框都躲开萌宠，别糊在它脸上
        self._dlg_keeper = DlgKeeper(self)
        _app = QApplication.instance()
        if _app is not None:
            _app.installEventFilter(self._dlg_keeper)
        try:
            global ASSETS
            _nm = self.cfg.get("character")
            if _nm and (CHAR_LIB / _nm / "character.png").exists():
                _d = CHAR_LIB / _nm
                if _d != ASSETS:
                    ASSETS = _d              # 上次用的是列表里的哪个形象
                    self.reload_image()      # 立刻按它重载：不然先按默认画一遍，重启后又"变回默认"
                    dbg("形象：启动按上次的「%s」加载" % _nm)
        except Exception:
            pass
        self.chat_panel = None        # 常驻聊天窗（要过一次才建）
        self.chat_log = []            # 聊天记录：关掉窗口也不丢
        self.thermo = None
        self.badges = None            # 人物右边的「联网 / 本地」两个小图标
        # 聊天图标直接画在人物图上（不是独立窗口），贴着头的右上方，和头像叠约 20px
        self._orb_open = False        # 聊天窗开着吗：开着就不转跑马灯
        self._orb_phase = 0.0
        self._orb_press = False
        self._orb_timer = None
        self._orb_hover = False
        self._orb_watch = None        # 鼠标压住图标时盯着它：聊天窗先淡、停 0.8 秒收框
        self._orb_hover_t0 = None
        self._orb_watch_armed = False  # 刚点开的那一下不算（手还压在图标上）
        self._chat_fade = None
        # 有新版本时挂在聊天图标旁边的小 ▲（不用翻菜单也看得见）
        self._upd_timer = None
        self._upd_phase = 0.0
        self._upd_hover = False
        self._upd_press = False
        # 桌角那把锁（锁住／解开位置）：不占菜单，直接在图上点
        self._lock_hover = False
        self._lock_press = False
        QTimer.singleShot(0, self._upd_sync)   # 上次记下的版本号如果比现在新，开场就把 ▲ 亮出来
        self.rain_win = None          # 人物背后那片代码雨（独立窗口，压在人物下面）
        self.wall_win = None          # 人物背后的主题墙（雪花 / 梅花 / 炉火 / 孔明灯 / 冰晶）
        self.snow_win = None          # 老名字，留着兼容
        self._rain_timer = None
        if not preview:
            QTimer.singleShot(2400, lambda: threading.Thread(target=self._auto_city, daemon=True).start())  # 窗口出来后再按 IP 认城市，别抢启动
            try:
                if self.cfg.get("code_rain", True):   # 默认就开：等人物摆好位置再铺
                    QTimer.singleShot(1600, lambda: self.toggle_code_rain(True))
                _th = self.wall_theme()
                if _th:
                    QTimer.singleShot(1800, lambda t=_th: self.set_wall_theme(t))
            except Exception:
                pass
            try:
                if THERMO_ENABLED and self.cfg.get("thermo_on", True):
                    QTimer.singleShot(1200, self.open_thermo)
            except Exception:
                dbg("温度计建不起来：" + traceback.format_exc()[-300:])
            try:
                QTimer.singleShot(900, self.open_badges)     # 人物右边的联网/本地小图标
            except Exception:
                pass

        self.timer = QTimer(self)
        self.timer.timeout.connect(self.tick)
        if not preview:
            self.timer.start(16)

        self.poll = QTimer(self)
        self.poll.timeout.connect(self.poll_player)
        if not preview:
            self.poll.start(200)

        self.chat_timer = QTimer(self)
        self.chat_timer.timeout.connect(self.chat_tick)
        if not preview:
            self.chat_timer.start(1500)
            QTimer.singleShot(1200, self.apply_chat_box)
            QTimer.singleShot(6000, self.sync_brain_model)   # 跑着的脑子跟配置不一致就换回来
            QTimer.singleShot(9000, self.check_update_async)  # 开机顺手问一句有没有新版
            QTimer.singleShot(13000, lambda: self.probe_asset_async())  # 再嗅一下包传上去没，好点绿点
            if self.cfg.get("chat_watch_on"):
                QTimer.singleShot(4000, self._prime_chat_seen)
        if not preview:
            # 每一步单独打点并兜住异常：启动慢/卡住时，看日志就知道卡在哪一步
            for _step, _fn in (("托盘", self.build_tray), ("热键", self.setup_hotkeys),
                               ("键盘钩子", self.setup_kb), ("划词翻译", self.setup_sel),
                               ("输入法监听", self.setup_ime_watch)):
                _t_step = time.time()
                try:
                    _fn()
                except Exception:
                    dbg("构造：%s 失败 %s" % (_step, traceback.format_exc()[-200:]))
                if time.time() - _t_step > 0.4:
                    dbg("构造：%s 花了 %.1fs" % (_step, time.time() - _t_step))
        # 右键菜单：不靠窗口事件（个别系统上右键根本送不进分层窗），
        # 自己每 60ms 看一眼右键——只读 GetAsyncKeyState + 光标位置，不装任何钩子
        self._r_btn = False
        self._r_open = False
        self._r_tm = QTimer(self)
        self._r_tm.setInterval(60)
        self._r_tm.timeout.connect(self._poll_right_click)
        if not preview:
            self._r_tm.start()
        self.setContextMenuPolicy(Qt.CustomContextMenu)
        self.customContextMenuRequested.connect(self._ctx_requested)
        self.setAcceptDrops(True)
        self.drop_hint = False
        dbg("窗口构造完成 %.2fs" % (time.time() - _t_build))

    # ---------------- 形象 ---------------- #
    def _ctx_requested(self, p):
        """CustomContextMenu 给的是窗口内坐标，转成屏幕坐标"""
        try:
            self._popup_menu(self.mapToGlobal(p))
        except Exception:
            dbg("右键菜单弹不出来：" + traceback.format_exc()[-800:])

    def _popup_menu(self, global_pos):
        """开右键菜单。global_pos 是屏幕坐标。建菜单时任何一步出错都要留痕。

        回到原来的 popup 行为（2026-12-16 用户要求回滚「固定模式」）：点别处、按 Esc、
        再点一下都会自己收；子菜单鼠标移上去就展开，不用一个个点。
        """
        if getattr(self, "_r_open", False):
            return
        try:
            m = self.menu()
            self._r_open = True
            self._root_menu = m
            self._menu_anchor = QPoint(global_pos)
            try:
                m.exec(global_pos)
            finally:
                self._r_open = False
                self._root_menu = None
                # 一级收掉时，贴在旁边那个「居中的二级入口」也一起收
                _sp = getattr(self, "_sub_pop", None)
                if _sp is not None:
                    try:
                        _sp.close()
                    except Exception:
                        pass
                    self._sub_pop = None
        except Exception:
            self._r_open = False
            self._root_menu = None
            dbg("右键菜单弹不出来：" + traceback.format_exc()[-800:])

    # ---- 固定面板：点别处才收 + 渐隐缩回 ----
    def _fade(self, w, a0, a1, ms):
        """窗口渐变（菜单渐显 / 渐隐都用它）"""
        try:
            an = QPropertyAnimation(w, b"windowOpacity", w)
            an.setDuration(ms)
            an.setStartValue(float(a0))
            an.setEndValue(float(a1))
            an.start(QAbstractAnimation.DeleteWhenStopped)
            return an
        except Exception:
            try:
                w.setWindowOpacity(float(a1))
            except Exception:
                pass
            return None

    def _close_root_menu(self):
        """收掉固定住的那块菜单：缩回当初右键那一点 + 渐隐，收完连子菜单一起清掉"""
        m = getattr(self, "_root_menu", None)
        self._root_menu = None
        self._r_open = False
        self._menu_closed_t = time.time()      # 记一下：这一下别紧接着又弹出新的
        try:
            self._menu_watch.stop()
        except Exception:
            pass
        try:
            if getattr(self, "_chat_menu", None) is not None and self._chat_menu.isVisible():
                self._chat_menu.hide()
        except Exception:
            pass
        if m is None:
            return
        try:
            m.removeEventFilter(self)
        except Exception:
            pass
        try:
            anchor = getattr(self, "_menu_anchor", None) or m.geometry().center()
            g0 = m.geometry()
            w = max(70, int(g0.width() * 0.5))
            h = max(40, int(g0.height() * 0.5))
            g1 = QRect(anchor.x() - w // 2, anchor.y() - h // 2, w, h)
            a1 = QPropertyAnimation(m, b"geometry", m)
            a1.setDuration(150)
            a1.setStartValue(g0)
            a1.setEndValue(g1)
            a1.setEasingCurve(QEasingCurve.InCubic)
            a2 = QPropertyAnimation(m, b"windowOpacity", m)
            a2.setDuration(150)
            a2.setStartValue(float(m.windowOpacity() or 1.0))
            a2.setEndValue(0.0)
            a2.finished.connect(m.deleteLater)
            a1.start(QAbstractAnimation.DeleteWhenStopped)
            a2.start(QAbstractAnimation.DeleteWhenStopped)
        except Exception:
            try:
                m.hide()
                m.deleteLater()
            except Exception:
                pass

    def eventFilter(self, obj, ev):
        """固定的右键菜单：Esc 收，点到外面也收（不然会一直挂在那儿）"""
        try:
            if obj is not None and obj is getattr(self, "_root_menu", None):
                t = ev.type()
                if t == QEvent.KeyPress and ev.key() == Qt.Key_Escape:
                    self._close_root_menu()
                    return True
                if t == QEvent.WindowDeactivate:
                    pass      # 固定模式：失焦不关
            # 窗口被别的操作收掉时同步一下状态
            if getattr(self, "_root_menu", None) is not None and not self._root_menu.isVisible():
                self._root_menu = None
                self._r_open = False
        except Exception:
            pass
        return False

    def contextMenuEvent(self, e):
        """键盘菜单键 / 系统合成的右键事件也走到同一个入口"""
        try:
            self._popup_menu(e.globalPos())
        except Exception:
            pass
        e.accept()

    def _poll_right_click(self):
        """自己盯着右键：光标在桌宠身上按下右键就开菜单（不依赖窗口事件）"""
        try:
            if self._r_open:
                return
            down = bool(ctypes.windll.user32.GetAsyncKeyState(2) & 0x8000)   # VK_RBUTTON
            if down and not self._r_btn:
                p = QCursor.pos()
                if self.frameGeometry().contains(p):
                    self._r_btn = True
                    self._popup_menu(p)
                    return
            self._r_btn = down
        except Exception:
            self._r_btn = False
    def reload_image(self):
        self.img = None
        self.img_open = None
        self.mouth = None
        self.mouth_rel = {"mx": 50.0, "my": 40.0, "mw": 18.0, "mh": 10.0}
        self._scaled_cache = {}
        if not self.cfg.get("use_image", True):
            return
        for name in ("character.png", "character.webp", "character.jpg"):
            p = ASSETS / name
            if p.exists():
                pm = QPixmap(str(p))
                if not pm.isNull():
                    self.img = pm
                break
        for name in ("character_open.png", "character_open.webp"):
            p = ASSETS / name
            if p.exists():
                pm = QPixmap(str(p))
                if not pm.isNull():
                    self.img_open = pm
                break
        # 嘴部小图层（优先使用，只叠嘴，不会整图闪）
        mp = ASSETS / "mouth_open.png"
        if mp.exists():
            pm = QPixmap(str(mp))
            if not pm.isNull():
                self.mouth = pm
                mj = ASSETS / "mouth.json"
                try:
                    if mj.exists():
                        self.mouth_rel.update(json.loads(mj.read_text(encoding="utf-8")))
                except Exception:
                    pass
        # 画面里那只小键盘的位置（四角百分比），用于把按键映射到键帽上
        kj = ASSETS / "keyboard.json"
        if kj.exists():
            try:
                self.kb_quad = json.loads(kj.read_text(encoding="utf-8"))
            except Exception:
                self.kb_quad = None
        # 双手敲击：抬手版手的补丁
        self.load_hands()
        self.build_hand_patch()

    def build_hand_patch(self):
        """没有 hands_full.png 时，自己造「抬手版」：把左右手各切一块，
        内容整体上移几个像素、边缘羽化，叠回原位就是手真的抬起来敲。
        这样任何拖进来的立绘都能双手敲键盘，不用额外素材。"""
        self.hand_patch = None
        if self.img is None or not self.kb_quad:
            return
        q = self.kb_quad
        xs = [q[k][0] for k in ("bl", "br", "fl", "fr")]
        ys = [q[k][1] for k in ("bl", "br", "fl", "fr")]
        x0, x1 = min(xs), max(xs)
        y0, y1 = min(ys), max(ys)
        kw = max(4.0, x1 - x0)
        kh = max(1.5, y1 - y0)
        W, H = self.img.width(), self.img.height()
        lift_max = max(5, int((kh / 100.0) * H * 0.22))     # 最大抬起量（图片像素）
        rx0 = max(0.0, x0 + kw * 0.01) / 100.0
        rx1 = min(100.0, x1 - kw * 0.01) / 100.0
        ry0 = max(0.0, y0 - kh * 1.25) / 100.0
        ry1 = min(100.0, y0 + kh * 0.10) / 100.0   # 只切到键面上沿，键盘不动
        if rx1 - rx0 < 0.08 or ry1 - ry0 < 0.03:
            return
        mid = (rx0 + rx1) / 2.0
        ov = (rx1 - rx0) * 0.08
        parts = []
        for side, a, b in (("l", rx0, mid + ov), ("r", mid - ov, rx1)):
            r = QRect(int(a * W), int(ry0 * H),
                      max(8, int((b - a) * W)), max(8, int((ry1 - ry0) * H)))
            r = r.intersected(QRect(0, 0, W, H))
            if r.width() < 8 or r.height() < 8:
                continue
            r2 = r.adjusted(0, 0, 0, lift_max).intersected(QRect(0, 0, W, H))
            base = _image_to_np(self.img.copy(r2).toImage())
            if base is None:
                continue
            layers = {}
            for name, d in (("mid", max(2, lift_max // 2)), ("max", lift_max)):
                shifted = _lift_np(base, d)
                fe = _feather_np(shifted, max(4, int(r2.width() * 0.12)), max(4, int(r2.height() * 0.10)))
                layers[name] = QPixmap.fromImage(_np_to_image(fe))
            parts.append({"side": side, "layers": layers,
                          "rect": (r2.x() / W, r2.y() / H, r2.width() / W, r2.height() / H)})
        if not parts:
            return
        self.hand_patch = {"parts": parts, "lift": lift_max}

    def load_hands(self):
        """（重新）读 hands_full.png 或 hands_l/r.png；换形象后要重调"""
        self.hands = {}
        self.hands_full = None
        self.ft0 = -9.0
        hj = ASSETS / "hands.json"
        if hj.exists():
            try:
                meta = json.loads(hj.read_text(encoding="utf-8"))
            except Exception:
                meta = {}
            for side, r in meta.items():
                hp = ASSETS / f"hands_{side}.png"
                if not hp.exists():
                    continue
                pm = QPixmap(str(hp))
                if pm.isNull():
                    continue
                self.hands[side] = {"pix": pm, "rect": r, "t0": -9.0}
        hf = ASSETS / "hands_full.png"
        if hf.exists():
            pm = QPixmap(str(hf))
            if not pm.isNull():
                self.hands_full = pm

    def scaled_cached(self, pm, w, h):
        key = (id(pm), w, h)
        hit = self._scaled_cache.get(key)
        if hit is None:
            hit = pm.scaled(int(w), int(h), Qt.KeepAspectRatio, Qt.SmoothTransformation)
            if len(self._scaled_cache) > 12:
                self._scaled_cache.clear()
            self._scaled_cache[key] = hit
        return hit

    # ---------------- 窗口 ---------------- #
    def apply_scale(self, s):
        self.scale = max(0.12, min(3.00, s))
        self.resize(int(self.base_w * self.scale), int(self.base_h * self.scale))
        self.cfg["scale"] = round(self.scale, 2)
        self.update()

    def target_pos(self):
        """按槽位算出默认站位：右下角，两个并排"""
        scr = QGuiApplication.primaryScreen().availableGeometry()
        if INSTANCE.get("pos") == "left":
            return (scr.left() + 26, scr.bottom() - self.height() - 6)
        return (scr.right() - self.width() - 40, scr.bottom() - self.height() - 8)

    def moveEvent(self, e):
        super().moveEvent(e)
        try:
            if getattr(self, "thermo", None) is not None:
                self.thermo_follow()
        except Exception:
            pass
        try:
            self._badges_sync()
        except Exception:
            pass
        try:
            if getattr(self, "rain_win", None) is not None and self.rain_win.isVisible():
                self._place_rain()
        except Exception:
            pass

    def resizeEvent(self, e):
        super().resizeEvent(e)
        try:
            if getattr(self, "thermo", None) is not None:
                self.thermo_follow()
        except Exception:
            pass
        try:
            self._badges_sync()
        except Exception:
            pass

    def restore_pos(self):
        x, y = self.cfg.get("x"), self.cfg.get("y")
        scr = QGuiApplication.primaryScreen().availableGeometry()
        if x is None or y is None:
            x, y = self.target_pos()
        x = max(scr.left() - 20, min(int(x), scr.right() - 40))
        y = max(scr.top() - 20, min(int(y), scr.bottom() - 40))
        self.move(int(x), int(y))

    # ---------------- 入场 / 出场动画 ---------------- #
    def play_intro(self):
        """从屏幕最右边探出半张脸打个招呼，再滑到自己的位置"""
        scr = QGuiApplication.primaryScreen().availableGeometry()
        tx, ty = self.x(), self.y()
        img = getattr(self, "img", None)          # 形象还没装好时别炸（缓存/异常都可能走到这）
        face = self.mouth_rel.get("mx", 50) / 100.0 * self.width() if img is not None \
            else self.width() * 0.5
        vis = int(min(self.width() * 0.78, max(self.width() * 0.62, face + self.width() * 0.14)))
        off = scr.right() - vis   # 只露到脸附近，像在门边偷看
        self.move(scr.right() + 10, ty)
        self.show()
        self.raise_()
        a1 = QPropertyAnimation(self, b"pos", self)
        a1.setDuration(650)
        a1.setStartValue(self.pos())
        a1.setEndValue(QPoint(off, ty))
        a1.setEasingCurve(QEasingCurve.OutCubic)

        def peek_done():
            # 启动不出声（用户要求取消）：只探头、滑进来，一句不说
            self.peek_t = QTimer(self)
            self.peek_t.setSingleShot(True)
            self.peek_t.timeout.connect(lambda: self._slide_in(tx, ty))
            self.peek_t.start(1100)

        a1.finished.connect(peek_done)
        self._intro_anim = a1
        a1.start()

    def _slide_in(self, tx, ty):
        a2 = QPropertyAnimation(self, b"pos", self)
        a2.setDuration(700)
        a2.setStartValue(self.pos())
        a2.setEndValue(QPoint(tx, ty))
        a2.setEasingCurve(QEasingCurve.OutCubic)
        self._intro_anim = a2
        a2.start()

    def farewell_quit(self):
        """先道别，再滑回屏幕右边，然后退出"""
        self.speak("拜拜～我先下班啦")
        scr = QGuiApplication.primaryScreen().availableGeometry()
        def go():
            a = QPropertyAnimation(self, b"pos", self)
            a.setDuration(700)
            a.setStartValue(self.pos())
            a.setEndValue(QPoint(scr.right() + 10, self.y()))
            a.setEasingCurve(QEasingCurve.InCubic)
            a.finished.connect(self._real_quit)
            self._intro_anim = a
            a.start()
        QTimer.singleShot(2200, go)

    def _real_quit(self):
        try:
            if self.kb is not None:
                self.kb.stop()
            self.stop_audio()
            self.unbind_all()
            if getattr(self, "usage", None) is not None:
                self.usage.hide()
                self.usage.deleteLater()
                self.usage = None
            if getattr(self, "badges", None) is not None:
                self.badges.hide()
                self.badges.deleteLater()
                self.badges = None
            if self.tray:
                self.tray.hide()
        except Exception:
            pass
        # 退出时把「本地模型 / 联网」两个开关的状态自动存下来（下次启动照这个来，关着就不许自己拉起）
        try:
            self.cfg["local_off"] = bool(LOCAL_OFF["on"])
            self.cfg["ollama_off"] = bool(OLLAMA_OFF["on"])
            self.cfg["net_allowed"] = bool(net_on())
            save_cfg(self.cfg)
            dbg("退出：开关已保存 local_off=%s ollama_off=%s net=%s"
                % (self.cfg["local_off"], self.cfg["ollama_off"], self.cfg["net_allowed"]))
        except Exception as e:
            dbg("退出保存开关出错 %r" % (e,))
        # 退出就把内存/显存全交回去：卸 ollama 模型、停自带大脑、关后台进程
        dbg("退出：开始清理本地模型与显存")
        try:
            th = threading.Thread(target=lambda: stop_local_models(kill_all=True), daemon=True)
            th.start()
            th.join(8.0)                 # 最多等 8 秒，清不完也照退
        except Exception as e:
            dbg("退出清理出错 %r" % (e,))
        try:
            release_gpu()
        except Exception:
            pass
        QApplication.instance().quit()

    # ---------------- 菜单外观（半透明，可调） ---------------- #
    def menu_alpha(self):
        try:
            return max(0.10, min(1.0, float(self.cfg.get("menu_alpha", 0.5))))
        except Exception:
            return 0.5

    def menu_skin(self):
        return str(self.cfg.get("menu_skin", "system") or "system")

    def set_menu_skin(self, key, silent=False):
        """换菜单皮肤（跟随系统 / 磨砂玻璃 / 墨夜 …），当场重上色"""
        self.cfg["menu_skin"] = key or "system"
        save_cfg(self.cfg)
        self.apply_menu_alpha()
        if not silent:
            label = dict(MENU_SKINS).get(self.cfg["menu_skin"], self.cfg["menu_skin"])
            self.toast(TR("菜单皮肤：%s") % TR(label))
        try:
            row = getattr(self, "_skin_item", None)
            if row is not None:
                row.set_current(self.cfg["menu_skin"])
        except Exception:
            pass

    def apply_menu_alpha(self, a=None):
        """菜单配色：皮肤（跟随系统/磨砂玻璃/墨夜…）＋透明度滑块，一起换成一套。

        滑块拖一下就实时变透/变实；边框、字色、选中色跟着走，不会一半黑一半白。
        """
        a = self.menu_alpha() if a is None else a
        app = QApplication.instance()
        if app is None:
            return
        c = menu_skin_palette(self.menu_skin(), a)
        # 浅色皮肤（磨砂玻璃 / 宣纸）里，自绘那几条要换深字，不然看着像没写
        global _MENU_DARK, _MENU_CARD, _MENU_CARD_BD
        sk = self.menu_skin()
        _MENU_DARK = None if sk in ("", "system") else True
        # 面板底图不要了：每一条自己是一块飘在空中的小卡片，颜色取皮肤主色
        tint = menu_skin_tint(sk)
        al = int(max(0.10, min(0.90, float(a))) * 255)
        card = "rgba(%d,%d,%d,%d)" % (tint.red(), tint.green(), tint.blue(), al)
        card_sel = c["sel_bg"]
        _MENU_CARD = QColor(tint.red(), tint.green(), tint.blue(), al)
        _MENU_CARD_BD = qcolor_from_css(c["bd"], 0.55)
        app.setStyleSheet(
            # 菜单本体完全透明（没有底板），只在每一条上画卡片：
            # 上 2 下 3 的间距跟自绘控件里的 paint_menu_card 对齐，整套都是 5px 空档、9px 圆角
            "QMenu{background:transparent;border:none;padding:4px 4px 5px 4px;}"
            "QMenu::item{margin:2px 2px 3px 2px;padding:6px 20px 6px 14px;"
            "border-radius:9px;border:1px solid %s;background-color:%s;color:%s;}"
            "QMenu::item:selected{background-color:%s;color:%s;border-color:%s;}"
            "QMenu::item:disabled{color:%s;background-color:rgba(%d,%d,%d,%d);}"
            "QMenu::separator{height:1px;background:%s;margin:7px 14px;}"
            "QMenu::indicator{width:14px;height:14px;}"
            % (c["bd"], card, c["fg"], card_sel, c["sel_fg"], c["sel_bg"],
               c["dis"], tint.red(), tint.green(), tint.blue(), max(0, int(al * 0.55)),
               c["sep"]))
        # 开着的菜单里，名字条/滑块条/开关条这些自绘控件跟着换字色
        try:
            dark = menu_is_dark()
            for cls in ("MenuGlowItem", "MenuLangItem", "MenuWallItem",
                        "MenuPortraitItem", "MenuSwitchItem", "MenuDualSwitchItem",
                        "MenuSplitItem"):
                cc = globals().get(cls)
                if cc is None:
                    continue
                for wdg in app.allWidgets():
                    if isinstance(wdg, cc):
                        wdg._dark = dark
                        wdg.update()
        except Exception:
            pass

    def _prepare_menu(self, m):
        """让菜单真的透出桌面：圆角 + 透明底 + 去系统投影"""
        try:
            for mm in [m] + m.findChildren(QMenu):
                mm.setAttribute(Qt.WA_TranslucentBackground, True)
                mm.setWindowFlag(Qt.NoDropShadowWindowHint, True)
        except Exception:
            pass
        return m

    def open_alpha_panel(self):
        self._alpha_panel = AlphaPanel(self)
        self._alpha_panel.show()
        self._alpha_panel.raise_()

    # ---------------- 托盘 ---------------- #
    def build_tray(self):
        self.apply_menu_alpha()   # 菜单半透明（配置里 menu_alpha 可调）
        self.setWindowIcon(self.make_icon())
        self.tray = QSystemTrayIcon(self.make_icon(), self)
        self.tray.setToolTip(TR("桌面形象（右键菜单）"))
        # 构造期绝不能 self.menu()：菜单里要问 ollama list / 声音引擎，全是子进程，
        # 一旦对面不答话，整只桌宠就卡在启动界面出不来。等真点托盘再建。
        self.tray.activated.connect(self.on_tray)
        self.tray.show()

    def on_tray(self, reason):
        """托盘被点：这时候才现建菜单"""
        try:
            if reason not in (QSystemTrayIcon.Trigger, QSystemTrayIcon.Context):
                return
            from PySide6.QtGui import QCursor
            self._tray_menu = self._prepare_menu(self.menu())
            self._tray_menu.popup(QCursor.pos())
        except Exception:
            dbg("托盘菜单打不开：" + traceback.format_exc()[-200:])

    def make_icon(self):
        # 优先用角色头像（icon_girl.png / icon_boy.png），没有才画占位笑脸。
        # 找的位置包含 exe 旁边、PyInstaller 解包目录、onedir 的 _internal，
        # 免得打包版因为路径不对又退回那个「默认 LOGO」的扁脸。
        slot = (INSTANCE or {}).get("slot") or "girl"
        roots = [BASE]
        try:
            _mei = Path(getattr(sys, "_MEIPASS", "") or "")
            if str(_mei) not in ("", "."):
                roots.append(_mei)
        except Exception:
            pass
        roots.append(BASE / "_internal")
        for name in (f"icon_{slot}.png", "icon_girl.png"):
            for root in roots:
                fp = root / name
                try:
                    if not fp.exists():
                        continue
                except Exception:
                    continue
                pm = QPixmap(str(fp))
                if not pm.isNull():
                    return QIcon(pm)
        pm = QPixmap(64, 64)
        pm.fill(Qt.transparent)
        p = QPainter(pm)
        p.setRenderHint(QPainter.Antialiasing)
        p.setBrush(QColor("#FFE3D3"))
        p.setPen(Qt.NoPen)
        p.drawEllipse(6, 8, 52, 52)
        p.setBrush(QColor("#4A3A63"))
        p.drawChord(6, 6, 52, 40, 0, 180 * 16)
        p.setBrush(QColor("#3B2A4E"))
        p.drawEllipse(19, 32, 7, 9)
        p.drawEllipse(38, 32, 7, 9)
        p.setBrush(QColor("#C4556B"))
        p.drawEllipse(26, 46, 12, 7)
        p.end()
        return QIcon(pm)

    # ---------------- 全局热键 ---------------- #
    def setup_hotkeys(self):
        if self._hotkey_filter is not None:
            return
        self._hotkey_filter = _HotkeyFilter(self.on_hotkey)
        QApplication.instance().installNativeEventFilter(self._hotkey_filter)
        self.register_binds()

    def register_binds(self):
        user32 = ctypes.windll.user32
        hwnd = int(self.winId())
        for hid in list(self._hotkey_ids):
            user32.UnregisterHotKey(hwnd, hid)
        self._hotkey_ids.clear()
        fails = []
        binds = self.cfg.get("binds", {})
        for i, (act, b) in enumerate(binds.items()):
            if act not in ANIM_NAMES:
                continue
            if act == "chat":
                # 呼出聊天窗走低级键盘钩子：这个键要整颗吞掉，不能再打进输入框
                continue
            hid = 0xA100 + i
            if user32.RegisterHotKey(hwnd, hid, 0x4000, int(b.get("vk", 0))):  # MOD_NOREPEAT
                self._hotkey_ids[hid] = act
            else:
                fails.append(b.get("label", "?"))
        if fails:
            self.toast("这些键被别的程序占用了：" + "、".join(fails))
        self.rebuild_tray()

    def on_hotkey(self, hid):
        act = self._hotkey_ids.get(int(hid))
        if not act:
            return
        if act in ("typing", "angry", "read"):
            return             # 这几个动作已经下线：菜单里没了，热键也不再响应
        if act == "chat":
            self.open_chat_panel()
        else:
            self.play_anim(act)

    def unbind_all(self):
        try:
            user32 = ctypes.windll.user32
            hwnd = int(self.winId())
            for hid in list(self._hotkey_ids):
                user32.UnregisterHotKey(hwnd, hid)
        except Exception:
            pass
        self._hotkey_ids.clear()

    # ---------------- 动作动画 ---------------- #
    def play_anim(self, name):
        if name not in ANIM_NAMES or name in ("read", "chat"):
            return
        self.anim = name
        self.anim_t0 = time.time()
        self.anim_dur = 3.6 if name == "typing" else 2.9
        self.particles = []
        self.shake = 0.0
        self._letter_accum = 0.0
        self._tap_flip = False
        self._slam_done = [False, False]
        self.show()
        self.raise_()
        self.update()

    def anim_state(self):
        if not self.anim:
            return None
        return {"name": self.anim, "t": time.time() - self.anim_t0,
                "dur": self.anim_dur, "particles": self.particles}

    def key_uv(self, ch):
        """字符 -> 键帽在键盘上的归一化坐标 (u 左右, v 前后 0=后排)"""
        if not ch:
            return (0.5, 0.94)
        if ch in ("⏎", "\n"):
            return (0.935, 0.62)
        if ch == "⇥":
            return (0.055, 0.36)
        if ch in ("·", " "):
            return (0.42 + random.uniform(-0.06, 0.06), 0.93)
        c = ch.lower()
        for r, row in enumerate(KB_ROWS):
            if c in row:
                n = len(row)
                i = row.index(c)
                u = (i + 0.5) / n
                # 键盘逐排错位，模拟真实排布
                u = u * 0.90 + 0.05 + KB_STAGGER[r]
                v = (r + 0.5) / 4.0 * 0.86 + 0.05
                if r == 3:
                    u += 0.03
                return (max(0.02, min(0.98, u)), v)
        return (0.5, 0.94)   # 汉字、表情等：落在空格键附近

    def key_point(self, u, v):
        """键盘归一化坐标 -> 立绘内的 base 像素坐标"""
        q = self.kb_quad
        if not q or self.img is None:
            return None
        iw = self.img.width() / self.img.height() * self.base_h
        ih = float(self.base_h)
        if iw > self.base_w:
            iw = self.base_w
            ih = self.img.height() / self.img.width() * iw
        ox = (self.base_w - iw) / 2
        oy = self.base_h - ih
        bl, br, fr, fl = q["bl"], q["br"], q["fr"], q["fl"]
        tx = bl[0] + (br[0] - bl[0]) * u
        ty = bl[1] + (br[1] - bl[1]) * u
        bx = fl[0] + (fr[0] - fl[0]) * u
        by = fl[1] + (fr[1] - fl[1]) * u
        px = ox + (tx + (bx - tx) * v) / 100.0 * iw
        py = oy + (ty + (by - ty) * v) / 100.0 * ih
        return px, py

    def spawn_letter(self, ch=None):
        pool = "abcdefghij0123456789ABCDEFG嗯啊哈呀嘿！？…"
        if ch is None and self.recent_chars:
            ch = self.recent_chars.pop()   # 有真实按键就飘真实字符
        if ch is None:
            ch = random.choice(pool)
        pos = None
        u, v = self.key_uv(ch)
        if not ch.isascii():                 # 汉字/表情：沿键盘横向散开，别全挤在空格上
            u = random.uniform(0.10, 0.88)
            v = random.uniform(0.16, 0.55)
        if self.cfg.get("keys_keyboard", True):
            pos = self.key_point(u, v)
        if pos is not None:
            ax, ay = pos
            self.key_flashes.append({"x": ax, "y": ay, "age": 0.0, "life": 0.34})
            if len(self.key_flashes) > 28:
                self.key_flashes.pop(0)
            jx, jy = random.uniform(-5, 5), random.uniform(-22, -12)
        elif self.img is not None:
            ax = self.mouth_rel["mx"] / 100 * self.base_w
            ay = self.mouth_rel["my"] / 100 * self.base_h + 12
            jx, jy = 34 + random.uniform(-6, 38), random.uniform(-16, 10)
        else:
            ax, ay = 160, 248
            jx, jy = random.uniform(-12, 24), random.uniform(-14, 8)
        notes_on = bool(self.cfg.get("keys_notes", False))
        glyph = ch
        if notes_on:
            # 字母变音符：字形换掉，音高按这个键算（和琴声一个调门）
            glyph = ("♪", "♫", "♬", "♩")[char_note(ch) % 4]
        part = {
            "kind": "letter", "ch": glyph, "note": notes_on,
            "x": ax + jx, "y": ay + jy,
            "vx": random.uniform(-10, 20), "vy": random.uniform(-78, -50),
            "g": 16, "life": random.uniform(1.5, 2.2), "age": 0.0,
            "rot": random.uniform(-10, 10), "vrot": random.uniform(-26, 26),
            "size": random.choice([19, 22, 25]),
            "color": random.choice(["#7E67C8", "#3D84B8", "#C4485F", "#2F8A5C", "#B4782E"]),
        }
        if notes_on:
            part["size"] = random.choice([26, 30, 34])
            part["life"] = random.uniform(1.9, 2.7)
            part["color"] = random.choice(["#7E67C8", "#9A6BC9", "#5E7BD6", "#B0629E"])
            part["vrot"] = random.uniform(-14, 14)
        self.particles.append(part)
        if len(self.particles) > 14:       # 打得太快也别糊成一片
            self.particles = self.particles[-14:]

    # ---------------- 真实键盘 -> 飘字 ---------------- #
    def setup_kb(self):
        need_hook = bool(self.cfg.get("keys_live", True))
        if need_hook:
            if self.kb is None:
                self.kb = _KbHook()
                self.kb.typed.connect(self.on_key_typed)
                self.kb.hot.connect(self.on_hot_key)
                self.kb.ask_hit.connect(self.on_ask_hit)
                self.kb.lip_hit.connect(self.toggle_lip)
                self.kb.watch_vk = self.watch_vks()   # 小键盘 . 只用来呼出聊天窗
            self.kb.on_char = self.click_instant      # 钩子线程直接出声，不等 Qt 队列
            if not self.kb.start():
                self.toast("键盘监听没装上（不影响其它功能）")
            else:
                if not hasattr(self, "_kb_timer") or self._kb_timer is None:
                    self._kb_timer = QTimer(self)
                    self._kb_timer.timeout.connect(lambda: self.kb and self.kb.refresh())
                    self._kb_timer.start(60000)   # 每分钟重装一次，防止被系统静默摘钩
        elif self.kb is not None:
            self.kb.stop()

    def on_ime_state(self, alive):
        self.ime_alive = bool(alive)

    def on_ime_text(self, s):
        """输入框里真出现了新字（中文！）：一个字一个字从键盘上飘起来"""
        if not s:
            return
        self._note_typing()          # 中文输入法也是一边打字一边丢麦克风采样
        self.ime_t = time.time()
        for ch in s:
            self.spawn_letter(ch)
            self.feed_type_buf(ch)
        self.update()

    def setup_ime_watch(self):
        """盯着焦点输入框，读输入法真正打出来的字"""
        if not self.cfg.get("ime_letters", False):
            return
        try:
            import typing_watch
        except Exception as e:
            print("输入框监听不可用:", e)
            return
        if self.watcher is not None:
            return
        self.watcher = typing_watch.TextWatcher(
            lambda s: self.sig_ime.emit(s),
            interval=0.35,
            on_state=lambda alive: self.sig_ime_state.emit(alive),
        )
        self.watcher.start()

    def stop_ime_watch(self):
        if self.watcher is not None:
            try:
                self.watcher.stop()
            except Exception:
                pass
            self.watcher = None

    def click_instant(self, ch):
        """键盘钩子线程里直接调用：只放声音，其它什么都不做（保证不卡钩子）"""
        self._note_typing()          # 主人正在打字：麦克风先闭一会儿（钩子线程里最早、最准）
        if not self.cfg.get("keys_live", True):
            return
        cp = getattr(self, "click", None)
        if cp is None:
            return
        if getattr(cp, "muted", False):
            cp.muted = False         # 静音标记漏复位时自愈，不然整晚都没声
        prof = self.cfg.get("kb_sound", "clicky")
        if prof and prof != "off":
            self.click.play(prof, float(self.cfg.get("kb_vol", 0.02)), char_note(ch))

    def _note_typing(self, hold=1.0):
        """敲了一下键：从现在起 hold 秒内的麦克风采样全部丢掉（打字时禁止录制声音）"""
        if not self.cfg.get("mic_quiet_typing", True):
            return
        m = getattr(self, "meter", None)
        if m is not None:
            try:
                m.quiet_until = max(float(getattr(m, "quiet_until", 0.0) or 0.0),
                                    time.time() + float(hold))
            except Exception:
                pass

    def on_key_typed(self, ch):
        self._note_typing()
        if not self.cfg.get("keys_live", True):
            return
        if self.watcher is not None:
            try:
                self.watcher.poke()        # 有人真在打字：这时候才去读输入框
            except Exception:
                pass
        self.recent_chars.append(ch)
        if len(self.recent_chars) > 24:
            self.recent_chars.pop(0)
        self.tap_hand(ch, sound=False)     # 声音已经在钩子线程里放过了
        # 输入法在打字（刚读到过输入框文字）时，别再飘拼音，等真字那条路飘
        # 但句尾符号不能吞：它要进句子、也可能是钩子失灵时的备用触发
        ime_hot = (self.cfg.get("ime_letters", False) and (time.time() - self.ime_t < 1.5)
                   and ch not in self.ASK_END)
        if not ime_hot:
            self.spawn_letter(ch)
            self.feed_type_buf(ch)
        self.update()

    ASK_END = ("\\", "＼", "|", "｜", "、")   # 句尾符号：1.2 秒内敲两下才交给 AI

    def _kb_ok(self):
        """键盘钩子还在不（钩子没装上就只能退回按字符数）"""
        kb = getattr(self, "kb", None)
        return bool(kb is not None and getattr(kb, "_hook", None))

    def on_ask_hit(self):
        """物理反斜杠键按了一下（\\、|、顿号都是它）：1.2 秒内按两下 = 这句话交给 AI。
        按物理键计数，不是按字符：中文输入法一次按键会吐一个顿号，不能算成两个字符。"""
        if not self.cfg.get("slash_ask", True):
            dbg("ask_hit: 打字问已关闭")
            return
        now = time.time()
        dbg("ask_hit: 物理键按下  gap=%.2f buf=%r" % (now - self._ask_key_t, (self.type_buf or "")[:30]))
        if now - self._ask_fired_t < 0.6:
            return                          # 刚答完一句，别连环触发
        if now - self._ask_key_t < 1.2:
            self._ask_key_t = 0.0
            self._ask_pending = (self.type_buf or "").strip(" \\/|｜、")
            self._fire_ask()                # 连按两下：说话
        else:
            self._ask_key_t = now           # 第一下：记着，等第二下
            if (self.type_buf or "").strip(" \\/|｜、　"):
                self.toast("再按一下这个键，我就回答你")

    def feed_type_buf(self, ch):
        """把敲的字攒起来；句尾符号只当正文，触发交给 on_ask_hit 数"物理按了两下"。"""
        buf = getattr(self, "type_buf", "")
        if ch in self.ASK_END:
            if ch in ("、", "|", "｜"):     # 顿号/竖线是正文的一部分（触发时剥掉）
                self.type_buf = (buf + ch)[-160:]
            if not self._kb_ok():           # 钩子没装上：只能按字符数，两个符号算两下
                self.on_ask_hit()
            return
        if ch == "⌫":                       # 退格能改前线
            self.type_buf = buf[:-1]
            return
        if ch in ("⏎", "·", "tab", "␣"):     # 回车/空格：空格算分隔，回车清空
            self.type_buf = (buf + " ")[-160:] if ch in ("·", "␣") else ""
            if ch == "⏎":
                self._ask_key_t = 0.0
            return
        if ch and ch.isprintable():
            self._ask_key_t = 0.0            # 中间又打了别的字 = 前一个符号只是标点
            self.type_buf = (buf + ch)[-160:]

    def _fire_ask(self):
        """真正把这段话送出去（主线程只做搬运，请求在后台线程）"""
        self._ask_fired_t = time.time()
        buf = getattr(self, "_ask_pending", "") or ""
        dbg("fire_ask: 送出 %r" % (buf[:40],))
        self._ask_pending = ""
        self.type_buf = ""
        self.ask_by_typing(buf)

    def tap_hand(self, ch, sound=True):
        """按键 -> 敲键声 + 两只手抬一下"""
        prof = self.cfg.get("kb_sound", "clicky")
        if sound and prof and prof != "off":
            self.click.play(prof, float(self.cfg.get("kb_vol", 0.02)), char_note(ch))
        if not self.cfg.get("hands_tap", True):
            return
        now = time.time()
        self.ft0 = now
        self.bob_t0 = now
        self._tap_side = "l" if str(ch).lower() in LEFT_KEYS else "r"
        if self.hands_full is not None or self.hand_patch is not None or not self.hands:
            return
        side = self._tap_side
        if side not in self.hands:
            side = "l" if "l" in self.hands else "r"
        now = time.time()
        # 两只手都动，主手先起、另一只错开 35ms，看起来才像双手在敲
        for s, h in self.hands.items():
            h["t0"] = now if s == side else now + 0.035
        self.bob_t0 = now

    def warm_click(self):
        """提前合成并静音播一次，避免第一下敲键卡一下"""
        try:
            prof = self.cfg.get("kb_sound", "clicky")
            if prof and prof != "off":
                data = self.click.variants(prof, 0.001)[0]
                self.click.out.play(data)
        except Exception:
            pass

    def set_kb_sound(self, key):
        self.cfg["kb_sound"] = key
        save_cfg(self.cfg)
        if key == "off":
            self.toast("敲键声已关闭")
        else:
            self.click.play(key, float(self.cfg.get("kb_vol", 0.02)))
            self.toast(f"敲键声：{CLICK_NAMES.get(key, key)}")

    def ask_kb_vol(self):
        cur = float(self.cfg.get("kb_vol", 0.02))
        v, ok = QInputDialog.getDouble(self, "敲键声音量", "0 ~ 1，默认 0.02 很轻；觉得吵就输入 0：", cur, 0.0, 1.0, 2)
        if ok:
            self.cfg["kb_vol"] = round(v, 2)
            save_cfg(self.cfg)
            self.click.play(self.cfg.get("kb_sound", "clicky"), float(v))
            self.toast(f"敲键声音量 {v:.2f}")

    def ask_piano_vol(self):
        """琴声单独的音量：只影响钢琴那款，不连带青轴/红轴的音量"""
        cur = float(self.cfg.get("piano_vol", PIANO_GAIN))
        v, ok = QInputDialog.getDouble(self, "琴声音量", "0 ~ 1，默认 0.30（= 原来音量的 30%）：", cur, 0.0, 1.0, 2)
        if ok:
            self.cfg["piano_vol"] = round(v, 2)
            save_cfg(self.cfg)
            self.click.piano_vol = round(v, 2)
            self.click.play("piano", float(self.cfg.get("kb_vol", 0.02)), 0)
            self.toast(f"琴声音量 {v:.2f}")

    def set_kb_instant(self, on):
        """立即模式：按下就响。关掉后连击走 60ms 平滑，声音更"干净"但不跟手"""
        self.cfg["kb_instant"] = bool(on)
        save_cfg(self.cfg)
        try:
            self.click.instant = bool(on)
        except Exception:
            pass
        self.toast("敲键声：立即模式（按下就响）" if on else "敲键声：平滑模式（连击合并）")

    def toggle_keys_live(self, checked):
        self.cfg["keys_live"] = bool(checked)
        save_cfg(self.cfg)
        self.setup_kb()
        self.setup_sel()
        self.toast("现在会跟着你敲的字飘" if checked else "已关掉键盘跟读")

    def toggle_keys_keyboard(self, checked):
        self.cfg["keys_keyboard"] = bool(checked)
        save_cfg(self.cfg)
        self.toast("字母从你按的那个键帽上冒出来" if checked else "字母改回从脸边飘")

    def toggle_keys_notes(self, checked):
        self.cfg["keys_notes"] = bool(checked)
        save_cfg(self.cfg)
        if checked:
            self.toast("打字改成飘音符 ♪ ♫（配琴声最像弹琴）")
        else:
            self.toast("音符效果关了，改回飘字母")

    def ask_hands_amp(self):
        from PySide6.QtWidgets import QInputDialog
        cur = float(self.cfg.get("hands_amp", 6.0))
        v, ok = QInputDialog.getDouble(self, "敲击幅度", "数值越大按得越明显（建议 4～9）：", cur, 1.0, 12.0, 1)
        if ok:
            self.cfg["hands_amp"] = round(v, 1)
            save_cfg(self.cfg)
            self.toast(f"抬手幅度改成 {v:.1f}")

    def toggle_mic_quiet_typing(self, checked):
        """打字时麦克风静音：默认开。关掉就恢复"任何时候都在听"。"""
        self.cfg["mic_quiet_typing"] = bool(checked)
        save_cfg(self.cfg)
        m = getattr(self, "meter", None)
        if m is not None and not checked:
            try:
                m.quiet_until = 0.0
            except Exception:
                pass
        self.toast("打字时不录麦克风：%s" % ("开" if checked else "关"))

    def toggle_hands_tap(self, checked):
        self.cfg["hands_tap"] = bool(checked)
        save_cfg(self.cfg)
        self.toast("打字时双手会跟着敲" if checked else "双手不动了")

    def self_test_tap(self):
        """自检：不走键盘钩子，直接敲三下，验证动作 + 飘字 + 敲键声"""
        def one(c):
            self.tap_hand(c, sound=True)   # 自检必须真出声，不然听不出敲键声好坏
            self.spawn_letter(c)
            self.update()
        for i, c in enumerate("abc"):
            QTimer.singleShot(i * 220, lambda c=c: one(c))
        kb_ok = "钩子已装" if (self.kb is not None and self.kb._hook) else "钩子没装"
        snd = CLICK_NAMES.get(self.cfg.get("kb_sound", "clicky"), self.cfg.get("kb_sound"))
        _m = "静音标记挂着" if getattr(getattr(self, "click", None), "muted", False) else ""
        _o = "" if getattr(getattr(self, "click", None), "out", None) is not None and self.click.out.ok else "声道没开"
        _w = "；".join(x for x in (_m, _o) if x)
        self.toast(f"敲三下试试（{kb_ok}，声音={snd}，音量={float(self.cfg.get('kb_vol', 0.02)):.2f}"
                   + (f"，注意：{_w}" if _w else "") + "）", 3600)

    def spawn_keys(self, n):
        # 飞键帽特效已下线（立绘上会变成一块块深灰"墨块"），保留函数为空壳
        return

    def update_anim(self, dt):
        if self.anim:
            t = time.time() - self.anim_t0
            if t > self.anim_dur:
                self.anim = None
                self.shake = 0.0
            else:
                pr = t / self.anim_dur
                if self.anim == "typing":
                    self._letter_accum += dt
                    while self._letter_accum > 0.085:
                        self._letter_accum -= 0.085
                        self.tap_hand(self._tap_flip and "a" or "l")
                        self._tap_flip = not self._tap_flip
                        self.spawn_letter()      # 桌上"打"出字来
                else:
                    if pr > 0.40 and not self._slam_done[0]:
                        self._slam_done[0] = True
                        self.shake = 9.0
                        self.spawn_keys(4)
                    if pr > 0.585 and not self._slam_done[1]:
                        self._slam_done[1] = True
                        self.shake = 15.0
                        self.spawn_keys(10)
        for q in list(self.particles):
            q["age"] += dt
            q["x"] += q["vx"] * dt
            q["y"] += q["vy"] * dt
            q["vy"] += q.get("g", 0) * dt
            q["rot"] = q.get("rot", 0) + q.get("vrot", 0) * dt
            if q["age"] >= q["life"]:
                self.particles.remove(q)
        for f in list(self.key_flashes):
            f["age"] += dt
            if f["age"] >= f["life"]:
                self.key_flashes.remove(f)
        self.shake *= 0.87
        if self.shake < 0.3:
            self.shake = 0.0
        self._shake_phase += dt * 42

    # ---------------- 改键位 ---------------- #
    def ask_bind(self):
        dlg = BindDialog(self.cfg.get("binds", {}), self)
        if dlg.exec() == QDialog.Accepted:
            self.cfg["binds"] = dlg.result_binds()
            save_cfg(self.cfg)
            self.register_binds()
            self.toast("键位已保存")

    def rebuild_tray(self):
        # 菜单改成"点托盘现建"了（构造期建菜单会被 ollama list 挂住），
        # 这里只把托盘图标和提示刷新一下，不再把整份菜单塞回托盘
        if self.tray:
            try:
                self.tray.setToolTip(TR("桌面形象（右键菜单）"))
                self.tray.show()
            except Exception:
                pass

    # ---------------- 菜单 ---------------- #
    # ---------------- 版本 / 更新 ---------------- #
    def _target_ver(self):
        """这一轮该看哪个版本：有新版看新版，否则看规矩里的下一个"""
        latest = str(getattr(self, "_latest_ver", "") or "").strip().lstrip("vV")
        if latest and ver_newer(latest, APP_VERSION):
            return latest
        return next_version(APP_VERSION)

    def probe_asset_async(self, ver=None, say=False, force=False):
        """联网时嗅一下（一次看几个版本，别太勤）：从「下一个版本」往后连看 SPAN 个。
        哪个版本服务器上真有安装包 → 那一版点绿点；都没有 → 这次先不点，等下次发版。"""
        if not net_on():
            if say:
                self.toast("联网关着，先打开联网才能看服务器上有没有这个包")
            return
        if self._asset_checking:
            return
        try:
            if (not force) and time.time() - float(self._assets_at or 0) < self.ASSET_TTL:
                return                      # 刚嗅过没多久，别一遍遍敲 GitHub
        except Exception:
            pass
        self._asset_checking = True
        self._assets_say = bool(say)        # 用户自己点出来的才回话，后台静默嗅不打扰
        if say:
            self.toast("嗅一下 v%s 往后几个版本的安装包…" % str(ver or self._target_ver()), 3000)
        base = str(ver or self._target_ver()).strip().lstrip("vV")

        def work():
            payload = ""
            try:
                payload = json.dumps(probe_range(base, span=self.ASSET_SPAN), ensure_ascii=False)
            except Exception:
                payload = ""
            try:
                self.sig_assets.emit(payload or "")
            except Exception:
                pass

        threading.Thread(target=work, daemon=True).start()

    def _on_assets_result(self, payload):
        """主线程：把这一批嗅探结果记下来，顺手算出「最高的能下版本」"""
        self._asset_checking = False
        try:
            data = json.loads(payload or "")
        except Exception:
            data = None
        if not isinstance(data, dict):
            # 一条都没拿到：多半是连不上 GitHub，或者匿名 API 额度用完了
            if getattr(self, "_assets_say", False):
                self.toast("没连上 GitHub（网络不通或 API 额度用完），过几分钟再点一次", 5000)
            return
        ok = data.get("ok") or {}
        if isinstance(ok, dict):
            for v, info in ok.items():
                v = str(v or "").strip().lstrip("vV")
                if v and isinstance(info, dict):
                    self._assets[v] = info
        tv = data.get("test") or {}
        if isinstance(tv, dict):
            self._assets_test = {}
            for v, info in tv.items():
                v = str(v or "").strip().lstrip("vV")
                if v and isinstance(info, dict):
                    self._assets_test[v] = info
        self._assets_at = time.time()
        self._assets_scanned = [str(v) for v in (data.get("scanned") or [])]
        try:
            self.cfg["assets_cache"] = {"at": int(time.time()),
                                        "ok": dict(self._assets),
                                        "test": dict(self._assets_test)}
            save_cfg(self.cfg)
        except Exception:
            pass
        newest = str(data.get("newest") or "").strip().lstrip("vV")
        if newest and ver_newer(newest, APP_VERSION) and ver_newer(newest, self._latest_ver or ""):
            # GitHub 的 latest 接口偶尔抽风，这里按「真有包的最高版本」补一刀
            self._latest_ver = newest
            self.cfg["latest_ver"] = newest
            try:
                save_cfg(self.cfg)
            except Exception:
                pass
        try:
            self._upd_sync()
        except Exception:
            pass
        self.update()

    def _asset_ready(self, ver):
        return bool(ver) and str(ver).strip().lstrip("vV") in self._assets

    def _asset_missing(self, ver):
        """真去嗅过、那一批也扫过它、但仍然没包 → 这才是「确实没有」"""
        v = str(ver or "").strip().lstrip("vV")
        if not v or v in self._assets:
            return False
        if not self._assets_at:
            return False
        return (not self._assets_scanned) or (v in self._assets_scanned)

    def _asset_dot(self, ver):
        """绿=有包能下，红=确实还没有（点不动），空=没嗅过/没联网，不算数"""
        if self._asset_ready(ver):
            return "ok"
        if self._asset_missing(ver):
            return "no"
        return ""

    def check_update_async(self, force=False, say=False):
        """后台问一次 GitHub 的最新版本；force=用户自己点的，say=结果要用气泡回话"""
        if self._update_checking:
            if say:
                self.toast("正在查更新，等我一下…")
            return
        if not net_on():
            if say:
                self.toast("联网关着，先打开联网才能查更新")
            return
        if not force:
            try:
                last = float(self.cfg.get("update_checked_at", 0) or 0)
            except Exception:
                last = 0.0
            if time.time() - last < 6 * 3600:      # 六小时内查过就信上次的结果
                return
        self._update_checking = True
        self._update_asking = bool(say)
        if say:
            self.toast("查一下有没有新版…")

        def work():
            v = ""
            try:
                v = check_update()
            except Exception:
                v = ""
            try:
                self.sig_update.emit(v or "")
            except Exception:
                pass

        threading.Thread(target=work, daemon=True).start()

    def _on_update_result(self, ver):
        """主线程：拿到版本号了，记下来 + 决定要不要提醒"""
        self._update_checking = False
        asking = self._update_asking
        self._update_asking = False
        ver = str(ver or "").strip().lstrip("vV")
        if not ver:
            if asking:
                self.toast("没问到最新版本（GitHub 没连上），过会儿再点一次")
            return
        self._latest_ver = ver
        self.cfg["latest_ver"] = ver
        self.cfg["update_checked_at"] = int(time.time())
        new = ver_newer(ver, APP_VERSION)
        if new and str(self.cfg.get("update_seen") or "") != ver:
            self.cfg["update_seen"] = ver      # 同一个版本只念一次
        try:
            save_cfg(self.cfg)
        except Exception:
            pass
        try:
            self._upd_sync()                   # 人物身上那颗 ▲ 该亮就亮，该灭就灭
        except Exception:
            pass
        if new:
            self.toast("有新版本 v%s 了：点我头上那颗 ▲ 就能更新" % ver, 7000)
        elif asking:
            self.toast("已经是最新版 v%s 啦" % APP_VERSION)
        self.probe_asset_async(ver if new else next_version(APP_VERSION))   # 顺手嗅一下包在不在，好在菜单上点绿点

    def update_download(self, ver=None, test=False):
        """点版本这一条：直接开浏览器，跳到这个版本的安装包（test=True 就下同版本测试包）"""
        ver = str(ver or getattr(self, "_latest_ver", "") or next_version(APP_VERSION)).strip().lstrip("vV")
        if not net_on() and not self._ask_turn_net_on():
            self.toast("联网关着，先打开联网再下安装包")
            return
        self.toast(("打开浏览器，去下 v%s 的测试包…" if test else "打开浏览器，去下 v%s 的安装包…") % ver, 3600)
        self._update_url_ver = ver            # 万一浏览器打不开，退回来用程序自己下

        def work():
            url = ""
            try:
                if test:
                    url = (getattr(self, "_assets_test", {}) or {}).get(ver, {}).get("url") or test_exe_url(ver)
                else:
                    url = pick_download_url(ver)
            except Exception:
                url = test_exe_url(ver) if test else update_exe_url(ver)
            try:
                self.sig_open_url.emit(url or (test_exe_url(ver) if test else update_exe_url(ver)))
            except Exception:
                pass

        threading.Thread(target=work, daemon=True).start()

    def update_copy_url(self, ver=None):
        ver = str(ver or getattr(self, "_latest_ver", "") or APP_VERSION).strip().lstrip("vV")
        url = update_exe_url(ver)
        try:
            QApplication.clipboard().setText(url)
            self.toast("安装包地址已复制：v%s" % ver, 3600)
        except Exception:
            self.toast("复制失败，地址是 " + url, 5000)

    def _name_menu(self, m):
        """一级菜单最上面那一条就是它的名字（默认 MOCO）：点一下就地改，
        不弹对话框（菜单这一条自己变成输入框，回车存、Esc 不改、点到别处也存）。
        名字条钉在最上面，不参与拖动排序，免得手一滑把名字拖到菜单底下找不着。"""
        gi = MenuGlowItem(self.pet_name(), m)
        gi.fixed = True
        gi.editable = True               # 原地输入，不弹框
        gi.marquee = True                # 最顶上那一条，给它一圈慢慢转的光，一眼能看见
        gi.center_text = True            # 名字当标题用：居中
        gi.card = False                  # 名字条自己有一圈蓝框，不再铺卡片（免得套两层）
        gi.setCursor(Qt.ArrowCursor)     # 不给抓手光标：这条拖不动，只认「点」
        gi.setToolTip(TR("它现在叫「%s」——点一下这里直接打字改名，回车就存（Esc 不改）")
                      % self.pet_name())
        wa = QWidgetAction(m)
        wa.setDefaultWidget(gi)
        wa.setProperty("fixed", True)
        wa.setProperty("mkey", "名字")
        m.addAction(wa)
        self._name_item = gi             # 改名后回来刷新文字用
        self._name_act = wa              # 排完顺序时把它按回最上面
        gi.renamed.connect(self.set_pet_name)
        return m

    def _wall_menu(self, m):
        """名字下面那一条：背景墙。◀ ▶ 换主题，中间按住左右拖＝透明度（10%~90%）。
        跟名字一样钉死：不参与拖动排序，菜单排过序也不会把它挤走。"""
        wi = MenuWallItem([(k, v[1]) for k, v in WALL_THEMES.items()],
                          self.wall_theme(), self.wall_alpha(), m)
        wi.setToolTip(TR("点两边箭头换背景主题（转到「不用背景墙」就是关掉）\n"
                         "中间那条按住左右拖 = 背景透明度（10%~90%），松手就记住"))
        wa = QWidgetAction(m)
        wa.setDefaultWidget(wi)
        wa.setProperty("fixed", True)
        wa.setProperty("mkey", "背景墙")
        m.addAction(wa)
        wi.theme_changed.connect(lambda k: self.set_wall_theme(k, silent=True))
        wi.alpha_preview.connect(lambda v: self.apply_wall_alpha(v, False))
        wi.alpha_done.connect(lambda v: self.apply_wall_alpha(v, True))
        self._wall_item = wi
        self._wall_act = wa
        return wi

    def _skin_menu(self, m):
        """背景墙下面那一条：菜单自己长什么样。
        ◀ ▶ 换皮肤（跟随系统 / 磨砂玻璃 / 墨夜 …），中间那条拖＝菜单透明度（10%~90%）。
        同一个滑块只管菜单本身的不透明，跟背景墙那条各管各的；钉死，不许拖。"""
        wi = MenuWallItem(list(MENU_SKINS), self.menu_skin(),
                          max(0.10, min(0.90, self.menu_alpha())), m, off_label=None)
        wi.setToolTip(TR("点两边箭头换菜单皮肤（第一个是跟随系统）\n"
                         "中间那条按住左右拖 = 菜单透明度（10%~90%），松手就记住"))
        wa = QWidgetAction(m)
        wa.setDefaultWidget(wi)
        wa.setProperty("fixed", True)
        wa.setProperty("mkey", "菜单皮肤")
        m.addAction(wa)
        wi.theme_changed.connect(lambda k: self.set_menu_skin(k, silent=True))
        wi.alpha_preview.connect(lambda v: self.apply_menu_alpha(v))
        wi.alpha_done.connect(lambda v: self.set_menu_alpha(v))
        self._skin_item = wi
        self._skin_act = wa
        return wi

    def set_menu_alpha(self, v):
        """菜单透明度：拖完松手才存（拖动过程只画不存）"""
        a = max(0.10, min(0.90, float(v)))
        self.cfg["menu_alpha"] = a
        save_cfg(self.cfg)
        self.apply_menu_alpha(a)

    def _portrait_menu(self, m):
        """名字下面那张「她自己的图」：拿当前立绘的上半身当封面，钉死不拖。
        关掉了就不加这一条（cfg 里的 menu_portrait）。"""
        # 这条永远是菜单的骨头，不许关（2026-12-15）：菜单里已经没有关它的入口了，
        # 老配置里若留着 menu_portrait=False 也照旧显示，别把她的图弄丢
        try:
            pic = ASSETS / "character.png"
        except Exception:
            pic = None
        wi = MenuPortraitItem(str(pic) if pic else "", m, None,     # 底色用当前皮肤的半透卡片色
                              zoom=self.cfg.get("menu_portrait_zoom", 1.0),
                              zoom_cb=self._set_portrait_zoom,
                              chars=self.character_dirs(),
                              cur=self.current_character(),
                              char_cb=self._switch_char_from_menu,
                              folder_cb=self.open_char_lib)
        wa = QWidgetAction(m)
        wa.setDefaultWidget(wi)
        wa.setProperty("fixed", True)
        wa.setProperty("mkey", "她的图")
        m.addAction(wa)
        self._portrait_item = wi
        self._portrait_act = wa
        return wi

    def _switch_char_from_menu(self, step):
        """菜单里这张图的左／右箭头：在形象库里绕着换造型，换完就地刷新这张图"""
        try:
            names = self.character_dirs()
        except Exception:
            return
        if not names:
            self.toast("形象库里还没有别的造型：拖张图进来就自动存")
            return
        cur = self.current_character()
        i = names.index(cur) if cur in names else 0
        nm = names[(i + int(step)) % len(names)]
        self.use_character(nm)
        it = getattr(self, "_portrait_item", None)
        if it is not None:
            try:
                it.set_char(str(CHAR_LIB / nm / "character.png"), nm)
            except Exception:
                pass

    def _set_portrait_zoom(self, z):
        """菜单里那张图的放大倍数：先记内存，停手 0.6 秒再写盘（滚的时候别每个刻度都存）"""
        try:
            self.cfg["menu_portrait_zoom"] = round(max(0.7, min(3.0, float(z))), 3)
        except Exception:
            return
        t = getattr(self, "_pz_timer", None)
        if t is None:
            t = QTimer(self)
            t.setSingleShot(True)
            t.setInterval(600)
            t.timeout.connect(lambda: save_cfg(self.cfg))
            self._pz_timer = t
        t.start()

    def toggle_menu_portrait(self, checked):
        """菜单里那张她的图：开/关（关了就省一截高度）"""
        self.cfg["menu_portrait"] = bool(checked)
        save_cfg(self.cfg)
        self.toast("菜单里放她的图" if checked else "菜单里不图了")

    def set_pet_name(self, name):
        """名字改到哪，哪儿跟着换：菜单这一条、聊天窗标题、说话的自称、署名"""
        name = str(name or "").strip()
        if not name:
            return
        old = self.pet_name()
        self.cfg["ai_name"] = name
        save_cfg(self.cfg)
        self._refresh_name_item()
        try:
            cp = getattr(self, "chat_panel", None)
            if cp is not None:
                cp.setWindowTitle(f"跟{self.pet_name()}聊天")
        except Exception:
            pass
        if name != old:
            self.toast("记住了，它现在叫 %s" % name, 3000)

    def _refresh_name_item(self):
        """名字改完，菜单里的那条文字跟着换（还开着的菜单不用重开）"""
        try:
            gi = getattr(self, "_name_item", None)
            if gi is not None:
                gi.text = self.pet_name()
                gi.setMinimumWidth(gi.fontMetrics().horizontalAdvance(gi.text) + 30)
                gi.setToolTip(TR("它现在叫「%s」——点一下就能改名") % self.pet_name())
                gi.update()
        except Exception:
            pass

    def _ver_menu(self, m):
        """语言下面的「版本」：一条，点一下就开浏览器。
        下哪个版本由版本号自己定 —— 已最新就照规矩下一个（1.1.1 → 1.1.2），
        查到有新版就下那个。"""
        latest = str(getattr(self, "_latest_ver", "") or "")
        new = bool(latest) and ver_newer(latest, APP_VERSION)
        target = latest if new else next_version(APP_VERSION)
        text = ("▲ " if new else "") + (TR("版本 v%s") % (latest if new else APP_VERSION))
        if new:
            dot = self._asset_dot(target)   # "ok"=绿（点得动） / "no"=红（点了不动） / ""=还没嗅到
        else:
            dot = "no"                      # 没新版：红灯直接亮着，就是「无更新」
        gi = MenuGlowItem(text, m)
        gi.fixed = True
        gi.center_text = True            # 版本这一条居中对齐（点还在右边，不挤字）
        gi.marquee = bool(new)           # 只有「有新版」才跑马灯，平时是安静的一条
        gi.dot = dot
        tip = "无更新：现在就是最新 v%s（服务器上也没有更高的版本）" % APP_VERSION
        if new and dot == "ok":
            tip = "有新版本 v%s（绿点）：点一下就用浏览器去下" % target
        elif new:
            tip = "查到新版本 v%s，但它的安装包还没传上去（红点）：现在点没反应" % target
        gi.setToolTip(tip)
        wa = QWidgetAction(m)
        wa.setDefaultWidget(gi)
        wa.setProperty("fixed", True)
        wa.setProperty("mkey", "版本")
        m.addAction(wa)
        if dot == "no":
            # 红点不再是个死按钮：点一下 = 立刻重查一次（绕开 10 分钟冷却），有包当场变绿
            gi.clicked.connect(lambda v=target: self.probe_asset_async(v, say=True, force=True))
        else:
            gi.clicked.connect(lambda: self.update_download(target))
        # ── 第二条：同版本测试包 ─────────────────────────────────────────
        # 版本号不变，只多一个 _test 包（MOCOAI_v<当前版本>_test.exe），
        # 专门用来验「有没有新版 → 绿点 → 点开下载」这一整条链路，不用真发新版。
        tver = ""
        _tests = getattr(self, "_assets_test", {}) or {}
        if APP_VERSION in _tests:
            tver = APP_VERSION                       # 同版本测试包优先
        else:
            _cand = [v for v in _tests if ver_newer(v, APP_VERSION)]
            if _cand:
                tver = max(_cand, key=ver_tuple)
        if tver:
            gi2 = MenuGlowItem("▲ 版本 v%s 测试" % tver, m)
            gi2.fixed = True
            gi2.center_text = True
            gi2.marquee = False
            gi2.dot = "ok"
            gi2.setToolTip(TR("自测包（v%s 同版本，文件名 MOCOAI_v%s%s.exe）：点一下去下它，"
                           "装完版本号不变，专门用来验更新链路") % (tver, tver, TEST_SUFFIX))
            wa2 = QWidgetAction(m)
            wa2.setDefaultWidget(gi2)
            wa2.setProperty("fixed", True)
            wa2.setProperty("mkey", "版本测试")
            m.addAction(wa2)
            gi2.clicked.connect(lambda v=tver: self.update_download(v, test=True))
        if net_on() and not self._asset_checking:
            # 菜单一打开顺手嗅一次（内部十分钟才真发请求）：一直挂着的人也能等到新版
            QTimer.singleShot(400, lambda v=target: self.probe_asset_async(v))
        return m

    def start_online_update(self, ver=None):
        """一键更新：程序里下安装包（带进度），下完退出并起安装包"""
        ver = str(ver or getattr(self, "_latest_ver", "") or APP_VERSION).strip().lstrip("vV")
        if not net_on() and not self._ask_turn_net_on():
            self.toast("联网关着，先打开联网才能更新", 3600)
            return
        old = getattr(self, "update_dlg", None)
        if old is not None and old.isVisible():
            old.raise_()
            old.activateWindow()
            return
        d = UpdateDownloader(self, ver)
        self.update_dlg = d
        d.sig_done.connect(lambda ok, info, v=ver: self._update_downloaded(ok, info, v))
        self.place_dialog(d)
        d.show()
        d.start()
        self.toast("开始下 v%s（约一百多兆，可取消）" % ver, 3200)

    def _update_downloaded(self, ok, info, ver):
        """下完了：问一句怎么装；没成就给两条退路（浏览器 / 复制地址）"""
        from PySide6.QtWidgets import QMessageBox
        if not ok:
            box = QMessageBox(self)
            box.setWindowTitle(TR("更新"))
            box.setIcon(QMessageBox.Warning)
            box.setText(TR("自己下没成功：%s") % str(info)[:120])
            box.setInformativeText("要改用浏览器下吗？")
            b_web = box.addButton("用浏览器下载", QMessageBox.AcceptRole)
            b_copy = box.addButton("复制地址", QMessageBox.ActionRole)
            b_no = box.addButton("算了", QMessageBox.RejectRole)
            box.setDefaultButton(b_web)
            box.setEscapeButton(b_no)
            self.place_dialog(box)
            box.exec()
            who = box.clickedButton()
            if who is b_web:
                self.update_download(ver)
            elif who is b_copy:
                self.update_copy_url(ver)
            return
        path = str(info)
        box = QMessageBox(self)
        box.setWindowTitle(TR("装 v%s") % ver)
        box.setIcon(QMessageBox.Question)
        box.setText(TR("v%s 的安装包下好了。") % ver)
        box.setInformativeText("点「立即安装」我就先退出，安装包约 10 秒后自己起来，一路默认值装完就完事；"
                               "选「普通安装」你自己点下一步。")
        b_auto = box.addButton("立即安装（不用点下一步）", QMessageBox.AcceptRole)
        b_man = box.addButton("普通安装（我自己点）", QMessageBox.ActionRole)
        b_later = box.addButton("先不装", QMessageBox.RejectRole)
        box.setDefaultButton(b_auto)
        box.setEscapeButton(b_later)
        self.place_dialog(box)
        box.exec()
        who = box.clickedButton()
        if who is b_auto:
            self._run_installer(path, silent=True)
        elif who is b_man:
            self._run_installer(path, silent=False)
        else:
            try:
                subprocess.Popen(["explorer", "/select,", path])
            except Exception:
                pass
            self.toast("安装包先放着：%s" % Path(path).name, 4200)

    def _run_installer(self, path, silent=False):
        """先把自己退干净，再用一个小 bat 延时拉起安装包（不然 exe 被占用，装不上）"""
        path = str(path)
        if not os.path.exists(path):
            self.toast("安装包不见了：%s" % path, 5000)
            return
        bat = Path(tempfile.gettempdir()) / ("moco_update_%d.bat" % int(time.time()))
        lines = ["@echo off",
                 "ping -n 11 127.0.0.1 >nul",            # 等我这边道别 + 放掉文件锁
                 'start "" "%s"%s' % (path, " /S" if silent else ""),
                 'del "%~f0"']
        body = "\r\n".join(lines)
        try:
            bat.write_text(body, encoding="mbcs")
        except Exception:
            bat.write_text(body, encoding="utf-8")
        try:
            subprocess.Popen(["cmd", "/c", str(bat)], creationflags=0x08000000, close_fds=True)
        except Exception as e:
            self.toast("起安装包失败：%r" % (e,), 5000)
            return
        self.toast("萌宠先退一下，安装包约 10 秒后自己起来", 4200)
        QTimer.singleShot(700, self.quit_app)

    def _open_url(self, url):
        """主线程：交给浏览器打开；打不开的安装包就退回程序自己下"""
        url = str(url or "").strip()
        if not url:
            return
        ok = False
        try:
            import webbrowser
            ok = bool(webbrowser.open(url))
        except Exception:
            ok = False
        if ok:
            if url.lower().endswith(".exe"):
                self.toast("浏览器已经在下了，装完覆盖一下就好（配置和形象都留着）", 5200)
            return
        ver = str(getattr(self, "_update_url_ver", "") or "")
        if url.lower().endswith(".exe") and ver:
            self.toast("浏览器没反应，改由我自己下 v%s…" % ver, 3200)
            self.start_online_update(ver)
            return
        try:
            QApplication.clipboard().setText(url)
        except Exception:
            pass
        self.toast("浏览器没打开，地址已复制，粘到浏览器就能下", 5000)

    def _sub_menu(self, parent, title):
        """建一个能拖着排序的子菜单（每层各自记自己的顺序）"""
        sm = DragMenu(TR(title), parent)
        sm.setProperty("mkey", title)
        try:
            sm.orderChanged.connect(self._on_menu_order)
        except Exception:
            pass
        if isinstance(parent, QMenu):
            parent.addAction(sm.menuAction())
        return sm

    def _sub_row(self, parent, title):
        """一级菜单里「文字居中 + 右边 ›」的二级入口（用户要求：声音与口型 / AI 对话 居中）。

        做法：子菜单照旧用 DragMenu（同一套镂空皮肤），但不挂成普通菜单项，
        而是用一个居中的发光条当门面；点它（或停住）就把子菜单弹在右边。
        """
        sm = DragMenu(title, self)
        sm.setProperty("mkey", title)
        try:
            sm.orderChanged.connect(self._on_menu_order)
        except Exception:
            pass
        row = MenuGlowItem(title, parent)
        row.marquee = False              # 静态就好，别一直在那儿转
        row.center_text = True
        row.setToolTip(TR("点一下展开「%s」") % title)
        wa = QWidgetAction(parent)
        wa.setDefaultWidget(row)
        parent.addAction(wa)
        row.clicked.connect(lambda s=sm, w=row: self._popup_sub_row(s, w))
        # 停 0.18 秒（人还在这一条上）才展开，划过去不至于一路乱弹
        row.hovered.connect(lambda s=sm, w=row: QTimer.singleShot(
            180, lambda: self._popup_sub_row(s, w) if getattr(w, "_hover", False) else None))
        return sm

    def _popup_sub_row(self, sub, w):
        """把二级菜单贴在居中那一条的右边弹出来（一级菜单收掉时一起收）"""
        try:
            if sub.isVisible():
                return
            prev = getattr(self, "_sub_pop", None)
            if prev is not None and prev is not sub:
                try:
                    prev.close()
                except Exception:
                    pass
            pos = w.mapToGlobal(w.rect().topRight()) + QPoint(-6, 0)
            self._sub_pop = sub
            try:
                self._localize_menu(sub)   # 二级菜单不挂在右键菜单树上，弹之前现翻一遍
            except Exception:
                pass
            sub.popup(pos)
        except Exception as e:
            dbg("二级菜单弹不出来：%r" % (e,))

    def _menu_prepare(self, root):
        """给每一项打上"不随语言变"的标记，再按存下来的顺序排一遍"""
        order = self.cfg.get("menu_order") or {}

        def walk(menu):
            for a in menu.actions():
                if a.isSeparator():
                    continue
                if not str(a.property("mkey") or ""):
                    w = a.defaultWidget() if isinstance(a, QWidgetAction) else None
                    key = getattr(w, "text", "") or a.text()
                    a.setProperty("mkey", str(key or ""))
                sub = a.menu()
                if isinstance(sub, DragMenu):
                    sub.apply_order(order.get(sub.key_path()) or [])
                    walk(sub)

        if isinstance(root, DragMenu):
            for a in root.actions():
                if a.isSeparator():
                    continue
                if not str(a.property("mkey") or ""):
                    w = a.defaultWidget() if isinstance(a, QWidgetAction) else None
                    a.setProperty("mkey", str(getattr(w, "text", "") or a.text() or ""))
                sub = a.menu()
                if isinstance(sub, DragMenu):
                    sub.apply_order(order.get(sub.key_path()) or [])
                    walk(sub)

    def _on_menu_order(self, path, keys):
        """松手：把这一层的新顺序存进配置（key 用固定标记，切语言也不会丢）"""
        try:
            d = dict(self.cfg.get("menu_order") or {})
            if keys:
                d[path] = list(keys)
            else:
                d.pop(path, None)
            self.cfg["menu_order"] = d
            save_cfg(self.cfg)
            dbg("菜单顺序已保存：%s -> %s" % (path, "|".join(keys)))
        except Exception:
            dbg("菜单顺序保存失败：" + traceback.format_exc()[-160:])

    def reset_menu_order(self):
        """一键还原：把存下来的顺序全清掉，下次右键就是原样"""
        self.cfg["menu_order"] = {}
        save_cfg(self.cfg)
        self.toast("菜单顺序已还原", 3500)

    def menu(self):
        # 一级只留高频入口，其余按「声音与口型 / 形象与外观 / 动作 / AI / 助手 /
        # 环境 / 启动与系统」归类，避免一长条平铺找不到东西。
        m = DragMenu(self)
        self._name_item = None
        self._name_menu(m)              # 最上面：它叫什么（点一下就改）
        self._portrait_menu(m)          # 名字正下方：她自己的图（当前立绘上半身）
        self._wall_menu(m)              # 再下面：背景墙（◀ 主题 ▶ ＋ 透明度滑块）
        self._skin_menu(m)              # 再下面：菜单皮肤（◀ 皮肤 ▶ ＋ 菜单透明度）
        m.addSeparator()

        # ---- 声音与口型 ----
        m_sv = self._sub_row(m, "声音与口型")      # 居中显示（用户要求）
        # 「打个招呼（试口型）」这条按用户要求撤掉（2026-12-15）：试口型没必要占一条，
        # say_hello() 还留着（开机/解锁时的招呼还用它），只是菜单里不再入口
        m_v = self._sub_menu(m_sv, "声音（在用：%s）" % self._voice_label())
        self._build_voice_menu(m_v)
        m_v.addSeparator()
        a_rate = m_v.addAction(TR("语速（现在 %s，拖滑块调）…")
                               % str(self.cfg.get("rate", "+8%")).replace("+0%", "0%"))
        a_rate.triggered.connect(self.open_rate_panel)
        a_rate.setToolTip(TR("拖动滑块调说话快慢，双击滑块面板关掉；下一句生效"))

        m_click = self._sub_menu(m_sv, "敲键声")
        cur = self.cfg.get("kb_sound", "clicky")
        for key in ["off"] + CLICK_PROFILES:
            act = m_click.addAction(CLICK_NAMES.get(key, key))
            act.setCheckable(True)
            act.setChecked(cur == key)
            act.triggered.connect(lambda _=False, k=key: self.set_kb_sound(k))
        m_click.addSeparator()
        a_cv = m_click.addAction(TR("音量…"))
        a_cv.triggered.connect(self.ask_kb_vol)
        a_pv = m_click.addAction(TR("琴声音量…"))
        a_pv.triggered.connect(self.ask_piano_vol)
        a_pv.setToolTip(TR("琴声单独的音量；默认 0.30（= 原来的 30%），嫌吵就再调小"))
        a_ins = m_click.addAction(TR("立即响应（按下就响）"))
        a_ins.setCheckable(True)
        a_ins.setChecked(bool(self.cfg.get("kb_instant", True)))
        a_ins.triggered.connect(lambda c=False: self.set_kb_instant(bool(c)))
        a_ins.setToolTip(TR("开：每一下都当场发声，不合并、不排队；关：连击做 60ms 平滑"))

        # 「口型灵敏度」这个三级目录整块撤掉了（2026-12-15）：嘴跟不跟着说话、要不要对口型、
        # 框嘴/点嘴这些函数都还在（小键盘 0 照样能开对口型），只是菜单里不再挂这一层，
        # 菜单从「声音与口型」直接到「双手跟着敲键盘」，少点一层
        m_sv.addSeparator()
        # 「修口型」从原来的「形象与外观」搬进来（2026-12-15）：跟口型相关的都在这儿
        a_fix = m_sv.addAction(TR("修口型：让嘴部对齐"))
        a_fix.triggered.connect(self.ask_mouth_calib)
        a_fix.setToolTip(TR("换形象后嘴型对不上，就用这个把嘴框住重新对一次（最准的那个）"))
        a_hands = m_sv.addAction(TR("双手跟着敲键盘"))
        a_hands.setCheckable(True)
        a_hands.setChecked(bool(self.cfg.get("hands_tap", True)))
        a_hands.triggered.connect(self.toggle_hands_tap)
        a_amp = m_sv.addAction(TR("抬手幅度…"))
        a_amp.triggered.connect(self.ask_hands_amp)
        a_live = m_sv.addAction(TR("飘字跟随真实键盘"))
        a_live.setCheckable(True)
        a_live.setChecked(bool(self.cfg.get("keys_live", True)))
        a_live.triggered.connect(self.toggle_keys_live)
        a_kbmap = m_sv.addAction(TR("字母从键盘键帽上冒出"))
        a_kbmap.setCheckable(True)
        a_kbmap.setChecked(bool(self.cfg.get("keys_keyboard", True)))
        a_kbmap.triggered.connect(self.toggle_keys_keyboard)
        a_note = m_sv.addAction(TR("字母变成音符（飘 ♪ ♫）"))
        a_note.setCheckable(True)
        a_note.setChecked(bool(self.cfg.get("keys_notes", False)))
        a_note.setToolTip(TR("打出来的字不再飘字母，而是按这个键的音高飘音符；配「琴声」最像弹琴"))
        a_note.triggered.connect(self.toggle_keys_notes)

        # ---- 「形象与外观」这层撤了（2026-12-15）：下面这些都升到一级，功能一个不少 ----
        # 升上来就不用勾了：一律做成「单键开关」，右边写「开 / 关」，开着边框跑马灯
        def _sw(title, on, cb, tip=""):
            it = MenuSwitchItem(title, bool(on), m)
            if tip:
                it.setToolTip(tip)
            wa = QWidgetAction(m)
            wa.setDefaultWidget(it)
            m.addAction(wa)
            it.toggled.connect(cb)
            return it

        m.addSeparator()
        # 「用回立绘形象」「打开形象文件夹…」都删了（2026-12-15）：立绘就是那排图里的一张，
        # 点回去就行；形象目录改成点那排图**左下角的小文件夹**（就在图卡上，更顺手）。
        # 「换一个形象」也已删：那排五张图就是切换器，点旁边的小图就地换
        # 「大小」那条已删：直接在她身上滚滚轮就缩放，停 0.5 秒还有小动画教
        # 「菜单里放她的图」那条已删（2026-12-15）：名字下面那排图现在是造型切换器，
        # 是菜单的骨头，不该给关掉；cfg 里的 menu_portrait 与 toggle_menu_portrait() 留着不动。
        # 「保持在最上层」「固定位置」两条已删（2026-12-15）：她本来就钉在最上层；
        # 锁不锁直接点桌面右前角那颗锁图标，不用再占一行。
        if THERMO_ENABLED:
            _ti = _sw("温度计", self.cfg.get("thermo_on", True),
                      self.toggle_thermo, "开：她身边挂一块温度小卡（固定方形）")
            try:
                _ti.center_text = True      # 就写「温度计」三个字，居中
                _ti.update()
            except Exception:
                pass
        m.addSeparator()
        # 「绿色代码墙（人物身后，不占地方）」这条一级开关删了（2026-12-16 用户要求）：
        # 它和「形象与外观 → 绿码幕墙」是同一个东西，控制入口只留在绿码幕墙那层，
        # 默认就是绿码幕墙（matrix）。toggle_code_rain() 还留着，脚本/配置照样能改。

        # ---- AI 对话 ----
        m_ai = self._sub_row(m, "AI 对话")         # 居中显示（用户要求）
        # 「呼出聊天窗（小键盘 .）」这条删了（2026-12-16 用户要求）：一级菜单已经有
        # 带跑马灯的「AI聊天窗（小键盘.）」，小键盘点号也能直接开，这里重复占一行没意义
        a_ais = m_ai.addAction(TR("回答念出来"))
        a_ais.setCheckable(True)
        a_ais.setChecked(bool(self.cfg.get("ai_speak", True)))
        a_ais.triggered.connect(self.toggle_ai_speak)
        m_ai.addSeparator()
        # AI剪切板（2026-12-16 用户要求）：放在「AI 对话」二级里，跟下面那 5 条剪贴板功能
        # 合成一组 6 条（这几条挨在一起，不再被分隔线或旧顺序拆开）。整行就是总闸；
        # 关着＝物理隔绝（剪贴板一个字都不读），下面五条灰掉；开总闸后还要各自再打钩。
        self.clip_sw = MenuSwitchItem("AI剪切板", bool(self.cfg.get("clip_on")), m_ai)
        self.clip_sw.setToolTip(TR("总闸，默认关。关着的时候剪贴板一个字都不读，"
                                "下面翻译 / 划词 / 念出来 / 同语种发 AI 全部停用；"
                                "打开之后还要各自再打钩才生效。"
                                "存下来的原文和译文在程序目录的「AI剪切板」文件夹"))
        wa_clip = QWidgetAction(m_ai)
        wa_clip.setDefaultWidget(self.clip_sw)
        m_ai.addAction(wa_clip)
        self.clip_sw.toggled.connect(self.toggle_clip_on)
        clip_on = bool(self.cfg.get("clip_on"))

        a_tr = m_ai.addAction(TR("剪贴板外语自动翻译"))
        a_tr.setCheckable(True)
        a_tr.setChecked(bool(self.cfg.get("clip_trans", True)))
        a_tr.setEnabled(clip_on)          # 总闸关着：灰掉，勾也勾不动
        a_tr.triggered.connect(self.toggle_clip_trans)
        a_tr.setToolTip(TR("复制到剪贴板的文字如果不是界面语言，自动弹窗翻成界面语言"))
        a_trn = m_ai.addAction(TR("翻译剪贴板（现在就翻）"))
        a_trn.setEnabled(clip_on)
        a_trn.triggered.connect(lambda: self.translate_clip())
        a_trn.setToolTip(TR("不用等它自动判断，直接把剪贴板里的内容翻成界面语言"))
        a_sel = m_ai.addAction(TR("划词翻译（选中停1秒自动翻）"))
        a_sel.setCheckable(True)
        a_sel.setChecked(bool(self.cfg.get("select_trans", True)))
        a_sel.setEnabled(clip_on)
        a_sel.triggered.connect(self.toggle_sel_trans)
        a_sel.setToolTip(TR("在任何软件里拖选一段外文，停 1 秒不动，自动复制并翻成界面语言"))
        a_ts = m_ai.addAction(TR("翻译结果直接念出来（不弹窗）"))
        a_ts.setCheckable(True)
        a_ts.setChecked(bool(self.cfg.get("trans_speak_only", True)))
        a_ts.setEnabled(clip_on)
        a_ts.triggered.connect(self.toggle_trans_speak)
        a_ts.setToolTip(TR("勾上：翻完直接读出来，不弹小窗；取消：弹翻译小窗看文字"))
        a_cs = m_ai.addAction(TR("剪贴板同语种：念出来就发给 AI"))
        a_cs.setCheckable(True)
        a_cs.setChecked(bool(self.cfg.get("clip_same_ask", True)))
        a_cs.setEnabled(clip_on)
        a_cs.triggered.connect(self.toggle_clip_same_ask)
        a_cs.setToolTip(TR("复制的是跟界面同一个语言时：先念一遍内容，再原样发给我，让我接着答"))
        # 这 6 条绑成一组（用户要求）：AI剪切板 + 下面五条剪贴板功能，按这个顺序挨在一起，
        # 中间不插分隔线，也不许旧的拖动顺序把它们拆散
        try:
            _group = [wa_clip, a_tr, a_trn, a_sel, a_ts, a_cs]
            _acts = m_ai.actions()
            _i = _acts.index(a_ais) if a_ais in _acts else -1
            _before = _acts[_i + 1] if 0 <= _i < len(_acts) - 1 else None
            for _a in _group:
                m_ai.removeAction(_a)
            for _a in _group:
                m_ai.insertAction(_before, _a)
        except Exception as e:
            dbg("AI剪切板 分组没排上：%r" % (e,))
        m_ai.addSeparator()

        a_key = m_ai.addAction(TR("云端 KEY…（填 / 换智谱的 Key）"))
        a_key.triggered.connect(lambda: self.ask_cloud())
        a_key.setToolTip(TR("填了它，底栏「云端」那几档才用得上；没填就一律用本机模型。"
                         "窗里有去官网注册拿 Key 的链接"))
        m_ai.addSeparator()

        m_srv = self._sub_menu(m_ai, "连接与设置")
        a_aio = m_srv.addAction(TR("服务地址…"))
        a_aio.triggered.connect(self.ask_ai_url)
        # 「给它起个名字…」「第一步：双击 启动AI大脑.bat」两条按用户要求删掉（2026-12-16）
        a_ait2 = m_srv.addAction(TR("测试连接"))
        a_ait2.triggered.connect(self.test_ai)
        a_aicl = m_srv.addAction(TR("清空对话记忆"))
        a_aicl.triggered.connect(self.clear_ai_hist)

        # 聊天助手（2026-12-16 用户要求）：一条切成两半——左半边是开关（默认关），
        # 右半边进「设置 ›」；左边关着时右边进不去，关掉的那一刻里面功能项也一并归零。
        # 原来那条单独的「聊天助手」开关已删，不再占上面一行。
        m.addSeparator()
        self.chat_sw = MenuSplitItem("聊天助手", bool(self.cfg.get("chat_watch_on")),
                                     "设置", m)
        self.chat_sw.setToolTip(TR("左半边：开＝盯着聊天软件窗口，来消息交给 AI（默认先问我一下）；"
                                "默认关，关着完全不碰你的聊天窗口。"
                                "右半边：设置（不用先开左边也能进去看，关着时里面全灰）"))
        wa_chatsw = QWidgetAction(m)
        wa_chatsw.setDefaultWidget(self.chat_sw)
        m.addAction(wa_chatsw)
        self.chat_sw.toggled.connect(self.toggle_chat_watch)
        self.chat_sw.blocked.connect(lambda: self.toast("左边那颗先打开，才用得了里面的功能", 3000))
        # 设置菜单单独建（不挂在右键菜单里）：点/停右半边时自己弹出来，路径最简单，
        # 也不会出现「从父菜单摘掉 → 连带被删 → 点了没反应」那种坑
        m_chat = DragMenu("聊天助手 设置…", self)      # 用同一套镂空皮肤，看着跟别的菜单一致
        m_chat.setProperty("mkey", "聊天助手 设置…")
        self._chat_menu = m_chat
        a_chhint = m_chat.addAction(TR("左边那颗关着 —— 先打开，里面的功能才会亮"))
        a_chhint.setEnabled(False)
        self._chat_hint = a_chhint
        m_chat.addSeparator()
        self.chat_sw.opened.connect(self._open_chat_settings_safe)
        # 鼠标停在右半边也自动开（用户要「移过去就开」，不用一个个点）
        self.chat_sw.hovered.connect(self._open_chat_settings_safe)
        # 主开关已经升到一级了，这里不再重复放一份
        a_boxv = m_chat.addAction(TR("显示识别框（绿框＝我现在看的地方）"))
        a_boxv.setCheckable(True)
        a_boxv.setChecked(bool(self.cfg.get("chat_box_show", True)))
        a_boxv.triggered.connect(self.toggle_chat_box_show)
        m_chat.addAction(TR("手动框选识别区域（不放心就拖一个）…")).triggered.connect(self.pick_chat_box)
        m_chat.addAction(TR("取消手框（改回自动看截图找）")).triggered.connect(self.clear_chat_box)
        m_app = self._sub_menu(m_chat, "盯哪个软件")
        a_auto = m_app.addAction(TR("自动识别（推荐：前台哪个就盯哪个）"))
        a_auto.setCheckable(True)
        a_auto.setChecked(self.cfg.get("chat_app", "auto") in ("auto", "", None))
        a_auto.triggered.connect(lambda _=False: (self.cfg.__setitem__("chat_app", "auto"),
                                                 save_cfg(self.cfg),
                                                 self.toast("改成自动识别：" + self.chat_app_name())))
        for k, v in CHAT_APPS.items():
            act = m_app.addAction(v)
            act.setCheckable(True)
            act.setChecked(self.cfg.get("chat_app", "auto") == k)
            act.triggered.connect(lambda _=False, kk=k: (self.cfg.__setitem__("chat_app", kk),
                                                         save_cfg(self.cfg), self.toast(f"改盯 {CHAT_APPS[kk]}")))
        a_chmode = m_chat.addAction(TR("自动回复（不用我确认就发）"))
        a_chmode.setCheckable(True)
        a_chmode.setChecked(bool(self.cfg.get("chat_auto", False)))
        a_chmode.triggered.connect(lambda c: (self.cfg.__setitem__("chat_auto", bool(c)), save_cfg(self.cfg),
                                              self.toast("自动回复已开" if c else "改回先问我一下")))
        a_chdec = m_chat.addAction(TR("自动回复时说明「主人不在」"))
        a_chdec.setCheckable(True)
        a_chdec.setChecked(bool(self.cfg.get("chat_declare", True)))
        a_chdec.triggered.connect(lambda c: (self.cfg.__setitem__("chat_declare", bool(c)), save_cfg(self.cfg)))
        a_chsign = m_chat.addAction(TR("回复末尾加「--%s」") % (self.cfg.get("ai_name") or "MOCO"))
        a_chsign.setCheckable(True)
        a_chsign.setChecked(bool(self.cfg.get("chat_sign", True)))
        a_chsign.triggered.connect(lambda c: (self.cfg.__setitem__("chat_sign", bool(c)), save_cfg(self.cfg),
                                              self.toast("回复会带署名" if c else "回复不带署名了")))
        a_chcl = m_chat.addAction(TR("回复后收窗时间…"))
        a_chcl.triggered.connect(self.ask_chat_close_min)
        a_chcf = m_chat.addAction(TR("现在看一眼（试识别）"))
        a_chcf.triggered.connect(self.test_chat_once)
        a_chst = m_chat.addAction(TR("第一步：把聊天窗口打开、别最小化"))
        a_chst.setEnabled(False)
        m_chat.addSeparator()
        a_bub = m_chat.addAction(TR("回答时嘴边弹对话气泡"))
        a_bub.setCheckable(True)
        a_bub.setChecked(bool(self.cfg.get("bubble_on", True)))
        a_bub.triggered.connect(self.toggle_bubble)
        # 一级那颗关着：这一层能打开看，但里面的项一律灰掉（功能等同全关）
        if not bool(self.cfg.get("chat_watch_on")):
            for _a in m_chat.actions():
                if not _a.isSeparator():
                    _a.setEnabled(False)

        # ---- 启动与系统 ----
        # ---- 开机启动（一级，单键开关；原来「启动与系统」整层已撤）----
        gi_boot = MenuSwitchItem("开机启动", self.autostart_on(), m)
        gi_boot.center_text = True                                # 居中显示（用户要求）
        gi_boot.setToolTip(TR("开 = 开机自动出现；关 = 手动打开（只挂在当前用户的启动项，不写系统目录）"))
        wa_boot = QWidgetAction(m)
        wa_boot.setDefaultWidget(gi_boot)
        m.addAction(wa_boot)

        def _flip_boot(on):
            self.toggle_autostart(on)
            gi_boot.set_on(self.autostart_on())      # 以注册表为准回填：写失败就自动退回关

        gi_boot.toggled.connect(_flip_boot)

        # ---- 聊天窗（一级入口，带跑马灯：一眼能看见它该点）----
        wa_chat = QWidgetAction(m)
        gi_chat = MenuGlowItem("AI聊天窗（小键盘.）", m)
        gi_chat.center_text = True          # 文字居中（用户要求：这两条居中显示）
        gi_chat.clicked.connect(self._menu_open_chat)
        wa_chat.setDefaultWidget(gi_chat)
        m.addAction(wa_chat)

        # ---- 环境（一级入口：点一下直接开检测窗，没有二级菜单）----
        # 用户要求：这一栏只写「环境和模型」，并且居中
        a_env = QWidgetAction(m)
        gi_env = MenuGlowItem("环境和模型", m)
        gi_env.center_text = True
        gi_env.clicked.connect(self.open_env_check)
        a_env.setDefaultWidget(gi_env)
        m.addAction(a_env)

        # ---- 两个一级开关：本地（左半＝自带大脑，右半＝OLLAMA，各管各的）、联网 ----
        _lo, _ol = (not LOCAL_OFF["on"]), (not OLLAMA_OFF["on"])
        gd = MenuDualSwitchItem("本地", _lo, "OLLAMA", _ol, m)
        gd.setToolTip(TR("左半「本地」只管本机大脑 Qwen，右半「OLLAMA」只管 ollama；"
                      "两边各点各的，互不干扰。中间那个小红方块 = 两边一起关"))
        wa_local = QWidgetAction(m)
        wa_local.setDefaultWidget(gd)
        m.addAction(wa_local)
        self._sw_local = gd

        def _flip_dual(which, on):
            if which == "left":
                self.toggle_local_only(bool(on))
            else:
                self.toggle_ollama_only(bool(on))
            self._sync_menu_switches()
            self._badges_sync()

        gd.toggled.connect(_flip_dual)

        def _dual_all_off():
            """中间小方块：两边一起关（先亮「关…」，等后台真的卸完再落成关）"""
            if LOCAL_OFF["on"] and OLLAMA_OFF["on"]:
                return                            # 本来就都关着，什么都不用做
            gd.set_states(False, False, "关…", "关…")
            self.on_engine_alloff()               # 卸模型 + 停 11434 + 放显存

        gd.all_off.connect(_dual_all_off)

        gi_net = MenuSwitchItem("联网", bool(net_on()), m)
        gi_net.center_text = True                     # 就两个字，居中显示；右边照样留「开 / 关」
        gi_net.setToolTip(TR("联网：开 = 云端、在线语音、天气、更新都能用；关 = 一律不出网。"
                          "开和关都要点两下（防误触）"))
        wa_net = QWidgetAction(m)
        wa_net.setDefaultWidget(gi_net)
        m.addAction(wa_net)

        def _flip_net(on):
            """防误触：开、关两个方向都要点两下。
            第一下只亮琥珀色「确认？」，2.5 秒内再点同一个方向才真执行；
            这期间不点就自动收回，原来的状态一点没动。"""
            on = bool(on)
            real = bool(net_on())
            armed = bool(getattr(self, "_net_armed", False))
            pend = getattr(self, "_net_pending", None)
            if not armed or (pend is not None and bool(pend) != on):
                # 第一次点（或者中途换了方向）：只挂个待确认，不动真状态
                self._net_armed = True
                self._net_pending = on
                gi_net.set_on(real)                     # 先别让它跳
                gi_net.set_state_text("确认？", warn=True)
                gi_net.setToolTip(
                    ("再点一下才真的打开联网" if on else
                     "再点一下才真的断网（网一断云端、在线语音、天气、更新都停）"))
                self._net_arm_t.start(2500)             # 2.5 秒没点第二下就自动收回
                self.toast("要%s联网得再点一下这一条（2 秒多内有效）" % ("打开" if on else "关掉"), 2600)
                return
            # 第二下、方向一致：真执行
            self._net_armed = False
            self._net_pending = None
            self._net_arm_t.stop()
            gi_net.set_state_text("")
            self.toggle_net_switch(on)
            gi_net.set_on(bool(net_on()))
            self._sync_menu_switches()
            self._badges_sync()

        gi_net.toggled.connect(_flip_net)
        self._net_armed = False
        self._net_pending = None
        if not hasattr(self, "_net_arm_t") or self._net_arm_t is None:
            self._net_arm_t = QTimer(self)
            self._net_arm_t.setSingleShot(True)
            self._net_arm_t.timeout.connect(self._disarm_net)

        # 菜单开着的时候，本地 / OLLAMA / 联网 这几条每 0.4 秒跟真实状态对一次：
        # 后台切换、失败翻回、别处改过，都会当场显示出来，不会一直挂个旧字。
        self._sw_local, self._sw_net = gd, gi_net
        if not hasattr(self, "_menu_sw_t") or self._menu_sw_t is None:
            self._menu_sw_t = QTimer(self)
            self._menu_sw_t.setInterval(400)
            self._menu_sw_t.timeout.connect(self._sync_menu_switches)
        m.shown.connect(self._menu_sw_t.start)
        m.aboutToHide.connect(self._menu_sw_t.stop)

        # ---- 语言（一级一行：◀ 左两个 现在 右两个 ▶，没有二级菜单）----
        gl = MenuLangItem([("zh", "中文"), ("hant", "繁體中文"), ("en", "English"),
                           ("ja", "日本語"), ("ko", "한국어")], lang_get(), m)
        gl.setToolTip(TR("点两边的箭头换语言；直接点旁边的字也行"))
        wa_lg = QWidgetAction(m)
        wa_lg.setDefaultWidget(gl)
        wa_lg.setProperty("mkey", "语言 Language")
        m.addAction(wa_lg)

        def _lang_pick(code):
            self.set_lang(code)
            QTimer.singleShot(120, m.close)   # 切完收起菜单，下次右键整份菜单就是新语言

        gl.picked.connect(_lang_pick)

        # ---- 版本（语言下面）：当前版本、有没有新版、一键下安装包 ----
        self._ver_menu(m)

        # ---- 菜单自己也能改：排过顺序的话，给一条一键还原 ----
        if (self.cfg.get("menu_order") or {}):
            a_rst = m.addAction(TR("还原菜单顺序（拖动排过的话）"))
            a_rst.triggered.connect(self.reset_menu_order)

        m.addSeparator()
        a_quit = m.addAction(TR("退出"))
        a_quit.triggered.connect(self.quit_app)
        # 「AI 对话」这一层的旧顺序不再套用：不然那 6 条剪贴板功能会被甩到最下面去
        try:
            _mo = self.cfg.get("menu_order") or {}
            if _mo.pop("AI 对话", None) is not None:
                save_cfg(self.cfg)
        except Exception:
            pass
        self._menu_prepare(m)       # 打标记 + 套用存下来的顺序
        # 名字条永远钉在最上面：就算存下来的顺序把它挤开了，也按回去
        try:
            na = getattr(self, "_name_act", None)
            if na is not None and m.actions() and m.actions()[0] is not na:
                m.removeAction(na)
                m.insertAction(m.actions()[0], na)
        except Exception:
            pass
        self._localize_menu(m)      # 非中文时把上面的字全换成译文
        m.shown.connect(lambda: self._maybe_menu_hint(m))

        def _hide_hint():
            h = getattr(self, "_menu_hint", None)
            if h is not None and h.isVisible():
                h._dismiss()

        m.aboutToHide.connect(_hide_hint)
        return self._prepare_menu(m)

    def _maybe_menu_hint(self, m):
        """头两回右键：在菜单边上放一段「按住上下拖就能换位置」的小动画"""
        if not HINTS_ENABLED:
            return          # 引导卡已全部停用
        try:
            n = int(self.cfg.get("menu_drag_hint", 0) or 0)
        except Exception:
            n = 0
        if n >= 2:
            return
        self.cfg["menu_drag_hint"] = n + 1
        try:
            save_cfg(self.cfg)
        except Exception:
            pass
        try:
            h = getattr(self, "_menu_hint", None)
            if h is None:
                h = MenuDragHint()
                self._menu_hint = h
            scr = (m.screen() or QGuiApplication.primaryScreen()).availableGeometry()
            g = m.geometry()
            x = g.right() + 10
            if x + h.width() > scr.right():        # 右边放不下就翻到左边
                x = g.left() - h.width() - 10
            if x < scr.left():                     # 两边都放不下就压在菜单下方
                x = max(scr.left(), g.left())
            y = max(scr.top() + 4, min(g.top(), scr.bottom() - h.height() - 4))
            h.move(int(x), int(y))
            h.start()
        except Exception:
            dbg("排序提示出不来：" + traceback.format_exc()[-200:])

    def _localize_menu(self, menu):
        """按当前语言把菜单里显示的中文换成译文（一级 / 二级 / 三级全都走模块级那个）。"""
        return localize_menu_tree(menu)

    def set_lang(self, code):
        """右键菜单：切界面语言（中文 / 繁體中文 / English / 日本語 / 한국어）"""
        code = lang_set(code, self.cfg)
        _msg = {
            "zh": "语言已切回中文",
            "hant": "語言已切換為繁體中文",
            "en": "Language switched to English",
            "ja": "言語を日本語に切り替えました",
            "ko": "언어를 한국어로 변경했습니다",
        }
        try:
            self.toast(_msg.get(code, _msg["zh"]))
        except Exception:
            pass
        try:
            if getattr(self, "tray", None) is not None:
                self.tray.setToolTip(TR("桌面形象（右键菜单）"))
        except Exception:
            pass
        # 已经开着的窗口跟着换字（检测面板这类常驻窗口自己不会重建）
        try:
            import sys as _sys
            _ec = _sys.modules.get("env_check")
            if _ec is not None:
                _ec.retranslate_open()
        except Exception:
            pass
        try:
            d = getattr(self, "_env_dlg", None)
            if d is not None and hasattr(d, "retranslate"):
                d.retranslate()
        except Exception:
            pass
        try:
            cp = getattr(self, "chat_panel", None)
            if cp is not None and hasattr(cp, "retranslate"):
                cp.retranslate()
        except Exception:
            pass
        dbg("设置：语言 → %s" % code)

    def toggle_local_only(self, on):
        """一级菜单左半「本地」：只管自带大脑 Qwen，不动 ollama 那一半的开关"""
        on = bool(on)
        if on == (not LOCAL_OFF["on"]):
            self._sync_menu_switches()
            return
        if on:
            if not OLLAMA_OFF["on"]:
                self.toast("11434 只有一个口：起本机大脑会先把 ollama 停掉（右半会自动变关）", 4000)
            self._eng_busy = "local"
            self.on_engine_pick("local")
        else:
            if not OLLAMA_OFF["on"]:            # ollama 还活着：只关自己这一半
                set_local_off(True)
                self.cfg["local_off"] = True
                save_cfg(self.cfg)
                self._eng_busy = ""
                self._paint_lamps_now()
                self._sync_menu_switches()
                self.toast("本机大脑已关（ollama 还在跑）", 2800)
            else:
                self._eng_busy = "left_off"
                self.on_engine_alloff()

    def toggle_ollama_only(self, on):
        """一级菜单右半「OLLAMA」：只管 ollama，不动 Qwen 那一半的开关"""
        on = bool(on)
        if on == (not OLLAMA_OFF["on"]):
            self._sync_menu_switches()
            return
        if on:
            if not LOCAL_OFF["on"]:
                self.toast("11434 只有一个口：起 ollama 会先把 Qwen 停掉（左半会自动变关）", 4000)
            self._eng_busy = "ollama"
            self.on_engine_pick("ollama")
        else:
            self._eng_busy = "right_off"
            set_ollama_off(True)
            self.cfg["ollama_off"] = True
            save_cfg(self.cfg)
            self._paint_lamps_now()
            self._sync_menu_switches()

            def work():
                try:
                    self._shut_ollama()
                except Exception:
                    pass
                finally:
                    self.sig_eng_done.emit()

            threading.Thread(target=work, daemon=True).start()

    def toggle_local_switch(self, on):
        """右键菜单「本地模型」开关：勾上=加载，去掉=全关并放掉内存显存（不强行再拉起）"""
        on = bool(on)
        if on == (not LOCAL_OFF["on"]):
            return
        if on:
            self.on_engine_pick("local")
        else:
            self.on_engine_alloff()

    def _ask_turn_net_on(self):
        """点了云端却没联网：问一句要不要现在把联网打开（开了才用得上云）"""
        from PySide6.QtWidgets import QMessageBox
        try:
            box = QMessageBox(self)
            box.setWindowTitle(TR("云端要联网"))
            box.setIcon(QMessageBox.Question)
            box.setText(TR("现在「联网」是关着的，云端用不上。"))
            box.setInformativeText("要现在打开联网、切到云端吗？不想联网就继续用本地的。")
            b_yes = box.addButton("打开联网", QMessageBox.AcceptRole)
            b_no = box.addButton("先用本地", QMessageBox.RejectRole)
            box.setDefaultButton(b_yes)
            box.setEscapeButton(b_no)
            self.place_dialog(box)
            box.exec()
            if box.clickedButton() is b_yes:
                self.toggle_net_switch(True)
                return True
        except Exception:
            pass
        return False

    def toggle_net_switch(self, on):
        """右键菜单「联网」开关：去掉=一律不出去（云端、在线语音全停），本地照常用"""
        on = bool(on)
        if on == net_on():
            return
        set_net_on(on)
        self.cfg["net_allowed"] = on
        save_cfg(self.cfg)
        self._paint_lamps_now()
        self.toast("联网：开（云端可用）" if on else "联网：关（全本地，一个包都不往外发）", 4200)
        self.refresh_lamps()
        if on:
            QTimer.singleShot(900, self.check_update_async)          # 一开网就查有没有新版
            QTimer.singleShot(2600, lambda: self.probe_asset_async())  # 顺手嗅一下包在不在，好点绿点
        else:
            self._assets = {}          # 断网了就别再显示「有包」，那点绿点已经没有意义
            self._assets_test = {}
            self._assets_at = 0.0
            self._assets_scanned = []

    def on_panel_net(self, on):
        """聊天窗底栏那颗「联网」点实了：真的开关一次，再把面板上的灯同步过去"""
        self.toggle_net_switch(bool(on))
        try:
            self.chat_panel.set_engines(engine=self._engine_now(), net=net_on(), cfg=self.cfg)
        except Exception:
            pass

    def place_dialog(self, dlg):
        """把对话框挪到萌宠旁边的空位：先右边、再左边、再上下，实在不行丢屏幕另一侧"""
        try:
            scr = None
            try:
                scr = dlg.screen()
            except Exception:
                scr = None
            g = (scr or QApplication.primaryScreen()).availableGeometry()
            pr = self.frameGeometry()
            w = max(200, dlg.width())
            h = max(120, dlg.height())
            gap = 16
            cands = [
                (pr.right() + gap, pr.center().y() - h // 2),      # 右边
                (pr.left() - w - gap, pr.center().y() - h // 2),   # 左边
                (pr.center().x() - w // 2, pr.top() - h - gap),    # 上面
                (pr.center().x() - w // 2, pr.bottom() + gap),     # 下面
            ]
            for x, y in cands:
                x = max(g.left() + 8, min(int(x), g.right() - w - 8))
                y = max(g.top() + 8, min(int(y), g.bottom() - h - 8))
                if not QRect(x, y, w, h).intersects(pr.adjusted(-4, -4, 4, 4)):
                    dlg.move(x, y)
                    return
            x = g.left() + 48 if pr.center().x() > g.center().x() else g.right() - w - 48
            y = max(g.top() + 8, min(pr.center().y() - h // 2, g.bottom() - h - 8))
            dlg.move(max(g.left() + 8, int(x)), int(y))
        except Exception:
            pass

    def rate_pct(self):
        """当前语速百分比（cfg 里存的是 edge-tts 的字符串，如 '+8%'）"""
        m = re.search(r"([+-]?\d+)", str(self.cfg.get("rate", "+8%")))
        try:
            return int(m.group(1)) if m else 8
        except Exception:
            return 8

    def open_rate_panel(self):
        """弹出语速滑块，摆在萌宠旁边，拖着试下一句的速度"""
        try:
            if getattr(self, "rate_panel", None) is None:
                self.rate_panel = RatePanel(self)
            rp = self.rate_panel
            rp.sld.setValue(max(-50, min(80, self.rate_pct())))
            gap = 12
            x = self.x() + self.width() // 2 - rp.width() // 2
            y = self.y() + self.height() + gap
            scr = QApplication.primaryScreen().availableGeometry()
            if y + rp.height() > scr.bottom():
                y = self.y() - rp.height() - gap
            x = max(scr.left() + 8, min(x, scr.right() - rp.width() - 8))
            y = max(scr.top() + 8, min(y, scr.bottom() - rp.height() - 8))
            rp.move(x, y)
            rp.show()
            rp.raise_()
        except Exception:
            dbg("语速滑块打不开：" + traceback.format_exc()[-300:])

    def open_scale_panel(self):
        """弹出无级大小滑块，摆在萌宠旁边，按住拖着看效果"""
        try:
            if getattr(self, "scale_panel", None) is None:
                self.scale_panel = ScalePanel(self)
            sp = self.scale_panel
            sp.sld.setValue(int(round(self.scale * 100)))
            gap = 12
            x = self.x() + self.width() // 2 - sp.width() // 2
            y = self.y() + self.height() + gap
            scr = QApplication.primaryScreen().availableGeometry()
            if y + sp.height() > scr.bottom():
                y = self.y() - sp.height() - gap
            x = max(scr.left() + 8, min(x, scr.right() - sp.width() - 8))
            y = max(scr.top() + 8, min(y, scr.bottom() - sp.height() - 8))
            sp.move(x, y)
            sp.show()
            sp.raise_()
        except Exception:
            dbg("大小滑块打不开：" + traceback.format_exc()[-300:])

    def toggle_lock(self, checked):
        """固定位置：萌宠和温度计一起锁上，免得手一滑就拖跑了"""
        self.cfg["pet_locked"] = bool(checked)
        self.cfg["thermo_locked"] = bool(checked)
        save_cfg(self.cfg)
        dbg("固定位置：%s" % checked)
        self.toast("位置固定了，鼠标拖不动" if checked else "位置解开了，可以拖")
        if not checked:
            self._arm_wheel_hint()      # 刚解开：顺手告诉一声滚轮能缩放
        try:
            self.update(self._lock_rect().toRect().adjusted(-10, -10, 10, 10))
        except Exception:
            self.update()

    def toggle_thermo(self, checked):
        self.cfg["thermo_on"] = bool(checked)
        save_cfg(self.cfg)
        if checked:
            self.open_thermo()
        elif getattr(self, "thermo", None) is not None:
            self.thermo.hide()

    def toggle_wall_think(self, checked=False):
        """模型思考的时候，把它的思考文字滚到代码墙上（关掉就只看程序日志）"""
        self.cfg["wall_think"] = bool(checked)
        save_cfg(self.cfg)
        self.toast("思考上墙：%s" % ("开" if checked else "关"))

    # ---- 绿色代码雨（人物身后那面墙） ----
    def toggle_code_rain(self, checked=False):
        """开/关人物背后那片绿色代码墙：只念真日志，程序闲着就不吐字。"""
        global RUN_FEED
        on = bool(checked)
        self.cfg["code_rain"] = on
        save_cfg(self.cfg)
        if on:
            if getattr(self, "rain_win", None) is None:
                self.rain_win = RainWindow()
            cv = self.rain_win
            cv.start()                       # 先显出来，_place_rain 才肯给坐标
            self._place_rain()
            cv.lower_under(self)             # 永远压在人物后面
            RUN_FEED = self._rain_feed
            t = getattr(self, "_rain_timer", None)
            if t is None:
                t = QTimer(self)
                t.timeout.connect(self._place_rain)
                self._rain_timer = t
            t.start(600)                     # 人物拖动时墙跟着挪
            self.toast("代码墙：开（在人物背后）")
        else:
            RUN_FEED = None
            t = getattr(self, "_rain_timer", None)
            if t is not None:
                t.stop()
            cv = getattr(self, "rain_win", None)
            if cv is not None:
                cv.stop()
                try:
                    cv.close()
                except Exception:
                    pass
                self.rain_win = None
            self.toast("代码墙：关")

    def _place_rain(self):
        """以人物为中心铺开一片：左右各多出 100px，头上升高 120px，底边跟人物齐。
        代码墙和主题墙共用这块地方（同一套规矩），谁开着就摆谁。"""
        self._place_back(getattr(self, "rain_win", None))
        self._place_back(getattr(self, "wall_win", None))

    def _place_back(self, cv):
        """背景墙铺在人物身后：以人物为中心，左右各多一圈、头顶多一截，底边跟人物齐。
        整片按 WALL_K 缩一档（现在 60%），小一点不糊到头脸，也更省显卡。"""
        if cv is None or not cv.isVisible():
            return
        try:
            g = self.frameGeometry()
            scr = QGuiApplication.primaryScreen().availableGeometry()
            w = max(180, int((g.width() + 150) * WALL_K))
            h = max(180, int((g.height() + 110) * WALL_K))
            x = g.center().x() - w // 2
            y = g.bottom() - h + 8
            x = max(scr.left() + 2, min(x, scr.right() - w - 2))
            y = max(scr.top() + 2, min(y, scr.bottom() - h - 2))
            cv.setGeometry(int(x), int(y), int(w), int(h))
            cv.lower_under(self)                  # 永远压在人物后面
        except Exception:
            pass

    # ---- 背景墙（主题墙；位置规矩跟代码墙一样，透明度走菜单第二行那个滑块） ----
    def wall_theme(self):
        """现在用的是哪个主题：matrix＝绿色代码幕墙（默认），空串＝都没开"""
        t = self.cfg.get("wall_theme")
        if t is None:                       # 老配置：以前只有一个 snow_wall 开关
            t = "snow" if self.cfg.get("snow_wall") else ""
        if t in WALL_THEMES:
            return t
        return "matrix" if self.cfg.get("code_rain", True) else ""

    def wall_alpha(self):
        """墙的透明度：0.10 ~ 0.90"""
        try:
            v = float(self.cfg.get("wall_alpha", 0.80))
        except Exception:
            v = 0.80
        return max(0.10, min(0.90, v))

    def apply_wall_alpha(self, v, save=False):
        """拖滑块时实时改：只动画面，松手才写配置（别每挪一像素就写盘）"""
        v = max(0.10, min(0.90, float(v)))
        self.cfg["wall_alpha"] = v
        cv = getattr(self, "wall_win", None)
        if cv is not None:
            cv.alpha = v
            cv.update()
        if save:
            save_cfg(self.cfg)

    def set_wall_theme(self, theme, silent=False):
        """换主题：同一个窗口换个画法，不用关开关。
        "matrix"＝绿色代码幕墙（默认，走 code_rain 那面墙）；空串＝两面都关。"""
        theme = theme if theme in WALL_THEMES else ""
        if theme == "matrix":                  # 绿码幕墙：收掉粒子墙，改由代码墙顶上
            self.cfg["wall_theme"] = ""
            self.cfg["snow_wall"] = False
            save_cfg(self.cfg)
            cv = getattr(self, "wall_win", None)
            if cv is not None:
                cv.stop()
                try:
                    cv.close()
                except Exception:
                    pass
                self.wall_win = None
            if not self.cfg.get("code_rain", True) or getattr(self, "rain_win", None) is None:
                self.toggle_code_rain(True)
            if not silent:
                self.toast("背景墙：绿色代码幕墙")
            return
        self.cfg["wall_theme"] = theme
        self.cfg["snow_wall"] = (theme == "snow")      # 老字段跟着走，旧版读得懂
        save_cfg(self.cfg)
        cv = getattr(self, "wall_win", None)
        if not theme:
            if cv is not None:
                cv.stop()
                try:
                    cv.close()
                except Exception:
                    pass
                self.wall_win = None
            if getattr(self, "rain_win", None) is None:   # 代码墙也关着就没人需要跟着挪了
                t = getattr(self, "_rain_timer", None)
                if t is not None:
                    t.stop()
            if not silent:
                self.toast("背景墙：关")
            return
        if cv is None:
            self.wall_win = WallWindow(theme, self.wall_alpha())
            cv = self.wall_win
        elif getattr(cv, "theme", "") != theme:
            cv.set_theme(theme)                # 就地换主题，窗口不动
            cv.stop()
        cv.alpha = self.wall_alpha()
        cv.start()                             # 先显出来，_place_back 才肯给坐标
        self._place_rain()                     # 顺手把两面墙都摆到人物身后
        cv.lower_under(self)
        t = getattr(self, "_rain_timer", None)
        if t is None:
            t = QTimer(self)
            t.timeout.connect(self._place_rain)
            self._rain_timer = t
        t.start(600)                           # 人物拖动时墙跟着挪
        if not silent:
            self.toast(TR("背景墙：%s") % TR(WALL_THEMES[theme][1]))

    def toggle_snow_wall(self, checked=False):
        """老接口：开＝雪花，关＝收（菜单里已经换成主题列表了）"""
        self.set_wall_theme("snow" if checked else "")

    def _rain_feed(self, line, prio=False):
        """程序真在跑（有日志）才给代码雨喂字；闲着不吐字。"""
        cv = getattr(self, "rain_win", None)
        if cv is not None and cv.isVisible():
            cv.feed(line, prio)

    def toggle_top(self, checked):
        flags = self.windowFlags()
        if checked:
            flags |= Qt.WindowStaysOnTopHint
        else:
            flags &= ~Qt.WindowStaysOnTopHint
        self.setWindowFlags(flags | Qt.FramelessWindowHint | Qt.Tool)
        self.show()
        self.register_binds()  # 重建原生窗口后热键会失效，重新注册

    def toggle_intro(self, checked):
        self.cfg["intro"] = bool(checked)
        save_cfg(self.cfg)

    def autostart_on(self):
        """开机启动到底开没开：以注册表里的真实存在为准（配置只是备份）"""
        key = r"Software\Microsoft\Windows\CurrentVersion\Run"
        try:
            import winreg
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, key, 0, winreg.KEY_QUERY_VALUE) as k:
                v, _t = winreg.QueryValueEx(k, "DesktopPet")
                on = bool(str(v or "").strip())
                self.cfg["autostart"] = on
                return on
        except FileNotFoundError:
            self.cfg["autostart"] = False
            return False
        except Exception:
            return bool(self.cfg.get("autostart"))

    def toggle_autostart(self, checked):
        self.cfg["autostart"] = bool(checked)
        save_cfg(self.cfg)
        key = r"Software\Microsoft\Windows\CurrentVersion\Run"
        try:
            import winreg
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, key, 0, winreg.KEY_SET_VALUE) as k:
                if checked:
                    if FROZEN:
                        # 打包版：直接挂 exe 自己，不带参数
                        winreg.SetValueEx(k, "DesktopPet", 0, winreg.REG_SZ,
                                          f'"{sys.executable}"')
                    else:
                        exe = BASE / ".venv" / "Scripts" / "pythonw.exe"
                        winreg.SetValueEx(k, "DesktopPet", 0, winreg.REG_SZ,
                                          f'"{exe}" "{BASE / "pet.py"}" --slot girl --pos right')
                else:
                    try:
                        winreg.DeleteValue(k, "DesktopPet")
                    except FileNotFoundError:
                        pass
        except Exception as e:
            self.toast(f"设置开机自启失败：{e}")

    # ---------------- 动作 ---------------- #
    def toast(self, msg, ms=2200):
        if not self._on_main_thread():
            self.sig_toast.emit(msg)       # 后台线程不许直接碰托盘
            return
        if getattr(self, "tray", None):
            self.tray.showMessage(self.windowTitle(), msg, QSystemTrayIcon.Information, ms)

    def say_hello(self):
        self.speak("你好呀，我是住在你桌面上的小家伙。主人一说话，我的嘴就跟着动。")

    # ---------------- 本地 AI 对话 ---------------- #
    def pet_name(self):
        n = (self.cfg.get("ai_name") or "").strip()
        if n:
            return n
        return "MOCO"

    def persona_text(self):
        return AI_PERSONA.format(name=self.pet_name())

    def chat_vk(self):
        b = (self.cfg.get("binds") or {}).get("chat") or {}
        vk = int(b.get("vk", 110) or 110)
        if vk == 0x60:          # 老配置里还写着小键盘 0：一律按小键盘 . 处理
            vk = 0x6E
        return vk

    # 小键盘键在 NumLock 关掉时会变成上面那排功能键（0→Insert、1→End…）
    NUMPAD_TWIN = {96: 45, 97: 35, 98: 40, 99: 34, 100: 37, 101: 12,
                   102: 39, 103: 36, 104: 38, 105: 33, 110: 46}
    def watch_vks(self):
        """呼出聊天窗那个键：主键 + NumLock 关闭时的孪生键，都算"""
        vk = self.chat_vk()
        s = {vk}
        if vk in self.NUMPAD_TWIN:
            s.add(self.NUMPAD_TWIN[vk])
        else:
            for main, twin in self.NUMPAD_TWIN.items():
                if twin == vk:
                    s.add(main)
        return s

    def on_hot_key(self, vk, down):
        """键盘钩子来的按下：小键盘 . 是个开关——按一下开聊天窗，再按一下关掉。"""
        if not down or int(vk) not in self.watch_vks():
            return
        p = getattr(self, "chat_panel", None)
        if p is not None and p.isVisible():
            if p.isMinimized():
                p.showNormal()               # 最小化了就先还原，再按一下才收
                p.raise_()
                p.activateWindow()
                return
            p.hide()                          # 第二下：关
            try:
                self._sync_chat_orb()
            except Exception:
                pass
            self._orb_set_open(False)
            return
        self.open_chat_panel()                # 第一下：开


    def _try_set_city(self, text):
        """"我在广州""城市改成深圳" → 记下新城市，以后天气按它报"""
        m = re.search(r"(?:我(?:现在|这边|这里)?(?:在|住)|城市(?:改成|设为|换成|是)|定位到)\s*"
                      r"([\u4e00-\u9fa5]{2,6})", text or "")
        if not m:
            return False
        c = re.sub(r"(这边|这里|那边|附近|城里|上班|工作|呢|吧)$", "", m.group(1))
        if len(c) < 2:
            return False
        g = _geo(c)
        if not g:
            return False
        name = g[0] if g[0].endswith(("市", "县", "区")) else g[0] + "市"
        if name == (self.cfg.get("city") or ""):
            self.speak("我就是按%s报的呀～" % name.replace("市", ""))
            return True
        self.cfg["city"] = name
        self.cfg["city_manual"] = True
        save_cfg(self.cfg)
        dbg("城市：手动改成 %s" % name)
        self.sig_toast.emit("记下了，以后天气按 %s 报" % name.replace("市", ""))
        self.speak("好，以后天气按%s报～" % name.replace("市", ""))
        return True

    def chat_send(self, text, heard=False):
        """把一句话交给本地模型，回答念出来
        返回 True 表示已接手（调用方别再把忙旗子抹掉）"""
        text = (text or "").strip()
        if not text:
            return False
        if self._try_set_city(text):
            return False
        if (self.cfg.get("ai_mode", "local") == "cloud"
                and not (self.cfg.get("ai_cloud_key") or "").strip()):
            self.ask_cloud()            # 还没 Key：直接把"去官网注册 + 填 Key"的窗弹出来
            if not (self.cfg.get("ai_cloud_key") or "").strip():
                self.sig_toast.emit("先填个 Key 我才能连上云端～")
                return False
        if self.ai_busy:                 # 上一句还在想，别堆请求
            if time.time() - getattr(self, "_ai_busy_at", 0) > 75:
                self.ai_busy = False     # 上一句的线程崩了，别让这句永远排不上
                self._chat_thinking(False)
            else:
                self.sig_toast.emit("我还在想上一句，等我一下～")
                return False
        self.ai_busy = True
        self._ai_busy_at = time.time()
        self._chat_thinking(True)        # 开始想：聊天框转跑马灯
        self._chat_log_append("我", text)
        if heard:
            self.sig_toast.emit("你说：" + text)
        threading.Thread(target=self._chat_request, args=(text,), daemon=True).start()
        return True

    def _chat_request(self, text):
        hist = self.ai_hist
        try:
            self.sig_toast.emit("嗯…让我想想")
            hist.append({"role": "user", "content": text})
            turns = max(1, int(self.cfg.get("ai_turns", 6) or 6))
            del hist[:-turns * 2]
            long_ask = wants_long_reply(text)
            persona = self.persona_text()
            if self.cfg.get("ai_mode") == "local":
                persona += NO_THINK_HINT
            if long_ask:
                persona += LONG_HINT
            msgs = [{"role": "system", "content": persona}] + list(hist)
            mx = int(self.cfg.get("ai_max_tokens", 700) or 700)
            if long_ask:
                mx = max(mx, 2600)     # 写故事/列步骤：给足额度，别半路被砍
            wx = weather_reply(text, self.cfg.get("city") or "")
            if wx:
                ok, reply = True, wx
                self._last_ai_src = "tool"
                dbg("天气直答 %r" % wx)
            else:
                done = threading.Event()

                def _nudge():
                    if done.wait(2.0):
                        return
                    self.sig_toast.emit("我正在思考，等等")
                    dbg("chat: 两秒没想好，先提示一句")

                threading.Thread(target=_nudge, daemon=True).start()
                try:
                    ok, reply = self.ai_ask(msgs, mx, timeout=45 if self.cfg.get("ai_mode") == "cloud" else 60)
                finally:
                    done.set()
            dbg("AI 返回 ok=%s reply=%r" % (ok, str(reply)[:80]))
            if not ok:
                hist.pop()      # 没答上就把这句撤回，免得记忆错位
                self.sig_toast.emit(str(reply))
                return
            reply = clean_reply(reply, 4000 if long_ask else 900, keep_lines=long_ask)
            if not reply:
                hist.pop()
                self.sig_toast.emit("（它只想了半天没给答案，再问一次吧）")
                return
            hist.append({"role": "assistant", "content": reply})
            del hist[:-turns * 2]
            print(f"[AI] {text} -> {reply}")
            dbg("AI 清洗后 reply=%r" % (reply[:60],))
            if self.cfg.get("ai_speak", True):
                # 长回答别整篇念（五百字要念三分钟），念开头，全文留在聊天窗
                self.speak(reply if len(reply) <= 160
                           else reply[:150] + "……太长了，剩下的写在聊天窗里")
            self.sig_chat.emit(self.chat_who(), reply)
            self.sig_toast.emit(reply)
        finally:
            self.ai_busy = False
            self._chat_thinking(False)    # 想完了（答上/答不上/报错）：灭掉跑马灯

    def _net_quick(self, host, timeout=1.6, hard=2.2):
        """花两秒看外网通不通（DNS 卡住也不会把整句话拖到十秒）"""
        if not net_on():
            return False                 # 联网灯关着：当作没网，别出去探
        res = {"ok": False}

        def probe():
            try:
                import socket
                socket.create_connection((host, 443), timeout).close()
                res["ok"] = True
            except Exception:
                pass

        t = threading.Thread(target=probe, daemon=True)
        t.start()
        t.join(hard)
        return bool(res["ok"])

    def _think_delta(self, kind, text):
        """模型边想，边把这句字滚到绿色代码墙上"""
        tf = getattr(self, "_think_tf", None)
        if tf is None:
            tf = self._think_tf = ThinkFeed()
        tf.feed(kind, text)
        # 还没成形的那部分（想的过程）只用细语念：不抢正式回答的音量，也不掐正式回答
        if kind == "think":
            self.say_murmur(text)

    def _think_close(self):
        tf = getattr(self, "_think_tf", None)
        self._think_tf = None
        if tf is not None:
            try:
                tf.done()
            except Exception:
                pass

    def _ollama_standin(self, url=None):
        """11434 上蹲着的其实是 ollama 时，从它那儿挑一个已装模型顶上自带大脑"""
        got = getattr(self, "_standin_ollama", None)
        if got:
            return got
        base = (url or self.cfg.get("ai_url", "http://127.0.0.1:11434")).rstrip("/")
        m = ""
        try:
            import urllib.request
            with urllib.request.urlopen(base + "/api/version", timeout=2) as r:
                json.loads(r.read().decode("utf-8", "ignore"))     # 有 version 就是 ollama
            with urllib.request.urlopen(base + "/api/tags", timeout=3) as r:
                ms = json.loads(r.read().decode("utf-8", "ignore")).get("models") or []
            key = self.cfg.get("local_model") or "qwen"
            pref = {"qwen": ["qwen2.5:1.5b", "qwen2.5:3b"],
                    "3b": ["qwen2.5:3b", "qwen2.5:1.5b"],
                    "ds": ["deepseek-r1:1.5b", "deepseek-r1:7b"],
                    "7b": ["deepseek-r1:7b", "deepseek-r1:1.5b"]}.get(key, ["qwen2.5:1.5b"])
            names = [x.get("name") or x.get("model") or "" for x in ms]
            names = [n for n in names if n]
            pick = ""
            for w in pref:                       # 先按偏好顺序精确对
                if w in names:
                    pick = w
                    break
            if not pick:                          # 再按前缀兜（名字带 -instruct 之类）
                for w in pref:
                    for nm in names:
                        if nm.startswith(w.split(":")[0]):
                            pick = nm
                            break
                    if pick:
                        break
            m = pick or (names[0] if names else "")
        except Exception:
            m = ""
        if m:
            self._standin_ollama = m        # 记住，别每次提问都探一遍
        return m

    def warm_ollama_async(self, m, why="换模型"):
        """选完模型就当场把它装进显存：不等第一次提问才加载，也不让它 5 分钟被卸掉"""
        m = (m or "").strip()
        if not m or getattr(self, "_warming", "") == m:
            return
        if OLLAMA_OFF["on"]:
            dbg("不预热 %s：开关停在本地，ollama 是关的" % m)
            return
        self._warming = m
        self.sig_toast.emit("正在把 %s 装进显卡（%s）…" % (m, why))

        def job():
            t0 = time.time()
            try:
                # 11434 上如果蹲着的是自带大脑，先请它让位：本地只准跑一个模型
                if port_alive(11434):
                    _ok, _info = brain_health(1.0)
                    if _ok and _info.get("backend") != "ollama":
                        dbg("warm_ollama_async: 自带大脑占着 11434，先停掉再起 ollama")
                        kill_port(11434)
                        kill_brain_leftovers()
                        time.sleep(1.5)
                if not port_alive(11434):
                    start_ollama()
                    for _ in range(40):
                        if port_alive(11434):
                            break
                        time.sleep(0.5)
                # 先把原来占着显卡的模型卸干净，再装新的（8G 卡经不起两个模型挤）
                old = [x.get("name") or x.get("model") or "" for x in ollama_ps()]
                old = [o for o in old if o and o != m]
                if old:
                    self.sig_toast.emit("先把 %s 从显存里清出来…" % "、".join(old))
                    unload_ollama()
                ok, err = warm_ollama(m, "2h")
                if ok:
                    pct = ""
                    for x in ollama_ps():
                        nm = x.get("name") or x.get("model") or ""
                        if nm == m:
                            sz = float(x.get("size") or 0)
                            vr = float(x.get("size_vram") or 0)
                            if sz > 0:
                                pct = "，%d%% 在显卡上" % int(round(100 * vr / sz))
                            break
                    self.sig_toast.emit("%s 已装好，用了 %.1f 秒%s"
                                        % (m, time.time() - t0, pct))
                else:
                    self.sig_toast.emit("装 %s 没成功：%s" % (m, str(err)[:60]))
            except Exception:
                dbg("预热模型失败：" + traceback.format_exc()[-160:])
            self._warming = ""
        threading.Thread(target=job, daemon=True).start()

    def _ensure_local_hot(self, force=False):
        """本地模型该常驻显存：没挂就后台挂上。绝不阻塞当前这句话

        force=False 时看「启动时预热」开关；提问回答时传 force=True ——
        真的要问话了，模型必须挂上，这时候不受开关限制。
        """
        if not force and not self.cfg.get("preload_local", False):
            return
        if LOCAL_OFF["on"]:
            dbg("本地模型跳过预热：用户已关闭本地模型")
            return
        # 11434 上没有服务：开关停在"本地"才后台起自带大脑；
        # 停在 OLLAMA 那边时由开关自己负责拉 serve，这里别偷偷起（也就不会两套抢显存）
        alive, _info = brain_health(timeout=1.2)
        if not alive:
            if not OLLAMA_OFF["on"]:
                self.boot_local_async()
                dbg("本地模型预热：11434 没人，已让自带大脑后台启动")
            else:
                dbg("本地模型跳过预热：开关停在 OLLAMA，等它自己拉 serve")
            return
        m = (self.cfg.get("ollama_model") or "").strip() if not LOCAL_OFF["on"] else ""
        if not m:
            m = self._ollama_standin()          # 自带大脑其实走 ollama 时，挂那个
        if not m or getattr(self, "_warming", ""):
            return
        if any((x.get("name") or x.get("model")) == m for x in ollama_ps()):
            return                                   # 已经在显存里，别折腾
        self.warm_ollama_async(m, "先挂进显存")

    def local_model_hot(self):
        """本地模型这会儿是不是已经在显存里（热的，问就答）"""
        if not OLLAMA_OFF["on"]:                 # 开关停在 OLLAMA：只有它装进显存才算热
            return bool(ollama_ps())
        m = (self.cfg.get("ollama_model") or "").strip() if not LOCAL_OFF["on"] else ""
        if m:
            return any((x.get("name") or x.get("model")) == m for x in ollama_ps())
        # 自带大脑自己就把模型抱在显存里，没有 /api/ps：11434 上答的是它就当热的
        alive, info = brain_health(0.8)
        if not alive:
            return False
        if (info or {}).get("backend") == "ollama":
            # 11434 蹲的是 ollama：看它显存里到底有没有模型
            return bool(ollama_ps())
        return True

    def _ask_any(self, base, messages, max_tokens, temperature, t, api_key=None, model=None):
        """先走流式（思考能一句一句上墙），流式不通再退回一次性拿整段"""
        allow = bool(self.cfg.get("code_rain", True)) and bool(self.cfg.get("wall_think", True))
        ok, r, _st = ask_stream_model(
            base, messages, max_tokens, temperature, t,
            api_key=api_key, model=model, on_delta=self._think_delta, allow_think=allow)
        if ok:
            return ok, r
        if str(r).startswith("连不上") or "调用模型出错" in str(r):
            return ok, r          # 同一条路再试一遍也一样，别白等两遍
        return ask_local_model(base, messages, max_tokens, temperature, t,
                               api_key=api_key, model=model)

    def _ensure_wall(self):
        """模型要思考了：代码墙没开就当场拉起来，别让想法没地方滚"""
        if getattr(self, "rain_win", None) is not None:
            return
        self.cfg["code_rain"] = True
        try:
            self.toggle_code_rain(True)
        except Exception:
            dbg("拉代码墙失败：" + traceback.format_exc()[-200:])

    def ai_ask(self, messages, max_tokens=700, temperature=0.8, timeout=60):
        """按当前设置问模型（外面这层：顺手把模型的思考文字滚到代码墙上）"""
        self._think_tf = None
        if self.cfg.get("wall_think", True) and getattr(self, "rain_win", None) is None:
            self.sig_ensure_wall.emit()       # 建窗口得回主线程；这里只管举手
        if self.cfg.get("wall_think", True):
            feed_rain(">> 收到，正在想…", prio=True)   # 先让墙动起来，别让人以为卡死了
        # 要用的模型先挂进显存：后台干，绝不让这句话等它
        if not getattr(self, "_warming", ""):
            threading.Thread(target=self._ensure_local_hot, kwargs={"force": True}, daemon=True).start()
        try:
            return self._ai_ask_impl(messages, max_tokens, temperature, timeout)
        finally:
            self._think_close()

    def _ai_ask_impl(self, messages, max_tokens=700, temperature=0.8, timeout=60):
        """按当前设置问模型；一边不通就换另一边顶上：断网时云端会失败→自动落到本地"""
        url = self.cfg.get("ai_url", "http://127.0.0.1:11434")
        has_key = bool((self.cfg.get("ai_cloud_key") or "").strip())

        def local(t):
            if LOCAL_OFF["on"] and OLLAMA_OFF["on"]:
                return False, "本地模型全关着（滑块在中间）：拖到左边「本地」或右边「OLLAMA」才会回答"
            # 开关停在"本地"时不带 model，让自带大脑用它自己的模型；
            # 停在 OLLAMA 那边才把 ollama_model 报过去（否则大脑会收到它不认识的模型名）
            m = (self.cfg.get("ollama_model") or "").strip() if LOCAL_OFF["on"] else ""
            if not m:
                # 选了「桌宠自带大脑」，但 11434 上蹲着的常常是 ollama（自带大脑起不来），
                # 这时直接用 ollama 里已有的模型顶上，别让聊天报 model not found
                m = self._ollama_standin(url)
                if m:
                    self.sig_toast.emit("自带大脑没起来，这次先用 ollama 的 %s" % m)
            return self._ask_any(url, messages, max_tokens, temperature, t, model=m or None)

        def cloud(t):
            if not net_on():
                return False, "联网灯关着（聊天窗第三个灯），不发云端请求"
            m = self.cfg.get("ai_cloud_model", "")
            ok, r = self._ask_any(
                self.cfg.get("ai_cloud_url", ""), messages, max_tokens, temperature, t,
                api_key=self.cfg.get("ai_cloud_key", ""), model=m)
            if not ok:
                # 免费档经常被限流（429 "该模型当前访问量过大"）或改名下线：
                # 依次退到还在线的档位，别让聊天直接哑掉
                for alt in ("glm-4-flash", "glm-4-air", "glm-4.5-flash"):
                    if alt == m:
                        continue
                    ok2, r2 = self._ask_any(
                        self.cfg.get("ai_cloud_url", ""), messages, max_tokens, temperature, t,
                        api_key=self.cfg.get("ai_cloud_key", ""), model=alt)
                    if ok2:
                        dbg("ai_ask: %s 不通（%s），改用 %s" % (m, str(r)[:30], alt))
                        self.sig_toast.emit("云端 %s 忙，换了 %s 答的" % (m, alt))
                        return ok2, r2
            return ok, r

        if self.cfg.get("ai_mode", "local") == "cloud":
            if not (self.cfg.get("ai_cloud_key") or "").strip():
                # 没填 Key 就绝不能往云端发请求：发出去是 401，聊天窗就"打字没反应/直接崩"。
                # 这里只是提示一次，然后顺着往下走本地分支。
                if not getattr(self, "_nokey_told", False):
                    self._nokey_told = True
                    self.sig_toast.emit("还没填云端 Key，先用本地模型（右键 → AI 对话 → 云端 KEY…）")
                dbg("ai_ask: 选了云端但没 Key，改用本地")
            else:
                ok, reply = False, "（云端用不了，本地也没起来）"
                host = ""
                try:
                    host = (self.cfg.get("ai_cloud_url", "") or "").split("://")[-1].split("/")[0].split(":")[0]
                except Exception:
                    pass
                if host and not self._net_quick(host):
                    dbg("ai_ask: 网络不通（%s），直接用本地" % host)
                    self.sig_toast.emit("网络断了，改用本地大模型")
                else:
                    ok, reply = cloud(min(timeout, 40))     # 长回答要慢慢吐，别 12 秒就掐；断网前面已探过
                    if ok:
                        self._last_ai_src = "cloud"
                        return ok, reply
                    dbg("ai_ask: 云端不通(%r)，改用本地" % (str(reply)[:40],))
                try:
                    if not brain_health(1.0)[0]:
                        self.sig_toast.emit("云端连不上，先把本地大模型叫起来…")
                        ensure_brain(self.cfg.get("local_model", "qwen"), wait=20)
                except Exception:
                    pass
                ok2, reply2 = local(timeout)
                if ok2:
                    self._last_ai_src = "local"
                    self.sig_toast.emit("云端连不上，这次用本地大模型回的")
                    return ok2, reply2
                return ok, reply
        # 本地这条：先确认 11434 真有人，没有就自己拉起来（不用再去双击 BAT）
        # 选了本地却一个人都没有：后台先把大脑点着，别每句都偷偷借云端
        if not port_alive(11434):
            self.boot_local_async()
        # 本地模型还在往显存里装（冷）时，别让这句干等：先用云端答，
        # 后台装完立刻回本地——下一句就是本地模型自己答的。
        # 但"明确选了本地"时不许偷换：等它装好（最多 45 秒）就用本地答。
        if ((self.cfg.get("ai_mode") or "local") != "local"
                and (not self.local_model_hot()) and has_key
                and self.cfg.get("cloud_first_cold", True)):
            okc, rc = cloud(min(timeout, 40))
            if okc:
                self._last_ai_src = "cloud"
                self.sig_toast.emit("本地模型正在装进显存，这句先让云端答；装好就用回本地")
                dbg("ai_ask: 本地还没热，这句借用云端")
                return okc, rc
            dbg("ai_ask: 想先借云端也没成（%r），还是等本地" % (str(rc)[:40],))
        try:
            if not brain_health(0.8)[0]:
                m = (self.cfg.get("ollama_model") or "").strip()
                if LOCAL_OFF["on"]:
                    self.sig_toast.emit("本地模型已关闭（滑块拨到左边「本地」就能再打开）")
                elif m and not port_alive(11434):
                    self.sig_toast.emit("把 ollama 服务叫起来…")
                    start_ollama()
                else:
                    self.sig_toast.emit("第一次用本地模型，先把它装进内存（十几秒）…")
                    ensure_brain(self.cfg.get("local_model", "qwen"), wait=45)
        except Exception:
            pass
        ok, reply = local(timeout)
        if ok:
            self._last_ai_src = "local"
        if not ok and has_key:
            dbg("ai_ask: 本地失败(%r)，自动改用云端" % (str(reply)[:50],))
            ok2, reply2 = cloud(timeout)
            if ok2:
                self._last_ai_src = "cloud"
                return ok2, reply2
        return ok, reply

    def ask_cloud(self, want_model=""):
        """没配 Key 的时候点一下就能进来：选一家 → 点链接去注册 → 粘 Key → 保存"""
        if not isinstance(want_model, str):
            want_model = ""
        if not self._on_main_thread():
            # 这句是从后台线程（语音/打字）进来的：在子线程里 exec() 弹窗会让整个进程 access violation 闪退
            self.sig_cloud_key.emit(want_model)
            return
        dlg = CloudKeyDialog(self, self.cfg, want_model)
        if not dlg.exec():
            return
        d = dlg.data()
        for k, v in d.items():
            self.cfg[k] = v
        self.cfg["ai_mode"] = "cloud"
        save_cfg(self.cfg)
        self.toast("已接上云端：%s（不想用就点底栏「云端」那一栏，或直接点本地栏）"
                   % (d.get("ai_cloud_model") or "云端"))
        self.refresh_model_combo()          # 设置里填的模型，立刻出现在聊天框那个下拉里

    def _menu_open_chat(self):
        """菜单里那条跑马灯：先关菜单，再把聊天窗叫到最前（不阻塞、历史都留着）"""
        try:
            w = QApplication.activePopupWidget()
            while w is not None:
                w.close()
                w = QApplication.activePopupWidget()
        except Exception:
            pass
        self.open_chat_panel(activate=True)

    def open_chat_panel(self, activate=False, from_point=None):
        first = getattr(self, "chat_panel", None) is None
        if first:
            self.chat_panel = AskDialog(self, self.pet_name())
            self.chat_panel.submitted.connect(self.chat_send)
            self.chat_panel.model_pick.connect(self.pick_model)
            self.chat_panel.model_open.connect(self.open_model)
            self.chat_panel.engine_pick.connect(self.on_engine_pick)
            self.chat_panel.engine_alloff.connect(self.on_engine_alloff)
            self.chat_panel.net_set.connect(self.on_panel_net)
            self.chat_panel.cloud_key.connect(
                lambda: self.ask_cloud(self.cfg.get("ai_cloud_model") or ""))
            self.chat_panel.finished.connect(lambda _=0: self._remember_chat_geom())
            self.chat_panel.hidden.connect(self._sync_chat_orb)
            self.chat_panel.fill_models(self.model_choices(), self.model_current())
            for who, text in getattr(self, "chat_log", []):
                self.chat_panel.append(who, text)
        if not first:
            try:
                self.chat_panel._abort_shrink()
            except Exception:
                pass
        self.chat_panel.setWindowTitle(f"跟{self.pet_name()}聊天")
        self.chat_panel.fill_models(self.model_choices(), self.model_current())
        # 位置：上次关掉时在哪就在哪；第一回就摆在屏幕中间
        try:
            g = self.cfg.get("chat_geom")
            scr = (self.screen() or QGuiApplication.primaryScreen()).availableGeometry()
            if isinstance(g, (list, tuple)) and len(g) == 4:
                r = QRect(int(g[0]), int(g[1]), max(760, int(g[2])), max(560, int(g[3])))
            else:
                r = QRect(0, 0, 760, 560)
                r.moveCenter(scr.center())
            r.moveLeft(max(scr.left(), min(r.left(), scr.right() - r.width())))
            r.moveTop(max(scr.top(), min(r.top(), scr.bottom() - r.height())))
            self.chat_panel.setGeometry(r)
        except Exception:
            pass
        was_visible = self.chat_panel.isVisible()
        self.chat_panel.show()
        # 面板是后来才建的：正在想的话，打开也照样转跑马灯
        try:
            self.chat_panel.set_thinking(bool(getattr(self, "ai_busy", False)))
        except Exception:
            pass
        self.chat_panel.raise_()
        if not was_visible:
            # 从人物头上那颗图标的位置「长」出来：点图标、按小键盘 .、点菜单都一样
            pt = from_point if from_point is not None else self._orb_center_global()
            self._grow_chat(pt)
        self._sync_chat_orb()
        try:
            self._orb_tip_hide()            # 窗都开出来了，纸条没必要再挂着
        except Exception:
            pass
        self._orb_watch_start(armed=False)  # 打开后先「上膛」：手离开图标再压回来才算
        self.refresh_lamps()               # 三个通道的灯：打开就先体检一次
        t = getattr(self, "_lamp_timer", None)
        if t is None:
            t = QTimer(self)
            t.timeout.connect(self._lamp_tick)
            self._lamp_timer = t
        t.start(15000)
        if first or activate:
            self.chat_panel.activateWindow()
            self.chat_panel.ed.setFocus()
        return self.chat_panel

    def _sync_chat_orb(self):
        """图标状态跟聊天窗对齐：开着=不转，收起=转跑马灯（图标画在人物图上）"""
        p = getattr(self, "chat_panel", None)
        vis = bool(p is not None and p.isVisible())
        try:
            self._orb_set_open(vis)
        except Exception:
            pass
        if not vis:
            self._orb_watch_stop()                 # 窗收了就不用再盯着图标了
            self._orb_hover_t0 = None
            try:
                if p is not None:
                    p.setWindowOpacity(1.0)        # 下次打开别是半透明的
            except Exception:
                pass

    def _chat_thinking(self, on):
        """AI 在想的时候，聊天窗的消息区绕跑马灯；答完就灭"""
        p = getattr(self, "chat_panel", None)
        if p is None:
            return
        try:
            p.set_thinking(on)
        except Exception:
            pass

    def _remember_chat_geom(self):
        """聊天窗关掉的时候记一下位置大小，下次还摆那儿"""
        d = getattr(self, "chat_panel", None)
        if d is None:
            return
        try:
            g = d.geometry()
            if g.width() < 400 or g.height() < 300:
                return          # 正在往图标里缩：别把缩小后的尺寸当成用户摆的位置记下
            self.cfg["chat_geom"] = [int(g.x()), int(g.y()), int(g.width()), int(g.height())]
            save_cfg(self.cfg)
        except Exception:
            pass

    def _grow_chat(self, from_point):
        """聊天窗从图标那一小点「长」到正常大小：尺寸 + 透明度一起动"""
        d = getattr(self, "chat_panel", None)
        if d is None:
            return
        try:
            end = QRect(d.geometry())
            if end.width() < 300 or end.height() < 200:
                scr = (self.screen() or QGuiApplication.primaryScreen()).availableGeometry()
                w, h = min(760, scr.width() - 60), min(560, scr.height() - 80)
                end = QRect(scr.left() + (scr.width() - w) // 2,
                            scr.top() + (scr.height() - h) // 2, w, h)
            scr = (self.screen() or QGuiApplication.primaryScreen()).availableGeometry()
            end.moveLeft(max(scr.left(), min(end.left(), scr.right() - end.width())))
            end.moveTop(max(scr.top(), min(end.top(), scr.bottom() - end.height())))
            start = QRect(0, 0, 150, 112)
            start.moveCenter(QPoint(int(from_point.x()), int(from_point.y())))
            d.setMaximumSize(16777215, 16777215)
            d.setFixedSize(start.size())
            d.move(start.topLeft())
            d.setWindowOpacity(0.15)
            self._chat_grow = QVariantAnimation(d)
            self._chat_grow.setDuration(260)
            self._chat_grow.setStartValue(0.0)
            self._chat_grow.setEndValue(1.0)
            self._chat_grow.setEasingCurve(QEasingCurve.OutCubic)

            def _step(v):
                try:
                    v = float(v)
                    k = v * v * (3 - 2 * v)                 # 平滑一点
                    w = int(start.width() + (end.width() - start.width()) * k)
                    h = int(start.height() + (end.height() - start.height()) * k)
                    x = int(start.x() + (end.x() - start.x()) * k)
                    y = int(start.y() + (end.y() - start.y()) * k)
                    d.setFixedSize(max(150, w), max(112, h))
                    d.move(x, y)
                    d.setWindowOpacity(0.15 + 0.85 * k)
                except Exception:
                    pass

            def _done():
                try:
                    d.setMinimumSize(760, 560)
                    d.setMaximumSize(16777215, 16777215)
                    d.setGeometry(end)
                    d.setWindowOpacity(1.0)
                    d.raise_()
                    self._remember_chat_geom()
                except Exception:
                    pass

            self._chat_grow.valueChanged.connect(_step)
            self._chat_grow.finished.connect(_done)
            self._chat_grow.start()
        except Exception:
            dbg("展开动画失败：" + traceback.format_exc()[-300:])
            try:
                d.setWindowOpacity(1.0)
            except Exception:
                pass

    def _chat_log_append(self, who, text):
        """把一句对话记进历史，并同步到聊天窗（没有窗口就只记着）"""
        try:
            self.chat_log.append((who, text))
            del self.chat_log[:-200]
            if getattr(self, "chat_panel", None) is not None:
                self.chat_panel.append(who, text)
        except Exception as e:
            dbg("聊天记录出错: %r" % (e,))

    def clear_ai_hist(self):
        self.ai_hist = []
        self.toast("对话记忆已清空")

    def test_ai(self):
        def probe():
            ok, msg = self.ai_ask([{"role": "user", "content": "在吗"}], 32, timeout=60)
            self.sig_toast.emit(("大脑在： " + msg) if ok else msg)
        threading.Thread(target=probe, daemon=True).start()

    def ask_ai_url(self):
        url, ok = QInputDialog.getText(self, "AI 服务地址", "本地模型服务地址（默认 11434）：",
                                       text=self.cfg.get("ai_url", "http://127.0.0.1:11434"))
        if ok and url.strip():
            self.cfg["ai_url"] = url.strip()
            save_cfg(self.cfg)
            self.toast("地址已保存")

    def ask_ai_name(self):
        """老入口（右键 → AI 对话 → 连接与设置 ▸ 给它起个名字…）：还是弹框，效果一样"""
        n, ok = QInputDialog.getText(self, "给它起个名字",
                                     "名字（显示在菜单最上面，聊天窗标题也用它）：",
                                     text=self.pet_name())
        if ok:
            self.set_pet_name(n)

    def pick_mouth_box(self):
        """在图上把嘴框住 —— 换形象后嘴型不对，就用这个重新对一次（最准）"""
        p = ASSETS / "character.png"
        if not p.exists():
            self.toast("这个形象还没有 character.png")
            return
        d = BoxPicker(p, "用鼠标把嘴巴框住（拖一个小方块），点「确定」", self)
        if d.exec() == QDialog.Accepted and d.res:
            cx, cy, rw, rh = d.res
            self.cfg["mx"] = round(cx * 100, 2)
            self.cfg["my"] = round(cy * 100, 2)
            self.cfg["mw"] = round(max(2.0, rw * 100), 2)
            self.cfg["mh"] = round(max(1.5, rh * 100), 2)
            # 旧的口型图层对不上新形象，收进 .bak，改用「按框的位置张嘴」
            for f in ("mouth_open.png", "mouth.json"):
                fp = ASSETS / f
                if fp.exists():
                    try:
                        fp.replace(ASSETS / (f + ".bak"))
                    except OSError:
                        pass
            save_cfg(self.cfg)
            self.reload_image()
            self.mouth = None
            self.img_open = None
            self.update()
            self.toast(f"嘴框好了（宽 {self.cfg['mw']:.0f}% 高 {self.cfg['mh']:.0f}%），说句话试试", 3200)

    def pick_mouth(self):
        """点一下图片上嘴巴的位置，之后说话就在这个点上张嘴（不再依赖自动识别）"""
        p = ASSETS / "character.png"
        if not p.exists():
            self.toast("这个形象还没有 character.png")
            return
        d = PointPicker(p, "点一下嘴巴的正中间（点完自动保存）", self)
        if d.exec() == QDialog.Accepted and d.res:
            rx, ry = d.res
            self.cfg["mx"] = round(rx * 100, 2)
            self.cfg["my"] = round(ry * 100, 2)
            self.cfg["mw"] = 9.0
            self.cfg["mh"] = 6.5
            # 之前自动生成的嘴图层往往对不准，先收起来，改用「按点位置张嘴」
            for f in ("mouth_open.png", "mouth.json"):
                fp = ASSETS / f
                if fp.exists():
                    try:
                        fp.rename(ASSETS / (f + ".bak"))
                    except OSError:
                        pass
            save_cfg(self.cfg)
            self.reload_image()
            self.toast(f"嘴位已对准（{rx*100:.0f}% , {ry*100:.0f}%），说句话试试")

    def ask_chat_close_min(self):
        v, ok = QInputDialog.getDouble(self, "回复后收窗", "回复完成后多少分钟关闭这个聊天窗口（0=不关）：",
                                       float(self.cfg.get("chat_close_min", 2) or 0), 0, 60, 1)
        if ok:
            self.cfg["chat_close_min"] = v
            save_cfg(self.cfg)
            self.toast(f"收到，{v:.0f} 分钟后收窗" if v else "不会自动关窗")

    def test_chat_once(self):
        import chat_helper as ch
        win = self.chat_target()
        if not win:
            self.toast("没找到聊天软件窗口：把微信/QQ/Telegram/WhatsApp 打开、别最小化")
            return
        area = ch.chat_area(win["hwnd"], win["rect"], win.get("app") or "")
        if not area:
            self.toast("取不到聊天区域，窗口是不是太小/最小化了")
            return

        def work():
            img = self._grab_window(win["hwnd"], win["rect"], area)
            if img is None:
                self.sig_toast.emit("截图失败")
                return
            lines = [t for t in self._ocr_lines(img) if chat_line_ok(t)]
            self.sig_toast.emit("认出：" + ("｜".join(lines[-4:])[:150] if lines else "这块里没认出字"))
        threading.Thread(target=work, daemon=True).start()

    def toggle_slash_ask(self, checked):
        self.cfg["slash_ask"] = bool(checked)
        save_cfg(self.cfg)
        self.type_buf = ""
        self._ask_at = 0.0
        self.toast("打字问：句尾敲 \\ 或 、 或 | 就开口回答" if checked else "打字问已关掉")

    LOCAL_MODELS = (
        # key, 显示名, models 下的目录, 下载仓库（没装时点一下就下到这里）
        ("qwen", "本地 Qwen2.5-1.5B", "Qwen2.5-1.5B-Instruct", "Qwen/Qwen2.5-1.5B-Instruct"),
        ("ds", "本地 DeepSeek-R1-1.5B", "DeepSeek-R1-Distill-Qwen-1.5B",
         "deepseek-ai/DeepSeek-R1-Distill-Qwen-1.5B"),
        ("3b", "本地 Qwen2.5-3B", "Qwen2.5-3B-Instruct", "Qwen/Qwen2.5-3B-Instruct"),
        ("7b", "本地 DeepSeek-R1-7B", "DeepSeek-R1-Distill-Qwen-7B",
         "deepseek-ai/DeepSeek-R1-Distill-Qwen-7B"),
    )

    def model_folder(self, key):
        for k, _label, folder, _repo in self.LOCAL_MODELS:
            if k == key:
                return folder
        return ""

    def model_installed(self, key):
        folder = self.model_folder(key)
        if not folder:
            return False
        p = os.path.join(str(BASE), "models", folder)
        return os.path.isfile(os.path.join(p, "config.json"))

    def model_choices(self):
        """底栏三栏只列「现在能用的」：已装的本地 + ollama 已拉到的 + 云端；没装的一律不出现"""
        local = [(k, label, self.model_installed(k)) for k, label, _f, _r in self.LOCAL_MODELS]
        # models 目录里另外下好的 HF 模型（14B 全量、30B 之类）自动也列出来，
        # 不用改代码：有 config.json 就算下好了
        known = {f.lower() for _k, _l, f, _r in self.LOCAL_MODELS}
        try:
            root = os.path.join(str(BASE), "models")
            for nm in sorted(os.listdir(root)):
                if nm.lower() in known:
                    continue
                if os.path.isfile(os.path.join(root, nm, "config.json")):
                    nice = nm.replace("-Instruct", "").replace("-Distill-", " · ")
                    local.append(("hf:" + nm, "本地 " + nice, True))
        except Exception:
            pass
        out = [x for x in local if x[2]]
        cur = self.cfg.get("ai_cloud_model") or "glm-4-flash"
        seen = set()
        # 填了云端 Key（或地址就是智谱）就把这几档都列出来，方便在底栏左右翻
        if (self.cfg.get("ai_cloud_key") or "").strip() or "bigmodel.cn" in (self.cfg.get("ai_cloud_url") or ""):
            for m, label, _fee in self.CLOUD_MODELS:
                out.append(("cloud:" + m, label, True))
                seen.add(m)
        if cur not in seen:                    # 配置里是个我没列过的云模型，也让它能选中
            out.append(("cloud:" + cur, "云端 云 " + cur, True))
        # ollama 里拉好的大模型（7B / 14B / 32B…）也直接进下拉，选中就用它
        try:
            for nm in ollama_list():
                out.append(("ollama:" + nm, "ollama " + nm, True))
        except Exception:
            pass
        # 底栏只挑能用的：没装的本地模型不进栏（要装去右键菜单 → 环境）
        return out

    def download_model(self, key):
        """点灰色的模型就把它下到 models 目录（国内走 hf-mirror，断了能续）"""
        folder, repo = "", ""
        for k, _label, f, _r in self.LOCAL_MODELS:
            if k == key:
                folder, repo = f, _r
        if not folder:
            return
        dst = os.path.join(str(BASE), "models", folder)
        self.toast("开始下载 %s，后台下，不耽误聊天" % folder)
        logp = os.path.join(tempfile.gettempdir(), "pet_download.log")

        def dir_mb():
            try:
                n = 0
                for root, _ds, fs in os.walk(dst):
                    for f in fs:
                        try:
                            n += os.path.getsize(os.path.join(root, f))
                        except Exception:
                            pass
                return n / 1048576.0
            except Exception:
                return 0.0

        def work():
            import contextlib
            stop = threading.Event()

            def report():                     # 每 20 秒报一次进度，别让人觉得没反应
                last = -1
                while not stop.wait(20):
                    mb = dir_mb()
                    if mb - last >= 50:
                        last = mb
                        self.sig_toast.emit("%s 已下 %.1f GB" % (folder, mb / 1024.0))
            threading.Thread(target=report, daemon=True).start()
            try:
                os.environ["HF_ENDPOINT"] = "https://hf-mirror.com"
                os.environ["HF_HUB_DISABLE_PROGRESS_BARS"] = "1"   # pythonw 没有控制台，进度条会写空指针
                os.environ["HF_HUB_DISABLE_TELEMETRY"] = "1"
                from huggingface_hub import snapshot_download
                # stdout/stderr 在无控制台进程里是 None，一律接到日志文件，别让它崩
                with open(logp, "a", encoding="utf-8") as lf, \
                        contextlib.redirect_stdout(lf), contextlib.redirect_stderr(lf):
                    snapshot_download(repo_id=repo, local_dir=dst, resume_download=True,
                                      ignore_patterns=["*.gguf", "*.onnx", "*.h5", "*.msgpack", "*.ot"])
                stop.set()
                self.sig_toast.emit("下载好了：" + folder)
                self.sig_refresh_models.emit()
            except Exception as e:
                stop.set()
                dbg("download: %s 失败 %r" % (folder, str(e)[:160]))
                msg = str(e)[:50]
                if "huggingface_hub" in msg or "No module named" in msg:
                    msg = "安装包不带下载功能，要下模型请用源码版"
                self.sig_toast.emit("下载失败：" + msg)
            finally:
                stop.set()
        threading.Thread(target=work, daemon=True).start()

    CLOUD_MODELS = (
        # 模型编码, 下拉里显示的名字, 是否按量收费（显示时前面挂「免」或「费」）
        ("glm-4-flash-250414", "云端 免 glm-4-flash-250414", False),
        ("glm-4.7-flash", "云端 免 glm-4.7-flash", False),
        ("glm-4-flash", "云端 免 glm-4-flash 通用", False),
        ("glm-4.7", "云端 费 glm-4.7", True),
    )

    def model_current(self):
        # 云端只在真填了 Key 时才算"当前"；没 Key 一律显示本地，免得第一次启动就亮着云端
        if (self.cfg.get("ai_mode") or "local") == "cloud" and (self.cfg.get("ai_cloud_key") or "").strip():
            return "cloud:" + (self.cfg.get("ai_cloud_model") or "glm-4-flash")
        om = (self.cfg.get("ollama_model") or "").strip()
        if om:
            return "ollama:" + om
        key = self.cfg.get("local_model") or "qwen"
        if key not in ("qwen", "ds", "3b", "7b"):
            return "hf:" + key
        # 配的那个本地模型没装（没下载）：底下三栏里不会出现它，改成第一个装好的，别显示得跟真用的一样
        try:
            if not self.model_installed(key):
                inst = [k for k, _l, _f, _r in self.LOCAL_MODELS if self.model_installed(k)]
                if inst:
                    self.cfg["local_model"] = inst[0]
                    save_cfg(self.cfg)
                    return inst[0]
        except Exception:
            pass
        return key

    def open_model(self, key):
        """点底栏里的模型名 = 这一路的开关：
        关着 → 打开（切到那一路、把另一路清出显存、加载它）；
        开着且点的就是这个模型 → 关掉（卸模型、放掉内存显存）。"""
        if not key:
            return
        if getattr(self, "ai_busy", False):
            self.toast("等我答完这句再开关模型")
            return
        nm = key.split(":", 1)[1] if ":" in key else key

        # ---- 云端：有 Key 才算可用 ----
        if key.startswith("cloud:"):
            if not (self.cfg.get("ai_cloud_key") or "").strip():
                self.ask_cloud(nm or "glm-4-flash")     # 没 Key 才去填
                return
            if self.cfg.get("ai_mode") == "cloud" and \
                    (self.cfg.get("ai_cloud_model") or "glm-4-flash") == (nm or "glm-4-flash"):
                self.cfg["ai_mode"] = "local"            # 再点一次：把云端关掉
                save_cfg(self.cfg)
                self._paint_lamps_now()
                self.refresh_model_combo()
                self.toast("云端已关：回到本地这一路", 3000)
                return
            self.pick_model(key)                        # 开着/换一档：直接点亮
            return

        # ---- 本地 / OLLAMA ----
        tgt = "ollama" if key.startswith("ollama:") else "local"
        cur = self._engine_now()
        now_m = (self.cfg.get("ollama_model") if tgt == "ollama" else self.cfg.get("local_model")) or ""
        cur_m = "qwen2.5:1.5b" if (tgt == "ollama" and not now_m) else now_m
        if cur == tgt and (cur_m == nm or (tgt == "local" and not now_m)):
            # 开着、点的也还是它 → 关掉，把内存显存都还回去
            self.on_engine_alloff()
            self.toast("已关掉 %s：内存、显存都放掉" % ("本地大脑" if tgt == "local" else "OLLAMA"), 3200)
            return
        # 先把“用哪个”写进配置，后面无论走哪条路都会读到它
        self.cfg["ai_mode"] = "local"
        if tgt == "ollama":
            self.cfg["ollama_model"] = nm
        else:
            self.cfg["ollama_model"] = ""
            self.cfg["local_model"] = nm
        save_cfg(self.cfg)
        if cur != tgt:
            self.toast("打开 %s：先把另一路从内存/显存里清出来…" % nm, 3600)
            self.on_engine_pick(tgt)        # 标准切引擎流程：清旧的 → 起服务 → 加载它
        else:
            self.toast("打开 %s…" % nm, 2600)
            self.pick_model(key)            # 已经在这一路：当场换，或者重新装进显存
        self.refresh_model_combo()

    def pick_model(self, key):
        """聊天框里换了脑子：没装就先下，装好了本地热换，云端就改走云"""
        if not key:
            return
        if getattr(self, "ai_busy", False):
            # 正在答话时换：会把模型从显存里卸掉，答到一半就断了
            self.toast("等我答完这句再换模型")
            self.refresh_model_combo()
            return
        if key.startswith("panel:"):           # 下拉里的「环境」入口
            self.refresh_model_combo()
            self.open_env_check()
            return
        if key.startswith("ollama:"):          # ollama 里的大模型：滑块拨到右，请求直接指向它
            nm = key.split(":", 1)[1]
            self.cfg["ai_mode"] = "local"
            self.cfg["ollama_model"] = nm
            self._set_engine_flags("ollama")
            save_cfg(self.cfg)
            self._paint_lamps_now()
            self.refresh_model_combo()
            self.warm_ollama_async(nm, "换到 ollama")     # 当场卸旧的、装新的
            return
        if key.startswith("hf:"):              # models 目录里的其它 HF 模型（14B 全量…）
            nm = key.split(":", 1)[1]
            self.cfg["ai_mode"] = "local"
            self.cfg["ollama_model"] = ""
            self._set_engine_flags("local")
            save_cfg(self.cfg)
            self._paint_lamps_now()
            self.set_local_model(nm)
            # HF 模型也要吃显存：先把 ollama 那个从卡上请下去
            threading.Thread(target=unload_ollama, daemon=True).start()
            return
        if key.startswith("cloud:"):
            m = key.split(":", 1)[1] or "glm-4-flash"
            if not (self.cfg.get("ai_cloud_key") or "").strip():
                # 没 Key：别先把 ai_mode 改成 cloud（改了又用不了，看着就像"切不过去"）
                self.refresh_model_combo()      # 下拉先退回原来那个
                self.ask_cloud(m)               # 弹窗：去官网注册 + 粘 Key，填完它自己切过去
                return
            host = ""
            try:
                host = (self.cfg.get("ai_cloud_url", "") or "").split("://")[-1].split("/")[0].split(":")[0]
            except Exception:
                pass
            if host and not self._net_quick(host, 1.2, 1.7):
                # 断网时点了云端：直接说清楚，别让它挂着"云端"的名、背地里用本地答
                self.refresh_model_combo()
                if not net_on():
                    nudged = False
                    try:
                        nudged = bool(self.chat_panel.nudge_net())
                    except Exception:
                        nudged = False
                    if nudged:
                        self.toast("云模块旁边那颗「联网」已经点着了：再点一下才真的开", 5600)
                        return
                    if self._ask_turn_net_on():
                        # 刚把联网打开：再走一遍，别让这一下白点
                        QTimer.singleShot(150, lambda k=key: self.pick_model(k))
                        return
                self.toast("现在没网，云端用不了；先用本地的，联网再切", 4200)
                return
            self.cfg["ai_cloud_model"] = m
            self.cfg["ai_mode"] = "cloud"
            save_cfg(self.cfg)
            fee = [c for c in self.CLOUD_MODELS if c[0] == m]
            if fee and fee[0][2]:
                self.toast("注意：%s 是按量收费的" % m)
            else:
                self.toast("换成云端 " + m + " 了")
            self.refresh_model_combo()
            return
        if key == "cloud":
            self.cfg["ai_mode"] = "cloud"
            save_cfg(self.cfg)
            self.toast("换成云端 " + (self.cfg.get("ai_cloud_model") or "glm-4-flash") + " 了")
            return
        if not self.model_installed(key):
            self.refresh_model_combo()              # 下拉回到当前能用的那个
            self.toast("「%s」还没装，底栏只列装好的；要下模型：右键 → 环境" % key, 4200)
            return
        self.cfg["ai_mode"] = "local"
        self.cfg["ollama_model"] = ""      # 换回自带大脑：不清掉它下拉会弹回 ollama 那个
        self._set_engine_flags("local")
        save_cfg(self.cfg)
        self._paint_lamps_now()
        self.set_local_model(key)
        self._standin_ollama = ""
        m = self._ollama_standin()         # 11434 上是 ollama 的话，直接预热它
        if m:
            self.warm_ollama_async(m, "自带大脑改走 ollama")
        else:
            # 11434 上一个人都没有：当场把自带大脑拉起来，别等下一句话才发现"用不了"
            self.boot_local_async()

    def boot_local_async(self, wait_hint=""):
        """选了本地模型但 11434 没人：后台把自带大脑拉起来（不卡当前这句话）"""
        if LOCAL_OFF["on"]:
            dbg("boot_local_async: 本地模型已被关掉，不拉起")
            self.toast("本地模型是关着的：把滑块拨到左边「本地」")
            return False
        if port_alive(11434):
            return False
        if getattr(self, "_booting", 0) and time.time() - self._booting < 90:
            return False                     # 正在起，别连点几下起一堆
        self._booting = time.time()
        m = self.cfg.get("local_model", "qwen")
        self.sig_toast.emit("正在启动本地大脑（%s），第一次要十几秒…" % m)

        def work():
            try:
                ok, info = ensure_brain(m, wait=180)
                if ok:
                    self._booting = 0
                    self.sig_toast.emit("本地大脑就绪（%s），下一句就用它答" % (info.get("device") or ""))
                    try:
                        self._ensure_local_hot(force=True)
                    except Exception:
                        pass
                else:
                    self.sig_toast.emit("本地大脑没起来：右键 → 环境 检测一下模型文件")
            except Exception as e:
                dbg("boot_local_async 出错: %r" % (e,))
        threading.Thread(target=work, daemon=True).start()
        return True

    def open_thermo(self):
        """把温度计摆出来：绑着萌宠就跟着角走，没绑就用上次拖到的位置。
        顺手清掉可能残留的第二个温度计（老进程 / 重建窗口留下的），只留一个。"""
        if not THERMO_ENABLED:
            # 模块已停用：把老配置里残留的温度计窗口一并收掉
            try:
                for w in list(QApplication.topLevelWidgets()):
                    if isinstance(w, ThermoWidget):
                        w.hide()
                        w.deleteLater()
            except Exception:
                pass
            return
        try:
            for w in list(QApplication.topLevelWidgets()):
                if isinstance(w, ThermoWidget) and w is not getattr(self, "thermo", None):
                    try:
                        w.hide()
                        w.deleteLater()
                        dbg("温度计：清掉一个多余的")
                    except Exception:
                        pass
            if getattr(self, "thermo", None) is None:
                self.thermo = ThermoWidget(self.cfg, self)
            elif not self.thermo.isVisible():
                self.thermo.show()
            th = self.thermo
            self._bind_thermo_hint(th)
            if getattr(th, "square", False) or self.cfg.get("thermo_dock"):
                self.thermo_follow()
            else:
                pos = self.cfg.get("thermo_pos")
                scr = QApplication.primaryScreen().availableGeometry()
                if pos and len(pos) == 2:
                    x, y = int(pos[0]), int(pos[1])
                else:
                    x, y = self.x() - th.width() - 10, self.y() + 70
                x = max(scr.left(), min(x, scr.right() - th.width()))
                y = max(scr.top(), min(y, scr.bottom() - th.height()))
                th.move(x, y)
            th.show()
            th.raise_()
            dbg("温度计已摆上：%d,%d" % (th.x(), th.y()))
        except Exception:
            dbg("温度计打不开：" + traceback.format_exc()[-400:])

    def _bind_thermo_hint(self, th):
        """温度计喊“鼠标停够 0.5 秒”就把引导图贴到它旁边；“鼠标走开”就收走（只挂一次）"""
        if getattr(th, "_hint_bound", False):
            return
        try:
            th.hover_hint.connect(self._thermo_hint_show)
            th.hover_out.connect(self._thermo_hint_hide)
            th._hint_bound = True
        except Exception:
            dbg("温度计引导挂不上：" + traceback.format_exc()[-200:])

    def _thermo_hint_show(self):
        """只有鼠标在天气模快上停够半秒，才把这张引导图叫出来（平时不自己弹）"""
        if not HINTS_ENABLED:
            return          # 引导卡已全部停用
        th = getattr(self, "thermo", None)
        if th is None or not th.isVisible():
            return
        try:
            h = getattr(self, "_thermo_hint", None)
            if h is None:
                h = ThermoHint()
                self._thermo_hint = h
            scr = QApplication.primaryScreen().availableGeometry()
            gap = 10
            # 优先贴在温度计左边（离图标最近）；左边放不下就翻到右边
            px = th.x() - h.width() - gap
            if px < scr.left() + 4:
                px = th.x() + th.width() + gap
            px = max(scr.left() + 4, min(px, scr.right() - h.width() - 4))
            py = th.y() + th.height() // 2 - h.height() // 2
            py = max(scr.top() + 4, min(py, scr.bottom() - h.height() - 4))
            h.move(int(px), int(py))
            h.start()
            dbg("温度计：鼠标停住，贴引导卡 %d,%d" % (px, py))
        except Exception:
            dbg("温度计引导画不出来：" + traceback.format_exc()[-300:])

    def _thermo_hint_hide(self):
        """鼠标离开温度计：给 0.8 秒缓冲（够把鼠标挪到卡片上看），然后淡出收走"""
        def later():
            th = getattr(self, "thermo", None)
            try:
                if th is not None and th.underMouse():
                    return                   # 又回来了，别收
            except Exception:
                pass
            h = getattr(self, "_thermo_hint", None)
            if h is None:
                return
            try:
                if h.underMouse() or h.isVisible() is False:
                    return
                h._dismiss()
            except Exception:
                pass
        QTimer.singleShot(800, later)

    def open_badges(self):
        """人物右边的「联网 / 本地」两个状态图标（纯显示，不吃鼠标）
           + 底下那颗聊天图标（能点，点开聊天窗）"""
        try:
            if getattr(self, "badges", None) is None:
                self.badges = StatusBadges(self)
            self._badges_sync()
            self.badges.follow()
            self.badges.show()
            self.badges.raise_()
            self.open_usage()                 # wifi 上面那格：GPU / 显存 / 内存
            self.open_chat_orb()
        except Exception:
            dbg("状态图标打不开：" + traceback.format_exc()[-300:])

    # ---------------- 聊天图标（画在人物图上，不是独立窗口） ---------------- #
    def _orb_rect(self):
        """图标位置：压在头像右上方，跟头部叠大约 20px（按窗口比例算，换形象也不用改）"""
        s = max(0.6, self.scale)
        d = max(34.0, 40.0 * s)
        x = self.width() * 0.60 - d * 0.26
        y = self.height() * 0.05
        return QRectF(x, y, d, d)

    def _orb_center_global(self):
        r = self._orb_rect()
        return self.mapToGlobal(QPoint(int(r.center().x()), int(r.center().y())))

    def open_chat_orb(self):
        """聊天图标是画在图上的，不用建窗口；这里只把它的动画走起来"""
        self._orb_start()

    def _orb_start(self):
        if self._orb_timer is None:
            self._orb_timer = QTimer(self)
            self._orb_timer.setInterval(40)
            self._orb_timer.timeout.connect(self._orb_tick)
        if not self._orb_timer.isActive():
            self._orb_timer.start()

    def _orb_tick(self):
        if self._orb_open:                 # 开着的时候不用转，省点 CPU
            return
        self._orb_phase = (self._orb_phase + 0.02) % 1.0
        self.update(self._orb_rect().toRect().adjusted(-10, -10, 10, 10))

    def _orb_set_open(self, on):
        on = bool(on)
        if on == self._orb_open:
            return
        self._orb_open = on
        if on:
            if self._orb_timer is not None:
                self._orb_timer.stop()
        else:
            self._orb_start()
        self.update(self._orb_rect().toRect().adjusted(-10, -10, 10, 10))

    def _paint_orb(self, p):
        """把气泡图标画在人物图上：收起时外圈转跑马灯，开着就只留静态蓝边"""
        r = self._orb_rect()
        if r.width() < 8:
            return
        p.save()
        p.setRenderHint(QPainter.Antialiasing, True)
        cx, cy = r.center().x(), r.center().y()
        base = QColor(122, 172, 255)
        # 呼吸光
        glow = 0.30 + 0.30 * (0.5 + 0.5 * math.sin(self._orb_phase * math.tau))
        g = QRadialGradient(QPointF(cx, cy), r.width() * 0.62)
        g.setColorAt(0.0, QColor(base.red(), base.green(), base.blue(), int(80 * glow + 36)))
        g.setColorAt(1.0, QColor(base.red(), base.green(), base.blue(), 0))
        p.setPen(Qt.NoPen)
        p.setBrush(QBrush(g))
        p.drawEllipse(r.adjusted(-4, -4, 4, 4))
        # 圆底
        bg = QColor(28, 34, 48, 242) if sys_is_dark() else QColor(255, 255, 255, 246)
        p.setBrush(bg)
        p.setPen(QPen(QColor(base.red(), base.green(), base.blue(),
                             255 if self._orb_hover else 200), 1.8 * max(1.0, self.scale * 0.8)))
        p.drawEllipse(r)
        # 气泡：圆角框 + 尾巴 + 三个点
        col = QColor(126, 178, 255) if sys_is_dark() else QColor(56, 108, 216)
        p.setPen(QPen(col, 2.0 * max(1.0, self.scale * 0.7), Qt.SolidLine,
                      Qt.RoundCap, Qt.RoundJoin))
        p.setBrush(Qt.NoBrush)
        bw, bh = r.width() * 0.48, r.height() * 0.35
        box = QRectF(cx - bw / 2, cy - bh / 2 - bh * 0.08, bw, bh)
        p.drawRoundedRect(box, bw * 0.22, bw * 0.22)
        p.drawLine(QPointF(cx - bw * 0.18, box.bottom()),
                   QPointF(cx - bw * 0.30, box.bottom() + bh * 0.28))
        p.drawLine(QPointF(cx - bw * 0.30, box.bottom() + bh * 0.28),
                   QPointF(cx - bw * 0.02, box.bottom()))
        p.setPen(Qt.NoPen)
        p.setBrush(col)
        for k in (-0.22, 0.0, 0.22):
            p.drawEllipse(QPointF(cx + bw * k, box.center().y()), bw * 0.055, bw * 0.055)
        # 聊天窗收起时：外圈跑马灯
        if not self._orb_open:
            ring = r.adjusted(-1.4, -1.4, 1.4, 1.4)
            head = QColor(176, 216, 255, 250) if sys_is_dark() else QColor(52, 104, 214, 240)
            mid = QColor(122, 172, 255, 190) if sys_is_dark() else QColor(66, 124, 226, 175)
            gg = QConicalGradient(ring.center(), -(self._orb_phase * 360.0))
            gg.setColorAt(0.00, head)
            gg.setColorAt(0.10, mid)
            gg.setColorAt(0.24, QColor(mid.red(), mid.green(), mid.blue(), 0))
            gg.setColorAt(0.76, QColor(mid.red(), mid.green(), mid.blue(), 0))
            gg.setColorAt(0.90, mid)
            gg.setColorAt(1.00, head)
            p.setOpacity(0.34)
            pen = QPen(QBrush(gg), 3.0 * max(1.0, self.scale * 0.8))
            pen.setCapStyle(Qt.RoundCap)
            p.setPen(pen)
            p.setBrush(Qt.NoBrush)
            p.drawEllipse(ring)
            p.setOpacity(1.0)
            pen = QPen(QBrush(gg), 1.8 * max(1.0, self.scale * 0.8))
            pen.setCapStyle(Qt.RoundCap)
            p.setPen(pen)
            p.setBrush(Qt.NoBrush)
            p.drawEllipse(ring)
        p.restore()

    # ---- 鼠标在图标上停一会儿：冒一句「按小键盘 . 弹出聊天框」 ---- #
    def _orb_tip_arm(self):
        if not HINTS_ENABLED:
            return          # 引导小纸条已停用
        t = getattr(self, "_orb_tip_t", None)
        if t is None:
            t = QTimer(self)
            t.setSingleShot(True)
            t.setInterval(560)              # 停够半秒多才出，划过去不算
            t.timeout.connect(self._orb_tip_show)
            self._orb_tip_t = t
        t.start()

    def _orb_tip_show(self):
        if not getattr(self, "_orb_hover", False):
            return
        pnl = getattr(self, "chat_panel", None)
        if pnl is not None and pnl.isVisible():
            return                          # 窗都开着了，别再劝「按 . 弹出」
        self._orb_tip_to(1.0)

    def _orb_tip_hide(self):
        t = getattr(self, "_orb_tip_t", None)
        if t is not None and t.isActive():
            t.stop()
        self._orb_tip_to(0.0)

    def _orb_tip_to(self, target):
        try:
            cur = float(getattr(self, "_orb_tip_k", 0.0) or 0.0)
            a = getattr(self, "_orb_tip_anim", None)
            if a is not None and str(a.state()).endswith("Running"):
                a.stop()
            if abs(cur - float(target)) < 0.02:
                self._orb_tip_k = float(target)
                self.update()
                return
            a = QVariantAnimation(self)
            a.setDuration(170 if target > cur else 130)
            a.setStartValue(cur)
            a.setEndValue(float(target))
            a.setEasingCurve(QEasingCurve.OutCubic)

            def _step(x):
                self._orb_tip_k = float(x)
                self.update()               # 提示框会挪位置，整窗刷最稳

            a.valueChanged.connect(_step)
            self._orb_tip_anim = a
            a.start()
        except Exception:
            self._orb_tip_k = float(target)
            self.update()

    def _paint_orb_tip(self, p):
        """图标下面挂一张小纸条：按小键盘 . 弹出聊天框"""
        k = float(getattr(self, "_orb_tip_k", 0.0) or 0.0)
        if k <= 0.03:
            return
        sc = max(0.7, min(1.3, self.scale))
        txt = "按小键盘 . 弹出聊天框"
        p.save()
        p.setRenderHint(QPainter.Antialiasing, True)
        f = QFont(self.font())
        f.setPixelSize(max(11, int(12.5 * sc)))
        f.setBold(False)
        p.setFont(f)
        fm = QFontMetricsF(f)
        tw = fm.horizontalAdvance(txt)
        th = fm.height()
        padx, pady = 10 * sc, 5 * sc
        bw, bh = tw + padx * 2, th + pady * 2
        r = self._orb_rect()
        x = r.center().x() - bw / 2
        y = r.bottom() + 7 * sc
        x = max(4.0, min(x, self.width() - bw - 4.0))
        if y + bh > self.height() - 4:
            y = max(4.0, r.top() - 7 * sc - bh)
        box = QRectF(x, y, bw, bh)
        dark = sys_is_dark()
        bg = QColor(18, 22, 30, int(234 * k)) if dark else QColor(252, 253, 255, int(240 * k))
        bd = QColor(122, 172, 255, int(210 * k)) if dark else QColor(58, 104, 200, int(185 * k))
        fg = QColor(216, 230, 255, int(255 * k)) if dark else QColor(26, 40, 68, int(255 * k))
        p.setOpacity(min(1.0, k))
        # 指向图标的小尖角
        tip = QPointF(min(max(r.center().x(), box.left() + 12 * sc), box.right() - 12 * sc), box.top())
        p.setPen(Qt.NoPen)
        p.setBrush(bg)
        p.drawPolygon(QPolygonF([QPointF(tip.x() - 5 * sc, tip.y() + 1),
                                 QPointF(tip.x() + 5 * sc, tip.y() + 1),
                                 QPointF(tip.x(), tip.y() - 5 * sc)]))
        p.setPen(QPen(bd, 1.2 * sc))
        p.setBrush(bg)
        p.drawRoundedRect(box, 8 * sc, 8 * sc)
        p.setPen(fg)
        p.drawText(box, Qt.AlignCenter, txt)
        p.restore()

    def _orb_open_chat(self):
        """点图标：开着就收起来，没开就从图标那儿长出来"""
        p = getattr(self, "chat_panel", None)
        if p is not None and p.isVisible():
            p.hide()                                  # hideEvent 里会把图标切回跑马灯
            self._sync_chat_orb()
            self._orb_set_open(False)
            return
        self.open_chat_panel(activate=True, from_point=self._orb_center_global())

    # ---- 鼠标压到聊天图标上：聊天窗先渐渐透明，压住 0.8 秒就立刻收框 ---- #
    def _orb_watch_start(self, armed=False):
        if self._orb_watch is None:
            t = QTimer(self)
            t.setInterval(50)
            t.timeout.connect(self._orb_watch_tick)
            self._orb_watch = t
        self._orb_hover_t0 = None
        self._orb_watch_armed = bool(armed)
        if not self._orb_watch.isActive():
            self._orb_watch.start()

    def _orb_watch_stop(self):
        self._orb_hover_t0 = None
        if self._orb_watch is not None and self._orb_watch.isActive():
            self._orb_watch.stop()

    def _chat_opacity_to(self, target, ms=360):
        """聊天窗自己淡进淡出（4 毫秒以下就直接跳，不做动画）"""
        p = getattr(self, "chat_panel", None)
        if p is None:
            return
        try:
            target = float(target)
            cur = float(p.windowOpacity())
            if ms <= 0 or abs(cur - target) < 0.01:
                if abs(cur - target) >= 0.01:
                    p.setWindowOpacity(target)
                return
            if self._chat_fade is not None:
                try:
                    # 已经在往同一个目标淡了：别每 50ms 重开一次，不然永远走不完
                    if str(self._chat_fade.state()).endswith("Running") \
                            and abs(float(self._chat_fade.endValue()) - target) < 0.01:
                        return
                except Exception:
                    pass
                self._chat_fade.stop()
            a = QPropertyAnimation(p, b"windowOpacity", self)
            a.setDuration(int(ms))
            a.setStartValue(cur)
            a.setEndValue(target)
            a.setEasingCurve(QEasingCurve.OutCubic)
            a.start()
            self._chat_fade = a
        except Exception:
            try:
                p.setWindowOpacity(float(target))
            except Exception:
                pass

    def _orb_watch_tick(self):
        p = getattr(self, "chat_panel", None)
        if p is None or not p.isVisible():
            self._orb_watch_stop()
            return
        gp = QCursor.pos()
        try:
            on_panel = p.frameGeometry().contains(gp)
        except Exception:
            on_panel = False
        over = (not on_panel) and self._orb_rect().contains(QPointF(self.mapFromGlobal(gp)))
        if over:
            if not self._orb_watch_armed:
                return                                # 刚点开的时候手还在图标上，先不算
            if self._orb_hover_t0 is None:
                self._orb_hover_t0 = time.time()
                self._chat_opacity_to(0.18, 420)      # 指上去：先慢慢淡下去
            elif time.time() - self._orb_hover_t0 >= 0.80:
                self._orb_watch_stop()                # 压住 0.8 秒还没走开：立刻收框
                self._chat_opacity_to(1.0, 0)
                try:
                    p.hide()
                except Exception:
                    pass
                self._orb_hover = False
                try:
                    self._sync_chat_orb()
                except Exception:
                    pass
            return
        # 手挪开了（包括挪到聊天窗上）：恢复清晰，重新计时
        self._orb_watch_armed = True
        if self._orb_hover_t0 is not None:
            self._orb_hover_t0 = None
            self._chat_opacity_to(1.0, 200)
        elif not on_panel:
            q = getattr(p, "windowOpacity", None)
            try:
                if q is not None and float(p.windowOpacity()) < 0.99:
                    self._chat_opacity_to(1.0, 200)
            except Exception:
                pass

    # ---------------- 有新版本：人物身上挂个 ▲（不用翻菜单也看得见） ---------------- #
    def _upd_latest(self):
        """真有更高的版本才返回号，否则空串"""
        latest = str(getattr(self, "_latest_ver", "") or "").strip().lstrip("vV")
        try:
            return latest if (latest and ver_newer(latest, APP_VERSION)) else ""
        except Exception:
            return ""

    def _upd_rect(self):
        """挂在聊天图标的左上角外沿，不挡气泡；按窗口比例算，换形象不用改"""
        r = self._orb_rect()
        s = max(0.55, self.scale)
        d = max(19.0, 21.0 * s)
        return QRectF(r.left() - d * 0.62, r.top() - d * 0.46, d, d)

    def _upd_badge_on(self):
        return bool(self._upd_latest())

    def _upd_sync(self):
        """有新版本就把 ▲ 的转圈走起来，没有就停表、顺手擦掉"""
        on = self._upd_badge_on()
        if on:
            if self._upd_timer is None:
                self._upd_timer = QTimer(self)
                self._upd_timer.setInterval(40)
                self._upd_timer.timeout.connect(self._upd_tick)
            if not self._upd_timer.isActive():
                self._upd_timer.start()
        else:
            if self._upd_timer is not None:
                self._upd_timer.stop()
            self._upd_hover = False
            self._upd_press = False
        self.update()

    def _upd_tick(self):
        if not self._upd_badge_on():
            if self._upd_timer is not None:
                self._upd_timer.stop()
            return
        self._upd_phase = (self._upd_phase + 0.028) % 1.0
        self.update(self._upd_rect().toRect().adjusted(-14, -14, 14, 14))

    def _upd_click(self):
        """点 ▲ = 跟点菜单里那条版本一样：有绿点才真的去下，红点就什么都不做"""
        ver = self._upd_latest()
        if not ver:
            return
        dot = self._asset_dot(ver)
        if dot == "no":                  # 服务器上还没这个包，点了也只会是空页
            return
        self.update_download(ver)

    # ---- 桌角上那把锁：点一下锁住／解开萌宠位置 ----
    def _lock_rect(self):
        """锁的位置：按图片比例落在桌面右前角（换形象也在同一个角落），大小随缩放走。
        想挪地方就在配置里写 "lock_at": [rx, ry]（0~1 的比例）"""
        s = max(0.6, self.scale)
        d = max(24.0, 27.0 * s)
        rx, ry = 0.905, 0.645
        try:
            at = self.cfg.get("lock_at")
            if isinstance(at, (list, tuple)) and len(at) == 2:
                rx, ry = float(at[0]), float(at[1])
        except Exception:
            pass
        cx = self.width() * rx
        cy = self.height() * ry
        return QRectF(cx - d / 2.0, cy - d / 2.0, d, d)

    def _lock_hit(self):
        return self._lock_rect().adjusted(-3, -3, 3, 3)

    def _paint_lock(self, p):
        """小锁：锁着＝金黄实心、扣环闭合；解开＝灰色、扣环歪开着。
        平时淡淡的，鼠标靠近才亮起来（不抢人物）"""
        r = self._lock_rect()
        if r.width() < 8:
            return
        on = bool(self.cfg.get("pet_locked"))
        p.save()
        p.setRenderHint(QPainter.Antialiasing, True)
        cx, cy = r.center().x(), r.center().y()
        hot = bool(self._lock_hover)
        # 底片：暗色半透明圆角块，木头／白衣服上都看得清
        plate = QColor(28, 32, 40, 150 if hot else (110 if on else 70))
        p.setPen(Qt.NoPen)
        p.setBrush(plate)
        p.drawRoundedRect(r.adjusted(-2, -2, 2, 2), r.width() * 0.30, r.width() * 0.30)
        col = QColor(255, 205, 96) if on else QColor(214, 220, 232)
        if hot:
            p.setBrush(QColor(col.red(), col.green(), col.blue(), 60))
            p.drawRoundedRect(r.adjusted(-4, -4, 4, 4), r.width() * 0.32, r.width() * 0.32)
        # 锁身
        bw, bh = r.width() * 0.52, r.height() * 0.42
        body = QRectF(cx - bw / 2.0, cy + r.height() * 0.02, bw, bh)
        p.setPen(QPen(QColor(20, 22, 28, 200), max(1.0, r.width() * 0.05)))
        p.setBrush(col)
        p.drawRoundedRect(body, bw * 0.26, bw * 0.26)
        # 扣环：锁着是闭合的半圆压在锁身上，解开就挪到右上、开口
        sw = max(1.3, r.width() * 0.075)
        pen = QPen(col, sw)
        pen.setCapStyle(Qt.RoundCap)
        p.setPen(pen)
        p.setBrush(Qt.NoBrush)
        aw = bw * 0.52                              # 扣环半径
        path = QPainterPath()
        if on:
            path.moveTo(cx - aw, cy + r.height() * 0.03)
            path.arcTo(QRectF(cx - aw, cy + r.height() * 0.03 - aw * 1.30,
                              aw * 2, aw * 1.30 * 2), 180, -180)
            path.lineTo(cx + aw, cy + r.height() * 0.03)
        else:
            path.moveTo(cx - aw * 0.55, cy + r.height() * 0.03)
            path.arcTo(QRectF(cx - aw * 0.55, cy + r.height() * 0.03 - aw * 1.30,
                              aw * 2, aw * 1.30 * 2), 180, -120)
        p.drawPath(path)
        # 锁眼
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(38, 30, 10, 190) if on else QColor(60, 64, 74, 190))
        p.drawEllipse(QPointF(body.center().x(), body.center().y() - bh * 0.06),
                      bw * 0.10, bw * 0.10)
        p.restore()

    def _paint_upd_badge(self, p):
        if not self._upd_badge_on():
            return
        r = self._upd_rect()
        if r.width() < 6:
            return
        p.save()
        p.setRenderHint(QPainter.Antialiasing, True)
        s = max(1.0, self.scale * 0.8)
        cx, cy = r.center().x(), r.center().y()
        gold = QColor(255, 186, 74)
        # 呼吸光
        glow = 0.40 + 0.30 * (0.5 + 0.5 * math.sin(self._upd_phase * math.tau))
        g = QRadialGradient(QPointF(cx, cy), r.width() * 0.80)
        g.setColorAt(0.0, QColor(gold.red(), gold.green(), gold.blue(), int(110 * glow + 40)))
        g.setColorAt(1.0, QColor(gold.red(), gold.green(), gold.blue(), 0))
        p.setPen(Qt.NoPen)
        p.setBrush(QBrush(g))
        p.drawEllipse(r.adjusted(-5, -5, 5, 5))
        # 金底
        bg = QLinearGradient(r.topLeft(), r.bottomRight())
        bg.setColorAt(0.0, QColor(255, 204, 106) if sys_is_dark() else QColor(255, 196, 84))
        bg.setColorAt(1.0, QColor(226, 140, 24) if sys_is_dark() else QColor(214, 128, 14))
        p.setBrush(QBrush(bg))
        p.setPen(QPen(QColor(255, 240, 205, 235), 1.4 * s))
        p.drawEllipse(r)
        # 三角 ▲
        tri = QPolygonF([QPointF(cx, cy - r.height() * 0.22),
                         QPointF(cx + r.width() * 0.20, cy + r.height() * 0.16),
                         QPointF(cx - r.width() * 0.20, cy + r.height() * 0.16)])
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(58, 34, 0, 245))
        p.drawPolygon(tri)
        # 外圈跑马灯
        ring = r.adjusted(-1.6, -1.6, 1.6, 1.6)
        head = QColor(255, 246, 210, 255)
        mid = QColor(255, 186, 74, 190)
        gg = QConicalGradient(ring.center(), -(self._upd_phase * 360.0))
        gg.setColorAt(0.00, head)
        gg.setColorAt(0.12, mid)
        gg.setColorAt(0.26, QColor(mid.red(), mid.green(), mid.blue(), 0))
        gg.setColorAt(0.74, QColor(mid.red(), mid.green(), mid.blue(), 0))
        gg.setColorAt(0.88, mid)
        gg.setColorAt(1.00, head)
        p.setOpacity(0.32)
        pen = QPen(QBrush(gg), 3.2 * s)
        pen.setCapStyle(Qt.RoundCap)
        p.setPen(pen)
        p.setBrush(Qt.NoBrush)
        p.drawEllipse(ring)
        p.setOpacity(1.0)
        pen = QPen(QBrush(gg), 1.9 * s)
        pen.setCapStyle(Qt.RoundCap)
        p.setPen(pen)
        p.drawEllipse(ring)
        # 右下角那颗小点：绿=服务器上真有包（点得动），红=还没传上去（点了不动），空=没嗅到
        dot = self._asset_dot(self._upd_latest())
        if dot:
            core = QColor(78, 214, 116) if dot == "ok" else QColor(232, 84, 84)
            ddx = r.left() + r.width() * 0.06      # 放左下角：右下角跟聊天气泡撞上了
            ddy = r.bottom() - r.height() * 0.06
            drad = max(4.4, r.width() * 0.24)
            p.setPen(QPen(QColor(20, 18, 14, 190), 1.6 * s))
            p.setBrush(core)
            p.drawEllipse(QPointF(ddx, ddy), drad, drad)
        # 悬停：旁边伸一条小提示，告诉人点它会更新（只说「更新」，不啰嗦）
        if self._upd_hover:
            txt = ("%s 还没传上去" % self._upd_latest()) if dot == "no" \
                else ("%s → 点我更新" % self._upd_latest())
            f = p.font()
            f.setPixelSize(max(10, int(12 * s)))
            f.setBold(True)
            p.setFont(f)
            tw = p.fontMetrics().horizontalAdvance(txt)
            th_ = max(20.0, 22.0 * s)
            bx = min(max(2.0, r.right() + 6), max(2.0, self.width() - tw - 14))
            by = min(max(2.0, cy - th_ / 2), self.height() - th_ - 2)
            pill = QRectF(bx, by, tw + 14, th_)
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(28, 30, 38, 235))
            p.drawRoundedRect(pill, th_ / 2, th_ / 2)
            p.setPen(QColor(255, 226, 176))
            p.drawText(pill, Qt.AlignHCenter | Qt.AlignVCenter, txt)
        p.restore()

    def _badges_sync(self):
        """亮哪个：联网开关 + 本地大模型开没开（滑块在不在「关」）"""
        b = getattr(self, "badges", None)
        if b is not None:
            try:
                b.set_states(net=bool(net_on()), local=(self._engine_now() != "off"))
                b.follow()
            except Exception:
                pass
        u = getattr(self, "usage", None)      # 顶上那三根占用条跟着这一列一起挪
        if u is not None:
            try:
                u.follow()
            except Exception:
                pass

    def open_usage(self):
        """人物右边那列图标的最上面一格：GPU / 显存 / 内存 三根小竖条（纯显示，点穿）"""
        try:
            if not bool(self.cfg.get("usage_on", True)):
                return None
            if getattr(self, "usage", None) is None:
                self.usage = UsageBars(self, self.cfg)
            u = self.usage
            u.follow()
            u.show()
            u.raise_()
            return u
        except Exception:
            dbg("占用条打不开：" + traceback.format_exc()[-300:])
            return None

    def thermo_follow(self):
        """方形温度计：跟 wifi / 芯片 那两个灯排成一竖列（灯下面一格）；
        老的长条形态还照旧绑角。"""
        th = getattr(self, "thermo", None)
        if th is None:
            return
        scr = (self.screen() or QGuiApplication.primaryScreen()).availableGeometry()
        if getattr(th, "square", False):
            b = getattr(self, "badges", None)
            if b is not None and b.isVisible():
                x = b.x()
                y = b.y() + b.height() + 4
            else:
                x = self.x() + self.width() - 4
                y = self.y() + int(self.height() * 0.30) + 104
            x = max(scr.left(), min(x, scr.right() - th.width()))
            y = max(scr.top(), min(y, scr.bottom() - th.height()))
            th.move(int(x), int(y))
            th.raise_()
            return
        dock = self.cfg.get("thermo_dock")
        if not dock:
            return
        gap = 8
        # 默认贴左外侧（不压到人），屏幕左边放不下就翻到右边
        left_x = self.x() - th.width() - gap
        right_x = self.x() + self.width() + gap
        if left_x < scr.left():
            x = right_x
        elif right_x + th.width() > scr.right():
            x = left_x
        else:
            x = left_x
        if dock.endswith("bottom"):
            y = self.y() + self.height() - th.height() - gap
        else:
            y = self.y() + gap
        if dock.startswith("right"):
            x = right_x if right_x + th.width() <= scr.right() else left_x
        x = max(scr.left(), min(x, scr.right() - th.width()))
        y = max(scr.top(), min(y, scr.bottom() - th.height()))
        th.move(x, y)
        th.raise_()

    def _auto_city(self):
        """头一回跑：按 IP 认出本机在哪个城市；没配置就填上，配过的只提示不改"""
        time.sleep(1.5)
        old = (self.cfg.get("city") or "").strip()
        if old and self.cfg.get("city_manual"):
            return
        try:
            c = ip_city()
        except Exception:
            c = ""
        if not c:
            dbg("城市：没认出来（没网？）")
            return
        if _geo(c) is None:
            dbg("城市：%r 查不到坐标，忽略" % c)
            return
        name = c if c.endswith(("市", "县", "区", "州", "盟", "旗")) else c + "市"
        self.cfg["city_ip"] = name
        if not old:
            self.cfg["city"] = name
            save_cfg(self.cfg)
            dbg("城市：空配置 → 按 IP 填成 %s" % name)
            try:
                self.sig_toast.emit("天气以后按 %s 报" % name.replace("市", ""))
            except Exception:
                pass
            return
        save_cfg(self.cfg)
        if name != old:
            dbg("城市：按 IP 看是 %s，配置是 %s，不乱改" % (name, old))
            try:
                self.sig_toast.emit("按网络出口看在%s，天气照%s报；不对就说“我在%s”"
                                    % (name.replace("市", ""), old.replace("市", ""),
                                       name.replace("市", "")))
            except Exception:
                pass
        else:
            dbg("城市：认出 %s，跟配置一致" % name)

    def refresh_model_combo(self):
        p = getattr(self, "chat_panel", None)
        if p is not None:
            p.fill_models(self.model_choices(), self.model_current())
            try:
                # 换完模型顺手把三栏的彩色/可点状态刷一遍（云端切过来要立刻变蓝）
                p.set_engines(engine=self._engine_now(), net=net_on(), cfg=self.cfg)
            except Exception:
                pass

    def lamp_states(self):
        """三个通道现在能不能用：自带大脑 / ollama / 云端（绿灯才代表真能用）"""
        out = []
        ok = False
        try:
            ok = bool(brain_health(0.8)[0])
        except Exception:
            ok = False
        if not ok:
            try:
                ok = bool(self.model_installed(self.cfg.get("local_model") or "qwen"))
            except Exception:
                ok = False
        out.append(("自带大脑", ok))
        try:
            out.append(("ollama", bool(ollama_list())))
        except Exception:
            out.append(("ollama", False))
        okc = bool((self.cfg.get("ai_cloud_key") or "").strip())
        if okc:
            try:
                host = ((self.cfg.get("ai_cloud_url", "") or "")
                        .split("://")[-1].split("/")[0].split(":")[0])
                if host:
                    okc = self._net_quick(host)
            except Exception:
                pass
        out.append(("云端", okc))
        return out

    def refresh_lamps(self):
        p = getattr(self, "chat_panel", None)
        if p is None:
            return
        self._paint_lamps_now()        # 先把开关状态画上，体检结果慢慢回来

        def work():
            try:
                st = self.lamp_states()
            except Exception:
                st = []
            try:
                self.sig_lamps.emit(st)
            except Exception:
                pass

        threading.Thread(target=work, daemon=True).start()

    def _apply_lamps(self, states):
        p = getattr(self, "chat_panel", None)
        if p is not None:
            try:
                h = [v for _n, v in (states or [])]
                p.slider.set_engine(self._engine_now(), health=[h[0] if len(h) > 0 else None,
                                                                h[1] if len(h) > 1 else None])
                p.set_engines(engine=self._engine_now(), net=net_on(), cfg=self.cfg)
            except Exception:
                pass
        self._badges_sync()

    def lamp_allowed(self):
        """开关条状态：[本地模型, ollama, 联网]"""
        return [not LOCAL_OFF["on"], not OLLAMA_OFF["on"], net_on()]

    def _paint_lamps_now(self):
        """手指一松就重画：滑块位置 + 三栏的彩色/灰色，不等后面那圈体检"""
        p = getattr(self, "chat_panel", None)
        if p is not None:
            try:
                p.set_engines(engine=self._engine_now(), net=net_on(), cfg=self.cfg)
            except Exception:
                pass
        self._badges_sync()          # 人物右边那两个小图标也跟着变

    def _engine_now(self):
        """开关现在停在哪边：local / ollama / off"""
        lo, ol = not LOCAL_OFF["on"], not OLLAMA_OFF["on"]
        if lo:
            return "local"
        return "ollama" if ol else "off"

    def _set_engine_flags(self, mode):
        """立刻改全局开关 + 配置（不碰进程），让 UI 先翻转"""
        if mode == "local":
            set_local_off(False)
            set_ollama_off(True)
            self.cfg["local_off"], self.cfg["ollama_off"] = False, True
        elif mode == "ollama":
            set_local_off(True)
            set_ollama_off(False)
            self.cfg["local_off"], self.cfg["ollama_off"] = True, False
        else:
            set_local_off(True)
            set_ollama_off(True)
            self.cfg["local_off"], self.cfg["ollama_off"] = True, True
        save_cfg(self.cfg)

    def _disarm_net(self):
        """防误触窗口过了：撤掉「确认？」，状态回到真实的开 / 关"""
        self._net_armed = False
        self._net_pending = None
        self._sync_menu_switches()

    def _sync_menu_switches(self):
        """把「本地 / OLLAMA」「联网」的字跟真实状态对一遍（菜单开着时每 0.4 秒跑一次）"""
        busy = str(getattr(self, "_eng_busy", "") or "")

        def _busy_txt(side):
            if busy == "off":
                return "关…"
            if side == "left":
                if busy in ("left", "local"):
                    return "起…"
                if busy == "left_off":
                    return "关…"
            else:
                if busy in ("right", "ollama"):
                    return "起…"
                if busy == "right_off":
                    return "关…"
            return ""

        gd = getattr(self, "_sw_local", None)
        if gd is not None:
            lo = not LOCAL_OFF["on"]                 # 左半：自带大脑 Qwen
            ol = not OLLAMA_OFF["on"]                # 右半：ollama
            gd.set_states(lo, ol, _busy_txt("left"), _busy_txt("right"))
            lm = (self.cfg.get("local_model") or "qwen")
            om = (self.cfg.get("ollama_model") or "qwen2.5:1.5b")
            gd.setToolTip(
                TR("左半 本地（本机大脑 Qwen%s）：%s；右半 OLLAMA（%s）：%s。"
                "两半各点各的、互不干扰；同一时刻 11434 端口只放得下一个，起一个会顶掉另一个")
                % ((" %s" % lm) if lo else "", "开" if lo else "关",
                   om, "开" if ol else "关"))
        gn = getattr(self, "_sw_net", None)
        if gn is not None:
            n = bool(net_on())
            gn.set_on(n)
            if bool(getattr(self, "_net_armed", False)):
                gn.set_state_text("确认？", warn=True)
                pend = getattr(self, "_net_pending", None)
                gn.setToolTip(TR("再点一下才真的%s联网（2 秒多内有效；不点就自动收回）")
                              % ("打开" if pend else "关掉"))
            else:
                gn.set_state_text("")
                gn.setToolTip(TR("现在：%s。开/关都要点两下（防误触）") % ("联网中" if n else "已断网"))

    def _on_eng_done(self):
        """切换跑完了（成功或失败）：清掉中间态，按真实结果重新显示"""
        self._eng_busy = ""
        self._sync_menu_switches()

    def _engine_flip_back(self, mode):
        """目标引擎起不来：把开关翻回去，别让界面骗人"""
        self._set_engine_flags(mode)
        self._paint_lamps_now()

    def on_engine_pick(self, target):
        """滑块拖到哪就切到哪：local / off / ollama。先翻转（立刻看到），再清内存显存"""
        if target == "off":
            self.on_engine_alloff()
            return
        cur = self._engine_now()
        if target == cur and cur != "off":
            self._paint_lamps_now()
            return
        self._eng_busy = target              # 菜单里那一条先写「起…」
        self._set_engine_flags(target)
        self._paint_lamps_now()                     # ← 手指一松就变样，不等加载
        if target == "ollama":
            self.toast("切到 OLLAMA：先收掉本地大脑、清显存，再起 ollama…", 3600)
        else:
            self.toast("切到本地大脑：先卸掉 ollama、清显存，再加载…", 3600)
        threading.Thread(target=lambda: self._switch_engine_work(target), daemon=True).start()
        self.refresh_lamps()

    def on_engine_alloff(self):
        """开关右键：两个本地模型都关掉，内存/显存全还"""
        self._eng_busy = "off"               # 菜单里写「关…」，清完再落成「关」
        self._set_engine_flags("off")
        self._paint_lamps_now()
        self.toast("本地模型全关：正在把内存、显存都清出来…", 3600)

        def work():
            try:
                n = stop_local_models(kill_all=True)
                self.sig_toast.emit("已全关（清了 %d 个进程），大模型不会再被强行拉起" % n)
            except Exception as e:
                self.sig_toast.emit("全关失败：%s" % e)
            finally:
                self.sig_eng_done.emit()

        threading.Thread(target=work, daemon=True).start()
        self.refresh_lamps()

    def _switch_engine_work(self, target):
        """真正干活的：两个本地模型同一时刻只准跑一个。
        切 ollama → 先 kill 自带大脑 + 释放显存 → 起 ollama serve → 预热模型
        切 local  → 先 ollama stop 卸模型 + 杀 ollama 进程 → 释放显存 → 起自带大脑"""
        try:
            if target == "ollama":
                try:
                    unload_ollama(wait_free=3)
                except Exception:
                    pass
                try:
                    ok, info = brain_health(0.8)
                    if ok and (info or {}).get("backend") != "ollama":
                        if port_alive(11434):
                            kill_port(11434)          # 11434 上是自带大脑，先把它请走
                except Exception:
                    pass
                kill_brain_only()
                if port_alive(11434):
                    kill_port(11434)
                release_gpu()
                time.sleep(0.8)
                ol = ollama_exe()
                if not ol:
                    self.sig_toast.emit("没装 ollama：先用自带大脑顶着（开关已切回本地）")
                    self.sig_engine_flip.emit("local")
                    return
                subprocess.Popen([ol, "serve"], cwd=str(Path(ol).parent), **_no_window())
                _STARTED["ollama"] = True
                for _ in range(30):
                    if port_alive(11434):
                        break
                    time.sleep(0.5)
                if not port_alive(11434):
                    self.sig_toast.emit("ollama 没起来（11434 没响应），看看是不是被拦了")
                    self.sig_engine_flip.emit("local")
                    return
                mdl = (self.cfg.get("ollama_model") or "qwen2.5:1.5b").strip()
                self.cfg["ollama_model"] = mdl
                save_cfg(self.cfg)
                ok = self._ollama_warmup(mdl)
                self.sig_toast.emit(("OLLAMA 就绪：%s 已在显存" % mdl) if ok
                                    else ("OLLAMA 起了，但 %s 没加载成（先 ollama pull %s）" % (mdl, mdl)))
            else:
                # 切回本地大脑
                try:
                    unload_ollama(wait_free=4)
                except Exception:
                    pass
                kill_image("ollama.exe")
                kill_image("ollama_llama_server.exe")
                kill_image("ollama_runner.exe")
                if port_alive(11434):
                    kill_port(11434)
                kill_brain_only()
                release_gpu()
                time.sleep(0.8)
                mdl = self.cfg.get("local_model", "qwen")
                ok, info = ensure_brain(mdl, wait=180, manual=True)
                self.sig_toast.emit(("本地大脑就绪：%s（%s）" % (mdl, (info or {}).get("device") or "cpu"))
                                    if ok else "本地大脑没起来，看看模型是不是没下全")
            self.sig_lamps.emit(self.lamp_states())
        except Exception as e:
            dbg("切引擎出错: %r" % (e,))
            self.sig_toast.emit("切引擎出错：%s" % e)
            self.sig_engine_flip.emit("local" if target == "ollama" else "ollama")
        finally:
            self.sig_eng_done.emit()          # 切完了：菜单里那条把「起…」换成真正的「开 / 关」

    def _shut_ollama(self):
        """第二个灯关掉时：先把 ollama 里的模型卸出显存，再停它的 serve"""
        try:
            unload_ollama(wait_free=4)
        except Exception:
            pass
        try:
            ok, info = brain_health(1.0)
            if ok and (info or {}).get("backend") == "ollama":
                kill_port(11434)
        except Exception:
            pass
        kill_image("ollama.exe")
        kill_image("ollama_llama_server.exe")
        kill_image("ollama_runner.exe")
        release_gpu()
        self.sig_toast.emit("ollama 已关，显存已释放")

    def _lamp_tick(self):
        """聊天窗开着的时候，隔一会儿体检一次通道（关着就不折腾）"""
        p = getattr(self, "chat_panel", None)
        if p is None or not p.isVisible():
            return
        # 一开聊天窗，就把它要用的本地模型先装进显存，别等你打完字才开始加载
        # 但开关是「关」的时候绝不拉起（用户关了就是关了，不许自己加载）
        if (not getattr(self, "_warm_boot", False)
                and self._engine_now() != "off"
                and (self.cfg.get("ai_mode") or "local") == "local"):
            self._warm_boot = True
            m = (self.cfg.get("ollama_model") or "").strip()
            if not m:
                m = self._ollama_standin()
            if m and not any((x.get("name") or x.get("model")) == m for x in ollama_ps()):
                self.warm_ollama_async(m, "开机就用它")
        if getattr(self, "_lamp_busy", False):
            return
        self._lamp_busy = True
        QTimer.singleShot(4000, lambda: setattr(self, "_lamp_busy", False))
        self.refresh_lamps()

    def use_ollama_model(self, name):
        """选 ollama 里的大模型；空串=改回桌宠自带大脑"""
        name = (name or "").strip()
        self.cfg["ollama_model"] = name
        save_cfg(self.cfg)
        if name:
            self.toast("本地大模型：%s\n右键 → 本地模型 → 重启本地模型 就换上" % name, 5000)
        else:
            self.toast("改回桌宠自带大脑（下次打开本地模型生效）", 4200)

    def set_local_model(self, key):
        """选本地大脑用哪个模型；服务开着就当场换，不用重启。
        key 可以是 qwen/ds/3b/7b，也可以是 models 下的目录名（14B 全量这类）。"""
        key = (key or "qwen").strip() or "qwen"
        self.cfg["local_model"] = key
        save_cfg(self.cfg)
        name = {"qwen": "Qwen2.5-1.5B-Instruct",
                "ds": "DeepSeek-R1-Distill-1.5B",
                "3b": "Qwen2.5-3B-Instruct",
                "7b": "DeepSeek-R1-Distill-7B"}.get(key, key)
        self.toast("本地大脑：换成 " + name + "…")

        def work():
            import urllib.request
            try:
                req = urllib.request.Request(
                    "http://127.0.0.1:11434/reload",
                    data=json.dumps({"model": key}).encode("utf-8"),
                    headers={"Content-Type": "application/json"})
                with urllib.request.urlopen(req, timeout=180) as r:
                    info = json.loads(r.read().decode("utf-8", "ignore"))
                self.sig_toast.emit("已切换：" + info.get("model", name))
            except Exception:
                self.sig_toast.emit("已记下 " + name + "，下次启动 AI 大脑时生效")
        threading.Thread(target=work, daemon=True).start()
        self.refresh_model_combo()

    def sync_brain_model(self):
        """已经在跑的大脑如果跟配置里的模型不是同一个，就当场换成配置里的那个"""
        want = self.cfg.get("local_model") or "qwen"
        folder = {"qwen": "qwen2.5-1.5b-instruct",
                  "ds": "deepseek-r1-distill-qwen-1.5b",
                  "3b": "qwen2.5-3b-instruct",
                  "7b": "deepseek-r1-distill-qwen-7b"}.get(want, want)
        ok, info = brain_health(1.5)
        if not ok:
            return
        if str(info.get("backend") or "") == "ollama":
            # ollama 的 /api/version 不报模型名，以前这里把 got 当空串，
            # 于是每次启动都判定"模型不对，换成配置的"，顺手把模型整个加载一遍。
            # 启动阶段最忌讳这个，直接跳过。
            dbg("brain: 11434 上是 ollama，跳过模型一致性检查（不加载模型）")
            return
        got = str(info.get("model") or "")
        if folder in got:
            dbg("brain: 模型一致 %s（%s）" % (got, info.get("device")))
            return
        dbg("brain: 配置要 %s，在跑的却是 %s，换成配置的" % (want, got))
        self.set_local_model(want)

    def toggle_copy_grab(self, checked):
        """读到拼音时，允许全选复制一次焦点输入框，把主人真正打的那行字抓过来"""
        self.cfg["ask_copy_grab"] = bool(checked)
        save_cfg(self.cfg)
        if checked:
            self.toast("开好了：按两下时如果只读到拼音，我会自动复制输入框里的原文")
        else:
            self.toast("关掉了：只读到拼音时就按读音猜，不再碰你的输入框")

    def toggle_mouth_mic(self, checked):
        """嘴型信号：麦克风（我说它就动）↔ 扬声器回环（电脑出声它才动）"""
        self.cfg["mouth_mic"] = bool(checked)
        save_cfg(self.cfg)
        self.restart_meter()
        if checked:
            self.toast("好了：我一说话，它的嘴就跟着动（听麦克风）")
        else:
            self.toast("改回听扬声器：电脑放声音时它才动嘴")

    def toggle_lip(self, on=None):
        """小键盘 0 / 菜单：开或关"对口型"。开着只听声音抬嘴，不存任何音频文件。"""
        if on is None:
            on = not bool(self.cfg.get("lip_on", False))
        on = bool(on)
        self.cfg["lip_on"] = on
        try:
            save_cfg(self.cfg)
        except Exception:
            pass
        if on:
            if not self.cfg.get("mouth_mic", True):
                self.toast("现在是「听扬声器」那条：要改成听麦克风，得在 config_girl.json 里把 mouth_mic 改回 true", 4600)
                return
            self.restart_meter()
            self.toast("对口型：开（只抬嘴，不录音、不存文件；再按小键盘 0 关）", 3200)
        else:
            old = getattr(self, "meter", None)
            self.meter = None
            if old is not None:
                try:
                    if isinstance(old, MicMeter):
                        old.quiet_until = float("inf")   # 先掐数据，再收流
                    old.running = False
                    old.join(1.2)
                except Exception:
                    pass
            self.toast("对口型：关（麦克风不再采集）", 2600)
        dbg("对口型 → %s" % ("开" if on else "关"))

    def restart_meter(self):
        old = getattr(self, "meter", None)
        if old is not None:
            try:
                old.running = False
                old.join(1.2)
            except Exception:
                pass
        try:
            self.meter = MicMeter() if self.cfg.get("mouth_mic", True) else LoopbackMeter()
            _lip = self.cfg.get("lip_on", False)
            if isinstance(self.meter, MicMeter) and not _lip:
                self.meter.quiet_until = float("inf")     # 口型没开：不启动采集
            if (not isinstance(self.meter, MicMeter)) or _lip:
                self.meter.start()
        except Exception as e:
            dbg("重置嘴型信号失败: %r" % (e,))
            self.meter = None

    def toggle_ime_letters(self, checked):
        self.cfg["ime_letters"] = bool(checked)
        save_cfg(self.cfg)
        if checked:
            self.setup_ime_watch()
            self.toast("飘字改用输入框里的真字（中文也能飘对）")
        else:
            self.stop_ime_watch()
            self.toast("飘字改回按键字母")

    def ask_by_typing(self, text):
        """句尾敲 \\ 或 、 或 | → 把刚打的这段字交给 AI，语音回答。
        主线程只负责挑好文本、清缓冲、提示，请求模型全在后台，界面不卡。"""
        text = (text or "").strip()
        self.type_buf = ""
        full = ""
        w = getattr(self, "watcher", None)
        if w is not None:
            try:
                full = getattr(w, "full", "") or ""
            except Exception:
                full = ""
        full = " ".join(full.replace("\n", " ").replace("\r", " ").split())[:400]
        # 输入框里的真全文最准（钩子攒的字会被空格/回车清掉，也捞不到输入法整句）
        if looks_pinyin(text) and full and not looks_pinyin(full):
            text = full                       # 缓冲里是拼音、输入框里已是真汉字：用真字
        elif len(full) >= max(2, len(text)) and len(full) <= 400:
            text = full
        dbg("ask_by_typing: 键盘=%r 输入框=%r" % (text[:30], full[:30]))
        text = text.strip(" \\/|｜、，。！？；：,.!?;:　")
        if len(text) < 2 and len(full) >= 2:
            text = full.strip(" \\/|｜、，。！？；：,.!?;:　")
        if looks_pinyin(text):
            # 拼音还没上屏：worker 里会再确认一次并给提示，这里先不打扰
            pass
        self.toast("嗯，我看看…" if len(text) >= 2 else "没看到字，去读剪贴板…")
        threading.Thread(target=self._ask_typing_worker, args=(text,), daemon=True).start()

    def _ask_typing_worker(self, text):
        """后台把这句话送出去。任何一步都不许静默：要有可见提示，出错也要说出来"""
        try:
            self._ask_typing_inner(text)
        except Exception as e:
            dbg("worker 异常: %r" % (e,))
            self.sig_toast.emit("我这边出错了：%s（详情见 %s）" % (e, DEBUG_LOG))

    def _ask_typing_inner(self, text):
        src = (text or "").strip()
        if len(src) < 2:                     # 没攒到按键：用复制好的那段
            clip = _clip_text_safe().strip()
            src = clip if 2 <= len(clip) <= 800 else ""
        src = " ".join(src.strip(" \t\r\n\\/|｜、，。！？；：,.!?;:").split())
        # 拼音/没字的时候，当场再读几次焦点输入框（输入法刚上屏的那一下常常读不到）
        if len(src) < 2 or looks_pinyin(src):
            dbg("worker: 缓存不够用(%r)，当场读输入框" % (src[:20],))
            best = ""
            for _i in range(3):
                live = " ".join(read_focus_text().replace("\n", " ").replace("\r", " ").split())[:400]
                live = live.strip(" \t\r\n\\/|｜、，。！？；：,.!?;:")
                dbg("worker: 第%d次读到 %r" % (_i + 1, live[:40]))
                if len(live) >= 2 and not looks_pinyin(live):
                    best = live
                    break                       # 拿到真汉字就别再读了
                if len(live) > len(best):
                    best = live                 # 只有拼音也留着，交给模型按读音理解
                time.sleep(0.12)
            if len(best) >= 2:
                src = best
        # UIA 读不到（微信/浏览器/游戏输入框常见）：直接全选复制一次，拿到主人真正打的那行字
        if looks_pinyin(src) and self.cfg.get("ask_copy_grab", True):
            got = " ".join(grab_focus_text_by_copy().replace("\n", " ").split())[:400]
            got = got.strip(" \t\r\n\\/|｜、，。！？；：,.!?;:")
            if len(got) >= 2 and not looks_pinyin(got):
                dbg("worker: 复制抓到输入框 %r" % (got[:40],))
                src = got
        # 还不行就看主人是不是刚把他打的字复制好了
        if looks_pinyin(src):
            clip = " ".join(_clip_text_safe().replace("\n", " ").split())[:800]
            clip = clip.strip(" \t\r\n\\/|｜、，。！？；：,.!?;:")
            if len(clip) >= 2 and not looks_pinyin(clip):
                dbg("worker: 用剪贴板里的字 %r" % (clip[:40],))
                src = clip
        if len(src) < 2:
            self.sig_toast.emit("没读到字：先把话打进输入框（或复制好），再按两下 \\ 这个键")
            return
        if looks_pinyin(src):
            # 拼音还没选字也照发：模型会按读音理解成中文再回答（不再直接拒绝）
            dbg("worker: 只拿到拼音，照发让模型按读音理解：%r" % (src[:40],))
            self.sig_toast.emit("读到的是拼音，我按读音理解一下…")
        # 先看 AI 大脑在不在：本地模式就等它就绪再问；云端模式顺手把它拉起来（不耽误这次回答）
        mode = self.cfg.get("ai_mode", "local")
        ok, info = brain_health(1.2)
        if not ok:
            dbg("worker: 本地大脑未运行（mode=%s）" % mode)
            now = time.time()
            quiet = (now - getattr(self, "_brain_told", 0.0)) > 90
            if mode == "local":
                self.sig_toast.emit("正在打开大模型…（首次约 10～20 秒）")
                if quiet:
                    self._brain_told = now
                    self.sig_say.emit("正在打开大模型，稍等我一下下")
                # 加载期间每 7 秒冒一句，别让人以为死机
                stop = threading.Event()

                def heartbeat():
                    t0 = time.time()
                    while not stop.wait(7):
                        self.sig_toast.emit("大模型还在加载…（%d 秒）" % int(time.time() - t0 + 7))
                threading.Thread(target=heartbeat, daemon=True).start()
                try:
                    ok, info = ensure_brain(self.cfg.get("local_model", "qwen"), wait=30)
                finally:
                    stop.set()
                if ok:
                    self.sig_toast.emit("大模型好了（%s / %s），我看看…"
                                        % (info.get("model"), info.get("device")))
                else:
                    self.sig_toast.emit("大模型现在不能用，先用云端回答你")
                    if quiet:
                        self.sig_say.emit("大模型现在用不了，我先用云端的脑子回答你")
            else:
                start_brain(self.cfg.get("local_model", "qwen"))   # 后台起，不阻塞
                self.sig_toast.emit("正在后台打开大模型（这次先用云端答）")
            self._brain_told = time.time()
        else:
            dbg("worker: 本地大脑在线 model=%s device=%s" % (info.get("model"), info.get("device")))
        dbg("worker: 交给模型 %r" % (src[:40],))
        self.sig_toast.emit("它读到：" + src[:60])
        self.chat_send(src)

    def on_clip_changed(self):
        """剪贴板变了：不是界面语言就自带翻译。任何异常都不许影响主循环。"""
        try:
            if self.preview or not self.cfg.get("clip_on"):
                return                    # 总闸关着：剪贴板一个字都不读（物理隔绝）
            if not self.cfg.get("clip_trans", True):
                return
            if getattr(self, "_sel_guard", False):
                return                    # 这一条是"划词"自己按 Ctrl+C 取的，交给划词那条路处理
            now = time.time()
            if now - getattr(self, "_clip_t", 0.0) < 0.4:
                return
            self._clip_t = now
            text = (_clip_text_safe() or "").strip()
            if len(text) < 2:
                return
            if len(text) > int(self.cfg.get("clip_trans_max", 1500) or 1500):
                return
            if text == getattr(self, "_last_clip", ""):
                return
            src = _lang_of_text(text)
            tgt = lang_get()
            if not src:
                return                    # 认不出语种：不打扰
            self._last_clip = text
            if src == tgt:
                # 跟界面同一个语言：先念一遍，再原样发给 AI 让它接着答
                if not self.cfg.get("clip_same_ask", True):
                    return
                mx = int(self.cfg.get("clip_same_max", 300) or 300)
                if len(text) > mx:
                    dbg("剪贴板同语种但太长（%d 字 > %d），不念不问" % (len(text), mx))
                    return
                dbg("剪贴板同语种：先念再问（%d 字）" % len(text))
                self._clip_read_then_ask(text)
                return
            dbg("剪贴板外语：%s → %s（%d 字）" % (src, tgt, len(text)))
            self.translate_clip(text, tgt)
        except Exception as e:
            dbg("剪贴板翻译出错：%r" % (e,))

    def _clip_read_then_ask(self, text):
        """同语种：念一遍剪贴板里的字，念出口的同时立刻把这句发给 AI"""
        try:
            self._clip_save(text)           # 总闸开着才落 txt
            self.speak(text)
            self.sig_toast.emit("念出来，同时问它：%s" % text[:40])
            # 不等念完：张嘴就把这句丢给 AI，回答在后面接上
            QTimer.singleShot(0, lambda: self.chat_send(text))
        except Exception as e:
            dbg("念了再问出错：%r" % (e,))

    def toggle_clip_same_ask(self, checked):
        if checked and not self.cfg.get("clip_on"):
            self.toast("先打开 AI剪切板 总闸，再给这一条打钩", 3500)
            return
        self.cfg["clip_same_ask"] = bool(checked)
        save_cfg(self.cfg)
        self.toast("剪贴板同语种：念出来就发给 AI" if checked else "剪贴板同语种：只念不问")

    def translate_clip(self, text=None, tgt=None):
        """把剪贴板（或指定文本）翻成界面语言。默认不弹窗，翻完直接念出来"""
        if not self.cfg.get("clip_on"):
            self.toast("AI剪切板关着：先到「AI 对话」里把它打开，再给翻译打钩", 4000)
            return
        text = text if text is not None else (_clip_text_safe() or "").strip()
        if len(text) < 2:
            self.toast("剪贴板里没有可翻的文字")
            return
        tgt = tgt or lang_get()
        if self.cfg.get("trans_speak_only", True):
            self.sig_toast.emit("翻一下这句%s…" % TRANS_LANG_NAME.get(_lang_of_text(text), "外文"))
            threading.Thread(target=self._trans_speak_worker, args=(text, tgt), daemon=True).start()
            return
        if self.trans_win is None:
            self.trans_win = TransWin(self)
            self.trans_win.setStyleSheet(self.styleSheet() if self.styleSheet() else "")
        self.trans_win.show_text(text, tgt)
        self.sig_toast.emit("翻一下剪贴板里的%s…" % TRANS_LANG_NAME.get(_lang_of_text(text), "外文"))

    def _trans_speak_worker(self, text, tgt):
        """不弹窗：翻完直接在后台念出来"""
        try:
            name = TRANS_LANG_NAME.get(tgt, "简体中文")
            prompt = ("你是翻译。把用户给的这段文字翻译成自然的%s。"
                      "只输出译文本身，不要解释、不要加引号、不要写“译文：”这类前缀。"
                      "译文要口语、能直接念出来，别带 Markdown 符号。" % name)
            ok, res = self.ai_ask(
                [{"role": "system", "content": prompt},
                 {"role": "user", "content": text[:4000]}], 1200, 0.2, 120)
            out = (res or "").strip()
            if not ok or not out:
                self.sig_toast.emit("没翻出来：%s" % (out or "模型没有返回内容"))
                return
            out = out.replace("**", "").replace("`", "")
            self._clip_save(text, out)      # 总闸开着才落 txt，右半边打开的就是这个目录
            self.sig_toast.emit("译文：%s" % out[:60])
            head = TRANS_PREFIX.get(tgt, TRANS_PREFIX["zh"])
            self.speak(head + out)
        except Exception as e:
            dbg("念译文出错：%r" % (e,))
            self.sig_toast.emit("念译文出错：%s" % (e,))

    def toggle_trans_speak(self, checked):
        self.cfg["trans_speak_only"] = bool(checked)
        save_cfg(self.cfg)
        self.toast("翻译结果：直接念出来" if checked else "翻译结果：弹小窗显示")

    def toggle_clip_trans(self, checked):
        if checked and not self.cfg.get("clip_on"):
            self.toast("先打开 AI剪切板 总闸，再给这一条打钩", 3500)
            return
        self.cfg["clip_trans"] = bool(checked)
        save_cfg(self.cfg)
        self.toast("剪贴板外语自动翻译：%s" % ("开" if checked else "关"))

    # ---------------- 划词翻译：选中文字停 1 秒，自动翻 ---------------- #
    def setup_sel(self):
        """装鼠标钩子：拖选完 → 等 1 秒（期间又动就重新计时）→ 自己按 Ctrl+C 取选中文字"""
        if getattr(self, "_sel_timer", None) is not None:
            if getattr(self, "_sel_hook", None) is None and not self.preview \
                    and self.cfg.get("select_trans", True):
                self._sel_try_hook()
            return
        self._sel_timer = QTimer(self)
        self._sel_timer.setSingleShot(True)
        self._sel_timer.setInterval(1000)
        self._sel_timer.timeout.connect(self._sel_fire)
        self._sel_guard = False
        self._sel_hook = None
        if self.preview or not self.cfg.get("select_trans", True):
            return
        self._sel_try_hook()

    def _sel_try_hook(self):
        """全局鼠标钩子已取消。

        低层鼠标钩子（WH_MOUSE_LL）会把全系统每一次鼠标移动都先送进本进程的
        Python 回调，主线程一忙光标就发飘（CPU 反而很低）。为了不拖慢整机鼠标，
        这里直接不装：划词自动翻译不再自动触发，其它功能不受影响。
        """
        self._sel_hook = None
        dbg("划词翻译：全局鼠标钩子已取消（不拖慢鼠标），不再自动触发")

    def _own_window_under_cursor(self):
        """光标是不是落在自己的窗口上（在桌宠/聊天窗/翻译窗上划，别翻）"""
        try:
            p = QCursor.pos()
            for w in QApplication.topLevelWidgets():
                if w.isVisible() and w.geometry().contains(p):
                    return True
        except Exception:
            pass
        return False

    def on_sel_drag(self):
        try:
            if self.preview or not self.cfg.get("select_trans", True):
                return
            if getattr(self, "_sel_guard", False):
                return
            if self._own_window_under_cursor():
                return
            # 每次划完都重新计时：连续划就等最后一下停下来再翻
            if getattr(self, "_sel_timer", None) is not None:
                self._sel_timer.start()
        except Exception as e:
            dbg("划词计时出错：%r" % (e,))

    def _sel_fire(self):
        """停稳 1 秒：复制选中文字，不是界面语言就送去翻译"""
        try:
            if self.preview or not self.cfg.get("select_trans", True):
                return
            if self._own_window_under_cursor():
                return
            old = _clip_text_safe() or ""
            self._sel_guard = True
            try:
                u = ctypes.windll.user32
                VK_CTRL, VK_C = 0x11, 0x43
                u.keybd_event(VK_CTRL, 0, 0, 0)
                u.keybd_event(VK_C, 0, 0, 0)
                u.keybd_event(VK_C, 0, 2, 0)
                u.keybd_event(VK_CTRL, 0, 2, 0)
            except Exception as e:
                dbg("划词复制失败：%r" % (e,))
                self._sel_guard = False
                return
            QTimer.singleShot(180, lambda: self._sel_check(old))
        except Exception as e:
            self._sel_guard = False
            dbg("划词出错：%r" % (e,))

    def _sel_check(self, old):
        try:
            text = (_clip_text_safe() or "").strip()
            if len(text) < 2 or text == old:
                return                     # 没选中东西（只是点了一下）
            mx = int(self.cfg.get("clip_trans_max", 1500) or 1500)
            if len(text) > mx:
                return
            src = _lang_of_text(text)
            tgt = lang_get()
            if not src or src == tgt:
                return                     # 本来就是界面语言：不打扰
            self._last_clip = text
            dbg("划词外语：%s → %s（%d 字）" % (src, tgt, len(text)))
            self.translate_clip(text, tgt)
        except Exception as e:
            dbg("划词判定出错：%r" % (e,))
        finally:
            QTimer.singleShot(600, self._sel_release)

    def _sel_release(self):
        self._sel_guard = False

    def toggle_sel_trans(self, checked):
        if checked and not self.cfg.get("clip_on"):
            self.toast("先打开 AI剪切板 总闸，再给这一条打钩", 3500)
            return
        self.cfg["select_trans"] = bool(checked)
        save_cfg(self.cfg)
        if checked and getattr(self, "_sel_hook", None) is None:
            self.setup_sel()
        self.toast("划词翻译（停 1 秒自动翻）：%s" % ("开" if checked else "关"))

    def toggle_bubble(self, checked):
        self.cfg["bubble_on"] = bool(checked)
        self.bubble_on = bool(checked)
        save_cfg(self.cfg)
        if not checked and self.bubble is not None:
            self.bubble.hide()

    # ---------------- 聊天软件助手（微信 / QQ …） ---------------- #
    def chat_app_name(self):
        """现在盯的软件叫什么（自动模式就把识别结果说出来）"""
        key = self.cfg.get("chat_app", "auto") or "auto"
        if key in ("auto", "", None):
            key = getattr(self, "_chat_app_now", "") or ""
            if not key:
                try:
                    import chat_helper as ch
                    key = ch.detect_app()
                except Exception:
                    key = ""
            return CHAT_APPS.get(key, "聊天软件")
        return CHAT_APPS.get(key, "聊天软件")

    def chat_target(self):
        """当前盯着的那个窗口（没有就 None）。chat_app=auto 时自动认前台是哪个聊天软件"""
        import chat_helper as ch
        app = self.cfg.get("chat_app", "auto") or "auto"
        if app in ("auto", "", None):
            win = ch.auto_window()
            self._chat_app_now = (win or {}).get("app", "")
            return win
        self._chat_app_now = app
        return ch.main_window(app)

    def _open_chat_settings(self, root=None):
        """点（或停住）「聊天助手」右半边：先把一级菜单收掉，再把设置菜单按在原位弹出来。

        设置菜单是单独建的 QMenu（不挂在右键菜单里），这里直接 exec 它；
        出错要 toast 出来，别静悄悄什么都不发生（之前「打不开」就是被静默吞了）。
        """
        sm = getattr(self, "_chat_menu", None)
        if sm is None or self.chat_sw is None:
            dbg("聊天助手入口：菜单还没建（chat_sw=%r menu=%r）" % (self.chat_sw, sm))
            self.toast("聊天助手设置菜单没建起来，右键重新开一次菜单", 3500)
            return
        try:
            if sm.isVisible():
                dbg("聊天助手入口：设置菜单已经开着，忽略这次")
                return
        except Exception:
            self._chat_menu = None
            self.toast("聊天助手设置菜单失效了，右键重新开一次菜单", 3500)
            return
        try:
            pos = self.chat_sw.mapToGlobal(self.chat_sw.rect().bottomRight())
        except Exception:
            pos = QCursor.pos()
        root = root if root is not None else getattr(self, "_root_menu", None)

        def _go():
            try:
                dbg("聊天助手入口：准备弹出 @%s（root=%r 开着=%s）"
                    % (pos, root, bool(self.cfg.get("chat_watch_on"))))
                self._localize_menu(sm)          # 设置菜单也要跟着语言走（它不在右键菜单树里）
                _on = bool(self.cfg.get("chat_watch_on"))
                _hint = getattr(self, "_chat_hint", None)
                if _hint is not None:
                    _hint.setVisible(not _on)
                if not _on:
                    for _a in sm.actions():
                        if not _a.isSeparator():
                            _a.setEnabled(False)     # 总闸关着：能看不能点
                else:
                    # 上次关着打开过一次，里面全被禁用了；这次开着进来要重新亮起来
                    for _a in sm.actions():
                        if not _a.isSeparator():
                            _a.setEnabled(True)
                    if _hint is not None:
                        _hint.setEnabled(False)
                # 桌宠本体是置顶窗口：菜单要是不够「上层」，就会被压在人物底下，
                # 看着像没弹出来、点也点不到。先给它抬到置顶层。
                try:
                    sm.setWindowFlag(Qt.WindowStaysOnTopHint, True)
                except Exception:
                    pass
                sm.adjustSize()
                _g = (sm.screen() or QApplication.primaryScreen()).availableGeometry()
                _w, _h = sm.width(), sm.height()
                _x = min(pos.x(), _g.right() - _w - 6)
                _y = min(pos.y(), _g.bottom() - _h - 6)
                _x = max(_g.left() + 6, _x)
                _y = max(_g.top() + 6, _y)
                try:
                    # 再躲开桌宠本人：蹲在屏幕右边时，菜单正好压在人物身上
                    if QRect(_x, _y, _w, _h).intersects(self.frameGeometry()):
                        _x = max(_g.left() + 6, self.frameGeometry().left() - _w - 12)
                except Exception:
                    pass
                sm.popup(QPoint(_x, _y))
                sm.fit_on_screen()                   # 桌宠蹲屏幕右边时，别让菜单后半截跑出屏幕
                sm.raise_()
                sm.activateWindow()
                dbg("聊天助手设置已弹出 @%s -> %s" % (pos, sm.pos()))
            except Exception as e:
                dbg("聊天助手设置弹不出来：%r" % (e,))
                self.toast("聊天助手设置弹不出来：%r" % (e,), 4000)

        try:
            if root is not None:
                root.close()
        except Exception:
            pass
        QTimer.singleShot(150, _go)

    def _open_chat_settings_safe(self):
        """给信号用：任何异常都 toast 出来，绝不静默失败（「打不开」就是这么来的）"""
        try:
            self._open_chat_settings()
        except Exception as e:
            dbg("聊天助手入口异常：%r" % (e,))
            self.toast("聊天助手入口异常：%r" % (e,), 4000)

    def _chat_settings_all_off(self):
        """一级开关一关，里面也全关：自动回复 / 署名 / 识别框 / 气泡这些一并归零。

        「盯哪个软件」「回复后收窗时间」属于选项不是开关，保留不动，下次打开不用重设。
        """
        keys = ("chat_auto", "chat_declare", "chat_sign", "chat_box_show", "bubble_on")
        hit = [k for k in keys if self.cfg.get(k)]
        if not hit:
            return False
        for k in hit:
            self.cfg[k] = False
        save_cfg(self.cfg)
        return True

    # ---------------- AI剪切板（总闸 + 存稿目录） ---------------- #
    def clip_dir(self):
        """AI剪切板的存稿目录：程序目录下的「AI剪切板\\」，一天一个 txt"""
        d = Path(BASE) / "AI剪切板"
        try:
            d.mkdir(parents=True, exist_ok=True)
        except Exception as e:
            dbg("建 AI剪切板 目录失败：%r" % (e,))
        return str(d)

    def open_clip_dir(self):
        """点右半边：打开存稿目录（没有就先建出来）"""
        d = self.clip_dir()
        try:
            os.startfile(d)
            self.toast("AI剪切板 目录：%s" % d, 4000)
        except Exception as e:
            self.toast("打不开目录：%r" % (e,), 4000)

    def _clip_save(self, text, out=""):
        """总闸开着就把这一条落成 txt（原文 + 译文），关着一个字都不写"""
        if not self.cfg.get("clip_on"):
            return
        try:
            path = os.path.join(self.clip_dir(), "AI剪切板_%s.txt" % time.strftime("%Y-%m-%d"))
            with open(path, "a", encoding="utf-8") as f:
                f.write("[%s]\n原文：%s\n" % (time.strftime("%H:%M:%S"), text))
                if out:
                    f.write("译文：%s\n" % out)
                f.write("\n")
        except Exception as e:
            dbg("存 AI剪切板 失败：%r" % (e,))

    def toggle_clip_on(self, checked):
        """AI剪切板总闸：关＝物理隔绝（剪贴板一概不读），并把下面几个功能打回未勾选"""
        self.cfg["clip_on"] = bool(checked)
        if not checked:
            # 关就全关：下次要用得先开总闸，再自己重新打钩
            for k in ("clip_trans", "select_trans", "clip_same_ask"):
                self.cfg[k] = False
        save_cfg(self.cfg)
        if checked:
            self.toast("AI剪切板已打开：下面的翻译 / 划词 / 念出来，要再各自打钩才生效", 4500)
        else:
            self.toast("AI剪切板已关：剪贴板一个字都不读了，翻译 / 划词 / 同语种全停", 4500)

    def toggle_chat_watch(self, checked):
        self.cfg["chat_watch_on"] = bool(checked)
        save_cfg(self.cfg)
        if checked:
            win = self.chat_target()
            if not win:
                # 找不到窗口不再偷偷弹回关（用户看着就是「点了没亮」）：
                # 开关就留在开着，等聊天软件一开自己接上去。
                self.toast("聊天软件还没开（微信/QQ/Telegram/WhatsApp）：开起来我就自动开始盯（先别最小化）", 5000)
                self._chat_wait_for_win()
            else:
                self.toast(f"开始盯着「{self.chat_app_name()}」窗口（默认先给你确认）")
                self.chat_seen = set()
                self.chat_tick()
        else:
            t = getattr(self, "_chat_wait_tm", None)
            if t is not None and t.isActive():
                t.stop()
            # 关 = 全关（用户要求）：设置里那些功能项也一起归零，右半边也进不去了
            if self._chat_settings_all_off():
                self.toast("已停止盯聊天窗口：自动回复 / 署名 / 识别框 / 气泡也一起关了")
            else:
                self.toast("已停止盯聊天窗口")

    def _chat_wait_for_win(self):
        """开关开着但还没找到窗口：每 3 秒看一眼，微信/QQ 一起来就自动接上"""
        t = getattr(self, "_chat_wait_tm", None)
        if t is None:
            t = QTimer(self)
            t.setInterval(3000)
            t.timeout.connect(self._chat_wait_tick)
            self._chat_wait_tm = t
        if not t.isActive():
            t.start()

    def _chat_wait_tick(self):
        t = getattr(self, "_chat_wait_tm", None)
        if not self.cfg.get("chat_watch_on"):
            if t is not None:
                t.stop()
            return
        win = None
        try:
            win = self.chat_target()
        except Exception:
            win = None
        if not win:
            return
        if t is not None:
            t.stop()
        dbg("聊天助手：等到窗口了（%s）" % (win.get("app") or ""))
        try:
            self.chat_sw.set_on(True)
        except Exception:
            pass
        self.toast(f"找到「{self.chat_app_name()}」了，开始盯", 3500)
        self.chat_seen = set()
        self.chat_tick()

    def _prime_chat_seen(self):
        """开机/开盯先认一遍屏幕上的旧消息，别把历史消息当成新消息自动回出去"""
        def work():
            try:
                import chat_helper as ch
                win = self.chat_target()
                if not win:
                    self.sig_toast.emit("聊天助手：没找到聊天窗口（打开微信/QQ/Telegram/WhatsApp 再试）")
                    return
                area, custom = self._chat_area_now(win)
                if not area:
                    return
                img = self._chat_grab(win, area, custom)
                if img is None:
                    return
                lines = [t for t in self._ocr_lines(img) if chat_line_ok(t)]
                for t in lines:
                    self.chat_seen.add(norm_key(t))
                if lines:
                    self._chat_last_key = norm_key(lines[-1].strip())
                # 同一批行也当基线：以后条数变多/最后一句变了才算新消息
                rows = self._ocr_rows(img)
                wr = win["rect"]
                base = []
                for _cy, cx, t in rows:
                    if not chat_line_ok(t):
                        continue
                    rel_win = (area[0] + float(cx) - wr[0]) / float(max(1, wr[2]))
                    rel_box = float(cx) / float(max(1.0, area[2]))
                    if rel_win <= 0.55 and rel_box <= 0.62:
                        base.append(t.strip())
                self._chat_prev_rows = tuple(base)
                self._chat_primed = True      # 旧消息已经看在眼里，第一轮不回复
                self._chat_skip_once = True    # 紧接着那一轮只对基线，不算新消息
                dbg("prime: 盯 %s，历史 %d 行" % (self.chat_app_name(), len(lines)))
                self.sig_toast.emit("聊天助手就位：盯「%s」，历史 %d 行已记下，新消息会自动回"
                                    % (self.chat_app_name(), len(lines)))
            except Exception as e:
                dbg("预热聊天窗口失败: %r" % (e,))

        threading.Thread(target=work, daemon=True).start()

    def _chat_box_rect(self, win):
        """识别框的屏幕坐标：优先按"相对窗口的比例"算（窗口挪了/放大了框会跟着走）"""
        rel = self.cfg.get("chat_box_rel")
        if rel and win and len(rel) == 4:
            try:
                r = win["rect"]
                x = int(r[0] + float(rel[0]) * r[2])
                y = int(r[1] + float(rel[1]) * r[3])
                w = max(60, int(float(rel[2]) * r[2]))
                h = max(60, int(float(rel[3]) * r[3]))
                return [x, y, w, h]
            except Exception:
                pass
        box = self.cfg.get("chat_box")
        if box and len(box) == 4:
            try:
                return [int(v) for v in box]
            except Exception:
                pass
        return None

    @staticmethod
    def _runs(mask):
        """一串 True/False 里挑出连续 True 的区间 [(起, 止), …]"""
        out, start = [], None
        for i, v in enumerate(mask):
            if v and start is None:
                start = i
            elif not v and start is not None:
                out.append((start, i))
                start = None
        if start is not None:
            out.append((start, len(mask)))
        return out

    def _detect_text_box(self, img):
        """看截图自己找"消息文字在哪一块"——不靠固定比例，换窗口/换软件都能对上"""
        if img is None or np is None:
            return None
        try:
            h, w = img.shape[:2]
            if h < 90 or w < 90:
                return None
            b = img[:, :, 0].astype(np.float32)
            g = img[:, :, 1].astype(np.float32)
            r = img[:, :, 2].astype(np.float32)
            gray = b * 0.114 + g * 0.587 + r * 0.299
            edge = np.concatenate([gray[:5].ravel(), gray[-5:].ravel(),
                                   gray[:, :5].ravel(), gray[:, -5:].ravel()])
            bg = float(np.median(edge))
            fg = np.abs(gray - bg) > 30            # 和背景色不一样的都算内容
            y0, y1 = int(h * 0.06), int(h * 0.80)  # 掐掉标题栏和底部输入框
            band = fg[y0:y1, :]
            col_on = band.sum(axis=0) > max(2, int((y1 - y0) * 0.01))
            segs = self._runs(col_on)
            if not segs:
                return None
            merged = []
            for a, b2 in segs:                     # 太碎的间隔并起来
                if merged and a - merged[-1][1] <= int(w * 0.05):
                    merged[-1] = (merged[-1][0], b2)
                else:
                    merged.append((a, b2))
            merged = [s for s in merged if s[1] - s[0] > int(w * 0.03)]
            if not merged:
                return None
            # 贴着窗口左边、又不太宽、而且从上到下都密密麻麻的那一溜＝左侧会话列表
            def _cover(seg):
                x0, x1 = seg
                sub = fg[y0:y1, x0:x1]
                hit = (sub.sum(axis=1) > max(1, int((x1 - x0) * 0.02)))
                return float(hit.mean()) if len(hit) else 0.0
            if (merged and merged[0][0] < w * 0.05
                    and (merged[0][1] - merged[0][0]) < w * 0.35
                    and _cover(merged[0]) > 0.6):
                merged = merged[1:]
            if not merged:
                return None
            # 剩下的整体外框：左边对方的气泡、右边自己的气泡都要框进来
            a = min(s[0] for s in merged)
            b2 = max(s[1] for s in merged)
            # 不再按"首末有内容的行"往上裁：那样会把最上面那条消息裁掉、看不到对方新话
            pad = 12
            x = max(0, a - pad)
            y = max(0, y0 - pad)
            return [x, y, min(w, b2 + pad) - x, min(h, y1 + pad) - y]
        except Exception as e:
            dbg("识别聊天框失败: %r" % (e,))
            return None

    def _chat_text_box(self, win):
        """截整窗 + 图像分析 → 消息区屏幕坐标（1.5 秒缓存，避免抖动）"""
        if not win or np is None:
            return None
        now = time.time()
        cache = getattr(self, "_txt_box_cache", None)
        if cache and now - cache[0] < 1.5 and cache[1] == win.get("hwnd"):
            return cache[2]
        img = self._grab_window(win["hwnd"], win["rect"], win["rect"])
        box = self._detect_text_box(img)
        screen = None
        if box:
            r = win["rect"]
            screen = [r[0] + box[0], r[1] + box[1], box[2], box[3]]
            prev = getattr(self, "_txt_box_last", None)
            if prev and all(abs(prev[i] - screen[i]) < 25 for i in range(4)):
                screen = prev                       # 小抖动就沿用，别让框乱跳
        self._txt_box_last = screen
        self._txt_box_cache = (now, win.get("hwnd"), screen)
        return screen

    def _chat_area_now(self, win):
        """要识别的区域（屏幕坐标）：手动框过就用手动的，否则看截图自动找消息区"""
        box = self._chat_box_rect(win)
        if box and box[2] > 60 and box[3] > 60:
            return tuple(box), True
        if win:
            auto = self._chat_text_box(win)
            if auto and auto[2] > 80 and auto[3] > 50:
                return tuple(auto), True
        import chat_helper as ch
        return ch.chat_area(win["hwnd"], win["rect"], win.get("app") or ""), False

    def _chat_grab(self, win, area, custom):
        """截识别区域：框在聊天窗口里就走 PrintWindow（被挡住也能读），否则直接抓屏"""
        if custom:
            r = win["rect"]
            inside = (area[0] >= r[0] - 6 and area[1] >= r[1] - 6
                      and area[0] + area[2] <= r[0] + r[2] + 6
                      and area[1] + area[3] <= r[1] + r[3] + 6)
            if inside:
                return self._grab_window(win["hwnd"], r, area)
            return self._grab_rect(area)
        return self._grab_window(win["hwnd"], win["rect"], area)

    def chat_box_view(self):
        v = getattr(self, "_box_view", None)
        if v is None:
            v = self._box_view = ChatBoxView()
        return v

    def apply_chat_box(self):
        """按配置显示/隐藏那个高亮识别框（比例框会按当前聊天窗口现算位置）"""
        try:
            if not self.cfg.get("chat_box_show", True):
                self.chat_box_view().set_box(None)
                return
            win = self.chat_target()
            if not win:
                self.chat_box_view().set_box(None)
                return
            box, _ = self._chat_area_now(win)
            self.chat_box_view().set_box(list(box) if box else None)
        except Exception as e:
            dbg("显示识别框失败: %r" % (e,))

    def toggle_chat_box_show(self, checked):
        self.cfg["chat_box_show"] = bool(checked)
        save_cfg(self.cfg)
        self.apply_chat_box()
        self.toast("识别框已显示" if checked else "识别框已隐藏（照样在识别）")

    def clear_chat_box(self):
        self.cfg["chat_box"] = None
        self.cfg["chat_box_rel"] = None
        save_cfg(self.cfg)
        self._txt_box_cache = None
        self.apply_chat_box()
        self.toast("已取消手框：改回看截图自动找聊天区")

    def pick_chat_box(self):
        """拖一个框：以后只识别这块里的聊天"""
        self.toast("拖一个框住聊天内容（别框输入框和左侧联系人），Esc 取消", 3500)
        QTimer.singleShot(260, self._open_chat_picker)

    def _open_chat_picker(self):
        dlg = RegionPicker()
        dlg.show()
        dlg.activateWindow()
        dlg.raise_()
        self._picker = dlg
        QTimer.singleShot(300, lambda: self._wait_chat_picker(dlg))

    def _wait_chat_picker(self, dlg, i=0):
        if dlg.isVisible():
            if i < 600:
                QTimer.singleShot(100, lambda: self._wait_chat_picker(dlg, i + 1))
            return
        r = getattr(dlg, "rect_global", None)
        if r:
            try:  # 拖框拿到的是逻辑像素，统一换算成物理像素（跟 Win32 窗口坐标一致）
                d = float(QGuiApplication.primaryScreen().devicePixelRatio() or 1.0)
                r = [int(r[0] * d), int(r[1] * d), int(r[2] * d), int(r[3] * d)]
            except Exception:
                r = [int(v) for v in r]
            self.cfg["chat_box"] = r
            self.cfg["chat_box_show"] = True
            self.cfg["chat_watch_on"] = True
            try:
                win = self.chat_target()
                if win:
                    wx, wy, ww, wh = win["rect"]
                    if ww > 100 and wh > 100:
                        self.cfg["chat_box_rel"] = [round((r[0] - wx) / ww, 4),
                                                    round((r[1] - wy) / wh, 4),
                                                    round(r[2] / ww, 4),
                                                    round(r[3] / wh, 4)]
            except Exception:
                pass
            save_cfg(self.cfg)
            self.apply_chat_box()
            self._chat_primed = False          # 换了区域，重新认一遍旧消息
            self._chat_last_key = ""
            QTimer.singleShot(600, self._prime_chat_seen)
            self.toast(f"识别框已记下 {r[2]}×{r[3]}，以后只看这块、只回左边对方的字", 4000)
        else:
            self.toast("没框，还是按窗口比例自动算区域")

    def chat_tick(self):
        if not self.cfg.get("chat_watch_on"):
            return
        now = time.time()
        if now - getattr(self, "_box_move_at", 0) > 1.6:
            self._box_move_at = now
            try:
                v = getattr(self, "_box_view", None)
                if v is not None and v.isVisible():
                    win = self.chat_target()
                    box, _ = self._chat_area_now(win) if win else (None, False)
                    if box:
                        want = [int(box[0]), int(box[1]), int(box[2]), int(box[3])]
                        if want != list(v._box or []):
                            v.set_box(want)   # 消息区变了/窗口挪了，高亮框跟着走
            except Exception:
                pass
        if now - getattr(self, "_chat_shot_at", 0) < float(self.cfg.get("chat_interval", 1.2) or 1.2):
            return
        if self.ai_busy and now - getattr(self, "_ai_busy_at", now) > 75:
            self.ai_busy = False        # 上一句的线程要是崩了，别把扫描一起卡死
            self._chat_thinking(False)
            dbg("chat: 顺手清掉卡住的 ai_busy")
        if getattr(self, "_chat_busy", False) or self.ai_busy:
            return
        self._chat_shot_at = now
        self._chat_busy = True

        def work():
            try:
                self._chat_scan_once()
            finally:
                self._chat_busy = False

        threading.Thread(target=work, daemon=True).start()

    @staticmethod
    def _same_line(a, b):
        """OCR 同一行每次读出来会有一两个字不一样，别当成新消息"""
        if a == b:
            return True
        try:
            import difflib
            return difflib.SequenceMatcher(None, a[:30], b[:30]).ratio() > 0.82
        except Exception:
            return False

    def _chat_scan_once(self):
        import chat_helper as ch
        win = self.chat_target()
        if not win:
            return
        area, custom = self._chat_area_now(win)
        if not area:
            return
        img = self._chat_grab(win, area, custom)
        if img is None:
            return
        wr = win["rect"]
        wx, ww = float(wr[0]), float(max(1, wr[2]))
        ax = float(area[0])
        aw = float(max(1.0, area[2]))
        rows = [(cy, cx, l, r, t) for cy, cx, l, r, t in self._ocr_rows2(img) if chat_line_ok(t)]
        # 只看对方说的：气泡左边缘紧贴左边、右边缘不越到右边（自己的气泡右边缘一定贴右）
        left = []
        for _cy, _cx, l, rr, t in rows:
            rel_win = (ax + float(l) - wx) / ww
            lw = float(l) / aw
            rw = float(rr) / aw
            if rel_win <= 0.55 and lw <= 0.34 and rw <= 0.78 and not self._is_my_line(t):
                left.append(t.strip())
        if not left:
            return
        last = left[-1]
        if len(last) < 2:
            return
        prev_rows = getattr(self, "_chat_prev_rows", None)
        self._chat_prev_rows = tuple(left)
        key = norm_key(last)
        if not getattr(self, "_chat_primed", False):
            self._chat_primed = True    # 第一眼只看不动手，免得把旧消息当新消息回
            self._chat_last_key = key
            self.sig_toast.emit("聊天助手就位：等朋友发新消息就自动回")
            return
        if prev_rows is None:
            return
        if getattr(self, "_chat_skip_once", False):
            self._chat_skip_once = False   # 刚开机/刚换框，这一轮只当基线，别回旧消息
            self._chat_last_key = key
            return
        # 判断"有没有新消息"：气泡条数变多，或最后一句换了，都算
        # （同一个"你好"连发几条时，靠条数变多来看出来）
        grew = len(left) > len(prev_rows)
        changed = not self._same_line(last, prev_rows[-1])
        if not grew and not changed:
            return
        if key == getattr(self, "_chat_last_key", "") and not grew:
            return                      # 同一句话、条数也没变 = 没有新消息
        self._chat_last_key = key
        self.sig_toast.emit("来消息：" + last[:36])
        dbg("scan: 新消息 %r" % (last[:40],))
        self._chat_reply(win, last)

    def _is_my_line(self, text):
        """这句是不是我刚发出去的？长句被 OCR 拆成两半时也能认出来（防自己夸自己）"""
        t = (text or "").strip()
        if len(t) < 2:
            return False
        for s in getattr(self, "_my_said", []):
            s = (s or "").strip()
            if not s:
                continue
            if self._same_line(t, s):
                return True
            head = s[:6]
            if len(head) >= 4 and head in t:
                return True
            if len(t) >= 4 and t in s:
                return True
        return False

    def _chat_memory(self, who, text):
        """记一点聊天上下文，AI 才看得懂“你是”这种没头没尾的话"""
        hist = getattr(self, "_chat_hist", None)
        if hist is None:
            hist = self._chat_hist = []
        txt = (text or "").strip()
        if txt:
            hist.append((who, txt[:80]))
            del hist[:-12]
            if who == "我":
                mine = getattr(self, "_my_said", None)
                if mine is None:
                    mine = self._my_said = []
                mine.append(txt[:80])
                del mine[:-15]

    def _chat_reply(self, win, incoming):
        now = time.time()
        # 问天气这类有真数据的，问了就必须答：不吃冷却、不吃熔断，也不耗大模型
        wx = weather_reply(incoming, self.cfg.get("city") or "")
        if not wx:
            if now - getattr(self, "_chat_replied_at", 0) < 4:
                return          # 4 秒内只回一句，别对着连发几条消息疯狂刷屏
            # 熔断：一分钟内连回 8 条还停不下来，说明在跟自己对话，先歇一会儿
            burst = [t for t in getattr(self, "_reply_stamps", []) if now - t < 60]
            if len(burst) >= 8:
                self._reply_stamps = burst[-3:]
                self.toast("好像聊岔了，歇 20 秒再接着聊")
                self._burst_told = True
                dbg("chat: 触发熔断，最近 60 秒回了 %d 条" % len(burst))
                return
            burst.append(now)
            self._reply_stamps = burst
        self._chat_replied_at = now
        auto = bool(self.cfg.get("chat_auto", False))
        self._chat_memory("对方", incoming)
        hist = getattr(self, "_chat_hist", [])
        sys_msg = CHAT_PERSONA
        if len(hist) > 1:
            recent = "\n".join("%s：%s" % (w, t) for w, t in hist[-8:-1])
            sys_msg += "\n\n刚才的聊天记录：\n" + recent
        msgs = [{"role": "system", "content": sys_msg},
                {"role": "user", "content": incoming}]
        # 问天气这类，大模型本身查不到，直接查真数据回，别让它瞎编（上面已查过）
        if wx:
            ok, draft = True, wx
            self._last_ai_src = "tool"
            dbg("chat: 天气直答 %r" % wx)
        else:
            self.sig_toast.emit("在想怎么回：" + incoming[:20])
            # 两秒还没想出来，先在窗口里吱一声，别让人干等着以为我又聋了
            done = threading.Event()

            def _nudge():
                if done.wait(2.0):
                    return
                nm = (self.cfg.get("ai_name") or "MOCO").strip()
                tip = "我正在思考，等等"
                if self.cfg.get("chat_sign", True) and nm:
                    tip += " --" + nm
                dbg("chat: 两秒没想好，先吱一声")
                self.send_chat_reply(win, tip)

            threading.Thread(target=_nudge, daemon=True).start()
            try:
                ok, draft = self.ai_ask(msgs, 200, 0.8, timeout=60)
            finally:
                done.set()
            draft = clean_reply(draft) if ok else ""
        if not draft:
            draft = "在的，稍等我一下～"
        if auto:
            tail = AI_DECLARE if self.cfg.get("chat_declare", True) else ""
            if self.cfg.get("chat_sign", True):
                name = (self.cfg.get("ai_name") or "MOCO").strip()
                if name:
                    tail += " --" + name        # 末尾留个记号，一看就知道是MOCO回的
                    if getattr(self, "_last_ai_src", "") == "cloud":
                        tail += " 云"            # 云端答的，末尾多一个"云"，跟本地区分开
            if self.send_chat_reply(win, draft + tail):
                self._chat_memory("我", draft)
            return
        # 默认：等主人点发送
        girl = True
        dlg = ReplyDialog(title=f"{self.chat_app_name()} · {win['title'][:16]}",
                          incoming=incoming, draft=draft,
                          on_send=lambda txt: (self.send_chat_reply(win, txt),
                                               self._chat_memory("我", txt)),
                          on_auto=lambda: (self.cfg.__setitem__("chat_auto", True), save_cfg(self.cfg),
                                           self.toast("这个窗口改成自动回复了")),
                          on_skip=lambda: None)
        self.reply_dlg = dlg
        dlg.popup(offset=0 if girl else 0)

    @staticmethod
    def _key(vk, up=False):
        ctypes.windll.user32.keybd_event(vk, 0, 0x0002 if up else 0, 0)

    @classmethod
    def _clear_typing(cls):
        """Ctrl+A 全选输入框里已有的字——后面 Ctrl+V 会直接替换掉，
        这样回车就不会把上一句残留的草稿又发一遍（不要按 Delete，删多了容易把焦点弄跑）"""
        C, A = 0x11, 0x41
        cls._key(C)
        cls._key(A)
        cls._key(A, True)
        cls._key(C, True)
        time.sleep(0.18)

    def _sent_ok(self, win, text):
        """发完回看一眼：聊天区最后一行是不是我刚发的那句（OCR 认不出来就返回 None，不误判）"""
        try:
            area, custom = self._chat_area_now(win)
            img = self._chat_grab(win, area, custom)
            if img is None:
                return None
            rows = [t for _cy, _cx, t in self._ocr_rows(img) if chat_line_ok(t)]
            if not rows:
                return None
            probe = re.sub(r"\s+", "", text)[:5]
            got = re.sub(r"\s+", "", "".join(rows[-3:]))   # 最后几行里找，防 OCR 切成两行
            if not probe:
                return None
            return probe in got
        except Exception:
            return None

    def send_chat_reply(self, win, text):
        """真的把字打进去；后台线程来的请求排队回主线程做（切前台/点鼠标在主线程才靠谱）"""
        try:
            from PySide6.QtCore import QThread
            if QThread.currentThread() is not self.thread():
                box = {}
                ev = threading.Event()

                def run():
                    try:
                        box["r"] = self._send_chat_reply_ui(win, text)
                    except Exception:
                        box["r"] = False
                    finally:
                        ev.set()

                self._send_hooks = getattr(self, "_send_hooks", [])
                self._send_hooks.append(run)
                self.sig_send.emit(win, text)
                ev.wait(40)
                return box.get("r", False)
        except Exception as e:
            dbg("chat: 排队发送失败 %r" % (e,))
        return self._send_chat_reply_ui(win, text)

    def _run_send_hook(self):
        """主线程收到 sig_send：把排队的那次发送真正执行掉"""
        hooks = getattr(self, "_send_hooks", [])
        while hooks:
            fn = hooks.pop(0)
            try:
                fn()
            except Exception as e:
                dbg("chat: 主线程发送异常 %r" % (e,))

    def _send_chat_reply_ui(self, win, text):
        """真的把字打进去：置前 → 点输入框 → 全选旧字 → 粘贴 → 回车 → 回看一眼确认"""
        import chat_helper as ch
        now = time.time()
        last = getattr(self, "_last_send", None)
        if last and last[0] == text and now - last[1] < 8:
            return True                 # 同一句话别连着发两遍
        try:
            if not ch.is_alive(win.get("hwnd")):
                fresh = self.chat_target()      # 窗口被关掉/重建了，重新找一次
                if fresh:
                    win = fresh
                else:
                    self.toast("聊天窗口不见了，等你重新打开")
                    return False
            QApplication.clipboard().setText(text)
            ok_front = False
            for _ in range(3):
                if ch.bring_to_front(win["hwnd"]):
                    ok_front = True
                    break
                time.sleep(0.4)
            if not ok_front:
                self.toast("聊天窗口切不到前台，先手动点一下它，我再发")
                dbg("chat: 前台切换失败，跳过发送 %r" % (text[:20],))
                return False
            time.sleep(0.25)
            u = ctypes.windll.user32
            pt = (ctypes.c_long * 2)()
            try:
                u.GetCursorPos(ctypes.byref(pt))
            except Exception:
                pt[0] = pt[1] = -1
            r = win["rect"]
            # 点一下输入框：光切前台焦点还在标题栏，粘贴会落空
            # 点一下输入框（取输入框中间偏下一点，别落到工具栏上的按钮）
            u.SetCursorPos(int(r[0] + r[2] * 0.50), int(r[1] + r[3] * 0.84))
            time.sleep(0.12)
            u.mouse_event(0x0002, 0, 0, 0, 0)
            u.mouse_event(0x0004, 0, 0, 0, 0)
            time.sleep(0.2)
            self._clear_typing()        # 先清掉输入框里的残留
            self._paste_enter()
            try:
                u.SetCursorPos(pt[0], pt[1])
            except Exception:
                pass
            time.sleep(0.55)
            ok = self._sent_ok(win, text)
            if ok is False:
                # 字通常已经打进去了，只是回车被吞掉：先补敲回车，别急着重贴
                dbg("chat: 没看到发出去，补敲一次回车 %r" % (text[:20],))
                self._press_enter()
                time.sleep(0.6)
                ok = self._sent_ok(win, text)
            if ok is False:
                dbg("chat: 再试一次：重贴再发 %r" % (text[:20],))
                self._clear_typing()
                QApplication.clipboard().setText(text)
                self._paste_enter()
                time.sleep(0.75)
                ok = self._sent_ok(win, text)
            self._last_send = (text, now)
            if ok is False:
                self.toast("这句好像没发出去，你手动补一下～")
                dbg("chat: 发送校验失败 %r" % (text[:30],))
                return False
            self.sig_toast.emit("已发出：" + text[:32])
            dbg("chat: 已自动回复 %r" % (text[:40],))
            mine = getattr(self, "_my_said", None)
            if mine is None:
                mine = self._my_said = []
            mine.append(re.sub(r"\s*-{1,2}\s*" + re.escape((self.cfg.get("ai_name") or "MOCO")) + r"[“\"']?云?[”\"']?\s*$",
                               "", text)[:80])
            del mine[:-15]
            self.schedule_close_chat(win["hwnd"])
            return True
        except Exception as e:
            self.toast(f"发送失败：{e}")
            return False

    @staticmethod
    def _paste_enter():
        u = ctypes.windll.user32
        VK_CTRL, VK_V, VK_RETURN = 0x11, 0x56, 0x0D
        KEYUP = 0x0002
        u.keybd_event(VK_CTRL, 0, 0, 0)
        u.keybd_event(VK_V, 0, 0, 0)
        u.keybd_event(VK_V, 0, KEYUP, 0)
        u.keybd_event(VK_CTRL, 0, KEYUP, 0)
        time.sleep(0.2)                  # 等字真的落进输入框
        PetWindow._press_enter()

    @staticmethod
    def _press_enter():
        """敲一下回车（QQ 偶尔吞掉一下，按下抬起之间留点时间更稳）"""
        u = ctypes.windll.user32
        VK_RETURN, KEYUP = 0x0D, 0x0002
        u.keybd_event(VK_RETURN, 0, 0, 0)
        time.sleep(0.06)
        u.keybd_event(VK_RETURN, 0, KEYUP, 0)
        time.sleep(0.05)

    def schedule_close_chat(self, hwnd):
        """回复完 2 分钟（可调）把那个多余的窗口关掉"""
        mins = float(self.cfg.get("chat_close_min", 2) or 0)
        if mins <= 0:
            return
        import chat_helper as ch
        when = time.time() + mins * 60
        self._chat_close_at[hwnd] = when

        def later():
            try:
                if self._chat_close_at.get(hwnd, 0) and time.time() >= when and ch.is_alive(hwnd):
                    if ch.close_window(hwnd):
                        self.toast("已把刚才那个聊天窗口收起来了")
                self._chat_close_at.pop(hwnd, None)
            except Exception:
                pass

        QTimer.singleShot(int(mins * 60 * 1000) + 500, later)

    def _grab_rect(self, r):
        if np is None:
            return None
        try:
            # r 是物理像素（Win32 坐标）；Qt 截屏用的是逻辑像素，高分屏要除 dpr
            d = 1.0
            try:
                d = float(QGuiApplication.primaryScreen().devicePixelRatio() or 1.0)
            except Exception:
                pass
            x, y = int(r[0] / d), int(r[1] / d)
            w, h = max(8, int(r[2] / d)), max(8, int(r[3] / d))
            scr = QGuiApplication.screenAt(QPoint(x + w // 2, y + h // 2)) \
                or QGuiApplication.primaryScreen()
            pm = scr.grabWindow(0, x, y, w, h)
            if pm.isNull():
                return None
            img = pm.toImage().convertToFormat(QImage.Format_RGB888)
            w, h = img.width(), img.height()
            bpl = img.bytesPerLine()
            arr = np.frombuffer(img.constBits(), np.uint8, count=bpl * h).reshape(h, bpl)[:, :w * 3]
            return np.ascontiguousarray(arr.reshape(h, w, 3)[:, :, ::-1])
        except Exception:
            return None

    def _grab_window(self, hwnd, client_rect, area_screen):
        """按窗口自己抓图：被别的窗口盖住也能拿到内容（PrintWindow）；
        抓不到（全黑/不支持）才退回屏幕截图。返回 BGR 数组。"""
        if np is not None and hwnd:
            try:
                import ctypes
                from ctypes import wintypes as wt
                u32 = ctypes.windll.user32
                g32 = ctypes.windll.gdi32
                u32.GetDC.restype = ctypes.c_void_p
                u32.GetDC.argtypes = [ctypes.c_void_p]
                u32.ReleaseDC.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
                u32.GetClientRect.argtypes = [ctypes.c_void_p, ctypes.POINTER(wt.RECT)]
                u32.PrintWindow.argtypes = [ctypes.c_void_p, ctypes.c_void_p, wt.UINT]
                g32.CreateCompatibleDC.restype = ctypes.c_void_p
                g32.CreateCompatibleDC.argtypes = [ctypes.c_void_p]
                g32.CreateCompatibleBitmap.restype = ctypes.c_void_p
                g32.CreateCompatibleBitmap.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_int]
                g32.SelectObject.restype = ctypes.c_void_p
                g32.SelectObject.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
                g32.DeleteObject.argtypes = [ctypes.c_void_p]
                g32.DeleteDC.argtypes = [ctypes.c_void_p]
                g32.GetDIBits.argtypes = [ctypes.c_void_p, ctypes.c_void_p, wt.UINT, wt.UINT,
                                          ctypes.c_void_p, ctypes.c_void_p, wt.UINT]

                rc = wt.RECT()
                u32.GetClientRect(ctypes.c_void_p(hwnd), ctypes.byref(rc))
                w, h = rc.right, rc.bottom
                if w > 60 and h > 60:
                    hdc = u32.GetDC(ctypes.c_void_p(hwnd))
                    mdc = g32.CreateCompatibleDC(hdc)
                    bmp = g32.CreateCompatibleBitmap(hdc, w, h)
                    old = g32.SelectObject(mdc, bmp)
                    ok = u32.PrintWindow(ctypes.c_void_p(hwnd), mdc, 2)   # PW_RENDERFULLCONTENT
                    arr = None
                    if ok:
                        class BIH(ctypes.Structure):
                            _fields_ = [("biSize", wt.DWORD), ("biWidth", wt.LONG),
                                        ("biHeight", wt.LONG), ("biPlanes", wt.WORD),
                                        ("biBitCount", wt.WORD), ("biCompression", wt.DWORD),
                                        ("biSizeImage", wt.DWORD), ("biXPelsPerMeter", wt.LONG),
                                        ("biYPelsPerMeter", wt.LONG), ("biClrUsed", wt.DWORD),
                                        ("biClrImportant", wt.DWORD)]
                        bi = BIH()
                        bi.biSize = ctypes.sizeof(BIH)
                        bi.biWidth, bi.biHeight = w, -h
                        bi.biPlanes, bi.biBitCount, bi.biCompression = 1, 32, 0
                        buf = ctypes.create_string_buffer(w * h * 4)
                        g32.GetDIBits(mdc, bmp, 0, h, buf, ctypes.byref(bi), 0)
                        full = np.frombuffer(buf.raw, np.uint8).reshape(h, w, 4)[:, :, :3]
                        if float(full.mean()) > 6:         # 全黑 = 这个窗口不让抓
                            lx = max(0, min(int(area_screen[0]) - int(client_rect[0]), w - 2))
                            ly = max(0, min(int(area_screen[1]) - int(client_rect[1]), h - 2))
                            lw = min(int(area_screen[2]), w - lx)
                            lh = min(int(area_screen[3]), h - ly)
                            if lw > 40 and lh > 40:
                                arr = np.ascontiguousarray(full[ly:ly + lh, lx:lx + lw])
                    g32.SelectObject(mdc, old)
                    g32.DeleteObject(bmp)
                    g32.DeleteDC(mdc)
                    u32.ReleaseDC(ctypes.c_void_p(hwnd), hdc)
                    if arr is not None:
                        return arr
            except Exception as e:
                dbg("PrintWindow 抓图失败: %r" % (e,))
        return self._grab_rect(area_screen)

    @staticmethod
    def _ocr_rows2(img):
        """OCR 成 [(纵坐标, 横坐标中心, 左边界, 右边界, 文本)]：靠左的是对方说的，靠右的是自己发的"""
        try:
            from rapidocr_onnxruntime import RapidOCR
        except Exception:
            return []
        try:
            engine = getattr(PetWindow, "_ocr_engine", None)
            if engine is None:
                engine = PetWindow._ocr_engine = RapidOCR()
            res, _ = engine(img)
            rows = []
            for item in (res or []):
                box, txt = item[0], str(item[1])
                ys = [p[1] for p in box]
                xs = [p[0] for p in box]
                cy = sum(ys) / 4.0
                cx = sum(xs) / 4.0
                rows.append((cy, cx, min(xs), max(xs), txt))
            rows.sort(key=lambda x: (x[0], x[1]))
            return rows
        except Exception as e:
            print("聊天识别失败", e)
            return []

    @staticmethod
    def _ocr_rows(img):
        """OCR 成 [(纵坐标, 横坐标中心, 文本)]：靠左的是对方说的，靠右的是自己发的"""
        return [(cy, cx, t) for cy, cx, _l, _r, t in PetWindow._ocr_rows2(img)]

    @staticmethod
    def _ocr_lines(img):
        return [t for _cy, _cx, t in PetWindow._ocr_rows(img)]

    def toggle_ai_speak(self, checked):
        self.cfg["ai_speak"] = bool(checked)
        save_cfg(self.cfg)

    def open_env_check(self, auto=True):
        """打开环境/模型检测面板（依赖缺什么、模型下没下，勾上就能装）
        auto=False：打开但先不自动扫（首次启动自动弹时用，免得一开就十几项子进程）"""
        try:
            import env_check
            # 依赖/模型的联网走面板自己的「小门」（env_net，默认开），
            # 不再去动主程序那颗「联网」灯——两套开关互不干扰。
            try:
                if "env_net" not in self.cfg:
                    self.cfg["env_net"] = True
                    save_cfg(self.cfg)
                env_check.NET_DOOR["on"] = bool(self.cfg.get("env_net", True))
            except Exception:
                dbg("环境面板：联网小门初始化失败：" + traceback.format_exc()[-160:])
            old = getattr(self, "_env_dlg", None)
            if old is not None:
                try:
                    old.close()
                except Exception:
                    pass
            try:
                # 面板里的检测/安装日志、下载百分比，全接到代码墙上；
                # 进度用 prio=True，比普通日志先落地
                env_check._RAIN_FN = lambda t, p=False: feed_rain(t, p)
            except Exception:
                pass
            self._env_dlg = env_check.open_env_dialog(self, auto=auto)
        except Exception as e:
            self.toast("检测面板打不开：%s" % e)

    def _build_voice_menu(self, m_v):
        """声音菜单：先「要不要自动跟语言」，再按五种语言分组列音色，最后克隆音色库"""
        auto = bool(self.cfg.get("voice_auto", True))
        picked = dict(self.cfg.get("voice_pick") or {})
        cur = str(self.cfg.get("voice") or "")
        a_auto = m_v.addAction(TR("🌐 自动跟语言换嗓子（现在：%s）")
                               % (TR("开") if auto else TR("关")))
        a_auto.setCheckable(True)
        a_auto.setChecked(auto)
        a_auto.triggered.connect(lambda c=False: self.set_voice_auto(bool(c)))
        a_auto.setToolTip(TR("开：念中文用中文嗓子、念英文用英文嗓子；关：一直用下面选中的那个"))
        m_v.addSeparator()

        for lg, cn, vs in VOICE_BOOK:
            now_v = (picked.get(lg) or VOICE_DEFAULT.get(lg)) if auto else cur
            hd = m_v.addAction("— %s%s —" % (TR(cn), ("（%s）" % voice_label(now_v)) if auto else ""))
            hd.setEnabled(False)
            for nm, tag, v in vs:
                act = m_v.addAction(voice_label(v))
                act.setCheckable(True)
                act.setChecked((not auto) and cur == v)
                act.triggered.connect(lambda _=False, vv=v: self.set_voice(vv))
        m_v.addSeparator()

        ready = engine_ready()
        st = engine_state()
        if ready:
            a = m_v.addAction(TR("✅ 克隆引擎 F5-TTS：已装好"))
            a.setEnabled(False)
        elif st == "pkg":
            a = m_v.addAction(TR("⚠ 克隆引擎：权重有、运行库缺（点这里补装）"))
            a.triggered.connect(self.download_clone_engine)
        else:
            a = m_v.addAction(TR("⬇ 克隆引擎 F5-TTS：未下载（约 1.3GB，点这里装）"))
            a.triggered.connect(self.download_clone_engine)
        m_v.addSeparator()

        voices = list_clone_voices()
        a_me = m_v.addAction(TR("🗣 用我的声音（样本 %.0f 秒）") % self.sample_seconds())
        a_me.setCheckable(True)
        a_me.setChecked(cur == "master")
        a_me.setEnabled(bool(REF_WAV.exists()) and ready)
        a_me.triggered.connect(self.use_my_voice)

        for name, _w, _t in voices:
            act = m_v.addAction("🗣 " + name)
            act.setCheckable(True)
            act.setChecked(cur == "clone:" + name)
            act.setEnabled(ready)
            act.triggered.connect(lambda _=False, n=name: self.set_clone_voice(n))

        # 空位占位：列表看着长，也提醒还能放很多个音色
        for i in range(max(2, 8 - len(voices))):
            a = m_v.addAction(TR("＋ 空位 %d（复制声音后填进来）") % (len(voices) + i + 1))
            a.setEnabled(False)

        m_v.addSeparator()
        a_rec = m_v.addAction(TR("🎙 现场录一段（照着念 15 秒）…"))
        a_rec.setEnabled(ready)
        a_rec.triggered.connect(self.record_clone_voice)
        a_new = m_v.addAction(TR("➕ 用一段录音复制新声音…"))
        a_new.setEnabled(ready)
        a_new.triggered.connect(self.clone_voice_from_file)
        have_local = sum(1 for v in LOCAL_VOICES if (V_REF / v / "ref.wav").exists())
        a_lv = m_v.addAction(TR("💾 把官方音色存到本地（断网也能念，现有 %d/%d）")
                             % (have_local, len(LOCAL_VOICES)))
        a_lv.triggered.connect(self.build_local_voices)
        a_ren = m_v.addAction(TR("✏ 重命名克隆音色（改名字）…"))
        a_ren.setEnabled(bool(voices))
        a_ren.triggered.connect(self.rename_clone_voice)
        a_chk = m_v.addAction(TR("🔍 自检这个声音（念一句听回来）…"))
        a_chk.setEnabled(bool(voices) and ready)
        a_chk.triggered.connect(lambda: self.clone_check_async())
        a_del = m_v.addAction(TR("🗑 删掉某个克隆音色…"))
        a_del.setEnabled(bool(voices))
        a_del.triggered.connect(self.delete_clone_voice)
        a_dir = m_v.addAction(TR("📂 打开克隆音色文件夹"))
        a_dir.triggered.connect(self.open_voices_dir)
        m_v.addSeparator()
        a_ref = m_v.addAction(TR("重新生成我的参考音"))
        a_ref.triggered.connect(self.build_master_ref)
        a_clr = m_v.addAction(TR("清空我的声音样本…"))
        a_clr.triggered.connect(self.clear_voice_samples)

    def set_voice_auto(self, on):
        """自动跟语言：开着一句话念完自动换嗓子，关掉就固定用选中那个"""
        self.cfg["voice_auto"] = bool(on)
        save_cfg(self.cfg)
        self.toast(TR("自动跟语言：%s") % (TR("开") if on else TR("关")))

    def set_voice(self, v):
        self.cfg["voice"] = v
        self.cfg["voice_backup"] = v
        lg = VOICE_LANG.get(v)
        if lg:
            pick = dict(self.cfg.get("voice_pick") or {})
            pick[lg] = v
            self.cfg["voice_pick"] = pick
        save_cfg(self.cfg)
        self.toast(TR("音色已切换"))

    # ---- 克隆音色库：一段录音复制一个声音，可以存很多个，列表里挑着用 ----
    def _voice_label(self):
        """菜单标题上直接写清楚现在用的是谁，不用展开看"""
        v = str(self.cfg.get("voice") or "")
        if v.startswith("clone:"):
            return TR("克隆·") + v.split(":", 1)[1]
        if v == "master":
            return TR("我的声音")
        if self.cfg.get("voice_auto", True) and v not in ("", "master"):
            cur_v = VOICE_DEFAULT.get("tw" if lang_get() == "hant" else "zh")
            pick = dict(self.cfg.get("voice_pick") or {})
            cur_v = pick.get("tw" if lang_get() == "hant" else "zh") or cur_v
            return TR("自动·") + voice_label(cur_v)
        if v in VOICE_NAME:
            return voice_label(v)
        return v or TR("未设置")

    def record_clone_voice(self):
        """现场录一段：弹一张稿子照着念（参考文本就是稿子，最准），录完直接切成这个音色"""
        if not engine_ready():
            self.toast("先把克隆引擎装上再录")
            return

        def done(name, wav, txt, info=None):
            try:
                import shutil
                d = VOICES_DIR / name
                d.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(wav, d / "ref.wav")
                (d / "ref.txt").write_text(txt, encoding="utf-8")
                dbg("现场录音存成音色：%s（参考文本 %d 字，人声 %.1f 秒，音量 %.0fdB）"
                    % (name, len(txt), (info or {}).get("sec") or 0, (info or {}).get("peak_db") or 0))
                self.toast("录好了：%s，我换这个声音说一句" % name)
                self.set_clone_voice(name)
                QTimer.singleShot(9000, lambda n=name: self.clone_check_async(n))
            except Exception as e:
                self.toast("保存失败：%s" % e)

        self._rec_dlg = RecordDialog(self, done)
        self._rec_dlg.show()
        self._rec_dlg.raise_()
        self._rec_dlg.activateWindow()

    def build_local_voices(self):
        """点一下：把官方音色各合成一段参考音存到本地，之后断网也能用同音色念任意话"""
        if not engine_ready():
            self.toast("先把克隆引擎装上，才能断网出声")
            return
        if not (BASE / "gen_voice_refs.py").exists():
            self.toast("这份包里没带生成脚本，用源码版跑一次就好")
            return
        need = [v for v in LOCAL_VOICES if not (V_REF / v / "ref.wav").exists()]
        if not need:
            self.toast("官方音色都已经在本地了（voice_local 文件夹）")
            return
        self.toast("开始把这 %d 个音色的声音存到本地，需要联网几十秒…" % len(need))
        py = str(BASE / ".venv" / "Scripts" / "python.exe")
        if FROZEN or not Path(py).exists():
            py = str(sys.executable)

        def work():
            try:
                subprocess.run([py, str(BASE / "gen_voice_refs.py")], cwd=str(BASE),
                               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=900,
                               **_no_window())
                got = sum(1 for v in LOCAL_VOICES if (V_REF / v / "ref.wav").exists())
                self.sig_toast.emit("官方音色已存本地：%d/%d，断网也能用这些嗓子"
                                    % (got, len(LOCAL_VOICES)))
                dbg("官方音色本地化：%d/%d" % (got, len(LOCAL_VOICES)))
            except Exception as e:
                self.sig_toast.emit("存本地失败：%s" % e)

        threading.Thread(target=work, daemon=True).start()

    def rename_clone_voice(self):
        """给克隆音色改名字（打字输入），沿用就同步改当前选中项"""
        voices = list_clone_voices()
        if not voices:
            self.toast("还没有克隆音色")
            return
        names = [n for n, _w, _t in voices]
        old, ok = QInputDialog.getItem(self, "重命名克隆音色", "改哪个：", names, 0, False)
        if not ok or not old:
            return
        new, ok2 = QInputDialog.getText(self, "重命名克隆音色", "新名字（直接输入）：", text=old)
        new = (new or "").strip().replace("\\", "").replace("/", "")
        if not ok2 or not new or new == old:
            return
        if (VOICES_DIR / new).exists():
            self.toast("已经有叫「%s」的了，换个名字" % new)
            return
        try:
            (VOICES_DIR / old).rename(VOICES_DIR / new)
            if str(self.cfg.get("voice") or "") == "clone:" + old:
                self.cfg["voice"] = "clone:" + new
                save_cfg(self.cfg)
            self.toast("改好了：%s → %s" % (old, new))
            dbg("克隆音色改名：%s -> %s" % (old, new))
        except Exception as e:
            self.toast("改名失败：%s" % e)

    def set_clone_voice(self, name):
        if not engine_ready():
            self.toast("克隆引擎还没装，先点“下载引擎”")
            return
        if not (VOICES_DIR / name / "ref.wav").exists():
            self.toast("这个音色的参考音不见了")
            return
        self.cfg["voice"] = "clone:" + name
        save_cfg(self.cfg)
        self.toast("音色已切换：%s" % name)
        self.speak("你好，我现在是%s的声音" % name)

    CLONE_PROBE = "今天风不大，我把这句话慢慢念完，你听听这个声音像不像。"

    def clone_check_async(self, name=None):
        """克隆完自检：用新音色念一句固定的话，再用 whisper 听回来比对。
        对上了说明参考音干净、音色学到了；对不上就明确告诉主人重录，别让他瞎试。"""
        name = name or str(self.cfg.get("voice") or "").split(":", 1)[-1]
        ref = VOICES_DIR / name / "ref.wav"
        if not ref.exists():
            self.toast("没有这个音色的参考音")
            return
        t = VOICES_DIR / name / "ref.txt"
        ref_txt = t.read_text(encoding="utf-8").strip() if t.exists() else ""

        def work():
            try:
                self.sig_toast.emit("自检中：用这个声音念一句，再听回来核对…")
                if not port_alive(11435):
                    if not self._ensure_clone():
                        self.sig_toast.emit("自检跳过：克隆服务没起来")
                        return
                    for _i in range(40):          # 等权重加载完（最多 80 秒）
                        if port_alive(11435):
                            break
                        time.sleep(2)
                p = clone_tts_save(self.CLONE_PROBE, ref=ref, ref_text=ref_txt, timeout=240)
                if not p:
                    self.sig_toast.emit("自检跳过：这次没合成出来")
                    return
                got = ""
                try:
                    m = whisper_model()
                    segs, _i = m.transcribe(str(p), language="zh", vad_filter=True)
                    got = "".join(s.text for s in segs).strip()
                except Exception:
                    pass
                import difflib
                try:                       # whisper 常吐繁体，先转简体再比，否则白扣分
                    from opencc import OpenCC
                    got = OpenCC("t2s").convert(got)
                except Exception:
                    pass
                norm = lambda s: re.sub(r"[\s，。！？、,.!?;；:：\"“”'‘’]", "", s or "")
                a, b = norm(self.CLONE_PROBE), norm(got)
                if b:
                    sm = difflib.SequenceMatcher(None, a, b)
                    hit = sum(k for k in (blk.size for blk in sm.get_matching_blocks()))
                    pct = int(round(100.0 * hit / max(1, len(a))))
                    pct = max(0, min(100, pct))
                else:
                    pct = 0
                try:
                    import json as _json
                    (VOICES_DIR / name / "check.json").write_text(
                        _json.dumps({"pct": pct, "heard": got}, ensure_ascii=False), encoding="utf-8")
                except Exception:
                    pass
                # 第二关：音色像不像。吐字对了但嗓音跑偏，听感一样是"不像"
                vid, semis = 0.0, 0.0
                try:
                    rp = _voice_profile(ref)
                    op = _voice_profile(p)
                    vid, semis = _voice_similarity(rp, op)
                    if rp and op:
                        dbg("克隆自检音色：%s 相似 %.3f（基频 %.0f→%.0fHz，差 %.1f 半音）"
                            % (name, vid, rp["f0"], op["f0"], semis))
                        try:
                            import json as _json2
                            f = VOICES_DIR / name / "check.json"
                            d = _json2.loads(f.read_text(encoding="utf-8")) if f.exists() else {}
                            d.update({"vsim": round(vid, 3), "semis": round(semis, 1)})
                            f.write_text(_json2.dumps(d, ensure_ascii=False), encoding="utf-8")
                        except Exception:
                            pass
                except Exception as _e:
                    dbg("音色比对跳过: %r" % (_e,))

                dbg("克隆自检：%s 吐字 %d%% 音色 %.2f（听到：%r）" % (name, pct, vid, got[:30]))
                if not got:
                    self.sig_toast.emit("自检：没听回来（听写不可用），你直接听一句判断就行")
                elif pct < 55:
                    self.sig_toast.emit("自检没通过（吐字 %d%%）：参考音太杂/太短，建议重录一段" % pct)
                elif vid >= 0.90:
                    self.sig_toast.emit("自检通过：吐字 %d%%、音色 %d 分，这个声音稳" % (pct, round(vid * 100)))
                elif vid >= 0.80:
                    self.sig_toast.emit("自检：吐字 %d%%、音色 %d 分，能用；想更像就换一段更安静的录音"
                                        % (pct, round(vid * 100)))
                else:
                    self.sig_toast.emit("自检：吐字 %d%% 但音色只有 %d 分（音高差 %.1f 个半音）——"
                                        "参考音里可能混了别人声/杂音，建议重录" % (pct, round(vid * 100), semis))
            except Exception as e:
                dbg("克隆自检出错: %r" % (e,))
                self.sig_toast.emit("自检出错：%s" % e)

        threading.Thread(target=work, daemon=True).start()

    def clone_voice_from_file(self):
        if not engine_ready():
            self.toast("克隆引擎还没装，先点“下载引擎”")
            return
        path, _ = QFileDialog.getOpenFileName(
            self, "选一段干净的人声（10～30 秒最好）", str(Path.home() / "Music"),
            "音频 (*.wav *.mp3 *.flac *.m4a *.ogg);;所有文件 (*.*)")
        if not path:
            return
        name, ok = QInputDialog.getText(self, "复制声音", "给这个声音起个名字（例：MOCO、老王）：")
        name = (name or "").strip().replace("\\", "").replace("/", "")
        if not ok or not name:
            return
        d = VOICES_DIR / name

        def work():
            try:
                d.mkdir(parents=True, exist_ok=True)
                raw = d / "_raw.wav"
                import shutil
                self.sig_toast.emit("正在读这段录音…")
                if Path(path).suffix.lower() == ".wav":
                    shutil.copyfile(path, raw)
                else:
                    import subprocess
                    subprocess.run(["ffmpeg", "-y", "-i", path, "-ar", "24000", "-ac", "1", str(raw)],
                                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=120)
                if not raw.exists():
                    self.sig_toast.emit("转换失败，换 wav 试试")
                    return
                # 收拾成 F5 爱吃的参考音：挑最好的一段、掐静音、去轰声、归音量、24k
                self.sig_toast.emit("正在挑最干净的一段、去噪、配文字…")
                info = prep_ref_wav(raw, d / "ref.wav")
                try:
                    raw.unlink()
                except Exception:
                    pass
                if not (d / "ref.wav").exists():
                    self.sig_toast.emit("这段用不了，换一段干净点的")
                    return
                # 参考文本听写下的是"清理后的 ref.wav"，跟音频严格对齐（以前拿原文件听写会错位）
                txt = ""
                try:
                    m = whisper_model()
                    segs, _i = m.transcribe(str(d / "ref.wav"), language="zh", vad_filter=True)
                    txt = "".join(s.text for s in segs).strip()
                except Exception:
                    pass
                if txt:
                    (d / "ref.txt").write_text(txt, encoding="utf-8")
                self.sig_toast.emit("复制好了：%s（人声 %.1f 秒%s）" % (
                    name, info.get("sec") or 0, "，已自动配好参考文字" if txt else "，参考文字待补"))
                dbg("克隆音色新增：%s <- %s（%.1fs %.0fdB，SNR %.0fdB）"
                    % (name, path, info.get("sec") or 0, info.get("peak_db") or 0, info.get("snr_db") or 0))
                if not txt:
                    QTimer.singleShot(0, lambda: self._ask_ref_text(name))
                self.sig_clone_ready.emit(name)
            except Exception as e:
                self.sig_toast.emit("复制声音失败：%s" % e)

        threading.Thread(target=work, daemon=True).start()

    def _autocheck_later(self, name):
        """刚导入的新音色：等问候那句念完（约 9 秒）再跑自检，别两个合成挤一起"""
        QTimer.singleShot(9000, lambda n=name: self.clone_check_async(n))

    def _ask_ref_text(self, name):
        """听写不出来时，补一句"这段录音念的是什么字"——有文字克隆才像"""
        d = VOICES_DIR / name
        if not (d / "ref.wav").exists():
            return
        txt, ok2 = QInputDialog.getMultiLineText(
            self, "参考文字（可留空）",
            "这段录音里念的是什么字？有的话克隆更像（留空也能用）：", "")
        if ok2 and (txt or "").strip():
            (d / "ref.txt").write_text(txt.strip(), encoding="utf-8")
            self.toast("参考文字已存好，下次念就更贴了")

    def delete_clone_voice(self):
        voices = list_clone_voices()
        if not voices:
            self.toast("还没有克隆音色")
            return
        names = [n for n, _w, _t in voices]
        pick, ok = QInputDialog.getItem(self, "删掉克隆音色", "选一个：", names, 0, False)
        if not ok or not pick:
            return
        try:
            import shutil
            shutil.rmtree(VOICES_DIR / pick, ignore_errors=True)
            if str(self.cfg.get("voice", "")).endswith(pick):
                self.cfg["voice"] = "zh-CN-XiaoyiNeural"
                save_cfg(self.cfg)
            self.toast("已删掉：%s" % pick)
        except Exception as e:
            self.toast("删除失败：%s" % e)

    def open_voices_dir(self):
        try:
            os.startfile(str(VOICES_DIR))
        except Exception as e:
            self.toast("打不开文件夹：%s" % e)

    def download_clone_engine(self):
        """点一下：缺运行库先补库，再后台拉权重、起服务；好了主动说一声"""
        st = engine_state()
        if st == "ready":
            self.toast("引擎已经装好了")
            return
        py = str(BASE / ".venv" / "Scripts" / "python.exe")
        pyw = str(BASE / ".venv" / "Scripts" / "pythonw.exe")
        if not Path(py).exists():
            if FROZEN:
                # 安装版没有 .venv，直接用安装包带来的便携 Python（engine）
                ep = _engine_python()
                if not ep:
                    self.toast("先到环境检测面板把「便携 Python」装上，再来点这里")
                    return
                py = str(ep)
                pw = Path(py).with_name("pythonw.exe")
                pyw = str(pw) if pw.exists() else py
            else:
                py = pyw = sys.executable
        log = Path(os.environ.get("TEMP", ".")) / "pet_engine_download.log"
        env = dict(os.environ, HF_ENDPOINT="https://hf-mirror.com", PYTHONIOENCODING="utf-8")

        def job():
            try:
                has_pkg = engine_has("f5_tts")
                if not has_pkg:
                    self.sig_toast.emit("先补装克隆运行库，第一次要几分钟")
                    with open(log, "ab") as f:
                        subprocess.run([py, "-m", "pip", "install", "f5-tts",
                                        "-i", "https://pypi.tuna.tsinghua.edu.cn/simple"],
                                       stdout=f, stderr=f, timeout=2400)
                    _ENG_MOD_CACHE.clear()
                self.sig_toast.emit("启动克隆服务，权重没下完会自动接着下")
                f = open(log, "ab")
                subprocess.Popen([pyw, str(BASE / "clone_tts.py"), "--serve", "--port", "11435"],
                                 cwd=str(BASE), stdout=f, stderr=f, env=env,
                                 creationflags=0x08000000)
                for _ in range(360):
                    if engine_ready():
                        self.sig_toast.emit("克隆引擎装好了，可以复制声音了")
                        dbg("克隆引擎：就绪")
                        self.speak("克隆引擎装好了，丢一段录音给我就能学你说话")
                        return
                    time.sleep(5)
                self.sig_toast.emit("引擎还没起来，看看 pet_engine_download.log")
            except Exception as e:
                dbg("克隆引擎安装异常 %r" % (e,))
                self.sig_toast.emit("装引擎失败：%s" % e)

        threading.Thread(target=job, daemon=True).start()
        if st == "pkg":
            self.toast("权重已经有了，补装运行库就能用")
        else:
            self.toast("后台开始装克隆引擎（约 1.3GB），好了我说话告诉你")
        dbg("克隆引擎：开始安装，状态=%s" % st)

    def set_sens(self, s):
        self.sensitivity = s
        self.cfg["sensitivity"] = s
        save_cfg(self.cfg)

    def bubble_say(self, text, ms=6500):
        """在嘴边冒对话气泡，字一个个打出来（不抢焦点、不影响游戏）"""
        if not getattr(self, "bubble_on", True) or not (text or "").strip():
            return
        if not self._on_main_thread():
            return                     # 不是主线程就别碰控件，交给 speak 去排队
        girl = True
        try:
            if self.bubble is None:
                self.bubble = SpeechBubble(accent="#f08bb0" if girl else "#8fb4f0")
            self.bubble.show_text(text, ms, tail_left=girl)
            self.bubble.place_near(self.frameGeometry(), prefer_left=girl)
        except Exception as e:
            print("气泡显示失败:", e)

    def src_tag(self):
        """这句是谁答的：云端 glm / 本地 qwen / 天气工具。聊天窗里标清楚，别让人猜"""
        s = str(getattr(self, "_last_ai_src", "") or "")
        if s == "cloud":
            return "云端 " + str(self.cfg.get("ai_cloud_model") or "模型")
        if s == "tool":
            return "天气"
        if s == "local":
            m = (self.cfg.get("ollama_model") or "").strip() or (getattr(self, "_standin_ollama", "") or "")
            if m:
                return "本地 " + m
            return "本地 " + str(self.cfg.get("local_model") or "自带大脑")
        return ""

    def chat_who(self):
        """聊天记录里的说话人：云端答的在名字后面挂个「云」，一眼看出这句是谁给的"""
        nm = self.pet_name()
        if str(getattr(self, "_last_ai_src", "") or "") == "cloud":
            return nm + "云"
        return nm

    # ---------------- 细语（思考时小声嘟囔） ---------------- #
    def say_murmur(self, text):
        """模型还在想、还没给出正式回答：攒成一小句就小声念，正式回答一来立刻掐掉"""
        text = str(text or "")
        if not text.strip():
            return
        if not self.cfg.get("ai_speak", True) or not self.cfg.get("ai_murmur", True):
            return
        buf = (getattr(self, "_mur_buf", "") + text)[-400:]
        out = []
        while True:
            m = re.search(r"[。！？!?，,；;…\n]", buf)
            if not m:
                break
            out.append(buf[:m.end()])
            buf = buf[m.end():]
        if len(buf) >= 28:              # 一直不打标点也别憋着
            out.append(buf)
            buf = ""
        self._mur_buf = buf
        for piece in out:
            piece = piece.strip()
            if len(piece) < 2:
                continue
            self._mur_enqueue(piece[:40])

    def _mur_enqueue(self, piece):
        """丢给合成线程（只合成，不放）：出声一律回主线程，才掐得断"""
        try:
            q = getattr(self, "_mur_q", None)
            if q is None:
                import queue as _queue
                q = self._mur_q = _queue.Queue()
                threading.Thread(target=self._mur_worker, daemon=True).start()
            if q.qsize() >= 2:          # 合成跟不上就别念了，别让"嗯嗯"追着正式回答跑
                return
            self._mur_stop = False
            q.put(piece)
        except Exception:
            pass

    def _mur_worker(self):
        """只负责合成：本机 SAPI，快、不联网、不跟克隆引擎抢显存"""
        while True:
            try:
                piece = self._mur_q.get()
            except Exception:
                continue
            if getattr(self, "_mur_stop", False):
                continue
            try:
                wav = VOICE_DIR / ("tts_mur_%d.wav" % (int(time.time() * 1000) % 100000000))
                p = str(wav) if sapi_save(piece, wav, voice_locale(voice_for_text(piece, self.cfg))) else ""
            except Exception as e:
                dbg("细语合成出错 %r" % (e,))
                p = ""
            if not p:
                continue
            if getattr(self, "_mur_stop", False):
                try:
                    Path(p).unlink(missing_ok=True)
                except Exception:
                    pass
                continue
            self.sig_murmur.emit(p)

    def _mur_add(self, p):
        """主线程：收一句合成好的细语，排进小声播的队"""
        if getattr(self, "_mur_stop", False):
            try:
                Path(p).unlink(missing_ok=True)
            except Exception:
                pass
            return
        lst = getattr(self, "_mur_paths", None)
        if lst is None:
            lst = self._mur_paths = []
        if len(lst) >= 3:               # 排队太长就别念了，正式回答马上来
            try:
                Path(p).unlink(missing_ok=True)
            except Exception:
                pass
            return
        lst.append(str(p))
        self._mur_pump()

    def _mur_pump(self):
        """主线程里一句一句小声放；正式回答一开口，这里立刻被掐掉"""
        if getattr(self, "_mur_playing", False):
            try:
                playing = self.player.mode() == "playing"
            except Exception:
                playing = False
            if playing:
                return
            self._mur_playing = False
            try:
                self.player.release()
            except Exception:
                pass
        if getattr(self, "_mur_stop", False):
            self._mur_clear()
            return
        # 正式回答正在放：别拿细语去把它截断，等它说完
        if not getattr(self, "_mur_playing", False):
            try:
                if self.player.mode() == "playing":
                    lst0 = getattr(self, "_mur_paths", [])
                    while lst0:
                        try:
                            Path(lst0.pop(0)).unlink(missing_ok=True)
                        except Exception:
                            pass
                    return
            except Exception:
                pass
        lst = getattr(self, "_mur_paths", [])
        while lst and not getattr(self, "_mur_playing", False):
            p = lst.pop(0)
            try:
                vol = int(self.cfg.get("murmur_vol", 240) or 240)
                if self.player.play(p, delete_after=True, volume=vol):
                    self._mur_playing = True
                    self.talking = True
                    dbg("细语在念（音量 %d）：%s" % (vol, Path(p).name))
                else:
                    Path(p).unlink(missing_ok=True)
            except Exception:
                try:
                    Path(p).unlink(missing_ok=True)
                except Exception:
                    pass
        if lst or getattr(self, "_mur_playing", False):
            t = getattr(self, "_mur_timer", None)
            if t is None:
                t = self._mur_timer = QTimer(self)
                t.setInterval(120)
                t.timeout.connect(self._mur_pump)
            if not t.isActive():
                t.start()

    def _mur_clear(self):
        """把没放的那些细语文件删掉，计时器也停"""
        lst = getattr(self, "_mur_paths", None)
        if lst:
            for p in list(lst):
                try:
                    Path(p).unlink(missing_ok=True)
                except Exception:
                    pass
            lst.clear()
        t = getattr(self, "_mur_timer", None)
        if t is not None and t.isActive():
            t.stop()

    def stop_murmur(self):
        """正式回答要开口了：排队的细语全丢掉，正在嘟囔的那句掐掉"""
        self._mur_stop = True
        self._mur_buf = ""
        try:
            q = getattr(self, "_mur_q", None)
            while q is not None and not q.empty():
                q.get_nowait()
        except Exception:
            pass
        self._mur_clear()
        try:
            if self.player.mode() == "playing":
                self.player.stop()
        except Exception:
            pass
        try:
            self.player.release()
        except Exception:
            pass
        self._mur_playing = False

    def speak(self, text):
        # 后台线程（模型答完、语音听完）也会调到这里：Qt 控件只能在主线程碰，
        # 否则后台抢着 show() 气泡会和界面互相等锁，整个萌宠直接卡死没反应。
        if not self._on_main_thread():
            self.sig_murmur_off.emit()      # 让主线程先把细语掐掉
            self.sig_say.emit(text)
            return
        # 正式回答开口：先把细语掐掉，音量交还给正常说话
        try:
            self.stop_murmur()
        except Exception:
            pass
        dbg("speak: %r voice=%s" % (str(text)[:40], self.cfg.get("voice")))
        # 气泡留得够久：一句能看完，长句留更久（之前 6.5 秒常常没读完就没了）
        ms = max(6500, min(22000, int(len(str(text or "")) * 420)))
        self.bubble_say(text, ms)
        threading.Thread(target=self._say_once_play, args=(text,), daemon=True).start()

    def _say_once_play(self, text):
        """正式回答：合成好就立刻放（不放心里那层，主线程只负责出声）"""
        try:
            p = self._tts_once(text)
        except Exception:
            p = ""
        if p:
            self.sig_play.emit(p)

    def _on_main_thread(self):
        """当前是不是 GUI 主线程"""
        try:
            app = QApplication.instance()
            return app is None or QThread.currentThread() is app.thread()
        except Exception:
            return True

    def _ensure_clone(self):
        """克隆服务（11435）没开就把它拉起来——只拉进程，不装东西。
        没装克隆库（纯净版）就别折腾，免得每次都白等。"""
        if port_alive(11435):
            return False
        try:
            if getattr(self, "_clone_try", 0) and time.time() - self._clone_try < 120:
                return False
            self._clone_try = time.time()
            import importlib.util
            if not engine_has("f5_tts"):
                return False
            exe = str(brain_python()) if brain_python() else ""
            if not exe:
                return False
            log = open(Path(os.environ.get("TEMP", ".")) / "pet_clone.log", "ab")
            env = dict(os.environ, HF_ENDPOINT="https://hf-mirror.com", PYTHONIOENCODING="utf-8")
            subprocess.Popen([exe, str(BASE / "clone_tts.py"), "--serve", "--port", "11435"],
                             cwd=str(BASE), stdout=log, stderr=log, env=env, **_no_window())
            dbg("克隆服务：已拉起（首次要几十秒加载音色）")
            return True
        except Exception:
            dbg("拉克隆服务失败：" + traceback.format_exc()[-160:])
            return False

    def _tts_once(self, text):
        """合成一句话，返回音频路径（空串=没合成出来）。放不放、谁来放，交给调用方"""
        stamp = int(time.time() * 1000) % 100000000
        mp3 = VOICE_DIR / f"tts_{stamp}.mp3"
        ok = False
        v = str(self.cfg.get("voice") or "")
        if v == "master" or v.startswith("clone:"):
            # 用克隆出来的声音：master 是主人自己攒的样本，clone:<名字> 是音色库里的
            ref = REF_WAV
            ref_txt = ""
            if v.startswith("clone:"):
                name = v.split(":", 1)[1]
                ref = VOICES_DIR / name / "ref.wav"
                t = VOICES_DIR / name / "ref.txt"
                ref_txt = t.read_text(encoding="utf-8").strip() if t.exists() else ""
            launched = False
            if not port_alive(11435) and self._ensure_clone():
                launched = True
                self.sig_toast.emit("克隆引擎没开，我把它拉起来了；这句先用官方音色顶一下")
            p = clone_tts_save(text, ref=ref, ref_text=ref_txt, timeout=180)
            if not p and launched:
                # 刚拉起来的服务在加载权重（几十秒）：等它一下再重试一次，别急着降级到官方音色
                for _i in range(40):
                    if port_alive(11435):
                        break
                    time.sleep(2)
                p = clone_tts_save(text, ref=ref, ref_text=ref_txt, timeout=180)
            if p:
                return p
            # 分清两种失败：没参考音（要引导录样本）vs 引擎/依赖问题
            if not (ref and Path(ref).exists()) and not REF_WAV.exists():
                self.sig_toast.emit("还没有参考音：先说两句让我录下来，克隆才有声音")
            else:
                self.sig_toast.emit("克隆声音没合成出来（可在面板补装克隆运行库），先用官方音色顶着")
        v_pick = voice_for_text(text, self.cfg)
        v_use = (v_pick if v_pick and v_pick not in ("master",) and not v_pick.startswith("clone:")
                 else "zh-CN-XiaoyiNeural")
        # 断网时 edge-tts 必然失败还得白等 9 秒：先判一下网，网不通就直接走本地语音包
        now = time.time()
        if now - getattr(self, "_net_ts", 0) > 30:
            self._net_ts = now
            self._net_ok = net_on() and self._net_quick("speech.platform.bing.com", 1.2, 1.8)
        net = bool(getattr(self, "_net_ok", True)) and net_on()
        ok = False
        if net:
            try:
                ok = edge_tts_save(text, v_use, self.cfg.get("rate", "+8%"), mp3)
            except Exception as e:
                print("edge-tts 失败:", e)
                dbg("edge-tts 异常: %r" % (e,))
            if ok:
                dbg("TTS 成功：%s" % mp3.name)
                pack_save(text, v_use, mp3)      # 这句也存进本地语音包，下次没网照样原音色
                return str(mp3)
        hit = voice_pack_hit(text, v_use)
        if hit:
            dbg("TTS 用本地语音包：%s" % Path(hit).name)
            self.sig_play.emit(hit)
            return
        # 这句没预录过：用本机克隆引擎按"同一个音色"现合成（断网也有声音，还是那个嗓子）
        lref, ltxt = local_voice_ref(v_use)
        if lref is not None and engine_ready():
            if port_alive(11435) or self._ensure_clone():
                lp = clone_tts_save(text, ref=lref, ref_text=ltxt, timeout=180)
                if lp:
                    dbg("TTS 本地音色合成：%s <- %s" % (Path(lp).name, v_use))
                    self.sig_play.emit(lp)
                    return
        if not ok:
            wav = VOICE_DIR / f"tts_{stamp}.wav"
            try:
                ok = sapi_save(text, wav, voice_locale(v_use))
            except Exception as e:
                print("SAPI 失败:", e)
                dbg("SAPI 异常: %r" % (e,))
            if ok:
                dbg("TTS 用本机语音：%s" % wav.name)
                self.sig_play.emit(str(wav))
                return
            dbg("TTS 全部失败")
            self.sig_toast.emit("朗读失败：联网 TTS 和本机语音都不可用")
            return

    def _do_play(self, path):
        p = str(path)
        try:
            tmp = (Path(p).parent == VOICE_DIR and Path(p).name.startswith("tts_"))
        except Exception:
            tmp = False
        if self.player.play(p, delete_after=tmp):
            self.talking = True
        else:
            if tmp:                       # 没放出来也别留着这个临时文件
                try:
                    Path(p).unlink(missing_ok=True)
                except Exception:
                    pass
            self.toast("音频播放失败")

    # ---------------- 我的声音（克隆） ---------------- #
    def keep_master_sample(self, wav, text, sec=None):
        """每次说话留一份样本，攒够就能克隆成「我的声音」"""
        try:
            import shutil
            sec = sec if sec else wav_seconds(wav)
            if sec < 1.2 or not (text or "").strip():
                return
            if len(text.strip()) < 2:
                return
            SAMPLE_DIR.mkdir(exist_ok=True)
            files = sorted(SAMPLE_DIR.glob("s_*.wav"))
            total = sum(wav_seconds(f) for f in files)
            if total >= 180:          # 攒够 3 分钟就不再存了，够用
                return
            stamp = int(time.time() * 1000)
            shutil.copyfile(wav, SAMPLE_DIR / f"s_{stamp}.wav")
            (SAMPLE_DIR / f"s_{stamp}.txt").write_text(text.strip(), encoding="utf-8")
            total += sec
            if total >= 8 and not REF_WAV.exists():
                self.sig_toast.emit(f"你的声音样本够 {total:.0f} 秒了：右键 → 声音 → 用我的声音说话")
        except Exception as e:
            print("存样本失败:", e)

    def sample_seconds(self):
        try:
            return sum(wav_seconds(f) for f in SAMPLE_DIR.glob("s_*.wav"))
        except Exception:
            return 0.0

    def build_master_ref(self):
        """从攒下的样本里挑一段最合适的当参考音（F5 只要有 5～15 秒就够）"""
        import shutil
        SAMPLE_DIR.mkdir(exist_ok=True)
        cand = []
        for f in sorted(SAMPLE_DIR.glob("s_*.wav")):
            sec = wav_seconds(f)
            t = f.with_suffix(".txt")
            txt = t.read_text(encoding="utf-8").strip() if t.exists() else ""
            if 2.5 <= sec <= 14.0 and len(txt) >= 2:
                cand.append((f, sec, txt))
        if not cand:
            self.toast("样本还太少：先用语音对话说几句（每句 3 秒以上）")
            return False
        cand.sort(key=lambda x: (abs(x[1] - 7.0), -len(x[2])))
        f, sec, txt = cand[0]
        shutil.copyfile(f, REF_WAV)
        REF_TXT.write_text(txt, encoding="utf-8")
        self.toast(f"参考音好了：{sec:.1f} 秒。现在可以勾「用我的声音说话」")
        return True

    def use_my_voice(self, checked):
        if checked:
            if not REF_WAV.exists() and not self.build_master_ref():
                self.cfg["voice"] = "zh-CN-XiaoxiaoNeural"
                save_cfg(self.cfg)
                return
            self.cfg["voice"] = "master"
            save_cfg(self.cfg)
            self.toast("以后用你的声音念（要先开着 启动我的声音.bat）")
        else:
            self.cfg["voice"] = self.cfg.get("voice_backup") or "zh-CN-XiaoxiaoNeural"
            if self.cfg["voice"] == "master":
                self.cfg["voice"] = "zh-CN-XiaoxiaoNeural"
            save_cfg(self.cfg)
            self.toast("用回官方音色")

    def clear_voice_samples(self):
        n = 0
        for f in list(SAMPLE_DIR.glob("*")):
            try:
                f.unlink()
                n += 1
            except OSError:
                pass
        self.toast(f"已清空 {n} 个样本文件")

    def open_sample_dir(self):
        SAMPLE_DIR.mkdir(exist_ok=True)
        os.startfile(str(SAMPLE_DIR))

    def stop_audio(self):
        self.player.stop()
        self.player.close()
        self.talking = False

    def poll_player(self):
        if self.talking and self.player.mode() in ("stopped", ""):
            self.talking = False
            try:
                self.player.release()      # 播完就关设备、删掉这句的临时音频
            except Exception:
                pass
        try:
            self.click.cleanup()      # 回收已播完的敲键声缓冲
        except Exception:
            pass

    # ---------------- 形象替换 ---------------- #
    def ask_image(self):
        fs, _ = QFileDialog.getOpenFileNames(
            self, "选择形象图（可一次选两张：闭嘴图 + 张口图）",
            str(Path.home()), "图片 (*.png *.webp *.jpg *.jpeg *.bmp)")
        if fs:
            self.import_character(fs)

    def build_mouth_layer(self):
        """从「闭嘴图 + 张口图」里只裁出嘴那一小块，羽化后存成 mouth_open.png + mouth.json"""
        import numpy as np

        a_p, b_p = ASSETS / "character.png", ASSETS / "character_open.png"
        if not a_p.exists() or not b_p.exists():
            return False
        qa = QImage(str(a_p)).convertToFormat(QImage.Format_ARGB32)
        qb = QImage(str(b_p)).convertToFormat(QImage.Format_ARGB32)
        if qa.size() != qb.size():
            self.toast("两张图尺寸不一致，没法自动找嘴；请用同尺寸的闭嘴图和张口图")
            return False
        w, h = qa.width(), qa.height()
        A = np.frombuffer(qa.constBits(), np.uint8).reshape(h, qa.bytesPerLine() // 4, 4)[:, :w, :].astype(np.int16)
        B = np.frombuffer(qb.constBits(), np.uint8).reshape(h, qb.bytesPerLine() // 4, 4)[:, :w, :].astype(np.int16)
        d = (np.abs(B[:, :, :3] - A[:, :, :3]).sum(axis=2) / 3.0).astype(np.float32)
        valid = (A[:, :, 3] > 32) & (B[:, :, 3] > 32)  # 只比较两图都不透明的像素（透明区 RGB 无意义）
        if not valid.any():
            self.toast("两张图都是全透明的？检查一下 PNG 的 alpha")
            return False
        d[~valid] = 0.0
        thr = float(min(200.0, max(60.0, np.percentile(d[valid], 99.0) * 1.15)))
        mask = d > thr
        if int(mask.sum()) < 40:
            self.toast("两张图几乎一样，找不到嘴；请确认张口图真的张了嘴")
            return False
        # 只保留最大的连通块，避免把全图的细微差别算进来
        ys, xs = np.where(mask)
        pts = set(zip(ys.tolist(), xs.tolist()))
        seen, best = set(), []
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
            if len(comp) > len(best):
                best = comp
        if len(best) < 40:
            self.toast("没找到明显的嘴部差异；可换一张只有嘴不同的张口图")
            return False
        cys = [p[0] for p in best]
        cxs = [p[1] for p in best]
        pad = max(14, int(min(w, h) * 0.016))
        x0 = max(0, min(cxs) - pad); x1 = min(w, max(cxs) + 1 + pad)
        y0 = max(0, min(cys) - pad); y1 = min(h, max(cys) + 1 + pad)
        if (x1 - x0) * (y1 - y0) > 0.55 * w * h:
            self.toast("差异范围太大（超过半张图），叠上去会整张闪；请只改嘴部")
            return False
        # 把「嘴」这一块整体换成张口图的像素（先把闭嘴那张的小嘴整个盖住，再向外羽化）
        in_comp = np.zeros((h, w), bool)
        in_comp[np.array([p[0] for p in best]), np.array([p[1] for p in best])] = True
        # 填掉内部空洞，让它成为一个实心块
        holes = ~in_comp
        hx0, hy0 = max(0, min(cxs) - pad), max(0, min(cys) - pad)
        hx1, hy1 = min(w, max(cxs) + 1 + pad), min(h, max(cys) + 1 + pad)
        sub = in_comp[hy0:hy1, hx0:hx1].copy()
        reach = np.zeros_like(sub)
        stack = [(y, x) for y in range(sub.shape[0]) for x in (0, sub.shape[1] - 1)]
        stack += [(y, x) for x in range(sub.shape[1]) for y in (0, sub.shape[0] - 1)]
        while stack:
            y, x = stack.pop()
            if 0 <= y < sub.shape[0] and 0 <= x < sub.shape[1] and not sub[y, x] and not reach[y, x]:
                reach[y, x] = True
                stack += [(y + 1, x), (y - 1, x), (y, x + 1), (y, x - 1)]
        sub = sub | (~reach)
        for _ in range(5):  # 膨胀几像素，确保旧的小嘴也被盖住
            p2 = sub.copy()
            p2[1:, :] |= sub[:-1, :]; p2[:-1, :] |= sub[1:, :]
            p2[:, 1:] |= sub[:, :-1]; p2[:, :-1] |= sub[:, 1:]
            sub = p2
        cw, ch = x1 - x0, y1 - y0
        weight = sub[:ch, :cw].astype(np.float32)
        for _ in range(4):  # 模糊出羽化边缘
            w2 = weight.copy()
            w2[1:, :] += weight[:-1, :]; w2[:-1, :] += weight[1:, :]
            w2[:, 1:] += weight[:, :-1]; w2[:, :-1] += weight[:, 1:]
            weight = w2 / 5.0
        weight = np.clip(weight * 1.6, 0.0, 1.0)
        rgb_a = A[y0:y1, x0:x1, :3].astype(np.float32)
        rgb_b = B[y0:y1, x0:x1, :3].astype(np.float32)
        rgb = rgb_a * (1 - weight[:, :, None]) + rgb_b * weight[:, :, None]
        alpha = A[y0:y1, x0:x1, 3].astype(np.float32) * weight
        C = np.dstack([rgb, alpha]).clip(0, 255).astype(np.uint8)
        out = QImage(C.data, cw, ch, cw * 4, QImage.Format_ARGB32).copy()
        out.save(str(ASSETS / "mouth_open.png"), "PNG")
        rel = {"mx": round((x0 + cw / 2) / w * 100, 2),
               "my": round((y0 + ch / 2) / h * 100, 2),
               "mw": round(cw / w * 100, 2),
               "mh": round(ch / h * 100, 2)}
        try:
            (ASSETS / "mouth.json").write_text(json.dumps(rel, ensure_ascii=False), encoding="utf-8")
        except Exception as e:
            print("写 mouth.json 失败:", e)
        print("嘴部图层:", rel, "crop", cw, ch)
        return True

    def pick_character(self):
        """换形象：只选一张（闭嘴图）也行；想嘴动得准，就一次选两张——第一张闭嘴、第二张张嘴"""
        files, _ = QFileDialog.getOpenFileNames(
            self, "选形象图：第一张闭嘴、第二张张嘴（只选一张也可以）",
            str(Path.home()), "图片 (*.png *.webp *.jpg *.jpeg *.bmp *.tif *.tiff)")
        if not files:
            return
        if len(files) > 2:
            files = files[:2]
        self.import_character(files)

    def import_character(self, paths):
        """把拖进来的图存成一个新形象（名字＝图片文件名），立刻换上并记进列表"""
        global ASSETS
        try:
            src = Path(paths[0])
            name = safe_char_name(src.stem)
            target = CHAR_LIB / name
            old = (target / "character.png").exists()
            msg = import_character_files(target, paths)
        except Exception as e:
            self.toast(f"导入失败：{e}")
            return
        ASSETS = target
        self.cfg["character"] = name
        self.cfg["use_image"] = True
        save_cfg(self.cfg)
        self.reload_image()
        self.load_hands()
        self.key_flashes = []
        self.tray_icon = None
        self.update()
        head = ("同名形象已更新：「%s」" % name) if old else ("已存进形象列表：「%s」" % name)
        body = head + "\n" + msg
        if len(paths) < 2:
            body += "\n嘴要是对不准：把张口那张拖进来时会自动找嘴；还偏就用框嘴工具（菜单里已不挂入口）"
        self.toast(body, 6000)
        QTimer.singleShot(1300, lambda: self.toast("右键 → 形象（%d 个）可以随时换回来" % len(self.character_dirs()), 4200))

    # ---- 形象列表（assets_lib 下每个文件夹就是一个形象） ----
    def character_dirs(self):
        out = []
        try:
            for d in sorted(CHAR_LIB.iterdir(), key=lambda x: x.name.lower()):
                if d.is_dir() and (d / "character.png").exists():
                    out.append(d.name)
        except Exception:
            pass
        return out

    def current_character(self):
        try:
            if ASSETS.parent == CHAR_LIB:
                return ASSETS.name
        except Exception:
            pass
        return ""

    def use_character(self, name):
        """切换到形象列表里的某个"""
        global ASSETS
        d = CHAR_LIB / name
        if not (d / "character.png").exists():
            self.toast("这个形象里没有 character.png")
            return
        ASSETS = d
        self.cfg["character"] = name
        self.cfg["use_image"] = True
        save_cfg(self.cfg)
        self.reload_image()
        self.load_hands()
        self.key_flashes = []
        self.update()
        self.toast("已换成「%s」" % name)

    def open_char_lib(self):
        try:
            os.startfile(str(CHAR_LIB))
        except Exception:
            self.toast("打不开形象文件夹：%s" % CHAR_LIB)

    def dragEnterEvent(self, ev):
        md = ev.mimeData()
        if md.hasUrls():
            for u in md.urls():
                if u.toLocalFile().lower().endswith((".png", ".webp", ".jpg", ".jpeg", ".bmp", ".tif", ".tiff")):
                    self.drop_hint = True
                    self.update()
                    ev.acceptProposedAction()
                    return
        ev.ignore()

    def dragLeaveEvent(self, ev):
        self.drop_hint = False
        self.update()
        super().dragLeaveEvent(ev)

    def dropEvent(self, ev):
        self.drop_hint = False
        paths = [u.toLocalFile() for u in ev.mimeData().urls() if u.toLocalFile()]
        if paths:
            ev.acceptProposedAction()
            self.update()
            self.import_character(paths)
        else:
            self.update()

    def ask_open_image(self):
        f, _ = QFileDialog.getOpenFileName(self, "选择张口图（与形象同尺寸、同位置）",
                                          str(ASSETS), "图片 (*.png *.webp)")
        if not f:
            return
        try:
            pm = QPixmap(f)
            if pm.isNull():
                raise ValueError("无法读取图片")
            pm.save(str(ASSETS / "character_open.png"), "PNG")
            ok = self.build_mouth_layer()
            self.reload_image()
            self.update()
            if ok:
                self.toast("已从两张图里裁出嘴部图层：现在说话只有嘴会开合")
            else:
                self.toast("已存下张口图，但没自动裁出嘴图层，可用「修口型」调位置")
        except Exception as e:
            self.toast(f"设置失败：{e}")

    def use_image_again(self):
        self.cfg["use_image"] = True
        save_cfg(self.cfg)
        self.reload_image()
        self.update()
        if self.img is None:
            self.toast("assets 里还没有立绘：character.png")
        else:
            self.toast("已用回立绘形象")

    def ask_mouth_calib(self):
        """可视化修口型：拖框圈嘴 → 保存并生效"""
        if not (ASSETS / "character.png").exists():
            self.toast("这个形象里没有 character.png")
            return
        dlg = MouthCalibDialog(self, ASSETS)
        if dlg.exec() == QDialog.Accepted and dlg.saved:
            self.cfg["mouth_k"] = round(dlg.kval, 2)
            save_cfg(self.cfg)
            self.reload_image()
            self.key_flashes = []
            self.update()
            self.toast("口型已更新：说到哪嘴就张到哪", 4200)


    def _ollama_warmup(self, model):
        """让 ollama 真的把模型读进显存（keep_alive 30 分钟）"""
        import urllib.request
        try:
            body = json.dumps({"model": model, "prompt": "你好", "stream": False,
                               "keep_alive": "30m"}).encode("utf-8")
            req = urllib.request.Request("http://127.0.0.1:11434/api/generate", data=body,
                                         headers={"Content-Type": "application/json"})
            with urllib.request.urlopen(req, timeout=180) as r:
                r.read()
            dbg("ollama warmup ok: %s" % model)
            return True
        except Exception as e:
            dbg("ollama warmup 失败 %r" % (e,))
            return False

    def quit_app(self):
        # 依赖/模型正在装的时候先拦一下：这时候退出，会把环境装成半截
        try:
            import env_check
            if env_check.BUSY.get("on"):
                from PySide6.QtWidgets import QMessageBox as _MB
                r = _MB.question(
                    self, "依赖 / 模型还在安装",
                    "现在退出会中断安装，可能留下装一半的依赖或模型（下次还得重来）。\n\n"
                    "建议等它装完再退。真要现在退出吗？",
                    _MB.No, _MB.No)
                if r != _MB.Yes:
                    self.toast("好，先不退出，等它装完")
                    return
                try:
                    env_check.BUSY["on"] = False
                except Exception:
                    pass
        except Exception:
            pass
        # 记住位置，然后走「道别 → 滑出右边 → 退出」的动画
        self.cfg["x"], self.cfg["y"] = self.x(), self.y()
        save_cfg(self.cfg)
        try:
            if getattr(self, "meter", None) is not None:
                self.meter.running = False
        except Exception:
            pass
        self.farewell_quit()

    def stop_anim(self):
        self.anim = None
        self.particles = []
        self.shake = 0.0
        self.update()

    # ---------------- 鼠标 ---------------- #
    def enterEvent(self, e):
        super().enterEvent(e)
        self._arm_wheel_hint()          # 停半秒就告诉她「滚轮能缩放」

    def leaveEvent(self, e):
        super().leaveEvent(e)
        t = getattr(self, "_wheel_hint_t", None)
        if t is not None and t.isActive():
            t.stop()                    # 走开就不提示了
        try:
            self._orb_tip_hide()
        except Exception:
            pass

    def _arm_wheel_hint(self):
        """鼠标进到她身上时挂一个 0.5 秒的闹钟：停够 0.5 秒才出引导，划过去不算"""
        try:
            if self.cfg.get("pet_locked"):          # 锁着时滚轮本来就不生效，不弹
                return
            if int(self.cfg.get("wheel_hint", 0) or 0) >= 4:   # 教过几回就别再烦人
                return
        except Exception:
            return
        t = getattr(self, "_wheel_hint_t", None)
        if t is None:
            t = QTimer(self)
            t.setSingleShot(True)
            t.setInterval(500)
            t.timeout.connect(self._show_wheel_hint)
            self._wheel_hint_t = t
        t.start()

    def _show_wheel_hint(self):
        if not HINTS_ENABLED:
            return          # 引导卡已全部停用
        try:
            if self.cfg.get("pet_locked"):
                return
            h = getattr(self, "_wheel_hint", None)
            if h is None:
                h = WheelHint()
                self._wheel_hint = h
            g = self.frameGeometry()
            scr = (QGuiApplication.screenAt(g.center()) or QGuiApplication.primaryScreen()).availableGeometry()
            w, hh = h._W, h._H
            x = g.right() + 10
            if x + w > scr.right() - 6:
                x = g.left() - w - 10
            x = max(scr.left() + 6, min(x, scr.right() - w - 6))
            y = g.top() + int(g.height() * 0.18)
            y = max(scr.top() + 6, min(y, scr.bottom() - hh - 6))
            h.move(int(x), int(y))
            h.start()
            try:
                self.cfg["wheel_hint"] = int(self.cfg.get("wheel_hint", 0) or 0) + 1
                save_cfg(self.cfg)
            except Exception:
                pass
        except Exception:
            dbg("缩放提示弹不出来：" + traceback.format_exc()[-300:])

    def _dismiss_wheel_hint(self):
        h = getattr(self, "_wheel_hint", None)
        if h is not None and h.isVisible():
            h._dismiss()

    def _in_resize_corner(self, pos):
        m = 26
        return pos.x() > self.width() - m and pos.y() > self.height() - m

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton:
            # 先看是不是点在聊天图标上：点它只开/收聊天窗，不当拖拽
            if self._upd_badge_on() and self._upd_rect().contains(e.position()):
                self._upd_press = True
                e.accept()
                return
            if self._lock_hit().contains(e.position()):
                self._lock_press = True      # 桌角那把锁：锁着也要能点（就靠它解锁）
                e.accept()
                return
            if self._orb_rect().contains(e.position()):
                self._orb_press = True
                e.accept()
                return
            if self.cfg.get("pet_locked"):
                e.accept()
                return
            if self._in_resize_corner(e.position().toPoint()):
                self._resizing = True
                self._resize_from = (e.globalPosition().toPoint().x(), self.width())
                e.accept()
                return
            self._drag_off = e.globalPosition().toPoint() - self.frameGeometry().topLeft()
            e.accept()

    def mouseDoubleClickEvent(self, e):
        """备用入口：右键菜单被系统吃掉时，双击她也能开同一个菜单"""
        if e.button() == Qt.LeftButton and not self.cfg.get("pet_locked"):
            try:
                self._drag_off = None
                self._popup_menu(e.globalPosition().toPoint())
            except Exception:
                dbg("双击开菜单失败：" + traceback.format_exc()[-500:])
            e.accept()
            return
        super().mouseDoubleClickEvent(e)

    def mouseMoveEvent(self, e):
        if self._lock_press:        # 按在锁上拖着走：不算拖窗
            e.accept()
            return
        if self._orb_press or self._upd_press:   # 按在图标上拖着走：不算拖窗
            e.accept()
            return
        if self._resizing and self._resize_from:
            dx = e.globalPosition().toPoint().x() - self._resize_from[0]
            self.apply_scale((self._resize_from[1] + dx) / self.base_w)
            e.accept()
            return
        if self._drag_off is not None and e.buttons() & Qt.LeftButton:
            self.move(e.globalPosition().toPoint() - self._drag_off)
            e.accept()
            return
        over = self._orb_rect().contains(e.position())
        if over != self._orb_hover:
            self._orb_hover = over
            if over:
                self._orb_tip_arm()          # 停够半秒多：冒出「按小键盘 .」
            else:
                self._orb_tip_hide()
            self.update(self._orb_rect().toRect().adjusted(-10, -10, 10, 10))
        uover = bool(self._upd_badge_on() and self._upd_rect().adjusted(-3, -3, 3, 3).contains(e.position()))
        if uover != self._upd_hover:
            self._upd_hover = uover
            self.update(self._upd_rect().toRect().adjusted(-14, -14, 170, 14))
        lover = self._lock_hit().contains(e.position())
        if lover != self._lock_hover:
            self._lock_hover = lover
            self.update(self._lock_rect().toRect().adjusted(-10, -10, 10, 10))
        self.setCursor(Qt.PointingHandCursor if (over or uover or lover) else
                       (Qt.SizeFDiagCursor if self._in_resize_corner(e.position().toPoint())
                        else Qt.ArrowCursor))

    def mouseReleaseEvent(self, e):
        if self._lock_press:
            was = self._lock_hit().contains(e.position())
            self._lock_press = False
            if was:
                self.toggle_lock(not bool(self.cfg.get("pet_locked")))
            e.accept()
            return
        if self._upd_press:
            was = bool(self._upd_badge_on() and self._upd_rect().adjusted(-3, -3, 3, 3).contains(e.position()))
            self._upd_press = False
            if was:
                self._upd_click()
            e.accept()
            return
        if self._orb_press:
            was = self._orb_rect().contains(e.position())
            self._orb_press = False
            if was:
                self._orb_open_chat()
            e.accept()
            return
        if self._resizing:
            self._resizing = False
            self._resize_from = None
            save_cfg(self.cfg)
            return
        if self._drag_off is not None:
            self._drag_off = None
            self.cfg["x"], self.cfg["y"] = self.x(), self.y()
            save_cfg(self.cfg)

    def mouseDoubleClickEvent(self, e):
        if e.button() == Qt.LeftButton:
            if self._lock_hit().contains(e.position()):
                e.accept()
                return                      # 锁上双击别顺手把聊天窗也开了
            if self._upd_badge_on() and self._upd_rect().adjusted(-3, -3, 3, 3).contains(e.position()):
                e.accept()
                return                      # ▲ 上双击别顺手把聊天窗也开了
            if self._orb_rect().contains(e.position()):
                e.accept()
                return                      # 图标上双击别又开一遍聊天窗
            self.open_chat_panel()      # 双击直接开聊天窗（原来那个"朗读文字"已下架）

    def wheelEvent(self, e):
        self._dismiss_wheel_hint()       # 自己会滚了就不用看着引导了
        if self.cfg.get("pet_locked"):
            return
        self.apply_scale(self.scale + (0.06 if e.angleDelta().y() > 0 else -0.06))
        save_cfg(self.cfg)

    # ---------------- 动画 ---------------- #
    def tick(self):
        now = time.time()
        dt = min(0.1, max(0.0, now - self._last))
        self._last = now
        self.update_anim(dt)

        # 眨眼
        if now > self._blink_t + 0.16:
            self.blink = max(0.0, self.blink - 0.22)
            if self.blink <= 0.0 and now > self._blink_t + 0.5:
                self._blink_t = now + random.uniform(2.5, 6.0)
        if now > self._blink_t:
            self.blink = min(1.0, self.blink + 0.35)

        # 目标开合度
        mtr = getattr(self, "meter", None)      # 录音时可能临时让出设备，别让嘴型代码炸
        rms = mtr.rms if mtr is not None else 0.0
        # 正在录音（我按着键说话）时，直接拿录音流的电平，最快也最准
        lv, lv_t = _REC_LV
        if lv > 0 and (time.time() - lv_t) < 0.40:
            rms = max(rms, lv)
        if isinstance(mtr, MicMeter):           # 麦克风电平比回环小，得放大
            gate = float(self.cfg.get("mic_gate", 0.004))
            span = float(self.cfg.get("mic_span", 0.085))
        else:
            gate = float(self.cfg.get("meter_gate", 0.006))
            span = float(self.cfg.get("meter_span", 0.11))
        raw = max(0.0, rms - gate) / max(span, 1e-4)
        raw = min(1.0, raw) ** 0.62 * self.sensitivity

        # 自己说话时一定张嘴：麦克风里未必收得到自己的声音
        if self.talking:
            t = now * 9.0
            syn = 0.45 + 0.35 * math.sin(t) * math.sin(t * 0.37 + 1.1)
            syn *= 0.65 + 0.35 * random.random()
            raw = max(raw, syn)

        if raw > self.open_:
            self.open_ += (raw - self.open_) * 0.55
        else:
            self.open_ += (raw - self.open_) * 0.20
        self.open_ = max(0.0, min(1.0, self.open_))
        self._phase += 0.05
        self.update()

    # ---------------- 绘制 ---------------- #
    def paintEvent(self, ev):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing, True)
        p.setRenderHint(QPainter.SmoothPixmapTransform, True)
        w, h = self.width(), self.height()
        if self.shake > 0.2:
            p.translate(math.sin(self._shake_phase) * self.shake * self.scale,
                        math.cos(self._shake_phase * 1.7) * self.shake * 0.55 * self.scale)
        if self.img is not None:
            self.paint_image_mode(p, w, h)
        else:
            p.save()
            p.scale(self.scale, self.scale)
            self.paint_vector(p)
            p.restore()
        if self.drop_hint:
            # 拖图进来时给个明显提示：虚线框 + 「松手就换形象」
            pen = QPen(QColor(255, 130, 190, 235), max(2.0, 3.0 * self.scale))
            pen.setStyle(Qt.DashLine)
            p.setPen(pen)
            p.setBrush(QColor(255, 200, 225, 40))
            inset = 4 * self.scale
            p.drawRoundedRect(QRectF(inset, inset, w - 2 * inset, h - 2 * inset),
                              12 * self.scale, 12 * self.scale)
            p.setBrush(Qt.NoBrush)
            f = p.font()
            f.setPixelSize(max(11, int(13 * self.scale)))
            f.setBold(True)
            p.setFont(f)
            txt = "松手就换形象"
            tw = p.fontMetrics().horizontalAdvance(txt)
            ty = 30 * self.scale
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(255, 120, 180, 225))
            p.drawRoundedRect(QRectF((w - tw) / 2 - 8, ty - 14 * self.scale,
                                     tw + 16, 26 * self.scale), 9 * self.scale, 9 * self.scale)
            p.setPen(QColor(255, 255, 255))
            p.drawText(QRectF(0, ty - 12 * self.scale, w, 24 * self.scale),
                       Qt.AlignHCenter | Qt.AlignVCenter, txt)
        self._paint_orb(p)          # 聊天气泡直接叠在人物图上（头像右上方）
        self._paint_lock(p)         # 桌角那把锁：点一下锁住／解开位置
        self._paint_upd_badge(p)    # 有新版本时，气泡左上角挂一颗跳动的 ▲
        self._paint_orb_tip(p)      # 鼠标压在图标上停一会儿：告诉一句「按小键盘 . 弹出聊天框」
        p.end()

    def paint_image_mode(self, p, w, h):
        pm = self.img
        scaled = self.scaled_cached(pm, w, h)
        ox = (w - scaled.width()) / 2
        oy = h - scaled.height()
        bob = math.sin(self._phase) * 1.5 * self.scale
        # 敲键时的整体轻弹（上下 + 极轻微缩放），远处也看得出手在敲
        dtb = time.time() - self.bob_t0
        if 0 <= dtb < 0.20:
            k = 1.0 - dtb / 0.20
            bob += 3.2 * self.scale * k * (0.7 + 0.3 * abs(math.sin(dtb * 62.0)))
        p.drawPixmap(int(ox), int(oy + bob), scaled)
        if self.open_ > 0.02 and self.mouth is not None:
            # 只把「张嘴」那一小块叠上去，随音量淡入
            rel = self.mouth_rel
            mx = rel["mx"] / 100 * scaled.width() + ox
            my = rel["my"] / 100 * scaled.height() + oy + bob
            mw = rel["mw"] / 100 * scaled.width()
            mh = rel["mh"] / 100 * scaled.height() * (0.72 + 0.42 * min(1.0, self.open_))
            p.setOpacity(min(1.0, self.open_ / 0.15))
            p.drawPixmap(QRectF(mx - mw / 2, my - mh / 2, mw, mh),
                         self.mouth, QRectF(self.mouth.rect()))
            p.setOpacity(1.0)
        elif self.open_ > 0.02 and self.img_open is not None:
            op = self.scaled_cached(self.img_open, w, h)
            p.setOpacity(min(1.0, self.open_ * 1.6))
            p.drawPixmap(int(ox), int(oy + bob), op)
            p.setOpacity(1.0)
        elif self.open_ > 0.02:
            # 没有嘴图层也没有张口图：把嘴那一小块原地放大，看着就是张嘴（不另画黑口，不破坏画风）
            mx = self.cfg.get("mx", 50) / 100 * scaled.width() + ox
            my = self.cfg.get("my", 37) / 100 * scaled.height() + oy + bob
            mw = max(6.0 * self.scale, self.cfg.get("mw", 9) / 100 * scaled.width())
            mh = max(4.0 * self.scale, self.cfg.get("mh", 6.5) / 100 * scaled.height())
            op = min(1.0, self.open_)
            grow = 0.10 + 0.45 * op                 # 张到最大时放大 ~1.5 倍
            sw, sh = mw * (1 - grow * 0.45), mh * (1 - grow)
            sx = max(0.0, min(scaled.width() - sw, mx - sw / 2 - ox))
            sy = max(0.0, min(scaled.height() - sh, my - sh / 2 - (oy + bob)))
            if sw > 2 and sh > 2:
                p.save()
                p.setRenderHint(QPainter.Antialiasing, True)
                clip = QPainterPath()
                clip.addEllipse(QRectF(mx - mw * 0.46, my - mh * 0.46, mw * 0.92, mh * 0.92))
                p.setClipPath(clip)
                p.drawPixmap(QRectF(mx - mw / 2, my - mh / 2, mw, mh),
                             scaled, QRectF(sx, sy, sw, sh))
                p.restore()
            else:
                p.setPen(Qt.NoPen)
                p.setBrush(QColor(126, 46, 58, int(150 + 90 * op)))
                p.drawEllipse(QRectF(mx - mw / 2, my - mh * op / 2, mw, max(1.5 * self.scale, mh * op)))

        # 双手敲击：按键后把「抬手版的手」叠上去一小会儿
        self._paint_hands(p, scaled, ox, oy, bob)

        # 立绘模式下的动作特效：发怒泛红 + 飘字母 / 飞键帽
        st = self.anim_state()
        if st and st["name"] == "angry":
            k = min(1.0, max(0.0, st["t"] / 0.4))
            p.drawPixmap(int(ox), int(oy + bob), self.tint_layer(scaled, k))
        if self.particles or self.key_flashes:
            p.save()
            p.scale(self.scale, self.scale)
            p.translate(0, (h / self.scale - self.base_h))
            self._paint_key_flashes(p)
            for q in self.particles:
                _draw_particle(p, q)
            p.restore()

    def _paint_key_flashes(self, p):
        """按键在画面里的小键盘上亮一下（键帽发光）"""
        if not self.kb_quad or not self.key_flashes:
            return
        iw = self.img.width() / self.img.height() * self.base_h
        ih = float(self.base_h)
        if iw > self.base_w:
            iw = self.base_w
            ih = self.img.height() / self.img.width() * iw
        kw = max(3.2, iw * 0.029)
        kh = max(2.6, ih * 0.013)
        p.setPen(Qt.NoPen)
        for f in self.key_flashes:
            k = 1.0 - f["age"] / f["life"]
            a = int(215 * k * k + 20)
            r = 1.0 + (1.0 - k) * 0.9
            p.setBrush(QColor(255, 205, 225, min(235, a)))
            p.drawRoundedRect(QRectF(f["x"] - kw * r / 2, f["y"] - kh * r / 2, kw * r, kh * r), 1.6, 1.6)
            p.setBrush(QColor(255, 255, 255, min(200, int(a * 0.8))))
            p.drawRoundedRect(QRectF(f["x"] - kw * 0.34, f["y"] - kh * 0.34, kw * 0.68, kh * 0.68), 1.2, 1.2)

    def _paint_hands(self, p, scaled, ox, oy, bob):
        """按键 -> 手抬离键盘一下再落回（抬手版补丁），看得出在敲"""
        if not self.cfg.get("hands_tap", True):
            return
        dt = time.time() - self.ft0
        if dt < 0 or dt > 0.26:
            return
        if dt < 0.09:
            k = 1.0
        else:
            k = max(0.0, 1.0 - (dt - 0.09) / 0.17)
        if k <= 0.02:
            return
        if self.hands_full is not None:
            # 整帧抬手版：双手同时在敲，整张图逐像素对齐，不会有接缝
            if dt <= 0.22:
                if dt < 0.11:
                    k = 1.0
                else:
                    k = max(0.0, 1.0 - (dt - 0.11) / 0.11)
                if k > 0.02:
                    fp = self.scaled_cached(self.hands_full, scaled.width(), scaled.height())
                    p.setOpacity(min(1.0, k * 1.7))
                    p.drawPixmap(int(ox), int(oy + bob), fp)
                    p.setOpacity(1.0)
            return
        if self.hand_patch is not None:
            # 抬手版：被按的那一侧抬到最高、另一侧抬一半，落手时渐变回去
            side = getattr(self, "_tap_side", "l")
            for part in self.hand_patch["parts"]:
                k2 = k if part["side"] == side else k * 0.5
                lv = "max" if k2 > 0.62 else ("mid" if k2 > 0.12 else None)
                if lv is None:
                    continue
                pix = part["layers"][lv]
                rx, ry, rw, rh = part["rect"]
                w = rw * scaled.width()
                h = rh * scaled.height()
                px = ox + rx * scaled.width()
                py = oy + bob + ry * scaled.height()
                fp = self.scaled_cached(pix, max(4, int(w)), max(4, int(h)))
                p.drawPixmap(QRectF(px, py, w, h), fp, QRectF(fp.rect()))
            return
        if not self.hands:
            return
        amp = float(self.cfg.get("hands_amp", 3.0)) * self.scale
        now = time.time()
        for h in self.hands.values():
            dt = now - h["t0"]
            if dt < 0 or dt > 0.22:
                continue
            if dt < 0.014:
                k = 1.0
            elif dt < 0.11:
                k = 1.0
            else:
                k = max(0.0, 1.0 - (dt - 0.11) / 0.11)
            if k <= 0.02:
                continue
            # 抬起后再轻轻上下颤一下，像手指在连敲
            wobble = -amp * 0.9
            if 0.014 < dt < 0.10:
                wobble = -amp * (0.55 + 0.45 * abs(math.sin((dt - 0.014) * 46.0)))
            r = h["rect"]
            px = ox + r["x"] / 100 * scaled.width()
            py = oy + bob + r["y"] / 100 * scaled.height() + wobble
            p.setOpacity(min(1.0, k * 1.7))
            p.drawPixmap(QRectF(px, py, r["w"] / 100 * scaled.width(), r["h"] / 100 * scaled.height()),
                         h["pix"], QRectF(h["pix"].rect()))
            p.setOpacity(1.0)

    def tint_layer(self, scaled, k):
        """只给角色实体部分染色（忽略半透明的阴影），避免整块红底"""
        import numpy as np
        key = (id(scaled), round(k, 2))
        hit = getattr(self, "_tint_cache", None)
        if hit and hit[0] == key:
            return hit[1]
        q = scaled.toImage().convertToFormat(QImage.Format_ARGB32)
        w, h = q.width(), q.height()
        a = np.frombuffer(q.constBits(), np.uint8).reshape(h, q.bytesPerLine() // 4, 4)[:, :w, :]
        alpha = a[:, :, 3].astype(np.float32)
        mask = np.clip((alpha - 150.0) * 3.0, 0, 255) * (0.32 * k)
        out = np.zeros((h, w, 4), np.uint8)   # 独立连续内存，避免行跨度错位
        out[:, :, 0] = 70   # B
        out[:, :, 1] = 70   # G
        out[:, :, 2] = 255  # R
        out[:, :, 3] = mask.astype(np.uint8)
        pm = QPixmap.fromImage(QImage(out.data, w, h, w * 4, QImage.Format_ARGB32).copy())
        self._tint_cache = (key, pm)
        return pm

    def paint_vector(self, p):
        draw_character(p, self.open_, self.blink, self._phase, self.anim_state())



def render_preview(out_path=None):
    """渲染几种状态对照图（闭嘴 / 说话 / 敲键盘 / 发怒），用于检查画面（不弹窗）"""
    from PySide6.QtGui import QImage
    cfg = load_cfg()
    w = PetWindow(cfg, preview=True)
    w.scale = 1.0
    w.resize(w.base_w, w.base_h)

    if w.img is not None:
        ax = w.mouth_rel["mx"] / 100 * w.base_w
        ay = w.mouth_rel["my"] / 100 * w.base_h + 14
    else:
        ax, ay = 160, 248

    letters = [{"kind": "letter", "ch": c, "x": ax + 44 + dx, "y": ay + 30 - dy,
                "vx": 0, "vy": 0, "g": 0, "age": 0.25, "life": 1.4, "rot": r,
                "size": s, "color": col}
               for c, dx, dy, r, s, col in (
                   ("a", -22, 6, -12, 15, "#9C8AD0"),
                   ("敲", 2, 22, 6, 17, "#6FA8CF"),
                   ("7", 24, 40, 14, 13, "#D06A80"),
                   ("！", -10, 58, -8, 15, "#63A57C"))]
    keys = [{"kind": "key", "x": ax - 40 + i * 26, "y": ay + 30 - i * 22, "vx": 0, "vy": 0, "g": 0,
             "age": 0.2, "life": 1.2, "rot": i * 40, "vrot": 0} for i in range(4)]

    panels = [
        ("闭嘴", 0.0, None),
        ("说话", 0.85, None),
        ("敲键盘", 0.2, {"name": "typing", "t": 1.2, "dur": 3.6, "particles": letters}),
        ("发怒", 0.92, {"name": "angry", "t": 1.72, "dur": 2.9, "particles": keys}),
    ]
    frames = []
    for title, lv, anim in panels:
        img = QImage(w.base_w, w.base_h, QImage.Format_ARGB32_Premultiplied)
        img.fill(Qt.transparent)
        p = QPainter(img)
        p.setRenderHint(QPainter.Antialiasing, True)
        p.setRenderHint(QPainter.SmoothPixmapTransform, True)
        w.open_ = lv
        w._phase = 0.6
        if w.img is not None:
            w.anim = anim["name"] if anim else None
            w.anim_dur = anim["dur"] if anim else 1.0
            w.anim_t0 = time.time() - (anim["t"] if anim else 0.0)
            w.particles = anim["particles"] if anim else []
            w.paint_image_mode(p, w.base_w, w.base_h)
            w.anim = None
            w.particles = []
        else:
            draw_character(p, lv, 0.0, 0.6, anim)
        p.end()
        frames.append(img)

    gap = 12
    total_w = w.base_w * len(frames) + gap * (len(frames) - 1)
    canvas = QImage(total_w, w.base_h, QImage.Format_ARGB32_Premultiplied)
    canvas.fill(QColor(28, 30, 38))
    p = QPainter(canvas)
    from PySide6.QtGui import QFont as _F
    for i, f in enumerate(frames):
        p.drawImage(i * (w.base_w + gap), 0, f)
        p.setPen(QColor("#8A8FA3"))
        p.setFont(_F("Microsoft YaHei", 11))
        p.drawText(i * (w.base_w + gap) + 14, 26, panels[i][0])
    p.end()
    out = Path(out_path) if out_path else (BASE / "preview_形象对照.png")
    canvas.save(str(out))
    print("saved", out, canvas.width(), canvas.height())
    return out


def _install_crash_log():
    """崩了也要留证据：pythonw 没有控制台，原生崩溃/未捕获异常默认全丢，
    这里把 faulthandler 和 excepthook 都写到 %TEMP%\\pet_crash.log"""
    path = Path(tempfile.gettempdir()) / "pet_crash.log"
    try:
        f = open(path, "a", encoding="utf-8", buffering=1)
        f.write("\n===== %s 启动 =====\n" % time.strftime("%m-%d %H:%M:%S"))
        faulthandler.enable(file=f, all_threads=True)
    except Exception:
        pass

    def _hook(exc_type, exc, tb):
        try:
            with open(path, "a", encoding="utf-8") as f2:
                f2.write("\n[%s] 未捕获异常\n" % time.strftime("%m-%d %H:%M:%S"))
                traceback.print_exception(exc_type, exc, tb, file=f2)
        except Exception:
            pass

    def _thook(args):
        try:
            with open(path, "a", encoding="utf-8") as f2:
                f2.write("\n[%s] 线程 %s 崩了\n" % (time.strftime("%m-%d %H:%M:%S"),
                                              getattr(args.thread, "name", "?")))
                traceback.print_exception(args.exc_type, args.exc_value, args.exc_traceback, file=f2)
        except Exception:
            pass

    sys.excepthook = _hook
    try:
        threading.excepthook = _thook
    except Exception:
        pass


def _other_pet_running():
    """看看这台机器上有没有别的桌宠窗口（不靠锁文件，程序被强杀留下残锁也不怕）"""
    try:
        import ctypes
        from ctypes import wintypes
        u = ctypes.windll.user32
        hit = []
        CB = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)

        def _cb(h, _l):
            if u.IsWindowVisible(h):
                n = u.GetWindowTextLengthW(h)
                if n:
                    buf = ctypes.create_unicode_buffer(n + 1)
                    u.GetWindowTextW(h, buf, n + 1)
                    t = buf.value
                    # 只认桌宠自己的标题（“桌面形象·女娃”），别把“桌面形象语音对齐”这种
                    # 别的软件窗口也算进来
                    if t in SLOT_TITLES.values() or t == "温度计" or t.startswith("桌面形象·"):
                        hit.append(t)
                        return False
            return True

        u.EnumWindows(CB(_cb), 0)
        return bool(hit)
    except Exception:
        return False


def _activate_existing():
    """把已经开着的那只 MOCO 窗口叫到前台。找到并抬起来了返回 True。
    以前这里是 MessageBoxW（模态），第二次双击的人得先点"确定"，
    加上闪屏不关，看起来就是"又卡在启动界面"。"""
    try:
        import ctypes
        from ctypes import wintypes

        u = ctypes.windll.user32
        hits = []

        @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
        def _cb(h, _l):
            try:
                if not u.IsWindowVisible(h):
                    return True
                n = u.GetWindowTextLengthW(h)
                if n <= 0:
                    return True
                buf = ctypes.create_unicode_buffer(n + 1)
                u.GetWindowTextW(h, buf, n + 1)
                if "MOCO" in buf.value:
                    hits.append(h)
            except Exception:
                pass
            return True

        u.EnumWindows(_cb, 0)
        if hits:
            u.ShowWindow(hits[0], 9)              # SW_RESTORE
            u.SetForegroundWindow(hits[0])
            return True
    except Exception:
        dbg("激活已有窗口失败：" + traceback.format_exc()[-200:])
    return False


def _kill_stale_instances():
    """上一个实例还在但不露窗口（多半卡死了）：清掉它和残留锁，让自己能起来"""
    try:
        me = os.getpid()
        import subprocess as _sp
        out = _sp.run(["tasklist", "/fi", "imagename eq MOCOAI.exe", "/fo", "csv", "/nh"],
                      capture_output=True, text=True, timeout=15, **_no_window())
        for line in (out.stdout or "").splitlines():
            parts = [x.strip('"') for x in line.split(",")]
            if len(parts) >= 2 and parts[1].isdigit() and int(parts[1]) != me:
                _sp.run(["taskkill", "/f", "/pid", parts[1]],
                        capture_output=True, timeout=15, **_no_window())
                dbg("清掉了卡住的上一个实例 PID=%s" % parts[1])
    except Exception:
        dbg("清理旧实例失败：" + traceback.format_exc()[-160:])


def _warn_dup():
    """兼容旧调用点：能激活就激活，激活不了就清掉旧的"""
    if not _activate_existing():
        _kill_stale_instances()


def _close_splash():
    """PyInstaller 的启动闪屏：窗口出来了就关掉（没带 splash 时静默跳过）"""
    try:
        import pyi_splash  # noqa: F401
        pyi_splash.close()
    except Exception:
        pass


def main():
    """外层只管一件事：不管里面怎么退出（重复启动、拿不到锁、构造报错），
    都要把启动闪屏关掉。以前闪屏只在窗口显示后关，走别的分支就一直盖着，
    看起来就是「卡在启动界面」。"""
    try:
        _main_inner()
    finally:
        _close_splash()


def _main_inner():
    _t0 = time.time()          # 启动打点用：窗口多久能露脸，日志里能看到
    setup_instance(sys.argv[1:])
    prune_voice_cache()
    try:
        # 图缓存别无限涨：菜单里那些小封面、缩放件都走 QPixmapCache，给个上限（默认小，但这里明写）
        from PySide6.QtGui import QPixmapCache
        QPixmapCache.setCacheLimit(24 * 1024)        # 24 MB
    except Exception:
        pass
    _install_crash_log()
    # 卡死自诊断：60 秒还没启动完，就把所有线程的调用栈写进 %TEMP%\pet_hang.log。
    # 只是看一眼堆在哪一行，不会杀进程，用户该等还是等。
    try:
        _hang = open(Path(tempfile.gettempdir()) / "pet_hang.log", "w", encoding="utf-8")
        INSTANCE["hang"] = _hang          # 留着句柄：抬起来之后要先关掉，才删得掉（Windows 不让删正在打开的文件）
        _hang.write("===== %s 启动超过 25 秒，以下是当时的线程栈 =====\n" % time.strftime("%Y-%m-%d %H:%M:%S"))
        _hang.flush()
        faulthandler.dump_traceback_later(25, repeat=False, file=_hang)
    except Exception:
        pass
    repair_engine_silent()      # 上次装到一半被关掉的话，这里把便携 Python 补齐
    dbg("启动 t=%.2fs（日志就绪）" % (time.time() - _t0))
    dbg("MOCO %s 启动｜本版修复：退出时 meter 为空（对口型关着）会 AttributeError 崩溃，已加判空保护；"
        "敲键声恢复、琴声 30%%、立即响应、形象记忆、默认不采集麦克风" % APP_VERSION)
    if "--preview" in sys.argv:
        app = QApplication(sys.argv)
        idx = sys.argv.index("--preview")
        target = sys.argv[idx + 1] if len(sys.argv) > idx + 1 else None
        render_preview(target)
        return
    cfg = load_cfg()
    # 联网默认打开：老配置里如果是「断网」，也在这版装好后自动打开一次
    # （认安装包写的 install_marker.txt，每次重装都会重新打开，免得装依赖时被自家开关挡住）
    try:
        _mk = ""
        _mkp = BASE / "install_marker.txt"
        if _mkp.exists():
            _mk = _mkp.read_text(encoding="utf-8", errors="ignore").strip()
        if (not cfg.get("net_allowed", True)) or (_mk and cfg.get("net_seen_marker") != _mk):
            cfg["net_allowed"] = True
            if _mk:
                cfg["net_seen_marker"] = _mk
            save_cfg(cfg)
            dbg("启动：联网灯已打开（默认开）")
    except Exception:
        dbg("启动：联网开关处理失败：" + traceback.format_exc()[-160:])
    LANG["v"] = str(cfg.get("lang") or "zh")   # 界面语言跟着配置走，默认中文
    #   没 Key 一律本地（以前打包版默认云端，第一次启动下拉就亮在云端，一打字就 401）；
    #   有 Key 则第一次自动切到云端，之后尊重用户手动选择。
    _ckey = (cfg.get("ai_cloud_key") or "").strip()
    if not _ckey:
        if (cfg.get("ai_mode") or "") == "cloud":
            cfg["ai_mode"] = "local"
            dbg("启动：没填云端 Key，大脑自动用本地")
        else:
            dbg("启动：没有云端 Key，大脑固定走本地")
    elif _ckey and not cfg.get("ai_mode_v1"):
        cfg["ai_mode"] = "cloud"
        cfg["ai_mode_v1"] = 1
        try:
            save_cfg(cfg)
        except Exception:
            pass
        dbg("启动：检测到云端 Key，默认走云端")
    app = QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(False)
    # 兜底：万一窗口构造里卡住（阻塞主线程、事件循环都没跑起来），
    # PyInstaller 的闪屏会一直盖在屏幕上，看起来就是"卡在启动界面"。
    # 这里用独立线程计时，20 秒还挂着就无条件收掉，至少不会堵死用户。
    threading.Timer(20.0, _close_splash).start()
    # 全机单例：一个锁文件放在 %LOCALAPPDATA%\DesktopPet，不跟程序目录绑定，
    # 所以就算装了两份、从不同文件夹启动，也只能开一只。
    # 外加窗口枚举兜底：程序被强杀留下残锁时也不会卡死再也开不起来。
    if "--allow-dup" not in sys.argv:
        if _other_pet_running():
            if _activate_existing():
                dbg("已有桌宠在跑，已把窗口切到前台，本次退出")
                return
            # 有进程但没有可见窗口：多半卡死在启动里，清掉再自己起
            dbg("上一个实例没有可见窗口，清理后重新启动")
            _kill_stale_instances()
        lock_dir = Path(os.environ.get("LOCALAPPDATA") or str(Path.home() / "AppData" / "Local")) / "DesktopPet"
        try:
            lock_dir.mkdir(parents=True, exist_ok=True)
        except Exception:
            lock_dir = BASE
        lock = QLockFile(str(lock_dir / "pet.lock"))
        lock.setStaleLockTime(15000)     # 被强杀后 15 秒自动可接管，不会永久锁死
        if not lock.tryLock(300):
            dbg("全机锁被占用，本次退出（要强制再开加 --allow-dup）")
            _warn_dup()
            return
        INSTANCE["lock"] = lock          # 拿住引用，进程活着锁就活着
    try:
        w = PetWindow(cfg)
        w.show()
        _close_splash()      # 窗口已经出来了，把启动闪屏收掉
        dbg("窗口已显示（启动总耗时 %.1f 秒）" % (time.time() - _t0))
        try:
            faulthandler.cancel_dump_traceback_later()   # 起来了就不用再抓栈了
            _hh = INSTANCE.pop("hang", None)
            if _hh:
                try:
                    _hh.close()          # 先放句柄，否则 Windows 上删不掉
                except Exception:
                    pass
            _hp = Path(tempfile.gettempdir()) / "pet_hang.log"
            # 只写了表头 = 这次没卡，撤掉，别让人以后误以为启动出过事
            if _hp.exists() and _hp.stat().st_size < 400:
                _hp.unlink()
        except Exception:
            pass
    except Exception:
        # 起不来别装死：弹个框把原因写清楚，比"双击没反应"强
        import traceback

        tb = traceback.format_exc()
        dbg("启动失败：\n" + tb[-2000:])
        try:
            import ctypes as _ct

            _ct.windll.user32.MessageBoxW(
                None,
                "MOCO 启动失败：\n\n" + tb[-700:] +
                "\n\n完整日志：%TEMP%\\pet_crash.log", "MOCOAI", 0x10)
        except Exception:
            pass
        return
    # 首次启动：把「依赖环境安装」面板摆到面前。
    # 判定方式除了老配置里的 env_intro，还认安装包写的 install_marker.txt——
    # 这样每次重新安装/覆盖安装后，哪怕 config_girl.json 是老配置（env_intro 已经是 1），
    # 也会再弹一次，不会出现「装了新包却看不到环境检测」。
    _marker = ""
    try:
        _mp = BASE / "install_marker.txt"
        if _mp.exists():
            _marker = _mp.read_text(encoding="utf-8", errors="ignore").strip()
    except Exception:
        _marker = ""
    _first_run = (not cfg.get("env_intro")) or (bool(_marker) and cfg.get("env_seen_marker") != _marker)
    if cfg.get("intro", True):
        QTimer.singleShot(250, w.play_intro)
    # 第一次打开：直接把「依赖环境安装」面板摆到面前，省得她自己干坐着、人在旁边干瞪眼
    if _first_run:
        cfg["env_intro"] = 1
        if _marker:
            cfg["env_seen_marker"] = _marker
        try:
            save_cfg(cfg)
        except Exception:
            pass
        dbg("首次启动：4 秒后把环境检测面板摆出来（marker=%s）" % (_marker or "无"))
        QTimer.singleShot(4000, lambda: w.open_env_check(auto=False))
    # 本地模型预热：默认不做。想开就勾右键菜单里的「启动时预热本地模型」，
    # 而且只在 11434 上已经有服务时预热 —— 绝不在启动阶段去拉起 ollama
    if not cfg.get("preload_local", False):
        dbg("启动：预热开关关着，不碰本地模型、不拉起 ollama")
    elif _first_run:
        dbg("首次启动：跳过本地模型预热，不拉起 ollama")
    else:
        QTimer.singleShot(5000, lambda: threading.Thread(
            target=w._ensure_local_hot, daemon=True).start())
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
