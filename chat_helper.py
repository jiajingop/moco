# -*- coding: utf-8 -*-
"""聊天软件窗口小工具（微信 / QQ / 钉钉 / 飞书 …）

只做三件事，不依赖任何第三方库：
  1. 找出目标聊天软件的窗口（hwnd、标题、屏幕矩形）
  2. 把窗口带到前台
  3. 到点把窗口关掉（用于「回复完 2 分钟后收起多余的窗口」）

读消息靠抓屏 + OCR（在 pet.py 里做，复用弹幕那套 RapidOCR）。
"""
import ctypes
import ctypes.wintypes as wt
import time

user32 = ctypes.WinDLL("user32", use_last_error=True)

APP_KEYWORDS = {
    "wechat": ["微信", "WeChat", "Weixin"],
    "qq": ["QQ", "TIM"],
    "dingtalk": ["钉钉", "DingTalk"],
    "feishu": ["飞书", "Feishu", "Lark"],
    "telegram": ["Telegram"],
}

# 按进程名认人最准：标题会变成联系人名字，光看标题会认不出来
APP_PROCS = {
    "wechat": ("wechat.exe", "weixin.exe", "wechatappex.exe"),
    "qq": ("qq.exe", "qqnt.exe", "qqprotect.exe", "tim.exe"),
    "dingtalk": ("dingtalk.exe",),
    "feishu": ("feishu.exe", "lark.exe"),
    "telegram": ("telegram.exe", "telegram desktop.exe"),
}

_k32 = ctypes.WinDLL("kernel32", use_last_error=True)
_k32.OpenProcess.argtypes = [wt.DWORD, wt.BOOL, wt.DWORD]
_k32.OpenProcess.restype = wt.HANDLE
_k32.CloseHandle.argtypes = [wt.HANDLE]
_k32.QueryFullProcessImageNameW.argtypes = [wt.HANDLE, wt.DWORD, wt.LPWSTR, ctypes.POINTER(wt.DWORD)]
_k32.QueryFullProcessImageNameW.restype = wt.BOOL
user32.GetWindowThreadProcessId.argtypes = [wt.HWND, ctypes.POINTER(wt.DWORD)]
user32.GetForegroundWindow.restype = wt.HWND
user32.SetForegroundWindow.argtypes = [wt.HWND]
user32.SetForegroundWindow.restype = wt.BOOL
user32.BringWindowToTop.argtypes = [wt.HWND]
user32.SetFocus.argtypes = [wt.HWND]
user32.AttachThreadInput.argtypes = [wt.DWORD, wt.DWORD, wt.BOOL]


def _proc_name(hwnd):
    """窗口属于哪个 exe（小写文件名），拿不到返回空串"""
    pid = wt.DWORD()
    try:
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        if not pid.value:
            return ""
        h = _k32.OpenProcess(0x1000, False, pid.value)   # QUERY_LIMITED_INFORMATION
        if not h:
            return ""
        try:
            buf = ctypes.create_unicode_buffer(520)
            size = wt.DWORD(520)
            if _k32.QueryFullProcessImageNameW(h, 0, buf, ctypes.byref(size)):
                return buf.value.rsplit("\\", 1)[-1].lower()
        finally:
            _k32.CloseHandle(h)
    except Exception:
        pass
    return ""

# 这些窗口标题后缀是"群/联系人"，说明已经打开了具体会话
_SKIP_TITLE = ("微信", "WeChat", "QQ", "TIM", "钉钉", "DingTalk", "飞书", "Feishu", "Telegram")


def _win_title(hwnd):
    n = user32.GetWindowTextLengthW(hwnd)
    if n <= 0:
        return ""
    buf = ctypes.create_unicode_buffer(n + 1)
    user32.GetWindowTextW(hwnd, buf, n + 1)
    return buf.value


def _client_rect(hwnd):
    """客户区（不含标题栏/边框）在屏幕上的矩形 (x, y, w, h)"""
    rc = wt.RECT()
    if not user32.GetClientRect(hwnd, ctypes.byref(rc)):
        return None
    pt = wt.POINT(0, 0)
    user32.ClientToScreen(hwnd, ctypes.byref(pt))
    w, h = rc.right - rc.left, rc.bottom - rc.top
    if w < 200 or h < 200:
        return None
    return (pt.x, pt.y, w, h)


def list_windows(app="wechat"):
    """列出某个聊天软件的可见窗口：[{hwnd, title, rect}]，按面积从大到小"""
    kws = APP_KEYWORDS.get(app, [app])
    out = []

    @ctypes.WINFUNCTYPE(wt.BOOL, wt.HWND, wt.LPARAM)
    def _cb(hwnd, _):
        try:
            if not user32.IsWindowVisible(hwnd):
                return True
            if user32.IsIconic(hwnd):
                return True
            t = _win_title(hwnd)
            # 标题常是联系人名（微信/QQ 都这样），所以先按进程名认，认不出再看关键词
            app_here, _tt = app_of_window(hwnd)
            if app != app_here and not any(k in t for k in kws):
                return True
            # 排除输入法候选、托盘等小窗
            r = _client_rect(hwnd)
            if not r:
                return True
            out.append({"hwnd": hwnd, "title": t, "rect": r})
        except Exception:
            pass
        return True

    user32.EnumWindows(_cb, 0)
    out.sort(key=lambda d: d["rect"][2] * d["rect"][3], reverse=True)
    return out


def main_window(app="wechat"):
    """取主窗口（面积最大的那个）；没有就 None"""
    ws = list_windows(app)
    return ws[0] if ws else None


def chat_area(hwnd, rect=None):
    """从窗口客户区里截出"聊天内容区"：右侧 62% 宽、去掉顶部标题条和底部输入框
    微信/QQ 的布局都是：左边会话列表、右边聊天区、下面输入框。"""
    r = rect or _client_rect(hwnd)
    if not r:
        return None
    x, y, w, h = r
    left = x + int(w * 0.22)          # 跳过左侧会话列表（QQ/微信列表大约占两成宽）
    top = y + int(h * 0.09)           # 跳过顶部标题/搜索
    bottom = y + int(h * 0.72)        # 跳过底部输入框
    width = w - int(w * 0.22) - 4
    height = max(80, bottom - top)
    return (left, top, int(width), int(height))


def bring_to_front(hwnd):
    """把窗口弄到前台——并且要系统真的接受了才算成功（返回 True）
    光调 SetForegroundWindow 经常被 Windows 的前台锁悄悄挡掉，
    而且在子线程里调用比在主线程更容易被拒，所以这里先敲一下 Alt 解锁。"""
    try:
        if not hwnd or not user32.IsWindow(hwnd):
            return False
        if user32.GetForegroundWindow() == hwnd:
            return True
        user32.ShowWindow(hwnd, 9 if user32.IsIconic(hwnd) else 5)
        # 经典做法：模拟按下/松开 Alt，让系统认为"用户刚操作过"，前台锁就放行了
        user32.keybd_event(0x12, 0, 0, 0)
        user32.keybd_event(0x12, 0, 0x0002, 0)
        try:
            user32.SwitchToThisWindow(hwnd, True)
        except Exception:
            pass
        user32.BringWindowToTop(hwnd)
        user32.SetForegroundWindow(hwnd)
        time.sleep(0.25)
        if user32.GetForegroundWindow() == hwnd:
            return True
        # 再试一次：把本线程和目标线程的输入队列接起来抢
        cur = _k32.GetCurrentThreadId()
        tid = user32.GetWindowThreadProcessId(hwnd, None)
        try:
            if tid and cur and tid != cur:
                user32.AttachThreadInput(cur, tid, True)
            user32.SetForegroundWindow(hwnd)
            user32.SetFocus(hwnd)
        finally:
            if tid and cur and tid != cur:
                user32.AttachThreadInput(cur, tid, False)
        time.sleep(0.3)
        return user32.GetForegroundWindow() == hwnd
    except Exception:
        return False


def close_window(hwnd):
    try:
        WM_CLOSE = 0x0010
        user32.PostMessageW(hwnd, WM_CLOSE, 0, 0)
        return True
    except Exception:
        return False


def is_alive(hwnd):
    return bool(user32.IsWindow(hwnd))


def app_of_window(hwnd):
    """这个窗口是哪个聊天软件：先看进程名，认不出来再看标题。返回 (app, 标题)"""
    t = ""
    try:
        t = _win_title(hwnd)
    except Exception:
        pass
    exe = _proc_name(hwnd)
    if exe:
        for app, procs in APP_PROCS.items():
            if exe in procs:
                return app, t
    for app, kws in APP_KEYWORDS.items():
        if any(k in t for k in kws):
            return app, t
    return "", t


def auto_window():
    """不用先选软件：前台就是聊天软件就用它，否则挑一个开着的最大窗口。
    返回 {"app","hwnd","title","rect"} 或 None"""
    try:
        hwnd = user32.GetForegroundWindow()
        if hwnd and user32.IsWindowVisible(hwnd) and not user32.IsIconic(hwnd):
            app, title = app_of_window(hwnd)
            if app:
                r = _client_rect(hwnd)
                if r:
                    return {"app": app, "hwnd": hwnd, "title": title, "rect": r}
    except Exception:
        pass
    best = None
    for app in APP_PROCS:
        try:
            ws = list_windows(app)
        except Exception:
            ws = []
        for w in ws:
            if best is None or w["rect"][2] * w["rect"][3] > best["rect"][2] * best["rect"][3]:
                best = dict(w, app=app)
    return best


def detect_app():
    """现在在用的聊天软件 key（wechat/qq/…）；没有就空串"""
    w = auto_window()
    return (w or {}).get("app", "")
