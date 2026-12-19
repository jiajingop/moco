# -*- coding: utf-8 -*-
"""形象白名单（2026-12-19 用户要求：只保留主图，别人别再批量重建）

任何「扫 assets_lib 目录、批量处理所有形象」的脚本，都要先过这里：
    from char_guard import ALLOWED, allowed, allowed_dirs, check_or_die

想以后再加形象，只改 ALLOWED 这一行就够了。
"""

ALLOWED = {"桌宠_03_少女"}


def allowed(name):
    return str(name) in ALLOWED


def allowed_dirs(root):
    """只返回白名单里的形象目录（顺序稳定，方便批量脚本直接遍历）"""
    from pathlib import Path
    root = Path(root)
    if not root.is_dir():
        return []
    return [p for p in sorted(root.iterdir()) if p.is_dir() and p.name in ALLOWED]


def check_or_die(name, what="形象"):
    """单个形象不是白名单成员：直接退出，不写任何文件"""
    if not allowed(name):
        raise SystemExit("⛔ 「%s」不在形象白名单里（当前只允许：%s）。"
                         % (name, "、".join(sorted(ALLOWED))))
    return str(name)
