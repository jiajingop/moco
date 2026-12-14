# -*- coding: utf-8 -*-
"""
桌面形象（桌宠）—— 语音口型对齐 + 动作
--------------------------------
* 透明、无边框、置顶窗口，左键拖动，滚轮 / 右下角拖拽自由缩放
* 口型由实时音量驱动（系统声音回环采集，任何播放出来的声音都算）
* 三种声音来源：TTS 朗读文字 / 播放音频文件 / 直接跟系统声音
* 动作：敲键盘（飘字母）、发怒砸键盘；默认绑小键盘 1 / 2，可自行改键
* 形象：默认内置矢量占位角色；放入 assets/character.png（可加 character_open.png）即换成自己的立绘
"""
APP_VERSION = "1.1.1"    # 内部版本号（跟安装包版本一致）

import os
import re
import sys
import json
import math
import time
import random
import queue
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

from PySide6.QtCore import (Qt, QTimer, QRectF, QRect, QPointF, QPoint, Signal, QObject, QAbstractNativeEventFilter,
                            QPropertyAnimation, QEasingCurve, QThread, QEvent, QLockFile)
from PySide6.QtGui import (QPainter, QColor, QPen, QBrush, QPainterPath, QLinearGradient, QFontMetricsF,
                           QRadialGradient, QPixmap, QImage, QIcon, QFont, QCursor,
                           QGuiApplication,  QFontMetrics)
from PySide6.QtWidgets import (QApplication, QWidget, QMenu, QInputDialog, QFileDialog,
                               QSystemTrayIcon, QDialog, QVBoxLayout,
                               QTextEdit, QPushButton, QHBoxLayout, QLabel,
                               QPlainTextEdit, QComboBox, QLineEdit, QProgressBar)

# 打包成 exe 之后，__file__ 指向解压出来的临时目录，配置、素材、音色都必须落在 exe 旁边，
# 所以这两种运行方式的“家目录”要分开算
FROZEN = bool(getattr(sys, "frozen", False))
BASE = Path(sys.executable).resolve().parent if FROZEN else Path(__file__).resolve().parent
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
    "girl": {"typing": (0x61, "小键盘1"), "angry": (0x62, "小键盘2"), "read": (0x63, "小键盘3"),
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
            _CC["obj"] = OpenCC("s2t")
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
    "声音与口型": "Voice & lip sync",
    "形象与外观": "Appearance",
    "动作与快捷键": "Actions & hotkeys",
    "AI 对话": "AI chat",
    "聊天助手（微信/QQ）": "Chat assistants",
    "启动与系统": "Startup & system",
    "环境与模型": "Environment & models",
    "语言 Language": "Language",
    "退出": "Exit",
    # ---- 朗读 ----
    "朗读文字…": "Read text…",
    "朗读剪贴板": "Read clipboard",
    "播放音频文件…": "Play audio file…",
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
    "温度计（挂在萌宠角上）": "Thermometer (pinned to the corner)",
    "绿色代码墙（人物身后，不占地方）": "Green code rain (behind the pet)",
    "　└ 模型思考时把想法滚到墙上": "　└ Scroll model thoughts onto the wall",
    # ---- 动作与快捷键 ----
    "改键位…": "Rebind keys…",
    "停掉当前动作": "Stop current action",
    # ---- AI 对话 ----
    "聊天窗（打字聊，开着不关）…": "Chat window (type, stays open)…",
    "聊天窗开着不关，历史一直留着": "The chat window stays open and keeps history",
    "回答念出来": "Speak the answer",
    "大脑选哪个": "Which brain",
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
    "本地大脑用哪个模型": "Which local model",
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
    "弹幕助手（还没测通，先关着）": "Danmaku assistant (untested, disabled)",
    "开着：认出新弹幕就回答": "On: answer new danmaku",
    "框选弹幕区域…": "Box the danmaku area…",
    "继续扫描": "Keep scanning",
    "只回答像问题的弹幕": "Only answer question-like danmaku",
    "回答间隔…": "Reply interval…",
    "扫描频率…": "Scan frequency…",
    "现在认一次（试识别）": "Recognize once (test)",
    "刷礼物就道谢（不用模型）": "Thank gifters (no model)",
    "回答时嘴边弹对话气泡": "Speech bubble at the mouth",
    # ---- 启动与系统 ----
    "开机自动出现": "Start with Windows",
    "启动时从右边探头打招呼": "Peek in from the right on startup",
    "重播入场动画": "Replay the intro animation",
    # ---- 环境与模型 ----
    "环境与模型检测（装模型 / 查缺什么，联网下）": "Environment & model check (install / diagnose)",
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
    "声音与口型": "声と口パク",
    "形象与外观": "キャラと見た目",
    "动作与快捷键": "動作とホットキー",
    "AI 对话": "AI 会話",
    "聊天助手（微信/QQ）": "チャット補助",
    "启动与系统": "起動とシステム",
    "环境与模型": "環境とモデル",
    "语言 Language": "言語",
    "退出": "終了",
    "朗读文字…": "テキストを読み上げ…",
    "朗读剪贴板": "クリップボードを読み上げ",
    "播放音频文件…": "音声ファイルを再生…",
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
    "温度计（挂在萌宠角上）": "温度計（ペットの角に固定）",
    "绿色代码墙（人物身后，不占地方）": "緑のコードの壁（後ろ、場所を取らない）",
    "　└ 模型思考时把想法滚到墙上": "　└ モデルの思考を壁に流す",
    "改键位…": "キー割り当てを変更…",
    "停掉当前动作": "現在の動作を止める",
    "聊天窗（打字聊，开着不关）…": "チャット窓（入力して会話、開いたまま）…",
    "聊天窗开着不关，历史一直留着": "チャット窓は開いたまま、履歴は保持",
    "回答念出来": "返答を読み上げる",
    "大脑选哪个": "頭脳を選ぶ",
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
    "本地大脑用哪个模型": "ローカルで使うモデル",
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
    "弹幕助手（还没测通，先关着）": "コメント補助（未テスト・停止中）",
    "开着：认出新弹幕就回答": "オン：新しいコメントに返答",
    "框选弹幕区域…": "コメント範囲を指定…",
    "继续扫描": "スキャン継続",
    "只回答像问题的弹幕": "質問っぽいコメントだけ返答",
    "回答间隔…": "返答の間隔…",
    "扫描频率…": "スキャン頻度…",
    "现在认一次（试识别）": "今すぐ認識（テスト）",
    "刷礼物就道谢（不用模型）": "ギフトにお礼（モデル不要）",
    "回答时嘴边弹对话气泡": "返答時に吹き出しを表示",
    "开机自动出现": "Windows 起動時に自動表示",
    "启动时从右边探头打招呼": "起動時に右からひょっこり挨拶",
    "重播入场动画": "登場アニメを再生",
    "环境与模型检测（装模型 / 查缺什么，联网下）": "環境とモデルの検査（導入・不足確認）",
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
    "声音与口型": "목소리와 입모양",
    "形象与外观": "캐릭터와 겉모습",
    "动作与快捷键": "동작과 단축키",
    "AI 对话": "AI 대화",
    "聊天助手（微信/QQ）": "채팅 도우미",
    "启动与系统": "시작 및 시스템",
    "环境与模型": "환경과 모델",
    "语言 Language": "언어",
    "退出": "종료",
    "朗读文字…": "텍스트 읽기…",
    "朗读剪贴板": "클립보드 읽기",
    "播放音频文件…": "오디오 파일 재생…",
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
    "温度计（挂在萌宠角上）": "온도계 (펫 모서리에 고정)",
    "绿色代码墙（人物身后，不占地方）": "초록 코드 벽 (뒤쪽, 자리 차지 없음)",
    "　└ 模型思考时把想法滚到墙上": "　└ 모델 생각을 벽에 흘리기",
    "改键位…": "키 변경…",
    "停掉当前动作": "현재 동작 멈추기",
    "聊天窗（打字聊，开着不关）…": "채팅 창 (입력해서 대화, 항상 열기)…",
    "聊天窗开着不关，历史一直留着": "채팅 창은 열린 채로, 기록 유지",
    "回答念出来": "답변 읽어주기",
    "大脑选哪个": "두뇌 선택",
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
    "本地大脑用哪个模型": "로컬 모델 선택",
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
    "弹幕助手（还没测通，先关着）": "댓글 도우미 (미검증, 꺼둠)",
    "开着：认出新弹幕就回答": "켜기: 새 댓글에 답변",
    "框选弹幕区域…": "댓글 영역 지정…",
    "继续扫描": "계속 스캔",
    "只回答像问题的弹幕": "질문 같은 댓글만 답변",
    "回答间隔…": "답변 간격…",
    "扫描频率…": "스캔 주기…",
    "现在认一次（试识别）": "지금 인식 (테스트)",
    "刷礼物就道谢（不用模型）": "선물 감사 인사 (모델 불필요)",
    "回答时嘴边弹对话气泡": "답변 시 말풍선 표시",
    "开机自动出现": "Windows 시작 시 자동 실행",
    "启动时从右边探头打招呼": "시작 시 오른쪽에서 인사",
    "重播入场动画": "등장 애니메이션 재생",
    "环境与模型检测（装模型 / 查缺什么，联网下）": "환경·모델 점검 (설치 / 진단)",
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
        "read": "Read selected text ({0})",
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
        "read": "選択した文字を読み上げ（{0}）",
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
        "read": "선택한 텍스트 읽기 ({0})",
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
    m = re.match(r"^朗读选中的文字（(.+)）$", s)
    if m:
        return T["read"].format(_tr_word(m.group(1), code))
    m = re.match(r"^语音对话（(.+)）$", s)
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
        ("朗读选中的文字（", "Read selected text ("),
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
        ("朗读选中的文字（", "選択した文字を読み上げ ("),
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
        ("朗读选中的文字（", "선택한 텍스트 읽기 ("),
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


DEFAULT_CFG = {
    "scale": 1.0,
    "lang": "zh",            # 界面语言：zh（默认）/ hant / en / ja / ko —— 右键菜单「语言 Language」里切
    "code_rain": True,       # 绿色代码墙默认开（人物身后那片，可在右键菜单关）
    "wall_think": True,      # 模型思考时把思考文字滚到代码墙上
    "preload_local": False,  # 启动时预热本地模型：默认关（占 1~2GB 显存、要等十几秒），
                             # 想要开就在右键菜单「环境与模型检测」下面勾「启动时预热本地模型」
    "cloud_first_cold": True,  # 本地还没挂好时，这句先让云端答，装完立刻回本地
    "mute_sys_rec": True,    # 录音时把整个系统静音（BGM/视频声别录进麦里）
    "menu_alpha": 0.5,       # 右键菜单底色不透明度：0.3（透）~1.0（实），深色系统默认半透
    "x": None,
    "y": None,
    "sensitivity": 1.0,
    "voice": "zh-CN-XiaoxiaoNeural",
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
    # 动作热键：动作名 -> {vk: 虚拟键码, label: 显示名}
    "binds": {
        "typing": {"vk": 0x61, "label": "小键盘1"},
        "angry": {"vk": 0x62, "label": "小键盘2"},
        "chat": {"vk": 0x6E, "label": "小键盘."},
    },
    # 本地 AI 语音对话（需要先手动启动「启动AI大脑.bat」）
    "ai_url": "http://127.0.0.1:11434",
    "ai_max_tokens": 700,      # 一句话别太长，桌宠念不完（要长内容时会临时加大）
    "ai_turns": 6,             # 记住最近几轮对话
    "ai_mic_seconds": 5,       # 最多录几秒，录完自动开始识别
    "ai_lang": "zh-CN",        # 本机离线识别用的语言
    "ai_speak": True,          # 回答要不要念出来
    "ai_translate_only": False,  # 听到外语：只念译文、不再接着回答
    "hold_to_talk": True,        # 语音对话：按住说、松手就结束
    "slash_ask": True,           # 句尾敲 \ 或 | 或 、 = 把这段话交给 AI 语音回答
    "slash_ask_key": 220,        # 触发键（220 = 反斜杠键）
    "ask_pause": 0.6,            # 敲完触发符停手多久才发问（秒）；连敲两下则立刻发问
    "ime_letters": False,       # 默认不读焦点输入框：UIA 在别人窗口上会 access violation，一打字就整只崩掉
    "ask_copy_grab": True,       # 读到拼音时，自动全选复制一次焦点输入框，拿到主人真正打的那行字
    "local_model": "qwen",       # 本地大脑：qwen=Qwen2.5-1.5B-Instruct（默认）/ ds=DeepSeek-R1-1.5B
    "ollama_model": "",          # 装了 ollama 时用它跑：写模型名，比如 qwen2.5:1.5b（空=用桌宠自带大脑）
    "ai_auto_translate": True,   # 听到外语自动翻译（关掉就当普通话处理）
    "ai_name": "",             # 空 = 按女娃/男娃自动取名
    # 大脑二选一：local = 本机模型；cloud = 云端免费模型（OpenAI 兼容接口）
    "ai_mode": "local",   # 大脑二选一：没填云端 Key 时一律本地；填了 Key 才优先云端
    "ai_cloud_provider": "",
    "ai_cloud_url": "",
    "ai_cloud_model": "",
    "ai_cloud_key": "",
    # 弹幕助手：盯住屏幕上选中的那块弹幕区，认出新的提问就交给 AI 回答
    "danmu_on": False,
    "danmu_scan_on": True,
    "danmu_rect": None,        # [x, y, w, h] 屏幕坐标
    # 聊天助手（微信/QQ）默认关着，自己开了才会碰聊天窗口
    "chat_watch_on": False,
    "chat_app": "auto",
    "city": "",                # 问天气默认报哪；空着就按 IP 自动认（装好第一次运行会填上）
    "thermo_on": True,         # 桌面温度计
    "thermo_pos": None,        # [x, y] 上次拖到的位置
    "thermo_zoom": 0.4,        # 温度计大小（1.0 = 原尺寸，越小越迷你）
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
    "danmu_interval": 1.2,     # 多久看一眼（秒）
    "danmu_only_q": True,      # 只回答像问题的弹幕
    "danmu_gap": 5.0,          # 两句回答之间至少隔几秒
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
              "chat": "语音对话"}

DANMU_PERSONA = (
    "你正陪主人一起看直播/视频，屏幕上滚动的弹幕里有人在提问。"
    "用一两句话（不超过三十个字）回答下面这条弹幕，语气像十二岁的小朋友，"
    "可以直接说“我觉得”“应该吧”，但不要自称助手或AI，不要讲大道理。"
)

# 判断一条弹幕是不是"刷礼物/进人"这类要道谢的
GIFT_WORDS = ("送出", "赠送", "开通", "舰长", "提督", "总督", "打赏", "礼物", "火箭", "飞机",
              "嘉年华", "小心心", "点赞", "点了个赞", "关注", "来了", "加入", "投喂", "充值",
              "VIP", "灯牌", "粉丝团", "送出了", "献上", "捧场")


def looks_like_gift(text):
    t = (text or "").strip()
    if len(t) < 2:
        return False
    return any(w in t for w in GIFT_WORDS)


def gift_nick(text):
    """从「小明 送出 火箭」这类行里抠出昵称，抠不到就返回空"""
    t = (text or "").strip()
    for sep in ("送出", "赠送", "开通", "打赏", "点了", "加入", "送出了", "关注了", ":", "：", " "):
        i = t.find(sep)
        if i > 0:
            name = t[:i].strip(" ·:：[]【】")
            if 1 <= len(name) <= 16:
                return name
    return ""


def gift_thanks_text(line, pet_name=""):
    """不花模型：直接给一句热乎的感谢词"""
    nick = gift_nick(line) or "老板"
    what = ""
    for w in ("火箭", "飞机", "嘉年华", "舰长", "小心心", "灯牌", "礼物", "粉丝团", "关注", "点赞"):
        if w in line:
            what = w
            break
    tails = ["谢谢{nick}的{what}～比心！", "哇，{nick}给{what}啦，开心！",
             "{nick}太客气啦，谢谢你的{what}～", "收到{nick}的{what}，我会更卖力的！"]
    tpl = random.choice(tails) if what else random.choice(
        ["谢谢{nick}～", "{nick}来啦，欢迎欢迎！", "谢谢{nick}捧场～"])
    return tpl.format(nick=nick, what=what)


# 判断一条弹幕是不是在提问
_Q_WORDS = ("吗", "呢", "什么", "怎么", "为啥", "为什么", "咋", "谁", "哪", "多少", "几",
            "如何", "能不能", "有没有", "是不是", "可以不", "求问", "请问", "问一下")


def looks_like_question(t):
    t = (t or "").strip()
    if not t:
        return False
    if "?" in t or "？" in t:
        return True
    return any(w in t for w in _Q_WORDS)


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
class MciPlayer:
    ALIAS = "petvoice"

    def __init__(self):
        self.winmm = ctypes.WinDLL("winmm")
        self.opened = False
        self.path = ""
        self.muted = False       # 录音期间置 True：一点声音都不往外放

    def _cmd(self, cmd, want_ret=False):
        if want_ret:
            buf = ctypes.create_unicode_buffer(512)
            err = self.winmm.mciSendStringW(ctypes.c_wchar_p(cmd), buf, 512, None)
            return err, buf.value
        return self.winmm.mciSendStringW(ctypes.c_wchar_p(cmd), None, 0, None), ""

    def close(self):
        if self.opened:
            self._cmd(f"close {self.ALIAS}")
            self.opened = False
            self.path = ""

    def play(self, path):
        if getattr(self, "muted", False):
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
        self._cmd(f"set {self.ALIAS} time format milliseconds")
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


V_PACK = BASE / "voice_pack"        # 5 个官方音色的离线常用句：没网也照样出声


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


def _no_window():
    """调用 powershell 之类外部程序时用：完全不弹黑框，也不抢焦点（打游戏时很关键）"""
    if os.name != "nt":
        return {}
    si = subprocess.STARTUPINFO()
    si.dwFlags |= subprocess.STARTF_USESHOWWINDOW
    si.wShowWindow = 0          # SW_HIDE
    return {"startupinfo": si, "creationflags": 0x08000000}   # CREATE_NO_WINDOW


def sapi_save(text, out_wav):
    tmp_txt = Path(tempfile.gettempdir()) / f"pet_tts_{int(time.time()*1000)}.txt"
    tmp_ps1 = Path(tempfile.gettempdir()) / f"pet_tts_{int(time.time()*1000)}.ps1"
    tmp_txt.write_text(text, encoding="utf-8")
    script = f"""
Add-Type -AssemblyName System.Speech
$txt = Get-Content -LiteralPath '{tmp_txt}' -Raw -Encoding UTF8
$s = New-Object System.Speech.Synthesis.SpeechSynthesizer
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


_WHISPER = {"model": None, "dev": "", "busy": False}
_WHISPER_LOCK = threading.Lock()


def whisper_model(cuda=True):
    """懒加载 faster-whisper 模型：有显卡走 cuda(float16)，没有就 cpu(int8)
    自带的 exe 里没打 faster-whisper，那就返回 None，让上层改走 engine 子进程"""
    if _WHISPER["model"] is not None:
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


def warm_whisper():
    try:
        whisper_model()
    except Exception as e:
        dbg("whisper 预热失败: %r" % (str(e)[:80],))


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


def start_brain(model="qwen", port=11434):
    """后台把本地大脑拉起来：完全不弹黑框，不抢焦点（打游戏时也能用）"""
    exe = brain_python()
    if not exe:
        dbg("start_brain: 没有可用的 Python 引擎（纯净版），跳过")
        return False
    script = BASE / "ai_brain.py"
    if not script.exists():
        dbg("start_brain: 找不到 ai_brain.py")
        return False
    try:
        subprocess.Popen([str(exe), str(script), "--model", str(model), "--port", str(port)],
                         cwd=str(BASE), **_no_window())
        dbg("start_brain: 已拉起 model=%s port=%s" % (model, port))
        return True
    except Exception as e:
        dbg("start_brain: 失败 %r" % (e,))
        return False


def start_ollama():
    """ollama 装了、但 serve 没起：后台拉起来（不弹黑框）"""
    import shutil
    cands = [shutil.which("ollama")]
    la = os.environ.get("LOCALAPPDATA") or ""
    if la:
        cands.append(str(Path(la) / "Programs" / "Ollama" / "ollama.exe"))
    cands.append(r"C:\Program Files\Ollama\ollama.exe")
    for c in cands:
        try:
            if c and Path(c).exists():
                subprocess.Popen([str(c), "serve"], **_no_window())
                dbg("start_ollama: 已拉起 %s serve" % c)
                return True
        except Exception as e:
            dbg("start_ollama: 失败 %r" % (e,))
    return False


def ensure_brain(model="qwen", wait=100):
    """确保本地大脑在跑：没跑就开，最多等 wait 秒。返回 (就绪吗, 状态信息)"""
    ok, info = brain_health()
    if ok:
        return True, info
    started = start_brain(model)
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
        self.setWindowTitle("接入云端大模型")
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

        tip = QLabel("① 左边选一家　② 点右边蓝色链接去官网注册、拿 API Key　③ 粘到下面　→　保存并使用")
        tip.setWordWrap(True)
        tip.setStyleSheet("font-size:13px;color:#b9bcc6;")
        root.addWidget(tip)

        body = QHBoxLayout()
        body.setSpacing(12)
        self.list = QListWidget()
        self.list.setWordWrap(True)
        self.list.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        for p in CLOUD_PRESETS:
            self.list.addItem(p[1])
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
        self.in_key.setPlaceholderText("粘贴 Key（只存在本机 config_girl.json 里，不会上传）")
        krow.addWidget(self.in_key, 1)
        self.show_key = QCheckBox("显示")
        self.show_key.toggled.connect(lambda on: self.in_key.setEchoMode(
            QLineEdit.Normal if on else QLineEdit.Password))
        krow.addWidget(self.show_key)
        root.addLayout(krow)

        self.custom = QCheckBox("自定义接口（自己填地址和模型名，比如本地的 one-api / ollama 网关）")
        self.custom.toggled.connect(self._toggle_custom)
        root.addWidget(self.custom)

        self.box_custom = QWidget()
        cl = QVBoxLayout(self.box_custom)
        cl.setContentsMargins(0, 0, 0, 0)
        cl.setSpacing(6)
        self.in_url = QLineEdit(self.cfg.get("ai_cloud_url", ""))
        self.in_url.setPlaceholderText("https://xxx/v1")
        self.in_model = QLineEdit(self.cfg.get("ai_cloud_model", ""))
        self.in_model.setPlaceholderText("模型名，例如 glm-4-flash")
        cl.addWidget(self.in_url)
        cl.addWidget(self.in_model)
        self.box_custom.setVisible(False)
        root.addWidget(self.box_custom)

        brow = QHBoxLayout()
        brow.addStretch(1)
        b_cancel = QPushButton("取消")
        b_cancel.clicked.connect(self.reject)
        b_ok = QPushButton("保存并使用")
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
        self.info.setText(
            "<div style='line-height:175%%'>"
            "<span style='font-size:16px;font-weight:600;color:#ffffff'>%s</span><br>"
            "<span style='color:#9aa0ae;font-size:12px'>模型名</span><br>"
            "<span style='color:#8ee6c8;font-size:13px'>%s</span><br><br>"
            "<span style='color:#9aa0ae;font-size:12px'>接口地址</span><br>"
            "<span style='color:#c3c6cf;font-size:12px'>%s</span><br><br>"
            "<a href='%s' style='color:#7cc4ff;font-size:14px'>🌐 去 %s 注册 / 拿 API Key</a><br>"
            "<span style='color:#7d8089;font-size:11px'>点一下会用默认浏览器打开</span>"
            "</div>" % (p[4], p[3], p[2], p[5], p[4]))

    def _toggle_custom(self, on):
        self.box_custom.setVisible(on)
        self.list.setEnabled(not on)
        self.info.setEnabled(not on)

    def _on_ok(self):
        from PySide6.QtWidgets import QMessageBox
        if self.custom.isChecked():
            if not self.in_url.text().strip() or not self.in_model.text().strip():
                QMessageBox.warning(self, "还差一点", "自定义接口要把地址和模型名都填上。")
                return
        elif not self.in_key.text().strip():
            QMessageBox.warning(self, "还没有 Key", "先在右边点链接注册，把 Key 粘到下面的框里。")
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
        self.setWindowTitle("修口型 · 拖框圈住嘴")
        self.dir = Path(assets_dir)
        self.qa = QImage(str(self.dir / "character.png"))
        self.base = QImage()
        self.layer = None
        self.show_open = True
        self.saved = False
        self.kval = float(parent.cfg.get("mouth_k", 1.8)) if hasattr(parent, "cfg") else 1.8
        if self.qa.isNull():
            QLabel("这个形象里没有 character.png")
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
        tip = QLabel("① 把红框拖到嘴上（拖框内=移动，拖右下黄角=改大小，滚轮=缩放）\n"
                     "② 点空白处，整框直接挪到那儿\n"
                     "③ 满意了按「保存并生效」")
        tip.setWordWrap(True)
        side.addWidget(tip)
        cb = QCheckBox("看张嘴效果（半透明叠在框里）")
        cb.setChecked(True)
        cb.toggled.connect(self._toggle_open)
        side.addWidget(cb)
        side.addWidget(QLabel("张嘴幅度"))
        sl = QSlider(Qt.Horizontal)
        sl.setRange(12, 30)
        sl.setValue(int(self.kval * 10))
        sl.valueChanged.connect(self._set_k)
        side.addWidget(sl)
        self.lbl_info = QLabel("")
        self.lbl_info.setWordWrap(True)
        side.addWidget(self.lbl_info)
        side.addStretch(1)
        b_auto = QPushButton("自动找嘴")
        b_auto.clicked.connect(self.auto_find)
        side.addWidget(b_auto)
        b_big = QPushButton("框放大一点")
        b_big.clicked.connect(lambda: self._zoom(1.15))
        side.addWidget(b_big)
        b_small = QPushButton("框缩小一点")
        b_small.clicked.connect(lambda: self._zoom(1 / 1.15))
        side.addWidget(b_small)
        b_ok = QPushButton("保存并生效")
        b_ok.setDefault(True)
        b_ok.clicked.connect(self.do_save)
        side.addWidget(b_ok)
        b_no = QPushButton("取消")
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
        self.lbl_info.setText("框中心 %.1f%% , %.1f%%　大小 %.1f%% × %.1f%%"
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
            self.lbl_info.setText("自动找嘴失败：%s" % str(e)[:50])
            return
        if not r:
            self.lbl_info.setText("没认出脸/嘴，手动拖框吧")
            return
        bw, bh = self.base.width(), self.base.height()
        self.box = QRectF(r["mx"] / 100.0 * bw - r["mw"] / 100.0 * bw / 2,
                          r["my"] / 100.0 * bh - r["mh"] / 100.0 * bh / 2,
                          r["mw"] / 100.0 * bw, r["mh"] / 100.0 * bh)
        self.clamp(); self.rebuild_layer(); self.canvas.update()

    def do_save(self):
        ok, info = save_mouth_box(self.dir, self.rel(), self.kval)
        if not ok:
            self.lbl_info.setText("没保存成：%s" % info)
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
                            # 录音键整颗吞掉：它只用来开聊天窗 + 录音，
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
        self.setText("请按键…")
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


class LampBar(QWidget):
    """三个小圆灯：自带大脑 / ollama / 云端，绿=能用，红=用不了，灰=还没测"""

    ORDER = ("自带大脑", "ollama", "云端")

    def __init__(self, parent=None):
        super().__init__(parent)
        self.states = [(n, None) for n in self.ORDER]
        self.setFixedSize(46, 22)
        self.setToolTip("三个通道：绿=能用，红=不可用")
        self.setAttribute(Qt.WA_TransparentForMouseEvents, False)

    def set_states(self, states):
        """states: [(名字, True/False/None), ...]"""
        got = {str(n): v for n, v in (states or [])}
        self.states = [(n, got.get(n)) for n in self.ORDER]
        lines = []
        for n, v in self.states:
            lines.append("%s：%s" % (n, "能用" if v else ("不可用" if v is False else "未检测")))
        self.setToolTip("\n".join(lines))
        self.update()

    def paintEvent(self, _e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing, True)
        d = 9
        gap = 6
        x = 1
        y = (self.height() - d) // 2
        for _n, v in self.states:
            if v is True:
                col = QColor(40, 226, 122)        # 绿：能用
                ring = QColor(28, 150, 84, 200)
            elif v is False:
                col = QColor(232, 66, 72)         # 红：不可用
                ring = QColor(150, 40, 44, 200)
            else:
                col = QColor(120, 124, 134)       # 灰：还没测
                ring = QColor(80, 84, 94, 180)
            p.setPen(QPen(ring, 1))
            p.setBrush(col)
            p.drawEllipse(x, y, d, d)
            x += d + gap
        p.end()


def dlg_flags():
    """聊天窗 / 各种面板统一用这个：带最小化 + 最大化按钮。
    Qt.Dialog 在 Windows 上只给一个 ✕，所以才要显式申请那两个按钮。"""
    return (Qt.Window | Qt.WindowTitleHint | Qt.WindowSystemMenuHint
            | Qt.WindowMinimizeButtonHint | Qt.WindowMaximizeButtonHint
            | Qt.WindowCloseButtonHint)


class AskDialog(QDialog):
    """常驻聊天窗：历史一直留着，回车连发；Esc / 关闭只是收起来，内容不会丢"""

    submitted = Signal(str)
    mic_clicked = Signal()
    model_pick = Signal(str)     # 聊天框里换大模型：本地/云端

    def __init__(self, parent, name="MOCO"):
        super().__init__(parent)
        self.setWindowFlags(dlg_flags())      # 最小化 + 最大化 + 关闭
        self.name = name
        self.setWindowTitle(f"跟{name}聊天")
        self.setModal(False)
        self.setMinimumSize(520, 600)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(14, 12, 14, 12)
        lay.setSpacing(8)

        self.view = QTextEdit()
        self.view.setReadOnly(True)
        self.view.setStyleSheet("QTextEdit{font-size:15px;padding:8px;}")
        lay.addWidget(self.view, 1)

        self.ed = QPlainTextEdit()
        self.ed.setPlaceholderText("想说什么就打字…（回车发送，Shift+回车换行）")
        self.ed.setFixedHeight(76)
        self.ed.setStyleSheet("QPlainTextEdit{font-size:16px;padding:6px;}")
        self.ed.setFocusPolicy(Qt.StrongFocus)
        self.ed.installEventFilter(self)     # 回车在输入框里就得拦住，不然它只会换行
        lay.addWidget(self.ed)

        row = QHBoxLayout()
        tip = QLabel("回车发送 · Shift+回车换行")
        tip.setStyleSheet("font-size:12px;color:#8a8598;")
        row.addWidget(tip)
        row.addStretch(1)
        self.b_model = QComboBox()
        self.b_model.setToolTip("换脑子：本地小模型快，云端 glm-4-flash 更聪明")
        self.b_model.setFixedHeight(34)
        self.b_model.setMinimumWidth(168)
        self.b_model.view().setMinimumWidth(272)
        self.b_model.setStyleSheet("QComboBox{font-size:12px;padding:2px 6px;border-radius:8px;}")
        row.addWidget(self.b_model)
        self.lamp = LampBar(self)          # 三个通道的状态灯：绿=能用，红=不可用
        row.addWidget(self.lamp)
        self.b_model.currentIndexChanged.connect(
            lambda _i: self.model_pick.emit(self.b_model.currentData() or ""))
        self.b_mic = QPushButton("🎤")
        self.b_mic.setToolTip("点一下开始语音，再点一下结束并发送")
        self.b_mic.setFixedSize(46, 34)
        self.b_mic.setStyleSheet("QPushButton{font-size:17px;border-radius:8px;}")
        self.b_mic.clicked.connect(lambda: self.mic_clicked.emit())
        row.addWidget(self.b_mic)
        b_send = QPushButton("发送")
        b_send.setStyleSheet("QPushButton{padding:6px 20px;font-size:14px;}")
        b_send.clicked.connect(self._send)
        row.addWidget(b_send)
        lay.addLayout(row)

        self._center()
        self.ed.setFocus()

    def fill_models(self, choices, current=""):
        """聊天框底部的大模型下拉：没下载的也列出来，灰着，点一下就下"""
        from PySide6.QtGui import QBrush, QColor
        self.b_model.blockSignals(True)
        self.b_model.clear()
        sep_done = False
        for item in (choices or []):
            key, label = item[0], item[1]
            ready = item[2] if len(item) > 2 else True
            if not ready and not sep_done:      # 没下载的统一排在一根分隔线后面
                self.b_model.insertSeparator(self.b_model.count())
                sep_done = True
            self.b_model.addItem(label if ready else label + " · 未装", key)
            i = self.b_model.count() - 1
            if not ready:
                self.b_model.setItemData(i, QBrush(QColor("#8b8b8b")), Qt.ForegroundRole)
                self.b_model.setItemData(i, "还没下载：点我就下到 models 目录", Qt.ToolTipRole)
            if key == current:
                self.b_model.setCurrentIndex(i)
        self.b_model.blockSignals(False)

    def set_recording(self, on):
        """录音中：麦克风变红方块，提示再点一下就结束"""
        self.b_mic.setText("⏹" if on else "🎤")
        self.b_mic.setStyleSheet(
            "QPushButton{font-size:17px;border-radius:8px;background:%s;}"
            % ("#ffd7e4" if on else "transparent"))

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
        self.resize(520, 600)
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
        self.setWindowTitle("改键位")
        self.setMinimumWidth(360)
        lay = QVBoxLayout(self)
        lay.addWidget(QLabel("点一下按钮，再按下你想用的键（Esc 放弃这次录入）。\n"
                             "建议用小键盘数字或 F 键，免得和日常打字抢键。"))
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
        ok = QPushButton("保存")
        cancel = QPushButton("取消")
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
# 弹幕助手：框一块屏幕区域 -> 定时截图 -> 本地 OCR -> 认出新弹幕
# --------------------------------------------------------------------------- #
class RegionPicker(QWidget):
    """全屏半透明，拖一个框选弹幕区域"""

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
                   "拖一个框，框住弹幕 / 评论区域（Esc 取消）")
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


class RainWindow(QWidget):
    """代码雨窗口：比人物大一圈，从人物背后铺开。

    用 Win32 的 SetWindowPos 把本窗口插到人物窗口「之后」（Z 序下方），
    所以字一定在人物背后，不会糊在脸上；窗口鼠标穿透，也不抢焦点。
    """

    def __init__(self):
        super().__init__(None, Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint
                         | Qt.Tool | Qt.WindowTransparentForInput | Qt.NoDropShadowWindowHint)
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        self.setAttribute(Qt.WA_ShowWithoutActivating, True)
        self.setWindowTitle("代码雨")
        self.rain = MatrixRain()
        self._lines = []
        self._t = QTimer(self)
        self._t.timeout.connect(self._tick)
        self.hide()

    def feed(self, line, prio=False):
        self.rain.feed(line, prio)

    def start(self):
        if not self._t.isActive():
            self._t.start(70)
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
        self.rain.step(self.width(), self.height())
        self._lines = [str(x) for x in list(RUN_LOG)[-2:]]
        self.update()

    def paintEvent(self, _e):
        w, h = self.width(), self.height()
        if w < 30 or h < 30:
            return
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing, True)
        self.rain.paint(p, w, h)
        p.end()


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
             "feishu": "飞书", "telegram": "Telegram"}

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
        lb_in = QLabel("对方：" + (incoming or "")[:150]); lb_in.setWordWrap(True)
        lb_in.setStyleSheet("color:#7d7583;")
        self.edit = QTextEdit(draft or "")
        self.edit.setFixedHeight(78)
        row = QHBoxLayout()
        b_ok = QPushButton("发送"); b_ok.setObjectName("ok")
        b_auto = QPushButton("自动回复这个窗口"); b_auto.setObjectName("auto")
        b_skip = QPushButton("忽略"); b_skip.setObjectName("skip")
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
        self.setWindowTitle("框住嘴巴")
        self.setModal(True)
        self.setFixedSize(640, 800)
        self.img = QImage(str(image_path))
        self.res = None
        self._draw = None
        self._p0 = None
        self._p1 = None
        self.tip = tip

        self.b_re = QPushButton("重来", self)
        self.b_re.setGeometry(250, 742, 110, 40)
        self.b_re.setStyleSheet("font-size:15px;")
        self.b_re.clicked.connect(self._reset)
        self.b_ok = QPushButton("确定", self)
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
        self.setWindowTitle("点一下位置")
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


class DanmuReader(threading.Thread):
    """后台线程跑 OCR（onnxruntime 不占 GIL）；结果用回调交给界面线程"""

    def __init__(self, on_lines):
        super().__init__(daemon=True)
        self.q = queue.Queue(maxsize=3)
        self.on_lines = on_lines
        self.engine = None
        self.running = True
        self.err = ""

    def submit(self, bgr):
        try:
            self.q.put_nowait(bgr)
        except queue.Full:
            pass

    def run(self):
        try:
            from rapidocr_onnxruntime import RapidOCR
            self.engine = RapidOCR()
        except Exception as e:
            self.err = f"识别引擎没装好：{e}"
            print("[弹幕]", self.err)
            return
        while self.running:
            try:
                img = self.q.get(timeout=0.5)
            except queue.Empty:
                continue
            try:
                res, _ = self.engine(img)
            except Exception as e:
                self.err = f"识别出错：{e}"
                continue
            lines = []
            for item in (res or []):
                try:
                    txt = str(item[1]).strip()
                except Exception:
                    continue
                if txt:
                    lines.append(txt)
            if lines:
                try:
                    self.on_lines(lines)
                except Exception:
                    pass


# --------------------------------------------------------------------------- #
# 主窗口
# --------------------------------------------------------------------------- #
class ThermoWidget(QWidget):
    """桌面温度计：竖着一根管，按刻度显示现在的温度；顶上挂天气图标
    晴挂太阳、多云太阳加云、阴天挂云、下雨云下面挂雨滴、下雪挂雪、雷挂闪电"""

    sig_done = Signal()

    def __init__(self, cfg, owner=None):
        super().__init__()
        self.cfg = cfg
        self.owner = owner            # 桌宠窗口，绑角时问它坐标
        self.data = None
        self.err = "正在查…"
        self.clear_bg = bool(cfg.get("thermo_clear", False))   # 透明底：只留温度计本身
        self.setWindowFlags(Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool)
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.zoom = float(self.cfg.get("thermo_zoom", 0.4) or 0.4)
        self.setFixedSize(max(34, int(176 * self.zoom)), max(80, int(432 * self.zoom)))
        self.setWindowTitle("温度计")
        self.setCursor(QCursor(Qt.OpenHandCursor))
        self._drag = None
        self.sig_done.connect(self.update)
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.refresh)
        self.timer.start(10 * 60 * 1000)     # 10 分钟自己更新一次
        QTimer.singleShot(2000, self.refresh)

    # ---------- 取数 ----------
    def refresh(self):
        threading.Thread(target=self._fetch, daemon=True).start()

    def _fetch(self):
        try:
            d = weather_data("", self.cfg.get("city") or "")
        except Exception:
            d = None
        if d:
            self.data = d
            self.err = ""
        elif not self.data:
            self.err = "没网，查不到"
        self.sig_done.emit()

    # ---------- 画 ----------
    def paintEvent(self, _e):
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
                p.drawText(QRectF(6, 197, W - 12, 12), Qt.AlignHCenter | Qt.AlignVCenter,
                           time.strftime("%H:%M 更新", time.localtime(d["ts"])))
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

    ZOOMS = (("迷你", 0.22), ("超小", 0.4), ("很小", 0.5), ("小", 0.65), ("中", 0.85), ("大", 1.0))

    def set_zoom(self, v):
        """调大小；窗口一变就把位置拉回屏幕里，别跑到屏幕外看不见"""
        self.zoom = max(0.18, min(1.6, float(v)))
        self.setFixedSize(max(34, int(176 * self.zoom)), max(80, int(432 * self.zoom)))
        self.cfg["thermo_zoom"] = round(self.zoom, 2)
        scr = QApplication.primaryScreen().availableGeometry()
        x = max(scr.left(), min(self.x(), scr.right() - self.width()))
        y = max(scr.top(), min(self.y(), scr.bottom() - self.height()))
        self.move(x, y)
        self.cfg["thermo_pos"] = [x, y]
        save_cfg(self.cfg)
        self.update()
        dbg("温度计：大小 %.2f → %dx%d" % (self.zoom, self.width(), self.height()))

    def wheelEvent(self, e):
        if e.modifiers() & Qt.ControlModifier:
            step = 0.1 if e.angleDelta().y() > 0 else -0.1
            self.set_zoom(round(self.zoom + step, 2))
        else:
            super().wheelEvent(e)

    def _toggle_bg(self):
        self.clear_bg = not self.clear_bg
        self.cfg["thermo_clear"] = self.clear_bg
        save_cfg(self.cfg)
        self.update()
        dbg("温度计：透明底=%s" % self.clear_bg)

    def _export(self):
        base = os.path.join(os.path.dirname(os.path.abspath(__file__)), "温度计.png")
        path, _ = QFileDialog.getSaveFileName(self, "导出温度计图片", base, "PNG 图片 (*.png)")
        if not path:
            return
        if not path.lower().endswith(".png"):
            path += ".png"
        ok = self.export_png(path, clear=self.clear_bg)
        dbg("温度计：导出 %s → %s" % (path, ok))

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton:
            if self.cfg.get("thermo_locked"):
                return
            self._drag = e.globalPosition().toPoint() - self.frameGeometry().topLeft()
            self.setCursor(QCursor(Qt.ClosedHandCursor))
        elif e.button() == Qt.RightButton:
            m = QMenu(self)
            m.addAction("刷新", self.refresh)
            m.addAction("换个城市…", self._pick_city)
            sub = m.addMenu("大小")
            for label, v in self.ZOOMS:
                act = sub.addAction(label + ("　✓" if abs(v - self.zoom) < 0.02 else ""))
                act.triggered.connect(lambda _=False, vv=v: self.set_zoom(vv))
            sub = m.addMenu("跟着萌宠")
            dock_now = self.cfg.get("thermo_dock") or ""
            for key, label in (("left_bottom", "贴左下角"), ("left_top", "贴左上角"),
                               ("right_bottom", "贴右下角"), ("right_top", "贴右上角"),
                               ("", "不跟，自己拖")):
                act = sub.addAction(label + ("　✓" if dock_now == key else ""))
                act.triggered.connect(lambda _=False, k=key: self._dock(k))
            a_lock = m.addAction("🔒 固定位置")
            a_lock.setCheckable(True)
            a_lock.setChecked(bool(self.cfg.get("thermo_locked")))
            a_lock.triggered.connect(self._toggle_lock)
            m.addAction("透明底 / 深色底", self._toggle_bg)
            m.addAction("导出 PNG…", self._export)
            m.addAction("隐藏温度计", self._hide_me)
            m.exec(e.globalPosition().toPoint())

    def mouseMoveEvent(self, e):
        if self._drag is not None:
            self.move(e.globalPosition().toPoint() - self._drag)

    def mouseReleaseEvent(self, e):
        if self._drag is not None:
            self._drag = None
            self.setCursor(QCursor(Qt.OpenHandCursor))
            self.cfg["thermo_pos"] = [self.x(), self.y()]
            save_cfg(self.cfg)

    def mouseDoubleClickEvent(self, e):
        self.refresh()

    def _toggle_lock(self, checked):
        self.cfg["thermo_locked"] = bool(checked)
        save_cfg(self.cfg)
        dbg("温度计：固定位置=%s" % checked)

    def _dock(self, where):
        """绑到萌宠的某个角；传空字符串就松开，可以自己拖"""
        self.cfg["thermo_dock"] = where or None
        save_cfg(self.cfg)
        if where and self.owner is not None:
            self.owner.thermo_follow()
        dbg("温度计：绑角=%r" % where)

    def _hide_me(self):
        self.cfg["thermo_on"] = False
        save_cfg(self.cfg)
        self.hide()

    def _pick_city(self):
        name, ok = QInputDialog.getText(self, "温度计", "报哪个地方：",
                                        text=self.cfg.get("city") or "")
        if not ok or not (name or "").strip():
            return
        g = _geo(name.strip())
        if not g:
            dbg("温度计：地名 %r 没找到" % name)
            return
        nm = g[0] if g[0].endswith(("市", "县", "区")) else g[0] + "市"
        self.cfg["city"] = nm
        self.cfg["city_manual"] = True
        save_cfg(self.cfg)
        self.refresh()


class ScalePanel(QWidget):
    """萌宠大小的无级调整条：拖一下滑块，萌宠实时变大变小"""

    def __init__(self, pet):
        super().__init__(None)
        from PySide6.QtWidgets import QSlider
        self.pet = pet
        self.setWindowFlags(Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool)
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setFixedSize(320, 96)
        self.setWindowTitle("萌宠大小")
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
        self.lab.setText("萌宠大小 %d%%%s　拖完双击关掉" % (v, tag))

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
        self.setWindowTitle("菜单透明度")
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
        self.lab.setText("菜单透明度 %d%%%s　拖完双击关掉" % (v, tag))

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
        self.setWindowTitle("语速")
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
        self.lab.setText("语速 %s%s　拖完双击关掉" % (shown, tag))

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
        self._sec = 12.0
        self._timer = None
        self._t0 = 0.0
        self._busy = False
        self.setWindowTitle("现场录一段（照着念）")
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
        row.addWidget(QLabel("名字"))
        self.ed = QLineEdit(default_name)
        row.addWidget(self.ed, 1)
        lay.addLayout(row)

        lay.addWidget(QLabel("照着下面这段念一遍，别抢、别念错字："))
        self.txt = QLabel(CLONE_SCRIPT)
        self.txt.setWordWrap(True)
        self.txt.setTextInteractionFlags(Qt.TextSelectableByMouse)
        self.txt.setStyleSheet(
            "background:#22252e;color:#fff;border:1px solid #3b4050;border-radius:8px;"
            "padding:12px;font-size:17px;line-height:150%;")
        lay.addWidget(self.txt)

        self.status = QLabel("点「开始录音」，3 秒后开口，念满 12 秒")
        self.status.setStyleSheet("color:#9aa3b8;font-size:12px;")
        lay.addWidget(self.status)

        self.bar = QProgressBar()
        self.bar.setRange(0, 100)
        self.bar.setValue(0)
        lay.addWidget(self.bar)

        btns = QHBoxLayout()
        btns.addStretch(1)
        self.b_cancel = QPushButton("取消")
        self.b_go = QPushButton("开始录音")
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
            self.status.setText("先给它起个名字")
            return
        if self._busy:
            return
        self.name = name
        self._busy = True
        self.b_go.setEnabled(False)
        self.b_cancel.setText("放弃这次")
        self.bar.setValue(0)
        self._t0 = time.time()
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._tick)
        self._timer.start(150)
        threading.Thread(target=self._work, daemon=True).start()

    def _tick(self):
        el = time.time() - self._t0
        if el < 3:
            self.status.setText("准备… %d" % max(1, int(3 - el + 0.99)))
            return
        rec = el - 3
        self.bar.setValue(int(min(1.0, rec / self._sec) * 100))
        if rec < self._sec:
            self.status.setText("正在录… 还剩 %d 秒" % max(0, int(self._sec - rec + 0.99)))
        else:
            self.status.setText("录制结束，正在核对…")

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
        got = ""
        try:
            m = whisper_model()
            segs, _info = m.transcribe(str(p), language="zh", vad_filter=True)
            got = "".join(s.text for s in segs).strip()
        except Exception:
            pass
        self.sig_finish.emit(("ok", (self.name, str(p), got)))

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
            self.b_cancel.setText("取消")
            self.status.setText(str(data))
            return
        name, wav, got = data
        import difflib
        ratio = difflib.SequenceMatcher(None, self._norm(got), self._norm(CLONE_SCRIPT)).ratio() if got else 0.0
        pct = int(round(ratio * 100))
        if got and pct < 60:
            self.status.setText("念得不太准（对上了 %d%%），建议重录一遍" % pct)
        else:
            self.status.setText("录好了%s" % ("（对上了 %d%%）" % pct if got else ""))
        self.bar.setValue(100)
        try:
            self.on_done(name, wav, CLONE_SCRIPT)
        except Exception as e:
            dbg("录制回调失败 %r" % (e,))
        self.accept()

    def reject(self):
        if self._timer:
            self._timer.stop()
            self._timer = None
        super().reject()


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
    sig_toast = Signal(str)
    sig_cloud_key = Signal(str)     # 后台线程要弹「填云端 Key」窗时，转给主线程
    sig_danmu = Signal(list)
    sig_ime = Signal(str)        # 输入框里真正出现的新字（输入法提交后的中文）
    sig_ime_state = Signal(bool)  # 最近有没有读到输入框
    sig_say = Signal(str)        # 后台线程要让萌宠开口（气泡+念），必须排队回主线程
    sig_chat = Signal(str, str)  # (谁, 说了什么)：把对话同步到常驻聊天窗
    sig_send = Signal(object, str)  # 后台线程要求"真的发一条消息"——切前台/点鼠标必须在主线程做
    sig_refresh_models = Signal()   # 模型下载完了：把下拉重刷一遍
    sig_ensure_wall = Signal()      # 模型要思考了：代码墙没开就先拉起来（建窗口必须在主线程）
    sig_lamps = Signal(object)      # 三个通道的体检结果：回主线程点亮那三盏灯
    sig_clone_ready = Signal(str)   # 现场录完一段：回主线程切成这个克隆音色

    def __init__(self, cfg, preview=False):
        super().__init__()
        _t_build = time.time()
        self.preview = preview
        self.tray = None
        self.cfg = cfg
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
        if not preview and _lip and bool(cfg.get("mouth_mic", True)):
            # 先把听写模型抱起来（约 2~4 秒），免得第一次按住说话还要干等
            QTimer.singleShot(1800, lambda: threading.Thread(target=warm_whisper, daemon=True).start())
        self._meter_on = bool(not preview and _lip)

        self.player = MciPlayer()
        self.click = ClickPlayer()
        self.click.piano_vol = float(cfg.get("piano_vol", PIANO_GAIN))   # 琴声只按这个比例出
        self.click.instant = bool(cfg.get("kb_instant", True))           # 立即模式：按下就响
        QTimer.singleShot(1200, self.warm_click)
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
        self.ai_recording = False
        self.ai_stop = None
        self.ai_hist = []
        self.danmu_hist = []
        self._chat_mode = "chat"

        # 弹幕助手状态
        self.danmu_reader = None
        self.danmu_queue = []
        self.danmu_gifts = []
        self.chat_seen = set()          # 聊天窗口已看过的行
        self._chat_close_at = {}        # hwnd -> 计划关闭时间
        self._danmu_seen = {}
        self._danmu_last = 0.0
        self._danmu_fail = 0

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
        self.sig_say.connect(self.speak)      # 后台线程要说话：排队回主线程再张口气泡
        self.sig_toast.connect(lambda m: self.tray.showMessage(self.windowTitle(), m, QSystemTrayIcon.Information, 2500)
                               if self.tray else None)
        self.sig_danmu.connect(self.on_danmu_lines)
        self.sig_chat.connect(self._chat_log_append)
        self.sig_send.connect(self._run_send_hook)   # 后台线程要发消息：排队回主线程再动鼠标键盘
        self.sig_refresh_models.connect(self.refresh_model_combo)
        self.sig_ensure_wall.connect(self._ensure_wall)
        self.sig_lamps.connect(self._apply_lamps)
        self.sig_clone_ready.connect(self.set_clone_voice)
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
        self.rain_win = None          # 人物背后那片代码雨（独立窗口，压在人物下面）
        self._rain_timer = None
        if not preview:
            QTimer.singleShot(2400, lambda: threading.Thread(target=self._auto_city, daemon=True).start())  # 窗口出来后再按 IP 认城市，别抢启动
            try:
                if self.cfg.get("code_rain", True):   # 默认就开：等人物摆好位置再铺
                    QTimer.singleShot(1600, lambda: self.toggle_code_rain(True))
            except Exception:
                pass
            try:
                if self.cfg.get("thermo_on", True):
                    QTimer.singleShot(1200, self.open_thermo)
            except Exception:
                dbg("温度计建不起来：" + traceback.format_exc()[-300:])

        self.timer = QTimer(self)
        self.timer.timeout.connect(self.tick)
        if not preview:
            self.timer.start(16)

        self.poll = QTimer(self)
        self.poll.timeout.connect(self.poll_player)
        if not preview:
            self.poll.start(200)

        self.danmu_timer = QTimer(self)
        self.danmu_timer.timeout.connect(self.danmu_tick)
        if not preview:
            self.danmu_timer.start(600)

        self.chat_timer = QTimer(self)
        self.chat_timer.timeout.connect(self.chat_tick)
        if not preview:
            self.chat_timer.start(1500)
            QTimer.singleShot(1200, self.apply_chat_box)
            QTimer.singleShot(6000, self.sync_brain_model)   # 跑着的脑子跟配置不一致就换回来
            if self.cfg.get("chat_watch_on"):
                QTimer.singleShot(4000, self._prime_chat_seen)
        if not preview:
            # 每一步单独打点并兜住异常：启动慢/卡住时，看日志就知道卡在哪一步
            for _step, _fn in (("托盘", self.build_tray), ("热键", self.setup_hotkeys),
                               ("键盘钩子", self.setup_kb), ("输入法监听", self.setup_ime_watch)):
                _t_step = time.time()
                try:
                    _fn()
                except Exception:
                    dbg("构造：%s 失败 %s" % (_step, traceback.format_exc()[-200:]))
                if time.time() - _t_step > 0.4:
                    dbg("构造：%s 花了 %.1fs" % (_step, time.time() - _t_step))
            if cfg.get("danmu_on") and cfg.get("danmu_rect"):
                self.danmu_reader = DanmuReader(self.sig_danmu.emit)
                self.danmu_reader.start()
        self.setContextMenuPolicy(Qt.CustomContextMenu)
        self.customContextMenuRequested.connect(lambda p: self.menu().exec(self.mapToGlobal(p)))
        self.setAcceptDrops(True)
        self.drop_hint = False
        dbg("窗口构造完成 %.2fs" % (time.time() - _t_build))

    # ---------------- 形象 ---------------- #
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
            self.speak("你好呀，我来上班啦～")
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
            if self.tray:
                self.tray.hide()
        except Exception:
            pass
        QApplication.instance().quit()

    # ---------------- 菜单外观（半透明，可调） ---------------- #
    def menu_alpha(self):
        try:
            return max(0.25, min(1.0, float(self.cfg.get("menu_alpha", 0.5))))
        except Exception:
            return 0.5

    def apply_menu_alpha(self, a=None):
        """菜单配色跟系统主题走：深色 → 黑底半透（默认 50%），浅色 → 白底

        滑块拖一下就实时变透/变实；边框、字色、选中色一起换，不会一半黑一半白。
        """
        a = self.menu_alpha() if a is None else a
        al = int(max(0.25, min(1.0, float(a))) * 255)
        app = QApplication.instance()
        if app is None:
            return
        if sys_is_dark():
            bg = "rgba(18,19,23,%d)" % al
            bd = "rgba(92,97,108,%d)" % min(255, al)
            fg = "#e9ecf4"
            sel_bg = "rgba(34,224,114,%d)" % int(al * 0.72)
            sel_fg = "#06130b"
            dis = "rgba(150,156,170,%d)" % min(255, int(al * 0.85))
            sep = "rgba(110,116,130,%d)" % min(255, int(al * 0.8))
        else:
            bg = "rgba(252,250,255,%d)" % al
            bd = "rgba(186,170,200,%d)" % min(255, al)
            fg = "#3a3642"
            sel_bg = "rgba(255,192,214,%d)" % min(255, al)
            sel_fg = "#2b2733"
            dis = "rgba(120,116,132,%d)" % min(255, al)
            sep = "rgba(160,150,178,%d)" % min(255, int(al * 0.8))
        app.setStyleSheet(
            "QMenu{background-color:%s;border:1px solid %s;border-radius:10px;padding:6px;}"
            "QMenu::item{padding:6px 26px 6px 20px;border-radius:6px;color:%s;}"
            "QMenu::item:selected{background-color:%s;color:%s;}"
            "QMenu::item:disabled{color:%s;}"
            "QMenu::separator{height:1px;background:%s;margin:5px 12px;}"
            "QMenu::indicator{width:14px;height:14px;}"
            % (bg, bd, fg, sel_bg, sel_fg, dis, sep))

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
        # 优先用角色头像（icon_girl.png / icon_boy.png），没有才画占位笑脸
        slot = (INSTANCE or {}).get("slot") or "girl"
        for name in (f"icon_{slot}.png", "icon_girl.png"):
            fp = BASE / name
            if fp.exists():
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
            if act == "chat" and self.cfg.get("hold_to_talk", True):
                # 按住说话走低级键盘钩子；这里再 RegisterHotKey 会把键吃掉，
                # 长按反而没反应（原来小键盘 0 就是这样），所以跳过
                continue
            hid = 0xA100 + i
            if user32.RegisterHotKey(hwnd, hid, 0x4000, int(b.get("vk", 0))):  # MOD_NOREPEAT
                self._hotkey_ids[hid] = act
            else:
                fails.append(b.get("label", "?"))
        if fails:
            self.toast("这些键被别的程序占用了：" + "、".join(fails) + "，可在「改键位」里换一个")
        self.rebuild_tray()

    def on_hotkey(self, hid):
        act = self._hotkey_ids.get(int(hid))
        if not act:
            return
        if act in ("typing", "angry"):
            return             # 这两个动作已经下线：菜单里没了，热键也不再响应
        if act == "read":
            self.read_selection()
        elif act == "chat":
            if self.cfg.get("hold_to_talk", True):
                # 按住说话：按下/松开由键盘钩子负责，这里不再切换
                return
            self.chat_toggle()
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
        need_hook = self.cfg.get("keys_live", True) or self.cfg.get("hold_to_talk", True)
        if need_hook:
            if self.kb is None:
                self.kb = _KbHook()
                self.kb.typed.connect(self.on_key_typed)
                self.kb.hot.connect(self.on_hot_key)
                self.kb.ask_hit.connect(self.on_ask_hit)
                self.kb.lip_hit.connect(self.toggle_lip)
            self.kb.watch_vk = self.watch_vks() if self.cfg.get("hold_to_talk", True) else None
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
        # 录音中不响（别把自己的敲键声录进麦克风）。但这个标记绝不能一直挂着，
        # 否则敲键声就"永远消失"了：录音早结束了（或那一路异常退出）就当场摘掉。
        if getattr(self, "ai_recording", False):
            t0 = getattr(self, "_rec_t0", 0.0)
            if t0 and (time.time() - t0) < 120.0:
                return
            self.ai_recording = False
            cp.muted = False
            dbg("敲键声：录音标记卡住了，已经清掉")
        if getattr(cp, "muted", False):
            cp.muted = False         # 同理：静音标记漏复位时自愈，不然整晚都没声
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
        if getattr(self, "ai_recording", False):
            sound = False      # 正在录音：一点敲键声都不放（会被录进去，也怕播放+采集打架）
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
                        if not getattr(self, "ai_recording", False):
                            self.spawn_letter()      # 录音时不往桌上"打"字，只留敲的手势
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
                self.tray.setToolTip("桌面形象（右键菜单）")
                self.tray.show()
            except Exception:
                pass

    # ---------------- 菜单 ---------------- #
    def menu(self):
        # 一级只留高频入口，其余按「朗读 / 声音与口型 / 形象与外观 / 动作 / AI / 助手 /
        # 环境与模型 / 启动与系统」归类，避免一长条平铺找不到东西。
        m = QMenu(self)
        a_hi = m.addAction("打个招呼（试口型）")
        a_hi.triggered.connect(self.say_hello)

        # ---- 朗读 ----
        m_rd = m.addMenu("朗读")
        a_speak = m_rd.addAction("朗读文字…")
        a_speak.triggered.connect(self.ask_speak)
        a_paste = m_rd.addAction("朗读剪贴板")
        a_paste.triggered.connect(self.speak_clipboard)
        read_key = self.cfg.get("binds", {}).get("read", {}).get("label", "未绑定")
        a_sel = m_rd.addAction(f"朗读选中的文字（{read_key}）")
        a_sel.triggered.connect(self.read_selection)
        m_rd.addSeparator()
        a_file = m_rd.addAction("播放音频文件…")
        a_file.triggered.connect(self.ask_audio)

        # ---- 声音与口型 ----
        m_sv = m.addMenu("声音与口型")
        m_v = m_sv.addMenu("声音（在用：%s）" % self._voice_label())
        self._build_voice_menu(m_v)
        m_v.addSeparator()
        a_rate = m_v.addAction("语速（现在 %s，拖滑块调）…"
                               % str(self.cfg.get("rate", "+8%")).replace("+0%", "0%"))
        a_rate.triggered.connect(self.open_rate_panel)
        a_rate.setToolTip("拖动滑块调说话快慢，双击滑块面板关掉；下一句生效")

        m_click = m_sv.addMenu("敲键声")
        cur = self.cfg.get("kb_sound", "clicky")
        for key in ["off"] + CLICK_PROFILES:
            act = m_click.addAction(CLICK_NAMES.get(key, key))
            act.setCheckable(True)
            act.setChecked(cur == key)
            act.triggered.connect(lambda _=False, k=key: self.set_kb_sound(k))
        m_click.addSeparator()
        a_cv = m_click.addAction("音量…")
        a_cv.triggered.connect(self.ask_kb_vol)
        a_pv = m_click.addAction("琴声音量…")
        a_pv.triggered.connect(self.ask_piano_vol)
        a_pv.setToolTip("琴声单独的音量；默认 0.30（= 原来的 30%），嫌吵就再调小")
        a_ins = m_click.addAction("立即响应（按下就响）")
        a_ins.setCheckable(True)
        a_ins.setChecked(bool(self.cfg.get("kb_instant", True)))
        a_ins.triggered.connect(lambda c=False: self.set_kb_instant(bool(c)))
        a_ins.setToolTip("开：每一下都当场发声，不合并、不排队；关：连击做 60ms 平滑")

        m_sp = m_sv.addMenu("口型灵敏度")
        a_mic = m_sp.addAction("嘴跟着我说话（听麦克风）")
        a_mic.setCheckable(True)
        a_mic.setChecked(bool(self.cfg.get("mouth_mic", True)))
        a_mic.triggered.connect(self.toggle_mouth_mic)
        a_lip = m_sp.addAction("对口型（小键盘0，默认关）")
        a_lip.setCheckable(True)
        a_lip.setChecked(bool(self.cfg.get("lip_on", False)))
        a_lip.triggered.connect(lambda c=False: self.toggle_lip(bool(c)))
        a_lip.setToolTip("默认不采集麦克风；按小键盘 0 才开，开了只听声音抬嘴，不录音、不存文件")
        a_qt = m_sp.addAction("打字时不录麦克风")
        a_qt.setCheckable(True)
        a_qt.setChecked(bool(self.cfg.get("mic_quiet_typing", True)))
        a_qt.triggered.connect(self.toggle_mic_quiet_typing)
        a_qt.setToolTip("敲键那一刻起 1 秒内的麦克风采样直接丢弃：敲键声一个字都录不进去，嘴也不跟着动")
        m_sp.addSeparator()
        for label, s in (("低（斯文）", 0.7), ("中", 1.0), ("高（夸张）", 1.5)):
            act = m_sp.addAction(label)
            act.setCheckable(True)
            act.setChecked(abs(self.sensitivity - s) < 0.01)
            act.triggered.connect(lambda _=False, ss=s: self.set_sens(ss))
        m_sp.addSeparator()
        a_mouth = m_sp.addAction("框一下嘴（换图后对不准用这个）…")
        a_mouth.triggered.connect(self.pick_mouth_box)
        a_mouth2 = m_sp.addAction("点一下嘴（大致对位）…")
        a_mouth2.triggered.connect(self.pick_mouth)

        m_sv.addSeparator()
        a_hands = m_sv.addAction("双手跟着敲键盘")
        a_hands.setCheckable(True)
        a_hands.setChecked(bool(self.cfg.get("hands_tap", True)))
        a_hands.triggered.connect(self.toggle_hands_tap)
        a_amp = m_sv.addAction("抬手幅度…")
        a_amp.triggered.connect(self.ask_hands_amp)
        a_try = m_sv.addAction("敲一下试试（自检）")
        a_try.triggered.connect(self.self_test_tap)
        a_live = m_sv.addAction("飘字跟随真实键盘")
        a_live.setCheckable(True)
        a_live.setChecked(bool(self.cfg.get("keys_live", True)))
        a_live.triggered.connect(self.toggle_keys_live)
        a_kbmap = m_sv.addAction("字母从键盘键帽上冒出")
        a_kbmap.setCheckable(True)
        a_kbmap.setChecked(bool(self.cfg.get("keys_keyboard", True)))
        a_kbmap.triggered.connect(self.toggle_keys_keyboard)
        a_note = m_sv.addAction("字母变成音符（飘 ♪ ♫）")
        a_note.setCheckable(True)
        a_note.setChecked(bool(self.cfg.get("keys_notes", False)))
        a_note.setToolTip("打出来的字不再飘字母，而是按这个键的音高飘音符；配「琴声」最像弹琴")
        a_note.triggered.connect(self.toggle_keys_notes)

        # ---- 形象与外观（我的立绘固定在最上面，换图/校准都收进来）----
        m_lk = m.addMenu("形象与外观")
        cur_ch = self.current_character()
        a_now = m_lk.addAction(f"● 我的立绘（{cur_ch}）" if cur_ch else "● 我的立绘（正在用）")
        a_now.setEnabled(False)
        a_use = m_lk.addAction("用回立绘形象")
        a_use.triggered.connect(self.use_image_again)
        a_fix = m_lk.addAction("修口型：让嘴部对齐")
        a_fix.triggered.connect(self.ask_mouth_calib)
        m_lk.addSeparator()

        names = self.character_dirs()
        m_ch = m_lk.addMenu("换一个形象（%d 个，拖图进来就自动存）" % len(names))
        if names:
            for nm in names:
                act = m_ch.addAction(("● " + nm) if nm == cur else ("　" + nm))
                act.triggered.connect(lambda _c=False, n=nm: self.use_character(n))
        else:
            a0 = m_ch.addAction("（还没有：把图片拖到萌宠身上）")
            a0.setEnabled(False)
        m_ch.addSeparator()
        m_ch.addAction("打开形象文件夹…", self.open_char_lib)
        m_lk.addSeparator()

        a_sz = m_lk.addAction("大小（现在 %d%%，拖滑块调）…" % int(round(self.scale * 100)))
        a_sz.triggered.connect(self.open_scale_panel)
        a_al = m_lk.addAction("菜单透明度（现在 %d%%，拖滑块调）…" % int(round(self.menu_alpha() * 100)))
        a_al.triggered.connect(self.open_alpha_panel)
        m_lk.addSeparator()
        a_top = m_lk.addAction("保持在最上层")
        a_top.setCheckable(True)
        a_top.setChecked(bool(self.windowFlags() & Qt.WindowStaysOnTopHint))
        a_top.triggered.connect(self.toggle_top)
        a_lock = m_lk.addAction("🔒 固定位置（萌宠和温度计都不许拖）")
        a_lock.setCheckable(True)
        a_lock.setChecked(bool(self.cfg.get("pet_locked")))
        a_lock.triggered.connect(self.toggle_lock)
        a_ther = m_lk.addAction("温度计（挂在萌宠角上）")
        a_ther.setCheckable(True)
        a_ther.setChecked(bool(self.cfg.get("thermo_on", True)))
        a_ther.triggered.connect(self.toggle_thermo)
        a_rain = m_lk.addAction("绿色代码墙（人物身后，不占地方）")
        a_rain.setCheckable(True)
        a_rain.setChecked(bool(self.cfg.get("code_rain")))
        a_rain.triggered.connect(self.toggle_code_rain)
        a_wt = m_lk.addAction("　└ 模型思考时把想法滚到墙上")
        a_wt.setCheckable(True)
        a_wt.setChecked(bool(self.cfg.get("wall_think", True)))
        a_wt.triggered.connect(self.toggle_wall_think)

        # ---- 动作与快捷键 ----
        m_anim = m.addMenu("动作与快捷键")
        binds = self.cfg.get("binds", {})
        for act_name, title in ANIM_NAMES.items():
            if act_name in ("typing", "angry"):
                continue      # 敲键盘是内部装样子用的，发怒纯装饰，这两个不进菜单
            key = binds.get(act_name, {}).get("label", "未绑定")
            a = m_anim.addAction(f"{title}（{key}）")
            if act_name == "read":
                a.triggered.connect(self.read_selection)
            else:
                a.triggered.connect(lambda _=False, n=act_name: self.play_anim(n))
        m_anim.addSeparator()
        a_bind = m_anim.addAction("改键位…")
        a_bind.triggered.connect(self.ask_bind)
        a_unbind = m_anim.addAction("停掉当前动作")
        a_unbind.triggered.connect(self.stop_anim)

        # ---- AI 对话 ----
        m_ai = m.addMenu("AI 对话")
        chat_key = self.cfg.get("binds", {}).get("chat", {}).get("label", "未绑定")
        a_chat = m_ai.addAction(f"跟它说话（{chat_key}）")
        a_chat.triggered.connect(self.chat_toggle)
        a_ait = m_ai.addAction("聊天窗（打字聊，开着不关）…")
        a_ait.triggered.connect(self.ask_chat_text)
        a_ait.setToolTip("聊天窗开着不关，历史一直留着")
        a_ais = m_ai.addAction("回答念出来")
        a_ais.setCheckable(True)
        a_ais.setChecked(bool(self.cfg.get("ai_speak", True)))
        a_ais.triggered.connect(self.toggle_ai_speak)
        m_ai.addSeparator()

        m_mode = m_ai.addMenu("大脑选哪个")
        a_loc = m_mode.addAction("本机模型（不联网、不花钱）")
        a_loc.setCheckable(True)
        a_loc.setChecked(self.cfg.get("ai_mode", "local") != "cloud")
        a_loc.triggered.connect(self.toggle_ai_local)
        a_cld = m_mode.addAction("云端大模型…（填 Key / 里面有点去官网注册的链接）")
        a_cld.triggered.connect(lambda: self.ask_cloud())
        cur_c = self.cfg.get("ai_cloud_model") or ""
        lab = m_mode.addAction(f"现在：{cur_c or '未选云端'}")
        lab.setEnabled(False)
        m_ai.addSeparator()

        m_hear = m_ai.addMenu("听我说话")
        a_hold = m_hear.addAction("按住说话、松手就结束")
        a_hold.setCheckable(True)
        a_hold.setChecked(bool(self.cfg.get("hold_to_talk", True)))
        a_hold.triggered.connect(self.toggle_hold_talk)
        a_msr = m_hear.addAction("录音时静音整个系统（BGM/视频别录进去）")
        a_msr.setCheckable(True)
        a_msr.setChecked(bool(self.cfg.get("mute_sys_rec", True)))
        a_msr.triggered.connect(self.toggle_mute_sys_rec)
        m_sec = m_hear.addMenu(f"一次录多久（现在 {float(self.cfg.get('ai_mic_seconds', 5) or 5):.0f} 秒）")
        for _s in (3, 5, 8, 10, 15):
            _a = m_sec.addAction(f"{_s} 秒")
            _a.triggered.connect(lambda _=False, v=_s: self.set_mic_seconds(v))
        a_slash = m_hear.addAction("打字问：句尾 \\ 或 、 或 | 就语音回答")
        a_slash.setCheckable(True)
        a_slash.setChecked(bool(self.cfg.get("slash_ask", True)))
        a_slash.triggered.connect(self.toggle_slash_ask)
        a_ime = m_hear.addAction("飘我真正打出来的字（读输入框，不用拼音）")
        a_ime.setCheckable(True)
        a_ime.setChecked(bool(self.cfg.get("ime_letters", False)))
        a_ime.triggered.connect(self.toggle_ime_letters)
        a_grab = m_hear.addAction("读到拼音时自动全选复制输入框（抓到我打的原文）")
        a_grab.setCheckable(True)
        a_grab.setChecked(bool(self.cfg.get("ask_copy_grab", True)))
        a_grab.triggered.connect(self.toggle_copy_grab)
        m_hear.addSeparator()
        a_atr = m_hear.addAction("听到外语自动翻译成中文")
        a_atr.setCheckable(True)
        a_atr.setChecked(bool(self.cfg.get("ai_auto_translate", True)))
        a_atr.triggered.connect(lambda c: (self.cfg.__setitem__("ai_auto_translate", bool(c)), save_cfg(self.cfg)))
        a_ato = m_hear.addAction("外语：只念译文、不再回答")
        a_ato.setCheckable(True)
        a_ato.setChecked(bool(self.cfg.get("ai_translate_only", False)))
        a_ato.triggered.connect(lambda c: (self.cfg.__setitem__("ai_translate_only", bool(c)), save_cfg(self.cfg)))

        m_lm = m_ai.addMenu("本地大脑用哪个模型")
        for key, label in (("qwen", "Qwen2.5-1.5B-Instruct（默认，听话、没思考）"),
                           ("ds", "DeepSeek-R1 蒸馏 1.5B（会先想、答得更绕）")):
            act = m_lm.addAction(label)
            act.setCheckable(True)
            act.setChecked((self.cfg.get("local_model") or "qwen") == key)
            act.triggered.connect(lambda _c=False, k=key: self.set_local_model(k))
        m_lm.addSeparator()
        m_big = m_lm.addMenu("大模型（ollama 里的 14B / 32B）")
        _names = ollama_list()
        _cur = (self.cfg.get("ollama_model") or "").strip()
        if _names:
            for _nm in _names:
                _a = m_big.addAction(("● " + _nm) if _nm == _cur else ("　" + _nm))
                _a.triggered.connect(lambda _c=False, n=_nm: self.use_ollama_model(n))
        else:
            _a0 = m_big.addAction("（还没有：安装依赖 → 模型里勾 14B/32B 去下）")
            _a0.setEnabled(False)
        m_big.addSeparator()
        m_big.addAction("不用 ollama（用桌宠自带大脑）", lambda: self.use_ollama_model(""))
        m_lm.addSeparator()
        a_lm_now = m_lm.addAction("现在是什么状态")
        a_lm_now.triggered.connect(self.check_local_model)

        m_srv = m_ai.addMenu("连接与设置")
        a_aio = m_srv.addAction("服务地址…")
        a_aio.triggered.connect(self.ask_ai_url)
        a_aip = m_srv.addAction("给它起个名字…")
        a_aip.triggered.connect(self.ask_ai_name)
        a_ait2 = m_srv.addAction("测试连接")
        a_ait2.triggered.connect(self.test_ai)
        a_aicl = m_srv.addAction("清空对话记忆")
        a_aicl.triggered.connect(self.clear_ai_hist)
        m_srv.addSeparator()
        a_aist = m_srv.addAction("第一步：双击 启动AI大脑.bat（要手动开）")
        a_aist.setEnabled(False)

        m_chat = m.addMenu("聊天助手（微信/QQ）")
        a_chon = m_chat.addAction("盯着聊天窗口，来消息就回")
        a_chon.setCheckable(True)
        a_chon.setChecked(bool(self.cfg.get("chat_watch_on")))
        a_chon.triggered.connect(self.toggle_chat_watch)
        a_boxv = m_chat.addAction("显示识别框（绿框＝我现在看的地方）")
        a_boxv.setCheckable(True)
        a_boxv.setChecked(bool(self.cfg.get("chat_box_show", True)))
        a_boxv.triggered.connect(self.toggle_chat_box_show)
        m_chat.addAction("手动框选识别区域（不放心就拖一个）…").triggered.connect(self.pick_chat_box)
        m_chat.addAction("取消手框（改回自动看截图找）").triggered.connect(self.clear_chat_box)
        m_app = m_chat.addMenu("盯哪个软件")
        a_auto = m_app.addAction("自动识别（推荐：前台哪个就盯哪个）")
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
        a_chmode = m_chat.addAction("自动回复（不用我确认就发）")
        a_chmode.setCheckable(True)
        a_chmode.setChecked(bool(self.cfg.get("chat_auto", False)))
        a_chmode.triggered.connect(lambda c: (self.cfg.__setitem__("chat_auto", bool(c)), save_cfg(self.cfg),
                                              self.toast("自动回复已开" if c else "改回先问我一下")))
        a_chdec = m_chat.addAction("自动回复时说明「主人不在」")
        a_chdec.setCheckable(True)
        a_chdec.setChecked(bool(self.cfg.get("chat_declare", True)))
        a_chdec.triggered.connect(lambda c: (self.cfg.__setitem__("chat_declare", bool(c)), save_cfg(self.cfg)))
        a_chsign = m_chat.addAction("回复末尾加「--%s」" % (self.cfg.get("ai_name") or "MOCO"))
        a_chsign.setCheckable(True)
        a_chsign.setChecked(bool(self.cfg.get("chat_sign", True)))
        a_chsign.triggered.connect(lambda c: (self.cfg.__setitem__("chat_sign", bool(c)), save_cfg(self.cfg),
                                              self.toast("回复会带署名" if c else "回复不带署名了")))
        a_chcl = m_chat.addAction("回复后收窗时间…")
        a_chcl.triggered.connect(self.ask_chat_close_min)
        a_chcf = m_chat.addAction("现在看一眼（试识别）")
        a_chcf.triggered.connect(self.test_chat_once)
        a_chst = m_chat.addAction("第一步：把聊天窗口打开、别最小化")
        a_chst.setEnabled(False)
        m_chat.addSeparator()
        # ---- 弹幕助手（收在聊天助手里，先灰着）----
        m_dm = m_chat.addMenu("弹幕助手（还没测通，先关着）")
        m_dm.setEnabled(False)      # 用户还没测试，入口先灰掉，别误点
        a_dm = m_dm.addAction("开着：认出新弹幕就回答")
        a_dm.setCheckable(True)
        a_dm.setChecked(bool(self.cfg.get("danmu_on")))
        a_dm.triggered.connect(self.toggle_danmu)
        a_dmr = m_dm.addAction("框选弹幕区域…")
        a_dmr.triggered.connect(self.pick_danmu_rect)
        a_dms = m_dm.addAction("继续扫描")
        a_dms.setCheckable(True)
        a_dms.setChecked(bool(self.cfg.get("danmu_scan_on", True)))
        a_dms.triggered.connect(self.toggle_danmu_scan)
        a_dmq = m_dm.addAction("只回答像问题的弹幕")
        a_dmq.setCheckable(True)
        a_dmq.setChecked(bool(self.cfg.get("danmu_only_q", True)))
        a_dmq.triggered.connect(self.toggle_danmu_only_q)
        a_dmg = m_dm.addAction("回答间隔…")
        a_dmg.triggered.connect(self.ask_danmu_gap)
        a_dmi = m_dm.addAction("扫描频率…")
        a_dmi.triggered.connect(self.ask_danmu_interval)
        a_dmt = m_dm.addAction("现在认一次（试识别）")
        a_dmt.triggered.connect(self.test_danmu_once)
        a_dmst = m_dm.addAction("待答队列 %d 条" % len(self.danmu_queue))
        a_dmst.setEnabled(False)
        a_dmgif = m_dm.addAction("刷礼物就道谢（不用模型）")
        a_dmgif.setCheckable(True)
        a_dmgif.setChecked(bool(self.cfg.get("danmu_gift", True)))
        a_dmgif.triggered.connect(lambda c: (self.cfg.__setitem__("danmu_gift", bool(c)), save_cfg(self.cfg)))
        a_bub = m_chat.addAction("回答时嘴边弹对话气泡")
        a_bub.setCheckable(True)
        a_bub.setChecked(bool(self.cfg.get("bubble_on", True)))
        a_bub.triggered.connect(self.toggle_bubble)

        # ---- 启动与系统 ----
        m_sys = m.addMenu("启动与系统")
        a_auto = m_sys.addAction("开机自动出现")
        a_auto.setCheckable(True)
        a_auto.setChecked(bool(self.cfg.get("autostart")))
        a_auto.triggered.connect(self.toggle_autostart)
        a_intro = m_sys.addAction("启动时从右边探头打招呼")
        a_intro.setCheckable(True)
        a_intro.setChecked(bool(self.cfg.get("intro", True)))
        a_intro.triggered.connect(self.toggle_intro)
        a_demo = m_sys.addAction("重播入场动画")
        a_demo.triggered.connect(self.play_intro)
        _m = getattr(self, "meter", None)
        a_state = m_sys.addAction(f"状态：{'声音采集中' if (_m and _m.ready) else '采集未就绪'}"
                                  f"（音量 {(_m.rms if _m else 0.0):.3f}）")
        a_state.setEnabled(False)

        # ---- 环境与模型 ----
        m_env = m.addMenu("环境与模型")
        a_deps = m_env.addAction("环境与模型检测（装模型 / 查缺什么，联网下）")
        a_deps.triggered.connect(self.open_env_check)
        a_pre = m_env.addAction("启动时预热本地模型（占显存约 1~2GB，默认关）")
        a_pre.setCheckable(True)
        a_pre.setChecked(bool(self.cfg.get("preload_local", False)))
        a_pre.triggered.connect(self.toggle_preload_local)
        m_env.addSeparator()
        a_lm_on = m_env.addAction("打开本地模型（先起 ollama，再加载模型）")
        a_lm_on.triggered.connect(lambda _=False: self.local_model_do("on"))
        a_lm_rs = m_env.addAction("重启本地模型（先关干净，再重新开）")
        a_lm_rs.triggered.connect(lambda _=False: self.local_model_do("restart"))
        a_lm_off = m_env.addAction("关闭本地模型（释放内存，连 ollama 一起关）")
        a_lm_off.triggered.connect(lambda _=False: self.local_model_do("off"))

        # ---- 语言（一级入口，默认中文；切完下次右键即生效）----
        m_lg = m.addMenu("语言 Language")
        for _code, _label in (("zh", "中文"), ("hant", "繁體中文"), ("en", "English"),
                              ("ja", "日本語"), ("ko", "한국어")):
            _a = m_lg.addAction(_label)
            _a.setCheckable(True)
            _a.setChecked(lang_get() == _code)
            _a.triggered.connect(lambda _=False, c=_code: self.set_lang(c))

        m.addSeparator()
        a_quit = m.addAction("退出")
        a_quit.triggered.connect(self.quit_app)
        self._localize_menu(m)      # 非中文时把上面的字全换成译文
        return self._prepare_menu(m)

    def _localize_menu(self, menu):
        """按当前语言把菜单里显示的中文换成译文。只动文字，不动逻辑。"""
        try:
            if lang_get() == "zh":
                return menu
            for act in menu.actions():
                if act.isSeparator():
                    continue
                sub = act.menu()
                if sub is not None:
                    act.setText(TR(act.text()))
                    self._localize_menu(sub)
                else:
                    act.setText(TR(act.text()))
                    tip = act.toolTip()
                    if tip:
                        act.setToolTip(TR(tip))
        except Exception:
            dbg("菜单翻译出错：" + traceback.format_exc()[-200:])
        return menu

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
        dbg("设置：语言 → %s" % code)

    def toggle_preload_local(self, on):
        """右键菜单：「启动时预热本地模型」——默认关，开了才在启动时把模型挂进显存"""
        self.cfg["preload_local"] = bool(on)
        try:
            save_cfg(self.cfg)
        except Exception:
            pass
        if not on:
            self.toast("关了：启动时不再预热本地模型，也不会去拉起 ollama")
            dbg("设置：预热开关 → 关")
            return
        self.toast("开了：下次启动会先把本地模型挂进显存（多等十几秒、占约 1~2GB 显存）")
        dbg("设置：预热开关 → 开")
        threading.Thread(target=self._ensure_local_hot, kwargs={"force": True}, daemon=True).start()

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
        """以人物为中心铺开一片：左右各多出 100px，头上升高 120px，底边跟人物齐。"""
        cv = getattr(self, "rain_win", None)
        if cv is None or not cv.isVisible():
            return
        try:
            g = self.frameGeometry()
            scr = QGuiApplication.primaryScreen().availableGeometry()
            w = max(300, int(g.width()) + 150)
            h = int(g.height()) + 110
            x = g.center().x() - w // 2
            y = g.bottom() - h + 8
            x = max(scr.left() + 2, min(x, scr.right() - w - 2))
            y = max(scr.top() + 2, min(y, scr.bottom() - h - 2))
            cv.setGeometry(int(x), int(y), int(w), int(h))
            cv.lower_under(self)                  # 永远压在人物后面
        except Exception:
            pass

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

    def ask_speak(self):
        text, ok = QInputDialog.getMultiLineText(self, "让它说话", "输入要朗读的文字：", "")
        if ok and text.strip():
            self.speak(text.strip())

    def say_hello(self):
        self.speak("你好呀，我是住在你桌面上的小家伙。主人一说话，我的嘴就跟着动。")

    def speak_clipboard(self):
        text = QGuiApplication.clipboard().text().strip()
        if text:
            self.speak(text)
        else:
            self.toast("剪贴板里没有文字")

    # ---------------- 朗读「选中的文字」 ---------------- #
    def read_selection(self, _depth=0):
        """把当前程序里选中的文字复制过来再朗读。
        做法：先留存剪贴板 -> 给前台窗口发 Ctrl+C -> 等剪贴板变了 -> 朗读。
        """
        self._cb_before = QGuiApplication.clipboard().text()
        try:
            user32 = ctypes.windll.user32
            VK_CTRL, VK_C = 0x11, 0x43
            user32.keybd_event(VK_CTRL, 0, 0, 0)
            user32.keybd_event(VK_C, 0, 0, 0)
            user32.keybd_event(VK_C, 0, 2, 0)
            user32.keybd_event(VK_CTRL, 0, 2, 0)
        except Exception as e:
            self.toast(f"复制失败：{e}")
            return
        QTimer.singleShot(160, lambda: self._poll_selection(0))

    def _poll_selection(self, i):
        cb = QGuiApplication.clipboard()
        text = (cb.text() or "").strip()
        if text and text != (self._cb_before or "").strip():
            self.speak(text)
            return
        if i < 8:
            QTimer.singleShot(110, lambda: self._poll_selection(i + 1))
        else:
            if text:
                # 剪贴板没变化，但里面有字：直接读现有内容
                self.speak(text)
            else:
                self.toast("没读到选中的文字：先框选文字，再按一次朗读键")

    # ---------------- 本地 AI 语音对话 ---------------- #
    def pet_name(self):
        n = (self.cfg.get("ai_name") or "").strip()
        if n:
            return n
        return "MOCO"

    def persona_text(self):
        return AI_PERSONA.format(name=self.pet_name())

    def chat_toggle(self):
        """按一次开始听，说完了再按一次（或录满自动结束）"""
        if self.ai_recording:
            if self.ai_stop is not None:
                self.ai_stop.set()
            self.ai_recording = False
            self.toast("好，我听听～")
            return
        self.start_listen()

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
        """要听的那个键：主键 + NumLock 关闭时的孪生键，都算"""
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
        """键盘钩子来的按下/松开：按住说、松手就结束"""
        if not self.cfg.get("hold_to_talk", True):
            return
        if int(vk) not in self.watch_vks():
            return
        # 按住不放系统会连发 down：只在"状态真的变了"时写日志，别在钩子线程里反复开文件
        st = (int(vk), bool(down))
        if getattr(self, "_hot_dbg_st", None) != st:
            self._hot_dbg_st = st
            dbg("hot_key vk=%s down=%s busy=%s rec=%s" % (vk, down, self.ai_busy, self.ai_recording))
        if down:
            if self.ai_recording and self.ai_stop is not None:
                self._end_listen()      # 录音中再按一下 = 说完了，立刻发，不等那 2 秒
                return
            self._hot_down = True
            self._hot_down_t = time.time()
            if self.ai_busy:
                now = time.time()
                if now - getattr(self, "_hot_busy_t", 0.0) > 2.5:   # 别一直念
                    self._hot_busy_t = now
                    self.toast("我还忙着上一句，等我说完再按～", 1600)
                return
            self.open_chat_panel()      # 按一下小键盘 .：聊天框弹出来
            # 不在钩子回调里直接开麦（上一版那样试过会在你机器上直接崩），
            # 交给主线程稍后一丁点再录，手感一样是"按了就录"
            QTimer.singleShot(120, self._hot_start_rec)
        else:
            self._hot_down = False
            # 松手不结束：说完停 2 秒自动发，或者再按一下 . 立刻发
            if not self.ai_recording and not self.ai_busy:
                pass

    def _hot_start_rec(self):
        """按下 0.12 秒后才真正开麦（防误触，也避开在钩子回调里直接开录音）"""
        if not getattr(self, "_hot_down", False) and \
           (time.time() - getattr(self, "_hot_down_t", 0.0)) > 0.6:
            return                      # 早就松手了，当作误碰
        if self.ai_recording or self.ai_busy:
            return
        self.start_listen(hold=True)

    def _end_listen(self):
        try:
            if self.ai_recording and self.ai_stop is not None:
                self.ai_stop.set()
                self.toast("好，我听听～", 1200)
                self._panel_mic_state()
        except Exception:
            pass

    def start_listen(self, hold=False, manual=False):
        if self.ai_recording or self.ai_busy:
            return
        self.ai_busy = True
        self.ai_recording = True
        self.ai_stop = threading.Event()
        self._abort_rec = False
        self._heard_voice = False
        sec = float(self.cfg.get("ai_mic_seconds", 5) or 5)
        if manual:
            sec = max(sec, 60.0)      # 点麦克风：一直录，再点一下才结束
            self.toast("我在听，说完停 2 秒我就答（也可以点 ⏹ 立刻结束）", 2600)
        elif hold:
            sec = max(sec, 30.0)      # 小键盘 . 开的：30 秒上限，按第二下立刻发
            self.toast("我在听，说完停 2 秒就发（再按一下 . 立刻发）", 2400)
        else:
            self.toast(f"我在听，最多 {sec:.0f} 秒（说完停 2 秒我就答）", 2500)
        self._mic_hold = bool(hold)
        self._mic_manual = bool(manual)
        self._sil_t0 = time.time()
        self._last_voice = 0.0        # 最后一次听到人声的时刻（说完停 2 秒就自动收工）
        # 注意：这里不再 _pause_mic_meter(True)。录音改成复用口型那条常开流，
        # 另开一条 soundcard 采集流会在 release 时崩（access violation）。
        self._set_audio_muted(True)   # 录音期间一点声音都不放：敲键声、朗读全停
        self._rec_t0 = time.time()    # 记下开始时间：万一这轮没收尾，敲键声到点自己恢复
        self._sys_mute(True)          # 连系统里的 BGM/视频一起掐掉，录进去只有人声
        self.play_anim("typing")     # 装个样子：它低头敲字
        self.anim_dur = 12.0         # 想的时候一直敲，别敲两下就发呆
        self._panel_mic_state()
        if not hasattr(self, "_sil_timer"):
            self._sil_timer = QTimer(self)
            self._sil_timer.timeout.connect(self._silence_tick)
        self._sil_timer.start(200)    # 3 秒还没人说话就自己停
        threading.Thread(target=self._chat_worker, args=(self.ai_stop, sec), daemon=True).start()

    def _silence_tick(self):
        """录音中盯电平：
        - 开口说过话以后，连续 2 秒没声音 → 自动收工，把前面录到的直接发给 AI
        - 一句都没说 → 3 秒就闪几下图标取消（原来的行为）"""
        if not self.ai_recording:
            self._sil_timer.stop()
            return
        now = time.time()
        lv, ts = _REC_LV[0], _REC_LV[1]
        spoken = lv > 0.02 and (now - ts) < 1.0
        if spoken:
            self._heard_voice = True
            self._last_voice = now
            return                      # 还在说，接着录
        if self._heard_voice:
            gap = now - (self._last_voice or now)
            if gap >= 2.0:              # 说完了，停了 2 秒：收工送去识别 + 回答
                self._sil_timer.stop()
                self.toast("说完啦，我这就答～", 1500)
                try:
                    self.ai_stop.set()  # 让录音线程收尾，已录的都保留
                except Exception:
                    pass
            return
        if now - getattr(self, "_sil_t0", 0.0) >= 3.0:
            self._sil_timer.stop()
            self._abort_rec = True
            self.toast("三秒没听到你说话，我先停啦～", 2200)
            self._flash_mic(6)
            self._end_listen()

    def _flash_mic(self, n=6):
        """把聊天窗那个麦克风图标闪几下，让人看见它确实在响应"""
        p = getattr(self, "chat_panel", None)
        if p is None:
            return

        def step(k):
            try:
                on = (k % 2 == 0)
                p.b_mic.setText("⏹" if on else "🎤")
                p.b_mic.setStyleSheet(
                    "QPushButton{font-size:17px;border-radius:8px;background:%s;}"
                    % ("#ffd7e4" if on else "transparent"))
            except Exception:
                return
            if k > 0:
                QTimer.singleShot(130, lambda: step(k - 1))
            else:
                self._panel_mic_state()

        step(n)

    def _set_audio_muted(self, on):
        """录音期间把所有发声口全关掉：敲键声、朗读、播放器一律静默。
        一边采集一边放音是这台机器上最容易崩的组合。"""
        on = bool(on)
        self._audio_muted = on
        for obj in (getattr(self, "click", None), getattr(self, "player", None)):
            try:
                if obj is not None:
                    obj.muted = on
            except Exception:
                pass
        if on:
            try:
                self.player.stop()      # 正在念的那句直接掐掉
                self.talking = False
            except Exception:
                pass

    def _sys_mute(self, on):
        """录音前把整个系统的声音掐掉（BGM、视频、提示音都别钻进麦里），录完还原"""
        if not self.cfg.get("mute_sys_rec", True):
            return
        try:
            import aud_mute
        except Exception:
            return
        try:
            if on:
                sm = getattr(self, "_smuter", None)
                if sm is None:
                    sm = self._smuter = aud_mute.SysMuter()
                if sm.mute():
                    dbg("录音：系统声音已静音")
            else:
                sm = getattr(self, "_smuter", None)
                self._smuter = None
                if sm is not None and sm.restore():
                    dbg("录音结束：系统声音已还原")
        except Exception as e:
            dbg("系统静音失败（不影响录音）：%r" % (e,))

    def _pause_mic_meter(self, on):
        """录音时要让出麦克风：必须把这条流彻底停掉再重新起，光"暂停"两个客户轮流抢设备会直接崩"""
        if on:
            m = getattr(self, "meter", None)
            if not isinstance(m, MicMeter):
                return
            try:
                self.meter = None      # 先摘掉引用：paintEvent 判空就不会碰到
                m.running = False
                m.join(1.5)
            except Exception:
                pass
        elif getattr(self, "meter", None) is None and self.cfg.get("lip_on", False):
            self.restart_meter()       # 录完再起一条干净的流（口型开着才需要）

    def _chat_worker(self, stop_event, sec=None):
        handed = False        # 是否已把"忙"这个旗子交给 chat_send
        try:
            if sec is None:
                sec = float(self.cfg.get("ai_mic_seconds", 5) or 5)
            wav = None
            try:
                _REC_LV[0] = 0.0
                m = getattr(self, "meter", None)
                if isinstance(m, MicMeter):
                    for _ in range(15):          # 最多等 1.5 秒让口型流就绪
                        if getattr(m, "ready", False):
                            break
                        time.sleep(0.1)
                if isinstance(m, MicMeter) and getattr(m, "ready", False):
                    # 走常开流，不新开采集流（那条路会崩）
                    wav = record_wav_from_meter(m, sec, stop_event=stop_event)
                else:
                    time.sleep(0.25)          # 口型那条流刚松手，设备要喘口气再开录音
                    wav = record_wav(sec, stop_event=stop_event)
            except Exception as e:
                dbg("录音失败: %r" % (e,))
                self.sig_toast.emit(f"麦克风用不了：{e}")
                return
            finally:
                time.sleep(0.15)
                self.ai_recording = False      # 先复位：后面任何 return 都不会把状态留成"还在录"
                self._rec_t0 = 0.0
                self._set_audio_muted(False)    # 录完了，声音可以出来了
                self._sys_mute(False)           # 系统声音还原
                self._pause_mic_meter(False)   # 录音一收，嘴型信号马上接回来
            self.ai_recording = False
            self._panel_mic_state()
            if getattr(self, "_abort_rec", False):
                self.sig_toast.emit("没听到你说话，这次先不发～")
                return
            if not wav:
                self.sig_toast.emit("没听到声音，凑近点再说一次吧")
                return
            sec = wav_seconds(wav)
            self.sig_toast.emit("在听清你说什么…")
            text = speech_to_text(wav, self.cfg.get("ai_lang", "zh-CN"), keep=True)
            foreign = looks_foreign(text) and self.cfg.get("ai_auto_translate", True)
            if not text or foreign:
                # 中文识别器听不懂外语：换英文识别器再试一次
                alt = speech_to_text(wav, "en-US", keep=True)
                if alt and (not text or len(alt) >= len(text)):
                    text, foreign = alt, looks_foreign(alt) or not any("\u4e00" <= c <= "\u9fff" for c in alt)
            self.keep_master_sample(wav, text, sec)
            if not text:
                self.sig_toast.emit("没听清…再说一次，或者右键用「打字问它」")
                return
            if foreign:
                # 外语：先翻成中文、把译文念出来，再接着回答
                self.sig_toast.emit(f"听到外语：{text}")
                ok, cn = self.ai_ask([{"role": "system", "content": TRANSLATE_PROMPT},
                                      {"role": "user", "content": text}], 200, 0.2, 90)
                if ok and cn:
                    self.sig_toast.emit(f"翻译：{cn}")
                    if self.cfg.get("ai_speak", True):
                        self.speak(cn)
                    if self.cfg.get("ai_translate_only", False):
                        return
                    text = cn
            self.ai_busy = False          # 先让位：不然 chat_send 会以为"上一句还在想"直接丢掉
            handed = self.chat_send(text, heard=True)
        finally:
            self.ai_recording = False
            self._panel_mic_state()
            if not handed:
                self.ai_busy = False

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

    def chat_send(self, text, heard=False, mode="chat"):
        """把一句话交给本地模型，回答念出来（mode=danmu 时用的是弹幕人设和另一套记忆）
        返回 True 表示已接手（调用方别再把忙旗子抹掉）"""
        text = (text or "").strip()
        if not text:
            return False
        if mode != "danmu" and self._try_set_city(text):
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
            else:
                self.sig_toast.emit("我还在想上一句，等我一下～")
                return False
        self.ai_busy = True
        self._ai_busy_at = time.time()
        if mode != "danmu":
            self._chat_log_append("我", text)
        if heard:
            self.sig_toast.emit("你说：" + text)
        threading.Thread(target=self._chat_request, args=(text, mode), daemon=True).start()
        return True

    def _chat_request(self, text, mode="chat"):
        hist = self.danmu_hist if mode == "danmu" else self.ai_hist
        try:
            self.sig_toast.emit("嗯…让我想想")
            hist.append({"role": "user", "content": text})
            turns = max(1, int(self.cfg.get("ai_turns", 6) or 6))
            del hist[:-turns * 2]
            long_ask = wants_long_reply(text) and mode != "danmu"
            persona = DANMU_PERSONA if mode == "danmu" else self.persona_text()
            if self.cfg.get("ai_mode") == "local":
                persona += NO_THINK_HINT
            if long_ask:
                persona += LONG_HINT
            msgs = [{"role": "system", "content": persona}] + list(hist)
            if mode == "danmu":
                mx = 60
            else:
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
            if mode != "danmu":
                self.sig_chat.emit(self.chat_who(), reply)
            self.sig_toast.emit(reply)
        finally:
            self.ai_busy = False

    def _net_quick(self, host, timeout=1.6, hard=2.2):
        """花两秒看外网通不通（DNS 卡住也不会把整句话拖到十秒）"""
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
        self._warming = m
        self.sig_toast.emit("正在把 %s 装进显卡（%s）…" % (m, why))

        def job():
            t0 = time.time()
            try:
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
        # 11434 上没有服务就到此为止：不主动拉起 ollama（启动阶段拉它最伤体验）
        alive, _info = brain_health(timeout=1.2)
        if not alive:
            dbg("本地模型跳过预热：11434 上没有服务，不主动拉起 ollama")
            return
        m = (self.cfg.get("ollama_model") or "").strip()
        if not m:
            m = self._ollama_standin()          # 自带大脑其实走 ollama 时，挂那个
        if not m or getattr(self, "_warming", ""):
            return
        if any((x.get("name") or x.get("model")) == m for x in ollama_ps()):
            return                                   # 已经在显存里，别折腾
        self.warm_ollama_async(m, "先挂进显存")

    def local_model_hot(self):
        """本地模型这会儿是不是已经在显存里（热的，问就答）"""
        m = (self.cfg.get("ollama_model") or "").strip() or (self._standin_ollama or "")
        if not m:
            return False
        return any((x.get("name") or x.get("model")) == m for x in ollama_ps())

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
            m = (self.cfg.get("ollama_model") or "").strip()
            if not m:
                # 选了「桌宠自带大脑」，但 11434 上蹲着的常常是 ollama（自带大脑起不来），
                # 这时直接用 ollama 里已有的模型顶上，别让聊天报 model not found
                m = self._ollama_standin(url)
                if m:
                    self.sig_toast.emit("自带大脑没起来，这次先用 ollama 的 %s" % m)
            return self._ask_any(url, messages, max_tokens, temperature, t, model=m or None)

        def cloud(t):
            m = self.cfg.get("ai_cloud_model", "")
            ok, r = self._ask_any(
                self.cfg.get("ai_cloud_url", ""), messages, max_tokens, temperature, t,
                api_key=self.cfg.get("ai_cloud_key", ""), model=m)
            if not ok and str(m).startswith(("glm-4.7", "glm-5")):
                # 新一代免费档经常被限流（429），自动退回稳定的那一档，别让聊天卡住
                ok2, r2 = self._ask_any(
                    self.cfg.get("ai_cloud_url", ""), messages, max_tokens, temperature, t,
                    api_key=self.cfg.get("ai_cloud_key", ""), model="glm-4-flash")
                if ok2:
                    dbg("ai_ask: %s 限流，改用 glm-4-flash" % m)
                    return ok2, r2
            return ok, r

        if self.cfg.get("ai_mode", "local") == "cloud":
            if not (self.cfg.get("ai_cloud_key") or "").strip():
                # 没填 Key 就绝不能往云端发请求：发出去是 401，聊天窗就"打字没反应/直接崩"。
                # 这里只是提示一次，然后顺着往下走本地分支。
                if not getattr(self, "_nokey_told", False):
                    self._nokey_told = True
                    self.sig_toast.emit("还没填云端 Key，先用本地模型（右键 → AI 对话 → 大脑选哪个 → 云端可填）")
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
        # 本地模型还在往显存里装（冷）时，别让这句干等：先用云端答，
        # 后台装完立刻回本地——下一句就是本地模型自己答的
        if (not self.local_model_hot()) and has_key and self.cfg.get("cloud_first_cold", True):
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
                if m and not port_alive(11434):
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
        self.toast("已接上云端：%s（不想用就右键 → AI 对话 → 大脑选哪个 → 本机模型）"
                   % (d.get("ai_cloud_model") or "云端"))
        self.refresh_model_combo()          # 设置里填的模型，立刻出现在聊天框那个下拉里

    def toggle_ai_local(self, checked):
        self.cfg["ai_mode"] = "local" if checked else "cloud"
        save_cfg(self.cfg)
        self.toast("用本机模型" if checked else "用云端模型")
        self.refresh_model_combo()

    def ask_chat_text(self):
        """打开常驻聊天窗（菜单入口）：不阻塞、不关、记录都留着，回车就发"""
        self.open_chat_panel(activate=True)

    def open_chat_panel(self, activate=False):
        first = getattr(self, "chat_panel", None) is None
        if first:
            self.chat_panel = AskDialog(self, self.pet_name())
            self.chat_panel.submitted.connect(self.chat_send)
            self.chat_panel.mic_clicked.connect(self.toggle_voice_from_panel)
            self.chat_panel.model_pick.connect(self.pick_model)
            self.chat_panel.fill_models(self.model_choices(), self.model_current())
            for who, text in getattr(self, "chat_log", []):
                self.chat_panel.append(who, text)
        self.chat_panel.setWindowTitle(f"跟{self.pet_name()}聊天")
        self.chat_panel.fill_models(self.model_choices(), self.model_current())
        self.chat_panel.show()
        self.chat_panel.raise_()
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

    def toggle_voice_from_panel(self):
        """聊天窗里点麦克风：开始录，再点一下才结束；3 秒没声会自己停"""
        if self.ai_recording:
            self._end_listen()
            return
        if self.ai_busy:
            self.toast("我还忙着上一句，等我一下～", 1500)
            return
        self.start_listen(manual=True)

    def _panel_mic_state(self):
        p = getattr(self, "chat_panel", None)
        if p is not None:
            try:
                p.set_recording(bool(self.ai_recording))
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
        n, ok = QInputDialog.getText(self, "给它起个名字", "名字：", text=self.pet_name())
        if ok:
            self.cfg["ai_name"] = n.strip()
            save_cfg(self.cfg)
            self.toast("名字已保存")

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
            self.toast("没找到聊天软件窗口：把微信/QQ 打开、别最小化")
            return
        area = ch.chat_area(win["hwnd"], win["rect"])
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

    def toggle_mute_sys_rec(self, checked):
        """录音时要不要把整个系统的声音掐掉"""
        self.cfg["mute_sys_rec"] = bool(checked)
        save_cfg(self.cfg)
        self.toast("录音时系统静音：%s" % ("开" if checked else "关"))

    def toggle_hold_talk(self, checked):
        self.cfg["hold_to_talk"] = bool(checked)
        save_cfg(self.cfg)
        self.setup_kb()          # 让钩子知道要盯哪个键
        self.toast("按住说话、松手就结束" if checked else "改成按一次开始、再按一次结束")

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
        """聊天框下拉：能用的排前面（已装的本地 + 云端），没安装的灰色垫到最后"""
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
        # 只有接的是智谱，才把这几个智谱模型列出来；换别家就只列你设置里填的那个
        if "bigmodel.cn" in (self.cfg.get("ai_cloud_url") or ""):
            for m, label, _fee in self.CLOUD_MODELS:
                out.append(("cloud:" + m, label, True))
                seen.add(m)
        if cur not in seen:                    # 配置里是个我没列过的云模型，也让它能选中
            out.append(("cloud:" + cur, "云端 " + cur, True))
        # ollama 里拉好的大模型（7B / 14B / 32B…）也直接进下拉，选中就用它
        try:
            for nm in ollama_list():
                out.append(("ollama:" + nm, "ollama " + nm, True))
        except Exception:
            pass
        out += [x for x in local if not x[2]]  # 未安装的统一排在最后
        # 下拉最下面挂个入口：直接开「环境与模型检测」，装模型/查缺什么都在那儿
        out.append(("panel:env", "⚙ 环境与模型检测（装模型 / 查缺什么）", True))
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
        # 模型编码, 下拉里显示的名字, 是否按量收费
        ("glm-4-flash-250414", "云端 GLM-4-Flash · 免费稳定", False),
        ("glm-4.7-flash", "云端 GLM-4.7-Flash · 免费更强", False),
        ("glm-4-flash", "云端 GLM-4-Flash 通用", False),
        ("glm-4.7", "云端 GLM-4.7 · 按量付费", True),
    )

    def model_current(self):
        # 云端只在真填了 Key 时才算"当前"；没 Key 一律显示本地，免得第一次启动就亮着云端
        if (self.cfg.get("ai_mode") or "local") == "cloud" and (self.cfg.get("ai_cloud_key") or "").strip():
            return "cloud:" + (self.cfg.get("ai_cloud_model") or "glm-4-flash")
        om = (self.cfg.get("ollama_model") or "").strip()
        if om:
            return "ollama:" + om
        key = self.cfg.get("local_model") or "qwen"
        return key if key in ("qwen", "ds", "3b", "7b") else "hf:" + key

    def pick_model(self, key):
        """聊天框里换了脑子：没装就先下，装好了本地热换，云端就改走云"""
        if not key:
            return
        if getattr(self, "ai_busy", False):
            # 正在答话时换：会把模型从显存里卸掉，答到一半就断了
            self.toast("等我答完这句再换模型")
            self.refresh_model_combo()
            return
        if key.startswith("panel:"):           # 下拉里的「环境与模型检测」入口
            self.refresh_model_combo()
            self.open_env_check()
            return
        if key.startswith("ollama:"):          # ollama 里的大模型：记下名字，请求直接指向它
            nm = key.split(":", 1)[1]
            self.cfg["ai_mode"] = "local"
            self.cfg["ollama_model"] = nm
            save_cfg(self.cfg)
            self.refresh_model_combo()
            self.warm_ollama_async(nm, "换到 ollama")     # 当场卸旧的、装新的
            return
        if key.startswith("hf:"):              # models 目录里的其它 HF 模型（14B 全量…）
            nm = key.split(":", 1)[1]
            self.cfg["ai_mode"] = "local"
            self.cfg["ollama_model"] = ""
            save_cfg(self.cfg)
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
            folder = self.model_folder(key)
            self.refresh_model_combo()              # 下拉回到当前能用的那个
            from PySide6.QtWidgets import QMessageBox
            box = QMessageBox(self)
            box.setWindowTitle("下载模型")
            box.setText("「%s」还没下载。\n现在从 hf-mirror 下到 models\\%s 吗？" % (folder, folder))
            box.setInformativeText("7B 大约 15GB，1.5B 大约 3GB；后台下载，不耽误你聊天。")
            b_ok = box.addButton("下载", QMessageBox.AcceptRole)
            box.addButton("算了", QMessageBox.RejectRole)
            box.setDefaultButton(b_ok)
            box.exec()
            if box.clickedButton() is b_ok:
                self.download_model(key)
            return
        self.cfg["ai_mode"] = "local"
        self.cfg["ollama_model"] = ""      # 换回自带大脑：不清掉它下拉会弹回 ollama 那个
        save_cfg(self.cfg)
        self.set_local_model(key)
        self._standin_ollama = ""
        m = self._ollama_standin()         # 11434 上是 ollama 的话，直接预热它
        if m:
            self.warm_ollama_async(m, "自带大脑改走 ollama")

    def open_thermo(self):
        """把温度计摆出来：绑着萌宠就跟着角走，没绑就用上次拖到的位置"""
        try:
            if getattr(self, "thermo", None) is None:
                self.thermo = ThermoWidget(self.cfg, self)
            th = self.thermo
            if self.cfg.get("thermo_dock"):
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

    def thermo_follow(self):
        """温度计绑在萌宠的角上：萌宠一动，它跟着挪"""
        th = getattr(self, "thermo", None)
        dock = self.cfg.get("thermo_dock")
        if th is None or not dock:
            return
        scr = QApplication.primaryScreen().availableGeometry()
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
                p.lamp.set_states(states)
            except Exception:
                pass

    def _lamp_tick(self):
        """聊天窗开着的时候，隔一会儿体检一次通道（关着就不折腾）"""
        p = getattr(self, "chat_panel", None)
        if p is None or not p.isVisible():
            return
        # 一开聊天窗，就把它要用的本地模型先装进显存，别等你打完字才开始加载
        if not getattr(self, "_warm_boot", False) and (self.cfg.get("ai_mode") or "local") == "local":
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

    def check_local_model(self):
        def work():
            import urllib.request
            try:
                with urllib.request.urlopen("http://127.0.0.1:11434/health", timeout=6) as r:
                    info = json.loads(r.read().decode("utf-8", "ignore"))
                self.sig_toast.emit(f"本地大脑在跑：{info.get('model')}（{info.get('device')}）")
            except Exception:
                self.sig_toast.emit("本地大脑没启动（双击 启动AI大脑.bat）；云端模型不受影响")
        threading.Thread(target=work, daemon=True).start()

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
                self.toast("现在是听扬声器那条：右键 → 口型灵敏度 →「嘴跟着我说话（听麦克风）」才能对口型", 4200)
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

    def set_mic_seconds(self, sec):
        """按一下录音键默认录几秒"""
        self.cfg["ai_mic_seconds"] = float(sec)
        save_cfg(self.cfg)
        self.toast(f"好了：按一下就录 {float(sec):.0f} 秒（按住说则松手就停）")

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

    def toggle_chat_watch(self, checked):
        self.cfg["chat_watch_on"] = bool(checked)
        save_cfg(self.cfg)
        if checked:
            win = self.chat_target()
            if not win:
                self.toast("没找到聊天软件窗口：把微信/QQ 打开、别最小化，再试一次")
            else:
                self.toast(f"开始盯着「{self.chat_app_name()}」窗口（默认先给你确认）")
                self.chat_seen = set()
                self.chat_tick()
        else:
            self.toast("已停止盯聊天窗口")

    def _prime_chat_seen(self):
        """开机/开盯先认一遍屏幕上的旧消息，别把历史消息当成新消息自动回出去"""
        def work():
            try:
                import chat_helper as ch
                win = self.chat_target()
                if not win:
                    self.sig_toast.emit("聊天助手：没找到聊天窗口（打开微信/QQ 再试）")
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
        return ch.chat_area(win["hwnd"], win["rect"]), False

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

    # ---------------- 弹幕助手 ---------------- #
    def toggle_danmu(self, checked):
        if checked:
            if not self.cfg.get("danmu_rect"):
                self.toast("先框一下弹幕区域：右键 → 弹幕助手 → 框选弹幕区域")
                self.cfg["danmu_on"] = False
                save_cfg(self.cfg)
                self.rebuild_tray()
                return
            if self.danmu_reader is None:
                self.danmu_reader = DanmuReader(self.sig_danmu.emit)
                self.danmu_reader.start()
            self.cfg["danmu_on"] = True
            self.cfg["danmu_scan_on"] = True
            self.toast("弹幕助手开着了：认出有人提问就答，答之前会先显示在通知里")
        else:
            self.cfg["danmu_on"] = False
            self.cfg["danmu_scan_on"] = False
            self.danmu_queue.clear()
            self.toast("弹幕助手已关")
        save_cfg(self.cfg)
        self.rebuild_tray()

    def toggle_danmu_scan(self, checked):
        self.cfg["danmu_scan_on"] = bool(checked)
        save_cfg(self.cfg)

    def toggle_danmu_only_q(self, checked):
        self.cfg["danmu_only_q"] = bool(checked)
        save_cfg(self.cfg)

    def pick_danmu_rect(self):
        self.toast("拖一个框住弹幕区域（Esc 取消）", 3000)
        QTimer.singleShot(220, self._open_picker)

    def _open_picker(self):
        dlg = RegionPicker()
        dlg.show()
        dlg.activateWindow()
        dlg.raise_()
        self._picker = dlg
        QTimer.singleShot(300, lambda: self._wait_picker(dlg))

    def _wait_picker(self, dlg, i=0):
        if dlg.isVisible():
            if i < 600:
                QTimer.singleShot(100, lambda: self._wait_picker(dlg, i + 1))
            return
        r = getattr(dlg, "rect_global", None)
        if r:
            self.cfg["danmu_rect"] = r
            self.cfg["danmu_on"] = True
            self.cfg["danmu_scan_on"] = True
            if self.danmu_reader is None:
                self.danmu_reader = DanmuReader(self.sig_danmu.emit)
                self.danmu_reader.start()
            save_cfg(self.cfg)
            self.rebuild_tray()
            self.toast(f"区域已记下：{r[2]}×{r[3]}，弹幕助手开始工作")
        else:
            self.toast("没选区域，弹幕助手没开")

    def _danmu_grab(self):
        """截弹幕区域，返回 BGR numpy（失败 None）"""
        r = self.cfg.get("danmu_rect")
        if not r or len(r) != 4 or np is None:
            return None
        try:
            scr = QGuiApplication.screenAt(QPoint(int(r[0]) + int(r[2]) // 2, int(r[1]) + int(r[3]) // 2)) \
                or QGuiApplication.primaryScreen()
            pm = scr.grabWindow(0, int(r[0]), int(r[1]), int(r[2]), int(r[3]))
            if pm.isNull():
                return None
            img = pm.toImage().convertToFormat(QImage.Format_RGB888)
            w, h = img.width(), img.height()
            if w < 10 or h < 10:
                return None
            bpl = img.bytesPerLine()
            arr = np.frombuffer(img.constBits(), np.uint8, count=bpl * h).reshape(h, bpl)[:, :w * 3]
            arr = arr.reshape(h, w, 3)
            return np.ascontiguousarray(arr[:, :, ::-1])
        except Exception as e:
            print("[弹幕] 截图失败", e)
            return None

    def danmu_tick(self):
        """每秒几次：有活就截图丢给 OCR 线程，顺手把队列里的问题交给 AI"""
        if not self.cfg.get("danmu_on"):
            return
        now = time.time()
        # 1) 采集
        if self.cfg.get("danmu_scan_on", True) and self.danmu_reader is not None \
                and now - getattr(self, "_danmu_shot_at", 0) >= float(self.cfg.get("danmu_interval", 1.2) or 1.2):
            self._danmu_shot_at = now
            img = self._danmu_grab()
            if img is not None:
                self.danmu_reader.submit(img)
            elif self.danmu_reader.err:
                self.toast(self.danmu_reader.err)
        # 2) 该答了：礼物优先道谢，其次回答问题
        if self.ai_busy:
            return
        if self.danmu_gifts and now - self._danmu_last >= float(self.cfg.get("danmu_gap", 5) or 5):
            self._danmu_last = now
            self.gift_thanks(self.danmu_gifts.pop(0))
            return
        if not self.danmu_queue:
            return
        if now - self._danmu_last < float(self.cfg.get("danmu_gap", 5) or 5):
            return
        text = self.danmu_queue.pop(0)
        self._danmu_last = now
        self.sig_toast.emit("弹幕：" + text[:40])
        self.chat_send(text, mode="danmu")

    def gift_thanks(self, line):
        """有人刷礼物/进人：念一句感谢，嘴边弹对话框，顺手比个心"""
        msg = gift_thanks_text(line)
        self.sig_toast.emit("礼物：" + line[:30])
        self.bubble_say(msg, ms=5200)
        if self.cfg.get("ai_speak", True):
            self.speak(msg)
        # 飘几颗爱心
        try:
            for _ in range(6):
                self.spawn_letter("♥")
        except Exception:
            pass

    def on_danmu_lines(self, lines):
        """界面线程：新认出来的行做去重 + 筛选"""
        if not self.cfg.get("danmu_on"):
            return
        now = time.time()
        # 老记录清理
        for k in [k for k, ts in self._danmu_seen.items() if now - ts > 180]:
            self._danmu_seen.pop(k, None)
        only_q = bool(self.cfg.get("danmu_only_q", True))
        for raw in lines:
            t = (raw or "").strip()
            key = norm_key(t)
            if len(key) < 2 or key.isdigit():
                continue
            if key in self._danmu_seen:
                continue
            # 飞屏弹幕每帧位置不同，识别结果会抖：和最近几条像的就不算新的
            dup = False
            for old in self._danmu_seen:
                if old == key or (abs(len(old) - len(key)) <= 4 and
                                  difflib.SequenceMatcher(None, old, key).ratio() > 0.82):
                    dup = True
                    break
            self._danmu_seen[key] = now
            if dup:
                continue
            if looks_like_gift(t) and self.cfg.get("danmu_gift", True):
                if len(self.danmu_gifts) < 4:
                    self.danmu_gifts.append(t)
                continue
            if only_q and not looks_like_question(t):
                continue
            if len(self.danmu_queue) < 6:
                self.danmu_queue.append(t)

    def ask_danmu_gap(self):
        v, ok = QInputDialog.getDouble(self, "回答间隔", "两条弹幕回答之间至少隔几秒：",
                                       float(self.cfg.get("danmu_gap", 5)), 1, 120, 1)
        if ok:
            self.cfg["danmu_gap"] = v
            save_cfg(self.cfg)

    def ask_danmu_interval(self):
        v, ok = QInputDialog.getDouble(self, "扫描频率", "多久看一次弹幕区域（秒）：",
                                       float(self.cfg.get("danmu_interval", 1.2)), 0.4, 10, 1)
        if ok:
            self.cfg["danmu_interval"] = v
            save_cfg(self.cfg)

    def test_danmu_once(self):
        """立刻截一次、认一次，把认到的文字报出来（调试用）"""
        if not self.cfg.get("danmu_rect"):
            self.toast("还没框区域呢")
            return

        def work():
            img = self._danmu_grab()
            if img is None:
                self.sig_toast.emit("截图失败：检查一下框选区域还在不在")
                return
            try:
                from rapidocr_onnxruntime import RapidOCR
                res, _ = RapidOCR()(img)
                texts = [str(i[1]) for i in (res or [])]
            except Exception as e:
                self.sig_toast.emit(f"识别失败：{e}")
                return
            msg = "｜".join(texts)[:180] if texts else "这块区域里没认出字"
            self.sig_toast.emit("认出：" + msg)

        threading.Thread(target=work, daemon=True).start()

    def open_env_check(self, auto=True):
        """打开环境/模型检测面板（依赖缺什么、模型下没下，勾上就能装）
        auto=False：打开但先不自动扫（首次启动自动弹时用，免得一开就十几项子进程）"""
        try:
            import env_check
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
        """声音菜单：官方音色在上，克隆引擎状态 + 自建音色库在下；没装的一律灰色垫底"""
        cur = str(self.cfg.get("voice") or "")
        for label, v in (("晓晓（女声·温柔）", "zh-CN-XiaoxiaoNeural"),
                         ("云希（男声·自然）", "zh-CN-YunxiNeural"),
                         ("晓伊（女声·少女）", "zh-CN-XiaoyiNeural"),
                         ("云健（男声·沉稳）", "zh-CN-YunjianNeural"),
                         ("辽宁小北（女声·东北）", "zh-CN-liaoning-XiaobeiNeural")):
            act = m_v.addAction(label)
            act.setCheckable(True)
            act.setChecked(cur == v)
            act.triggered.connect(lambda _=False, vv=v: self.set_voice(vv))
        m_v.addSeparator()

        ready = engine_ready()
        st = engine_state()
        if ready:
            a = m_v.addAction("✅ 克隆引擎 F5-TTS：已装好")
            a.setEnabled(False)
        elif st == "pkg":
            a = m_v.addAction("⚠ 克隆引擎：权重有、运行库缺（点这里补装）")
            a.triggered.connect(self.download_clone_engine)
        else:
            a = m_v.addAction("⬇ 克隆引擎 F5-TTS：未下载（约 1.3GB，点这里装）")
            a.triggered.connect(self.download_clone_engine)
        m_v.addSeparator()

        voices = list_clone_voices()
        a_me = m_v.addAction("🗣 用我的声音（样本 %.0f 秒）" % self.sample_seconds())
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
            a = m_v.addAction("＋ 空位 %d（复制声音后填进来）" % (len(voices) + i + 1))
            a.setEnabled(False)

        m_v.addSeparator()
        a_rec = m_v.addAction("🎙 现场录一段（照着念 12 秒）…")
        a_rec.setEnabled(ready)
        a_rec.triggered.connect(self.record_clone_voice)
        a_new = m_v.addAction("➕ 用一段录音复制新声音…")
        a_new.setEnabled(ready)
        a_new.triggered.connect(self.clone_voice_from_file)
        a_ren = m_v.addAction("✏ 重命名克隆音色（改名字）…")
        a_ren.setEnabled(bool(voices))
        a_ren.triggered.connect(self.rename_clone_voice)
        a_del = m_v.addAction("🗑 删掉某个克隆音色…")
        a_del.setEnabled(bool(voices))
        a_del.triggered.connect(self.delete_clone_voice)
        a_dir = m_v.addAction("📂 打开克隆音色文件夹")
        a_dir.triggered.connect(self.open_voices_dir)
        m_v.addSeparator()
        a_ref = m_v.addAction("重新生成我的参考音")
        a_ref.triggered.connect(self.build_master_ref)
        a_clr = m_v.addAction("清空我的声音样本…")
        a_clr.triggered.connect(self.clear_voice_samples)

    def set_voice(self, v):
        self.cfg["voice"] = v
        save_cfg(self.cfg)
        self.toast("音色已切换")

    # ---- 克隆音色库：一段录音复制一个声音，可以存很多个，列表里挑着用 ----
    def _voice_label(self):
        """菜单标题上直接写清楚现在用的是谁，不用展开看"""
        v = str(self.cfg.get("voice") or "")
        if v.startswith("clone:"):
            return "克隆·" + v.split(":", 1)[1]
        if v == "master":
            return "我的声音"
        for label, key in (("晓晓", "zh-CN-XiaoxiaoNeural"), ("云希", "zh-CN-YunxiNeural"),
                           ("晓伊", "zh-CN-XiaoyiNeural"), ("云健", "zh-CN-YunjianNeural"),
                           ("辽宁小北", "zh-CN-liaoning-XiaobeiNeural")):
            if v == key:
                return label
        return v or "未设置"

    def record_clone_voice(self):
        """现场录一段：弹一张稿子照着念（参考文本就是稿子，最准），录完直接切成这个音色"""
        if not engine_ready():
            self.toast("先把克隆引擎装上再录")
            return

        def done(name, wav, txt):
            try:
                import shutil
                d = VOICES_DIR / name
                d.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(wav, d / "ref.wav")
                (d / "ref.txt").write_text(txt, encoding="utf-8")
                dbg("现场录音存成音色：%s（参考文本 %d 字）" % (name, len(txt)))
                self.toast("录好了：%s，我换这个声音说一句" % name)
                self.set_clone_voice(name)
            except Exception as e:
                self.toast("保存失败：%s" % e)

        self._rec_dlg = RecordDialog(self, done)
        self._rec_dlg.show()
        self._rec_dlg.raise_()
        self._rec_dlg.activateWindow()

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
        try:
            d.mkdir(parents=True, exist_ok=True)
            dst = d / "ref.wav"
            import shutil
            if Path(path).suffix.lower() == ".wav":
                shutil.copyfile(path, dst)
            else:
                import subprocess
                subprocess.run(["ffmpeg", "-y", "-i", path, "-ar", "24000", "-ac", "1", str(dst)],
                               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=120)
            if not dst.exists():
                self.toast("转换失败，换 wav 试试")
                return
            txt, ok2 = QInputDialog.getMultiLineText(
                self, "参考文字（可留空）",
                "这段录音里念的是什么字？有的话克隆更像（留空也能用）：", "")
            if ok2 and (txt or "").strip():
                (d / "ref.txt").write_text(txt.strip(), encoding="utf-8")
            self.toast("复制好了：%s，我把声音换过去试试" % name)
            dbg("克隆音色新增：%s <- %s" % (name, path))
            self.set_clone_voice(name)
        except Exception as e:
            self.toast("复制声音失败：%s" % e)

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

    def speak(self, text):
        # 后台线程（模型答完、语音听完）也会调到这里：Qt 控件只能在主线程碰，
        # 否则后台抢着 show() 气泡会和界面互相等锁，整个萌宠直接卡死没反应。
        if not self._on_main_thread():
            self.sig_say.emit(text)
            return
        dbg("speak: %r voice=%s" % (str(text)[:40], self.cfg.get("voice")))
        # 气泡留得够久：一句能看完，长句留更久（之前 6.5 秒常常没读完就没了）
        ms = max(6500, min(22000, int(len(str(text or "")) * 420)))
        self.bubble_say(text, ms)
        if getattr(self, "ai_recording", False):
            return               # 录音中只出气泡，不出声（一边录一边放容易把设备搞崩）
        threading.Thread(target=self._tts_worker, args=(text,), daemon=True).start()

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

    def _tts_worker(self, text):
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
            if not port_alive(11435) and self._ensure_clone():
                self.sig_toast.emit("克隆引擎没开，我把它拉起来了；这句先用官方音色顶一下")
            p = clone_tts_save(text, ref=ref, ref_text=ref_txt, timeout=180)
            if p:
                self.sig_play.emit(p)
                return
            # 分清两种失败：没参考音（要引导录样本）vs 引擎/依赖问题
            if not (ref and Path(ref).exists()) and not REF_WAV.exists():
                self.sig_toast.emit("还没有参考音：先说两句让我录下来，克隆才有声音")
            else:
                self.sig_toast.emit("克隆声音没合成出来（可在面板补装克隆运行库），先用官方音色顶着")
        v_use = (v if v and v not in ("master",) and not v.startswith("clone:")
                 else "zh-CN-XiaoyiNeural")
        # 断网时 edge-tts 必然失败还得白等 9 秒：先判一下网，网不通就直接走本地语音包
        now = time.time()
        if now - getattr(self, "_net_ts", 0) > 30:
            self._net_ts = now
            self._net_ok = self._net_quick("speech.platform.bing.com", 1.2, 1.8)
        net = bool(getattr(self, "_net_ok", True))
        ok = False
        if net:
            try:
                ok = edge_tts_save(text, v_use, self.cfg.get("rate", "+8%"), mp3)
            except Exception as e:
                print("edge-tts 失败:", e)
                dbg("edge-tts 异常: %r" % (e,))
            if ok:
                dbg("TTS 成功：%s" % mp3.name)
                self.sig_play.emit(str(mp3))
                return
        hit = voice_pack_hit(text, v_use)
        if hit:
            dbg("TTS 用本地语音包：%s" % Path(hit).name)
            self.sig_play.emit(hit)
            return
        if not ok:
            wav = VOICE_DIR / f"tts_{stamp}.wav"
            try:
                ok = sapi_save(text, wav)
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
        if getattr(self, "ai_recording", False):
            return               # 录音中不出声（边录边放会把音频设备搞崩）
        if self.player.play(path):
            self.talking = True
        else:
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

    def ask_audio(self):
        f, _ = QFileDialog.getOpenFileName(self, "选择音频", str(Path.home()),
                                          "音频文件 (*.mp3 *.wav *.m4a *.flac *.ogg *.aac)")
        if f:
            self._do_play(f)

    def stop_audio(self):
        self.player.stop()
        self.player.close()
        self.talking = False

    def poll_player(self):
        if self.talking and self.player.mode() in ("stopped", ""):
            self.talking = False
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
            body += "\n嘴要是对不准：右键 → 口型灵敏度 →「框一下嘴」"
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

    # ---------- 本地模型总开关（打开 / 重启 / 关闭，同时管 ollama） ----------
    def local_model_do(self, what):
        if FROZEN:
            self.toast("这个安装包不带本地模型")
            return
        word = {"on": "打开", "off": "关闭", "restart": "重启"}.get(what, what)
        self.toast("正%s本地模型…" % ("在" + word))
        dbg("local_model_do: %s" % what)

        def work():
            try:
                self._local_model_work(what)
            except Exception as e:
                dbg("local_model_do 出错: %r" % (e,))
                self.sig_toast.emit("本地模型%s失败：%s" % (word, str(e)[:60]))

        threading.Thread(target=work, daemon=True).start()

    def _local_model_work(self, what):
        """off：杀掉 11434 进程 + ollama，释放内存
        on ：先起 ollama serve 再把模型加载进显存；没装 ollama 就用自带大脑
        restart：先按 off 全清，再按 on 起"""
        n = 0
        if what in ("off", "restart"):
            n += kill_port(11434)                      # 桌宠自带大脑 / 旧 ollama 服务
            if kill_image("ollama.exe"):
                n += 1
            kill_image("ollama_llama_server.exe")      # 老版 ollama 的 runner
            time.sleep(1.8)
            if what == "off":
                self.sig_toast.emit("本地模型关了，内存释放（清了 %d 个进程）" % n)
                return
        if what in ("on", "restart"):
            ol = ollama_exe()
            if ol:
                if not port_alive(11434):
                    subprocess.Popen([ol, "serve"], cwd=str(Path(ol).parent), **_no_window())
                    for _ in range(24):                # 最多等 12 秒
                        if port_alive(11434):
                            break
                        time.sleep(0.5)
                if not port_alive(11434):
                    self.sig_toast.emit("ollama 没起来（11434 没响应），看看是不是被拦了")
                    return
                mdl = (self.cfg.get("ollama_model") or "qwen2.5:1.5b").strip()
                self.cfg["ollama_model"] = mdl
                save_cfg(self.cfg)
                ok = self._ollama_warmup(mdl)
                self.sig_toast.emit(("ollama 起来了，%s 已装进显存" % mdl) if ok
                                    else ("ollama 起来了，但 %s 没加载成（先 ollama pull %s）" % (mdl, mdl)))
                return
            else:
                mdl = self.cfg.get("local_model", "qwen")
                ok, _info = ensure_brain(mdl, wait=120)
                self.sig_toast.emit(("本地大脑起来了（%s）" % mdl) if ok
                                    else "本地大脑没起来：模型没下就去右键 → 环境检测里补")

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
    def _in_resize_corner(self, pos):
        m = 26
        return pos.x() > self.width() - m and pos.y() > self.height() - m

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton:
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

    def mouseMoveEvent(self, e):
        if self._resizing and self._resize_from:
            dx = e.globalPosition().toPoint().x() - self._resize_from[0]
            self.apply_scale((self._resize_from[1] + dx) / self.base_w)
            e.accept()
            return
        if self._drag_off is not None and e.buttons() & Qt.LeftButton:
            self.move(e.globalPosition().toPoint() - self._drag_off)
            e.accept()
            return
        self.setCursor(Qt.SizeFDiagCursor if self._in_resize_corner(e.position().toPoint())
                       else Qt.ArrowCursor)

    def mouseReleaseEvent(self, e):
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
            self.ask_speak()

    def wheelEvent(self, e):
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
    _first_run = not cfg.get("env_intro")
    if cfg.get("intro", True):
        QTimer.singleShot(250, w.play_intro)
    # 第一次打开：直接把「依赖环境安装」面板摆到面前，省得她自己干坐着、人在旁边干瞪眼
    if _first_run:
        cfg["env_intro"] = 1
        try:
            save_cfg(cfg)
        except Exception:
            pass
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
