"""读出「当前焦点输入框里的真实文字」——也就是输入法提交之后的中文。

键盘钩子只能拿到物理按键（拼音、字母），中文是输入法自己"变"出来的，
所以要让桌宠飘出真正的汉字，只能去读输入框里的文本。

做法：每 0.2 秒用 UIAutomation 看一眼焦点控件；焦点控件不给文本时，
在前台窗口里按类型找编辑区（Edit / Document —— 只认这两种，
避免把窗口标题、按钮文字、输入法候选词当成正文）。
只把「比上一次多出来的那一段」交出去，不会把整段话反复读一遍。
读不到（全屏游戏、自绘控件、权限不足）就返回 None，调用方退回按键字母。
"""

import os
import threading
import time

try:
    import uiautomation as auto
except Exception:                      # 没装就整个功能自动降级
    auto = None

EDIT_TYPES = ("EditControl", "DocumentControl")


def _ctrl_text(ctrl, allow_name=False):
    """返回控件正文；""=支持编辑但当前是空的；None=这个控件不是输入区"""
    try:
        v = ctrl.GetValuePattern().Value
        return v if v is not None else ""
    except Exception:
        pass
    try:
        r = ctrl.GetTextPattern().DocumentRange.GetText(-1)
        return r if r is not None else ""
    except Exception:
        pass
    if allow_name:
        try:
            n = ctrl.Name
            if isinstance(n, str):
                return n
        except Exception:
            pass
    return None


def _find_edit(root, depth=0, max_depth=6, budget=None):
    """在前台窗口里找真正的输入区（Edit / Document），找不到返回 (None, None)

    budget 是个单元素列表当计数器用：控件树太深太宽（Chrome、Electron、微信）
    一路 GetChildren 下去会把 COM 拖崩（access violation），所以给个访问上限。
    """
    if root is None or depth > max_depth:
        return None, None
    if budget is not None:
        if budget[0] <= 0:
            return None, None
        budget[0] -= 1
    try:
        kind = root.ControlTypeName
    except Exception:
        return None, None
    if kind in EDIT_TYPES:
        t = _ctrl_text(root)
        if t is not None:
            return root, t
    try:
        kids = root.GetChildren()
    except Exception:
        return None, None
    for k in kids:
        c, t = _find_edit(k, depth + 1, max_depth, budget)
        if c is not None:
            return c, t
    return None, None


def diff_text(old, new):
    """返回 new 相对 old 新增加的那部分（中间插字、退格也尽量对）"""
    if old is None:
        return ""
    if new == old:
        return ""
    if new.startswith(old):
        return new[len(old):]
    i = 0
    m = min(len(old), len(new))
    while i < m and old[i] == new[i]:
        i += 1
    j = 0
    while j < m - i and old[len(old) - 1 - j] == new[len(new) - 1 - j]:
        j += 1
    return new[i:len(new) - j]


def clean_new(s):
    """只留看得见的字：换行、控制字符都不要"""
    out = []
    for c in s:
        if c in "\r\n\t":
            continue
        if c == " ":
            out.append("·")
        elif c.isprintable():
            out.append(c)
    return "".join(out)[-80:]


class TextWatcher(threading.Thread):
    """后台盯着焦点输入框，新出现的字通过 on_new 回调交出去"""

    def __init__(self, on_new, interval=0.35, on_state=None):
        super().__init__(daemon=True)
        self.on_new = on_new
        self.on_state = on_state
        self.interval = interval
        self._stop = False
        self.last = None
        self.full = None          # 最近一次读到的输入框全文（触发提问时用）
        self.alive = False        # 最近是否真读到过输入区
        self._hit = 0.0           # 最后一次键盘动作：没人打字就不去碰 UIA(碰多了会崩)

    def stop(self):
        self._stop = True

    def poke(self):
        """外面每敲一个键调一下：只有真在打字的时候才值得去读输入框"""
        self._hit = time.time()

    def _peek(self):
        """取一次「当前输入框 + 它的全文」，取不到返回 (None, None)

        只在**我们自己的窗口**是前台时才去读。原因：
        UIA 跨进程遍历别的程序（浏览器、微信、IDE）的控件树，在部分机器上会直接
        access violation 把整个进程打死（崩在 GetFocusedControl / ControlFromHandle
        里，Python 的 try/except 抓不到原生异常）。宁可读不到、退回按键字母，
        也不能因为用户"在别的窗口打了一行字"就整只桌宠消失。"""
        try:
            import ctypes
            from ctypes import wintypes

            u = ctypes.windll.user32
            hwnd = u.GetForegroundWindow()
            if not hwnd:
                return None, None
            pid = wintypes.DWORD(0)
            u.GetWindowThreadProcessId(wintypes.HWND(hwnd), ctypes.byref(pid))
            if int(pid.value) != os.getpid():
                return None, None       # 不是自己的窗口：一律不碰
        except Exception:
            return None, None
        try:
            # uiautomation 的 COM 缓存跟着线程走，每轮重绑一次，省得用着用着失效
            auto.InitializeUIAutomationInCurrentThread()
        except Exception:
            pass
        try:
            ctrl = auto.GetFocusedControl()
        except Exception:
            ctrl = None
        if ctrl is not None:
            try:
                kind = ctrl.ControlTypeName
            except Exception:
                kind = ""
            if kind in EDIT_TYPES:
                t = _ctrl_text(ctrl)
                if t is not None:
                    return ctrl, t
        # 焦点控件不给字（浏览器、聊天工具常见）：往前台窗口里找编辑区
        fg = None
        try:
            import ctypes
            hwnd = ctypes.windll.user32.GetForegroundWindow()
            if hwnd:
                fg = auto.ControlFromHandle(hwnd)
        except Exception:
            fg = None
        if fg is None:
            try:
                fg = auto.GetForegroundControl()
            except Exception:
                return None, None
        return _find_edit(fg, 0, 3, [60])   # 深度/预算都收窄：树走得越深越容易踩到会崩的控件

    def run(self):
        if auto is None:
            return
        try:
            auto.InitializeUIAutomationInCurrentThread()
        except Exception:
            pass
        try:
            auto.SetGlobalSearchTimeout(0.5)
        except Exception:
            pass
        blank = 0
        while not self._stop:
            if time.time() - self._hit > 4.0:
                # 好一会儿没人打字：干脆别去读（UIA 高频访问是这台机器上唯一的崩点）
                time.sleep(self.interval)
                continue
            ctrl, t = self._peek()
            if t is None:
                blank += 1
                if blank >= 6:          # 连续读不到：清基准，别把旧文本当参照
                    if self.last is not None:
                        self.last = None
                    self.full = None
                    self.alive = False
                    if self.on_state:
                        try:
                            self.on_state(False)
                        except Exception:
                            pass
                time.sleep(self.interval)
                continue
            blank = 0
            self.full = t
            self.alive = True
            if self.on_state:
                try:
                    self.on_state(True)
                except Exception:
                    pass
            if self.last is None:
                self.last = t                # 刚开始打的一小段（≤6 字）直接算新增，否则当基准，免得切窗口时刷一屏
                new = clean_new(t) if 0 < len(t) <= 6 else ""
            else:
                new = clean_new(diff_text(self.last, t))
                self.last = t
            if new:
                try:
                    self.on_new(new)
                except Exception:
                    pass
            time.sleep(self.interval)
