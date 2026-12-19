# -*- coding: utf-8 -*-
"""发亮字母 · 键盘摆放编辑器（按主键盘的位置，直接铺在人物立绘上拖）

左边是人物立绘 + 键盘，右边拖滑杆：中心位置 / 旋转 / 大小 / 拉伸 / 斜切。
调好点「生成图片」→ 参数写进 keys_glow\\config.json，同时重出所有 PNG。

    .venv\\Scripts\\python.exe tools_key_glow_editor.py
    .venv\\Scripts\\python.exe tools_key_glow_editor.py --shot   # 自检截图
"""

import sys
import json
from pathlib import Path

from PySide6.QtCore import Qt, QTimer, QPointF, QRectF
from PySide6.QtGui import QImage, QPainter, QPixmap, QColor, QFont, QPen
from PySide6.QtWidgets import (QApplication, QWidget, QHBoxLayout, QVBoxLayout, QLabel,
                               QSlider, QPushButton, QComboBox, QGroupBox, QGridLayout,
                               QMessageBox, QSizePolicy, QCheckBox, QDoubleSpinBox,
                               QColorDialog, QScrollArea, QFrame)

import tools_gen_key_glow as G
import i18n_glow as I18N          # 界面多语言：zh / hant / en / ja / ko（跟着桌宠的 lang 走）
from PIL import Image

OUT = G.DEFAULT_OUT
PET_DIR = Path(__file__).resolve().parent
# 2026-12-19：装成 exe 之后 __file__ 在 _MEI 临时目录里，配置和素材都在 exe 旁边那份。
# 这里跟着 MOCOAI.exe 的位置走，编辑器的滑杆值才写得回用户真正在用的配置。
if getattr(sys, "frozen", False):
    try:
        PET_DIR = Path(sys.executable).resolve().parent
    except Exception:
        pass
# 桌宠本体读哪份配置要看 --slot：两个都写，谁在用都能拿到新值
PET_CFGS = [PET_DIR / "config.json", PET_DIR / "config_girl.json"]


def pil_to_pixmap(im):
    im = im.convert("RGBA")
    qim = QImage(im.tobytes("raw", "RGBA"), im.width, im.height, QImage.Format_RGBA8888)
    return QPixmap.fromImage(qim.copy())


class Preview(QWidget):
    """棋盘格 + 人物 + 键盘；左键按住键盘可以直接拖"""

    def __init__(self):
        super().__init__()
        self.pm = None
        self.win = None
        self._drag = None
        self._drag_letter = False
        # 拖动中的「分层预览」：人物层固定、只让键盘层跟着光标走
        self.art_pm = None
        self.board_pm = None
        self.board_below = False
        self.board_dx = 0.0
        self.board_dy = 0.0
        self.layer_mode = False
        self.setMinimumSize(700, 520)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.setMouseTracking(True)

    def set_pixmap(self, pm):
        self.layer_mode = False          # 换了整幅合成图：退出分层预览
        self.pm = pm
        self.update()

    def set_layers(self, art_pm, board_pm, below):
        """给拖动用的两层：人物（可无）+ 键盘，谁压谁由 below 决定"""
        self.art_pm = art_pm
        self.board_pm = board_pm
        self.board_below = bool(below)
        self.board_dx = 0.0
        self.board_dy = 0.0

    def set_board_offset(self, dx, dy):
        """拖动中：只平移键盘层，人物一动不动"""
        self.board_dx = float(dx)
        self.board_dy = float(dy)
        self.layer_mode = True
        self.update()

    def clear_layers(self):
        self.layer_mode = False
        self.update()

    def _tf(self):
        """预览的缩放系数和左上偏移（跟 paintEvent 里同一套）"""
        if self.pm is None or self.pm.isNull():
            return None
        k = min((self.width() - 24) / float(self.pm.width()),
                (self.height() - 24) / float(self.pm.height()))
        w, h = self.pm.width() * k, self.pm.height() * k
        return k, (self.width() - w) / 2.0, (self.height() - h) / 2.0

    def _to_canvas(self, pos):
        tf = self._tf()
        if not tf:
            return None
        k, ox, oy = tf
        return ((pos.x() - ox) / k, (pos.y() - oy) / k)

    def mousePressEvent(self, e):
        if e.button() != Qt.LeftButton or self.win is None:
            return
        c = self._to_canvas(e.position())
        if not c:
            return
        # 先看是不是按住那颗「飘出来的字母」——它压在最上层
        if self.win.letter_hit(c[0], c[1]):
            self._drag_letter = True
            # 记住「按下的点」相对字心的偏移，拖的时候字不会往光标中心跳
            x, y, w, h = self.win.letter_rect()
            self._ldrag_off = (x + w / 2.0 - c[0], y + h / 2.0 - c[1])
            self.setCursor(Qt.ClosedHandCursor)
            return
        if self.win.kb_hit(c[0], c[1]):
            # 2026-12-19 用户要求：左键拖键盘只在管理员模式生效
            if not self.win.kb_drag_allowed():
                self.win.hint_admin_needed()
                return
            self._drag = (c[0], c[1], list(self.win.cfg.get("kb_pos") or [0, 0]))
            self.win.drag_start()
            self.setCursor(Qt.ClosedHandCursor)

    def mouseMoveEvent(self, e):
        if self._drag_letter:
            c = self._to_canvas(e.position())
            if c:
                ox, oy = getattr(self, "_ldrag_off", (0.0, 0.0))
                self.win.drag_letter(c[0] + ox, c[1] + oy)
            return
        if self._drag:
            c = self._to_canvas(e.position())
            if c:
                self.win.drag_kb(self._drag[2][0] + (c[0] - self._drag[0]),
                                 self._drag[2][1] + (c[1] - self._drag[1]))
            return
        # 没拖的时候：鼠标在字母/键盘上就变成一只小手，提醒「这儿能抓」
        if self.win is not None:
            c = self._to_canvas(e.position())
            if c and self.win.letter_hit(c[0], c[1]):
                self.setCursor(Qt.OpenHandCursor)
            else:
                grab = bool(c and self.win.kb_hit(c[0], c[1]) and self.win.kb_drag_allowed())
                self.setCursor(Qt.OpenHandCursor if grab else Qt.ArrowCursor)

    def mouseReleaseEvent(self, e):
        if e.button() != Qt.LeftButton:
            return
        if self._drag_letter:
            self._drag_letter = False
            self.setCursor(Qt.ArrowCursor)
            self.win.drag_letter_end()
            return
        if self._drag:
            self._drag = None
            self.setCursor(Qt.ArrowCursor)
            self.win.drag_kb_end()

    def paintEvent(self, e):
        p = QPainter(self)
        p.fillRect(self.rect(), QColor(250, 250, 252))
        s = 16
        for y in range(0, self.height(), s):
            for x in range(0, self.width(), s):
                if ((x // s) + (y // s)) % 2:
                    p.fillRect(x, y, s, s, QColor(236, 236, 242))
        if self.pm is None or self.pm.isNull():
            p.end()
            return
        k = min((self.width() - 24) / float(self.pm.width()),
                (self.height() - 24) / float(self.pm.height()))
        w, h = int(self.pm.width() * k), int(self.pm.height() * k)
        x0, y0 = (self.width() - w) // 2, (self.height() - h) // 2
        p.setRenderHint(QPainter.SmoothPixmapTransform, True)
        if self.layer_mode and self.board_pm is not None and not self.board_pm.isNull():
            # 拖动中：人物层钉死不动，键盘层跟着光标平移（以前整幅平移，人物会跟着跑）
            dx, dy = int(self.board_dx * k), int(self.board_dy * k)
            if self.board_below:
                p.drawPixmap(x0 + dx, y0 + dy, w, h, self.board_pm)
                if self.art_pm is not None and not self.art_pm.isNull():
                    p.drawPixmap(x0, y0, w, h, self.art_pm)
            else:
                if self.art_pm is not None and not self.art_pm.isNull():
                    p.drawPixmap(x0, y0, w, h, self.art_pm)
                p.drawPixmap(x0 + dx, y0 + dy, w, h, self.board_pm)
            self._draw_overlays(p, w, h)
            p.end()
            return
        p.drawPixmap(x0, y0, w, h, self.pm)
        self._draw_overlays(p, w, h)
        p.end()

    def _draw_overlays(self, p, w, h):
        # 飘出来的那颗字母：画在原地，按住能拖（拖 = 改 letter_dx / letter_dy）
        try:
            if self.win is not None and self.win.letter_visible():
                self.win.paint_letter(p, self._tf())
        except Exception:
            pass
        p.setPen(QColor(150, 150, 160))
        if self.pm is not None and not self.pm.isNull():
            p.drawText(10, self.height() - 8, "%d×%d" % (self.pm.width(), self.pm.height()))


class Win(QWidget):
    # key, 标题, 最小, 最大, 除数（值 = 滑杆值 / 除数）
    SLIDERS = [
        ("_cx", "中心 X（%）", 0, 2000, 10),
        ("_cy", "中心 Y（%）", 0, 2000, 10),
        ("kb_rotate", "旋转（度，0–360，正=顺时针）", 0, 360, 1),
        ("kb_scale", "大小", 10, 200, 100),
        ("kb_scale_x", "横向拉伸", 50, 200, 100),
        ("kb_scale_y", "纵向拉伸", 50, 200, 100),
        ("kb_shear", "斜切", -60, 60, 100),
        ("_px", "左右微调（px）", -1500, 1500, 1),
        ("_py", "上下微调（px）", -1500, 1500, 1),
    ]
    # 数字框怎么显示：值倍数、小数位、后缀（比例类内部存 0.34，框里显示 34%）
    SPINTYPE = {
        "_cx": (1.0, 1, "%"),
        "_cy": (1.0, 1, "%"),
        "kb_rotate": (1.0, 1, "°"),
        "kb_scale": (100.0, 0, "%"),
        "kb_scale_x": (100.0, 0, "%"),
        "kb_scale_y": (100.0, 0, "%"),
        "kb_shear": (1.0, 2, ""),
        "_px": (1.0, 0, ""),
        "_py": (1.0, 0, ""),
    }

    # 颜色行：config 键, 中文名, 附带开关(键, 名字)
    COLORS = [
        ("off_label", "没按时：字母", None),
        ("off_face_color", "没按时：键面", ("off_face", "填键面")),
        ("off_edge", "没按时：描边", ("off_frame", "画键框")),
        ("frame", "按下时：框 + 辉光", None),
        ("on_label", "按下时：字母", ("on_letter", "按下也印字母")),
    ]
    # 一键预设：白字透明底 / 白键帽黑字 / 白键帽白字 / 黑键帽白字
    PRESETS = [
        ("白字 · 透明键帽", {"off_face": False, "off_frame": False, "off_label": "#FFFFFF"}),
        ("白框 · 黑字", {"off_face": True, "off_face_color": "#FFFFFF", "off_face_alpha": 255,
                       "off_frame": True, "off_edge": "#B9BAC4", "off_label": "#000000"}),
        ("白框 · 白字", {"off_face": True, "off_face_color": "#FFFFFF", "off_face_alpha": 255,
                       "off_frame": True, "off_edge": "#B9BAC4", "off_label": "#FFFFFF"}),
        ("黑框 · 白字", {"off_face": True, "off_face_color": "#1A1A1E", "off_face_alpha": 255,
                       "off_frame": True, "off_edge": "#6A6A76", "off_label": "#FFFFFF"}),
    ]

    def __init__(self):
        super().__init__()
        self.setWindowTitle("发亮字母 · 按主键盘的位置摆放")
        self.resize(1280, 820)
        self.cfg = G.ensure_cfg(OUT)
        self.pcfg = self._load_pet_cfg()          # 飘字参数存在桌宠本体配置里，不是 keys_glow
        # 旋转现在按 0–360 显示：老的负角度（比如 -8°）先折算成 352°
        try:
            self.cfg["kb_rotate"] = float(self.cfg.get("kb_rotate", 0.0) or 0.0) % 360.0
        except Exception:
            self.cfg["kb_rotate"] = 0.0
        self.art = G.load_art()
        # 嘴部位置（飘字从嘴边往上飘）—— 直接读形象目录里的 mouth.json
        self.mouth = {"mx": 53.5, "my": 29.3, "mw": 11.6, "mh": 11.4}
        try:
            mj = OUT.parent / "mouth.json"
            if mj.exists():
                self.mouth.update(json.loads(mj.read_text(encoding="utf-8")))
        except Exception:
            pass
        self.flat_off = None
        self.flat_on = None
        self.sliders = {}
        self.spins = {}
        self.vals = {}
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.setInterval(40)
        self._timer.timeout.connect(self.refresh)
        # 拖完键盘自动「生成该坐标」：跟上次落盘的位置比，真变了才写
        self._applied_pos = [float(v) for v in (self.cfg.get("kb_pos") or [0, 0])]
        self._apply_timer = QTimer(self)
        self._apply_timer.setSingleShot(True)
        self._apply_timer.timeout.connect(self._auto_apply_pos)

        self.preview = Preview()
        self.preview.win = self
        self.color_btns = {}
        self.color_checks = {}
        self.fill_slider = None
        right_host = QWidget()
        right = QVBoxLayout(right_host)

        # 顶上这两项（显示人物立绘 / 键盘在人物下面）按用户要求隐藏起来：
        # 控件还留着、取值照旧（键盘层级仍按 config.json 的 kb_layer 走），只是不在界面上露脸
        row = QHBoxLayout()
        self.chk_art = QCheckBox("显示人物立绘")
        self.chk_art.setChecked(True)
        self.chk_art.stateChanged.connect(lambda _v: self.refresh())
        row.addWidget(self.chk_art)
        self.chk_below = QCheckBox("键盘在人物下面（手压着键盘）")
        self.chk_below.setChecked(str(self.cfg.get("kb_layer", "below")).lower() != "above")
        self.chk_below.stateChanged.connect(self._on_layer)
        row.addWidget(self.chk_below)
        self.row_top = QWidget()
        self.row_top.setLayout(row)
        right.addWidget(self.row_top)
        self.row_top.setVisible(False)

        box = QGroupBox("键盘在画面里的位置和大小")
        grid = QGridLayout(box)
        for i, (key, name, lo, hi, div) in enumerate(self.SLIDERS):
            lab = QLabel(name)
            s = QSlider(Qt.Horizontal)
            s.setRange(lo, hi)
            s.setValue(int(round(self._val_of(key) * div)))
            mult, dec, suffix = self.SPINTYPE.get(key, (1.0, 0, ""))
            sp = QDoubleSpinBox()
            sp.setDecimals(dec)
            sp.setSuffix(suffix)
            sp.setRange(lo * mult / float(div), hi * mult / float(div))
            sp.setSingleStep(mult / float(div))
            sp.setButtonSymbols(QDoubleSpinBox.NoButtons)   # 不要上下箭头，看着像输入框
            sp.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
            sp.setMinimumWidth(84)
            sp.setKeyboardTracking(False)                   # 敲回车/离开焦点才生效，别边打边算
            sp.setValue(self._val_of(key) * mult)
            s.valueChanged.connect(self._on_slider)
            sp.valueChanged.connect(lambda val, k=key: self._on_spin(k, val))
            grid.addWidget(lab, i, 0)
            grid.addWidget(s, i, 1)
            grid.addWidget(sp, i, 2)
            self.sliders[key] = s
            self.spins[key] = sp
            self.vals[key] = (sp, div, name)
        self.kb_box = box
        self.btn_unlock = QPushButton("🛡 进入管理员模式（解锁键盘位置 / 大小）")
        self.btn_unlock.setMinimumHeight(30)
        self.btn_unlock.clicked.connect(self.unlock_kb)
        grid.addWidget(self.btn_unlock, len(self.SLIDERS), 0, 1, 3)
        # 一句话说清「锁的到底是谁」：只锁位置/大小，别让人以为整个编辑器都不能用
        self.kb_lock_tip = QLabel("")
        self.kb_lock_tip.setWordWrap(True)
        grid.addWidget(self.kb_lock_tip, len(self.SLIDERS) + 1, 0, 1, 3)
        self._apply_kb_lock(False)      # 2026-12-19 用户要求：位置 / 大小默认就能改，不再锁

        self._build_color_box(right)
        self._build_letter_box(right)
        # 2026-12-19 用户要求：把「键盘在画面里的位置和大小」挪到「飘出来的字母」这一组下面
        right.addWidget(box)

        row2 = QHBoxLayout()
        row2.addWidget(QLabel("示例按键"))
        self.demo = QComboBox()
        self.demo.addItems([n for n in G.build_table() if len(n) == 1 and n.isalnum()])
        self.demo.setCurrentText(self.cfg.get("demo_key", "q"))
        self.demo.currentTextChanged.connect(lambda _t: self.rebuild())
        row2.addWidget(self.demo)
        right.addLayout(row2)

        b_gen = QPushButton("生成图片（写进 config.json + 全部 PNG）")
        b_gen.setMinimumHeight(40)
        b_gen.clicked.connect(self.do_gen)
        right.addWidget(b_gen)

        # 只把「摆放」推给桌面（键帽小图不重出，约 2 秒），桌面不会跟着编辑实时卡
        b_push = QPushButton("应用到桌面（只更新摆放）")
        b_push.setMinimumHeight(34)
        b_push.clicked.connect(self.commit_place)
        right.addWidget(b_push)

        b_restart = QPushButton("应用并重启桌宠")
        b_restart.setMinimumHeight(34)
        b_restart.clicked.connect(self.commit_and_restart)
        right.addWidget(b_restart)

        b_open = QPushButton("打开输出目录")
        b_open.clicked.connect(lambda: __import__("os").startfile(str(OUT)))
        right.addWidget(b_open)

        b_reset = QPushButton("恢复默认摆放")
        b_reset.clicked.connect(self.do_reset)
        right.addWidget(b_reset)

        tip = QLabel("位置：拖滑杆、敲数字框（管理员模式下还可以直接用左键在左边画面上拖键盘）。\n"
                     "颜色改完点「生成图片」才会写进 keys_glow\\config.json 并重出全部 PNG。")
        tip.setStyleSheet("color:#666")
        right.addWidget(tip)

        self.win_status = QLabel("改完点「应用到桌面」才会写进文件；编辑过程中桌面不动、不卡。")
        self.win_status.setStyleSheet("color:#7FD1B9")
        self.win_status.setWordWrap(True)
        right.addWidget(self.win_status)

        # 界面语言：默认跟着桌宠配置里的 lang，这里可以临时切一下（只影响编辑器本身）
        lrow = QHBoxLayout()
        lrow.addWidget(QLabel("界面语言"))
        self.lang_cb = QComboBox()
        self._lang_codes = list(I18N.LANGS)
        for _c in self._lang_codes:
            self.lang_cb.addItem(I18N.LANG_NAMES[_c], _c)
        try:
            self.lang_cb.setCurrentIndex(self._lang_codes.index(I18N.current()))
        except Exception:
            self.lang_cb.setCurrentIndex(0)
        self.lang_cb.currentIndexChanged.connect(self._on_lang)
        lrow.addWidget(self.lang_cb, 1)
        right.addLayout(lrow)
        right.addStretch(1)

        scroll = QScrollArea()
        scroll.setWidget(right_host)
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        self.scroll = scroll

        lay = QHBoxLayout(self)
        lay.addWidget(self.preview, 1)
        lay.addWidget(scroll, 0)

        self._on_slider()
        self.rebuild()
        I18N.translate_tree(self)      # 构造时直接带中文的控件（QLabel("…") / 分组标题）在这里统一翻
        self._fit_panel()              # 按当前语言量一遍右侧面板要多宽，别让外文被切

    def _fit_panel(self):
        """右侧面板宽度 = 内容最小宽度（外文比中文长得多），窗户跟着放宽"""
        try:
            need = int(self.scroll.widget().minimumSizeHint().width()) + 14
        except Exception:
            return
        need = max(430, min(920, need))
        self.scroll.setMinimumWidth(need)
        self.scroll.setMaximumWidth(need + 24)
        want = need + 760
        if self.width() < want:
            self.resize(want, self.height())

    # ---------- 颜色 ---------- #
    def _on_lang(self, i):
        """切界面语言：按中文原文把现有控件重刷一遍（画布里的那颗字也会跟着变）"""
        try:
            code = self.lang_cb.itemData(i) or "zh"
        except Exception:
            return
        I18N.set_lang(code)
        I18N.retranslate(self)
        self._fit_panel()               # 换语言后按新文字量重新调宽
        self.update()
        try:
            self.preview.update()
        except Exception:
            pass

    # ---------- 键盘位置 / 大小：2026-12-19 用户要求恢复，位置和大小对所有人生效 ---------- #
    @staticmethod
    def admin_ok():
        """本机是否已经进过管理员模式（保留着，v1.1.6 版本里没有管理员模式，恒 False）"""
        try:
            import tools_menu_trim as MT
            ok, _msg = MT.token_ok()
            return bool(ok)
        except Exception:
            return False

    def kb_drag_allowed(self):
        """左键拖键盘：现在对所有人生效（只受「锁定」开关影响，默认不锁）"""
        try:
            return not getattr(self, "kb_locked", False)
        except Exception:
            return True

    def hint_admin_needed(self):
        """非管理员时点了键盘：状态栏提示一句就行（不弹窗，别打断调颜色/字母）"""
        try:
            self.win_status.setText("🔒 键盘的位置 / 大小只在管理员模式可改：点上面的「🛡 进入管理员模式」解锁")
        except Exception:
            pass
        try:
            tip = getattr(self, "kb_lock_tip", None)
            if tip is not None:
                tip.setText("👉 想挪键盘、改大小：先输口令进管理员模式；旋转 / 颜色 / 键帽 / 飘字不受影响")
        except Exception:
            pass

    # 只有「位置 / 大小」这一组要管理员模式；旋转、颜色、键帽、字母、生成全都照常能用
    ADMIN_ONLY_KEYS = ("_cx", "_cy", "kb_scale", "kb_scale_x", "kb_scale_y", "kb_shear",
                       "_px", "_py")

    def _apply_kb_lock(self, locked):
        """只锁键盘的位置和大小（别的照常调），不是把整个编辑器锁死"""
        self.kb_locked = bool(locked)
        mine = set(self.ADMIN_ONLY_KEYS)
        for d in (getattr(self, "sliders", {}), getattr(self, "spins", {})):
            for k, w in d.items():
                w.setEnabled(not (self.kb_locked and k in mine))
                try:
                    w.setToolTip("🔒 键盘的位置 / 大小只在管理员模式可改" if (self.kb_locked and k in mine) else "")
                except Exception:
                    pass
        box = getattr(self, "kb_box", None)
        if box is not None:
            box.setTitle("键盘在画面里的位置和大小")
        tipbox = getattr(self, "kb_lock_tip", None)
        if tipbox is not None:
            tipbox.setText("🔒 位置 / 大小已锁定（旋转、颜色、键帽、飘字照常调）"
                           if self.kb_locked else
                           "✅ 位置 / 大小可以直接调：拖滑杆、敲数字，或在左边画面上左键拖键盘")
            tipbox.setStyleSheet("color:#E8B04B" if self.kb_locked else "color:#7FD1B9")
        btn = getattr(self, "btn_unlock", None)
        if btn is not None:
            btn.setVisible(self.kb_locked)

    def unlock_kb(self):
        """输管理员口令 -> 解锁这一组滑杆（关掉编辑器再开又会锁回去）"""
        try:
            import tools_menu_trim as MT
        except Exception:
            self.win_status.setText("找不到 tools_menu_trim.py，没法解锁")
            return
        first = None
        try:
            first = MT.ensure_lock()
        except Exception:
            pass
        g = MT.Gate(first_pin=first)
        g.exec()
        if not getattr(g, "ok", False):
            return
        try:
            MT.write_token()
        except Exception:
            pass
        self._apply_kb_lock(False)
        self.win_status.setText("已进入管理员模式：键盘位置 / 大小可以改了" +
                                "（凭证在 .admin_token.json，下次打开编辑器仍然要口令）")

    def _build_color_box(self, right):
        box = QGroupBox("键帽 / 字母颜色（白字、黑字随你挑）")
        grid = QGridLayout(box)
        grid.setHorizontalSpacing(6)
        grid.setVerticalSpacing(5)
        for i, (key, name, chk) in enumerate(self.COLORS):
            grid.addWidget(QLabel(name), i, 0)
            btn = QPushButton()
            btn.setFixedHeight(26)
            btn.setMinimumWidth(104)
            btn.setCursor(Qt.PointingHandCursor)
            btn.setToolTip("点一下选颜色（改完预览立刻变，点「生成图片」才落盘）")
            btn.clicked.connect(lambda _c=False, k=key, b=btn, n=name: self._pick_color(k, b, n))
            self._paint_swatch(btn, self.cfg.get(key, "#FFFFFF"))
            self.color_btns[key] = btn
            grid.addWidget(btn, i, 1)
            if chk:
                ck = QCheckBox(chk[1])
                ck.setChecked(bool(self.cfg.get(chk[0], False)))
                ck.stateChanged.connect(
                    lambda _v, k2=chk[0], c2=ck: self._set_bool(k2, c2.isChecked()))
                self.color_checks[chk[0]] = ck
                grid.addWidget(ck, i, 2)

        row = len(self.COLORS)
        grid.addWidget(QLabel("按下垫色浓淡"), row, 0)
        sl = QSlider(Qt.Horizontal)
        sl.setRange(0, 255)
        sl.setValue(int(self.cfg.get("fill_alpha", 110) or 0))
        sl.valueChanged.connect(self._set_fill)
        lb = QLabel(str(sl.value()))
        lb.setMinimumWidth(30)
        lb.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        self.fill_slider = sl
        self.fill_label = lb
        grid.addWidget(sl, row, 1)
        grid.addWidget(lb, row, 2)

        # 键面不透明：255 = 实心白框（不透明），0 = 只剩字母
        row2 = row + 1
        grid.addWidget(QLabel("键面不透明"), row2, 0)
        sl2 = QSlider(Qt.Horizontal)
        sl2.setRange(0, 255)
        sl2.setValue(int(self.cfg.get("off_face_alpha", 242) or 0))
        sl2.valueChanged.connect(self._set_face_alpha)
        self.face_slider = sl2
        lb2 = QLabel(str(sl2.value()))
        lb2.setMinimumWidth(30)
        lb2.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        self.face_label = lb2
        grid.addWidget(sl2, row2, 1)
        grid.addWidget(lb2, row2, 2)

        # 预设按钮排 2×2：外文名比中文长，排一行会被切掉
        prow = QGridLayout()
        prow.setSpacing(6)
        for i, (text, patch) in enumerate(self.PRESETS):
            b = QPushButton(text)
            b.setMinimumHeight(28)
            b.setToolTip("一键套用这组颜色，预览立刻变")
            b.clicked.connect(lambda _c=False, p=patch: self._apply_preset(p))
            prow.addWidget(b, i // 2, i % 2)
        grid.addLayout(prow, row2 + 1, 0, 1, 3)
        right.addWidget(box)

    # ---------- 飘出来的字母（打字飘字） ---------- #
    LETTER_KEYS = ("letter_size", "letter_color", "letter_color_random",
                   "key_letter_mirror", "letter_dx", "letter_dy", "keys_notes")

    def _load_pet_cfg(self):
        for p in reversed(PET_CFGS):            # config_girl.json 优先（--slot girl 用它）
            try:
                return json.loads(p.read_text(encoding="utf-8"))
            except Exception:
                continue
        return {}

    def _save_pet_cfg(self):
        """把飘字那几项写回两份配置（别的键一律不动）"""
        upd = dict((k, self.pcfg.get(k)) for k in self.LETTER_KEYS if k in self.pcfg)
        for p in PET_CFGS:
            try:
                d = json.loads(p.read_text(encoding="utf-8"))
            except Exception:
                continue
            d.update(upd)
            try:
                p.write_text(json.dumps(d, ensure_ascii=False, indent=2), encoding="utf-8")
            except Exception:
                pass

    def _add_pos_slider(self, grid, row, label, key, lo, hi, getter, setter):
        """飘字的位置滑杆：一行 = 标题 + 滑杆 + 数值框（拖滑杆、敲数字都行）"""
        grid.addWidget(QLabel(label), row, 0)
        sl = QSlider(Qt.Horizontal)
        sl.setRange(lo, hi)
        sl.setValue(int(round(float(getter(key) or 0))))
        sp = QDoubleSpinBox()
        sp.setDecimals(0)
        sp.setRange(lo, hi)
        sp.setSingleStep(10)
        sp.setButtonSymbols(QDoubleSpinBox.NoButtons)
        sp.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        sp.setMinimumWidth(84)
        sp.setKeyboardTracking(False)
        sp.setValue(float(getter(key) or 0))
        sl.valueChanged.connect(lambda v, k=key, s2=sp: (s2.blockSignals(True),
                                                         s2.setValue(v),
                                                         s2.blockSignals(False),
                                                         setter(k, v)))
        sp.valueChanged.connect(lambda val, k=key, s1=sl: (s1.blockSignals(True),
                                                           s1.setValue(int(round(val))),
                                                           s1.blockSignals(False),
                                                           setter(k, int(round(val)))))
        grid.addWidget(sl, row, 1)
        grid.addWidget(sp, row, 2)
        return sl, sp

    def _build_letter_box(self, right):
        box = QGroupBox("打字飘出来的字母（大小 / 颜色 / 翻转 / 位置）")
        grid = QGridLayout(box)
        grid.setHorizontalSpacing(6)
        grid.setVerticalSpacing(5)

        # 大小
        grid.addWidget(QLabel("飘字大小"), 0, 0)
        sl = QSlider(Qt.Horizontal)
        sl.setRange(30, 300)
        sl.setValue(int(self.pcfg.get("letter_size", 100) or 100))
        sl.valueChanged.connect(self._set_letter_size)
        self.letter_size_slider = sl
        lb = QLabel("%d%%" % sl.value())
        lb.setMinimumWidth(46)
        lb.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        self.letter_size_label = lb
        grid.addWidget(sl, 0, 1)
        grid.addWidget(lb, 0, 2)

        # 颜色
        grid.addWidget(QLabel("飘字颜色"), 1, 0)
        btn = QPushButton()
        btn.setFixedHeight(26)
        btn.setMinimumWidth(104)
        btn.setCursor(Qt.PointingHandCursor)
        btn.setToolTip("飘字统一用这个颜色（先把右边「多色随机」关掉）")
        btn.clicked.connect(self._pick_letter_color)
        self.letter_color_btn = btn
        self._paint_letter_swatch()
        grid.addWidget(btn, 1, 1)
        ck = QCheckBox("多色随机")
        ck.setChecked(bool(self.pcfg.get("letter_color_random", True)) or
                      not str(self.pcfg.get("letter_color", "") or "").strip())
        ck.stateChanged.connect(self._set_letter_random)
        self.letter_rnd_chk = ck
        grid.addWidget(ck, 1, 2)

        # 位置：飘字从哪儿开始飘（相对嘴边）
        getter = lambda k: self.pcfg.get(k, 0)
        setter = self._set_letter_pos
        self.letter_sliders = {}
        self.letter_spins = {}
        for row, key, label, lo, hi in ((2, "letter_dx", "飘字左右（px）", -600, 600),
                                        (3, "letter_dy", "飘字上下（px）", -900, 900)):
            sl, sp = self._add_pos_slider(grid, row, label, key, lo, hi, getter, setter)
            self.letter_sliders[key] = sl
            self.letter_spins[key] = sp

        # 大小写：原样 / 全大写 / 全小写
        grid.addWidget(QLabel("飘字大小写"), 4, 0)
        cb = QComboBox()
        cb.addItem("原样", "auto")
        cb.addItem("大写 ABC", "upper")
        cb.addItem("小写 abc", "lower")
        _cur = str(self.pcfg.get("letter_case", "upper") or "upper").lower()
        cb.setCurrentIndex({"auto": 0, "upper": 1, "lower": 2}.get(_cur, 1))
        cb.currentIndexChanged.connect(lambda i, c2=cb: self._set_letter_case(c2.itemData(i)))
        cb.setToolTip("飘出来的字母用大写还是小写；中文/符号不受影响")
        self.letter_case_cb = cb
        grid.addWidget(cb, 4, 1, 1, 2)
        # 翻转 + 小样预览（两个勾选框各占一行：外文较长，挤一行会被切）
        ck3 = QCheckBox("画面上显示这颗字（能直接拖）")
        ck3.setChecked(True)
        ck3.setToolTip("把飘出来的字母画在左边画面上，按住它拖就是改「左右 / 上下」这两个数")
        ck3.stateChanged.connect(lambda _v: self.preview.update())
        self.letter_chk = ck3
        grid.addWidget(ck3, 5, 0, 1, 2)
        ck2 = QCheckBox("左右翻转（镜像）")
        ck2.setChecked(bool(self.pcfg.get("key_letter_mirror", True)))
        ck2.stateChanged.connect(self._set_letter_mirror)
        self.letter_mirror_chk = ck2
        grid.addWidget(ck2, 6, 0, 1, 2)
        self.letter_demo = QLabel()
        self.letter_demo.setFixedSize(64, 64)
        self.letter_demo.setAlignment(Qt.AlignCenter)
        self.letter_demo.setStyleSheet("background:#12352E;border-radius:4px;")
        grid.addWidget(self.letter_demo, 5, 2, 2, 1)

        tip = QLabel("飘字不用点「生成图片」，改完立刻写进 config，桌宠会自动跟着变。\n"
                     "左边画面上那颗字母可以按住直接拖。")
        tip.setStyleSheet("color:#666")
        tip.setWordWrap(True)
        grid.addWidget(tip, 7, 0, 1, 3)

        self._paint_letter_demo()
        right.addWidget(box)

    # ---------- 飘字模块（画面上能拖的那颗） ---------- #
    BASE_W, BASE_H = 320.0, 380.0      # 桌宠的 base 坐标系，letter_dx / letter_dy 的 px 就在这儿量
    # spawn_letter() 里嘴部那点固定偏移 + 粒子抖动的平均值（jx≈34..72 取中、jy≈-16..10 取中）
    SPAWN = (50.0, 9.0)

    def letter_visible(self):
        ck = getattr(self, "letter_chk", None)
        return bool(ck is not None and ck.isChecked())

    def _canvas_wh(self):
        pm = getattr(self.preview, "pm", None)
        if pm is not None and not pm.isNull():
            return float(pm.width()), float(pm.height())
        cv = self.cfg.get("kb_canvas") or [1406, 1677]
        return float(cv[0]), float(cv[1])

    def letter_scale(self):
        """桌宠 base 坐标 -> 编辑器画面坐标 的倍数"""
        W, H = self._canvas_wh()
        return W / self.BASE_W, H / self.BASE_H

    def _num(self, key, d=0.0):
        try:
            return float(self.pcfg.get(key, d) or 0.0)
        except Exception:
            return d

    def letter_base_xy(self):
        """飘字出生点（base 坐标，已含 letter_dx / letter_dy）"""
        m = self.mouth
        return (m["mx"] / 100.0 * self.BASE_W + self.SPAWN[0] + self._num("letter_dx"),
                m["my"] / 100.0 * self.BASE_H + self.SPAWN[1] + self._num("letter_dy"))

    def letter_font_px(self):
        ls = max(0.3, min(3.0, self._num("letter_size", 100.0) / 100.0))
        sx, _sy = self.letter_scale()
        return max(8.0, 22.0 * ls * sx)

    def letter_rect(self):
        """那颗字在编辑器画面里的方框 (x, y, w, h)"""
        sx, sy = self.letter_scale()
        bx, by = self.letter_base_xy()
        x, y = bx * sx, by * sy
        s = self.letter_font_px() * 1.15
        return (x - s / 2.0, y - s / 2.0, s, s)

    def letter_hit(self, cx, cy):
        if not self.letter_visible():
            return False
        x, y, w, h = self.letter_rect()
        pad = 8.0
        return (x - pad) <= cx <= (x + w + pad) and (y - pad) <= cy <= (y + h + pad)

    def drag_letter(self, cx, cy):
        """拖到哪儿就把 letter_dx / letter_dy 改成对应的 px，滑杆和数字框跟着走"""
        sx, sy = self.letter_scale()
        m = self.mouth
        dx = cx / sx - m["mx"] / 100.0 * self.BASE_W - self.SPAWN[0]
        dy = cy / sy - m["my"] / 100.0 * self.BASE_H - self.SPAWN[1]
        self.pcfg["letter_dx"] = int(round(max(-600.0, min(600.0, dx))))
        self.pcfg["letter_dy"] = int(round(max(-900.0, min(900.0, dy))))
        self._sync_letter_ui()
        self.preview.update()
        self._letter_live()

    def drag_letter_end(self):
        """松手：立刻落盘（不等防抖），桌宠那边 1.5 秒内跟着变"""
        try:
            if getattr(self, "_lp_timer", None) is not None:
                self._lp_timer.stop()
        except Exception:
            pass
        self._save_pet_cfg()
        self.win_status.setText("飘字挪到 左右 %d / 上下 %d px（已写进 config）" %
                                (int(self.pcfg.get("letter_dx", 0) or 0),
                                 int(self.pcfg.get("letter_dy", 0) or 0)))

    def _sync_letter_ui(self):
        for key in ("letter_dx", "letter_dy"):
            v = self.pcfg.get(key, 0)
            s = getattr(self, "letter_sliders", {}).get(key)
            sp = getattr(self, "letter_spins", {}).get(key)
            if s is not None:
                s.blockSignals(True)
                s.setValue(int(round(float(v or 0))))
                s.blockSignals(False)
            if sp is not None:
                sp.blockSignals(True)
                sp.setValue(float(v or 0))
                sp.blockSignals(False)

    def paint_letter(self, p, tf):
        """把飘字画在预览上：虚线框 + 那颗字本身（跟着大小/颜色/镜像走）"""
        if not tf:
            return
        k, ox, oy = tf
        x, y, w, h = self.letter_rect()
        sxp, syp = ox + x * k, oy + y * k
        sw, sh = w * k, h * k
        col = str(self.pcfg.get("letter_color", "") or "").strip()
        if bool(self.pcfg.get("letter_color_random", True)) or not col:
            col = "#7E67C8"
        mir = bool(self.pcfg.get("key_letter_mirror", True))
        glyph = "A"
        try:
            glyph = self.demo.currentText() or "A"
        except Exception:
            pass
        glyph = self.letter_case_glyph(glyph)
        fpx = max(8, int(round(self.letter_font_px() * k * 0.92)))
        p.save()
        p.setRenderHint(QPainter.Antialiasing, True)
        p.setRenderHint(QPainter.TextAntialiasing, True)
        p.translate(sxp + sw / 2.0, syp + sh / 2.0)
        if mir:
            p.scale(-1.0, 1.0)
        f = p.font()
        f.setPixelSize(fpx)
        p.setFont(f)
        p.setPen(QColor(col))
        p.drawText(QRectF(-sw, -sh, sw * 2, sh * 2), Qt.AlignCenter, glyph)
        p.restore()
        p.setPen(QPen(QColor(60, 190, 160, 230), 1.5, Qt.DashLine))
        p.setBrush(Qt.NoBrush)
        p.drawRect(QRectF(sxp, syp, sw, sh))
        p.setPen(QColor(30, 140, 110))
        p.drawText(QPointF(sxp + 2, syp - 6), I18N.T("飘出来的字母（按住拖）"))

    def _set_letter_pos(self, key, v):
        self.pcfg[key] = int(round(v))
        self.preview.update()
        self._letter_live()

    # --- 飘字控件回调 --- #
    def _letter_live(self):
        """先把改动写进内存 + 存盘（有 0.4 秒防抖，拖滑杆不会一路狂写文件）"""
        if getattr(self, "_lp_timer", None) is None:
            t = QTimer(self)
            t.setSingleShot(True)
            t.setInterval(400)
            t.timeout.connect(self._save_pet_cfg)
            self._lp_timer = t
        self._lp_timer.start()

    def _set_letter_size(self, v):
        self.pcfg["letter_size"] = int(v)
        self.letter_size_label.setText("%d%%" % int(v))
        self._paint_letter_demo()
        self.preview.update()
        self._letter_live()

    def _paint_letter_swatch(self):
        hexv = str(self.pcfg.get("letter_color", "") or "").strip().upper()
        if str(self.pcfg.get("letter_color_random", True)) or not hexv:
            self.letter_color_btn.setText("多色随机")
            self.letter_color_btn.setStyleSheet(
                "QPushButton{background:#3A3F4A;color:#EFEFEF;border:1px solid #8A8A96;"
                "border-radius:4px;font-family:Consolas,monospace;}")
        else:
            self._paint_swatch(self.letter_color_btn, hexv)

    def _pick_letter_color(self):
        cur = QColor(str(self.pcfg.get("letter_color", "") or "#7E67C8"))
        c = QColorDialog.getColor(cur, self, "选颜色 —— 飘出来的字母")
        if not c.isValid():
            return
        self.pcfg["letter_color"] = c.name().upper()
        self.pcfg["letter_color_random"] = False
        self.letter_rnd_chk.blockSignals(True)
        self.letter_rnd_chk.setChecked(False)
        self.letter_rnd_chk.blockSignals(False)
        self._paint_letter_swatch()
        self._paint_letter_demo()
        self.preview.update()
        self._letter_live()

    def _set_letter_random(self, on):
        self.pcfg["letter_color_random"] = bool(on)
        self._paint_letter_swatch()
        self._paint_letter_demo()
        self.preview.update()
        self._letter_live()

    def _set_letter_mirror(self, on):
        self.pcfg["key_letter_mirror"] = bool(on)
        self._paint_letter_demo()
        self.preview.update()
        self._letter_live()

    def _set_letter_case(self, v):
        self.pcfg["letter_case"] = str(v or "upper")
        self._paint_letter_demo()
        self.preview.update()
        self._letter_live()

    def letter_case_glyph(self, s):
        """按「飘字大小写」转换要画的字"""
        v = str(self.pcfg.get("letter_case", "upper") or "upper").lower()
        if v == "upper":
            return s.upper()
        if v == "lower":
            return s.lower()
        return s

    def _paint_letter_demo(self):
        """右下角小样：按当前大小/颜色/翻转画一个 A，所见即所得"""
        if getattr(self, "letter_demo", None) is None:
            return
        try:
            px = int(round(20 * float(self.pcfg.get("letter_size", 100) or 100) / 100.0))
        except Exception:
            px = 20
        px = max(8, min(56, px))
        mir = bool(self.pcfg.get("key_letter_mirror", True))
        col = str(self.pcfg.get("letter_color", "") or "#7E67C8")
        if bool(self.pcfg.get("letter_color_random", True)) or not col.strip():
            col = "#7E67C8"
        pm = QPixmap(64, 64)
        pm.fill(QColor("#12352E"))
        p = QPainter(pm)
        p.setRenderHint(QPainter.Antialiasing, True)
        p.setRenderHint(QPainter.TextAntialiasing, True)
        try:
            p.translate(32, 32)
            if mir:
                p.scale(-1, 1)
            f = p.font()
            f.setPixelSize(px if mir else px)
            p.setFont(f)
            p.setPen(QColor(col))
            p.drawText(-32, -32, 64, 64, Qt.AlignCenter, self.letter_case_glyph("A"))
        finally:
            p.end()
        self.letter_demo.setPixmap(pm)
        try:
            self.letter_demo.setText("")
        except Exception:
            pass

    @staticmethod
    def _paint_swatch(btn, hexv):
        """色块按钮：底色就是当前色，字用对比色写十六进制值"""
        hexv = str(hexv or "#FFFFFF").upper()
        c = QColor(hexv)
        lum = 0.299 * c.red() + 0.587 * c.green() + 0.114 * c.blue()
        fg = "#111111" if lum > 140 else "#F2F2F2"
        btn.setText(hexv)
        btn.setStyleSheet(
            "QPushButton{background:%s;color:%s;border:1px solid #8A8A96;"
            "border-radius:4px;font-family:Consolas,monospace;}" % (hexv, fg))

    def _pick_color(self, key, btn, name):
        cur = QColor(str(self.cfg.get(key, "#FFFFFF")))
        c = QColorDialog.getColor(cur, self, "选颜色 —— %s" % name)
        if not c.isValid():
            return
        self.cfg[key] = c.name().upper()          # #RRGGBB
        self._paint_swatch(btn, self.cfg[key])
        self.rebuild()

    def _set_bool(self, key, on):
        self.cfg[key] = bool(on)
        self.rebuild()

    def _set_fill(self, v):
        self.cfg["fill_alpha"] = int(v)
        if getattr(self, "fill_label", None) is not None:
            self.fill_label.setText(str(int(v)))
        self._timer.start()

    def _set_face_alpha(self, v):
        """键面不透明度：255 = 实心方框，越小越透"""
        self.cfg["off_face_alpha"] = int(v)
        if getattr(self, "face_label", None) is not None:
            self.face_label.setText(str(int(v)))
        self._timer.start()

    def _apply_preset(self, patch):
        self.cfg.update(patch)
        self._sync_color_ui()
        self.rebuild()

    def _sync_color_ui(self):
        """把 cfg 里的颜色/开关刷回控件（预设、恢复默认之后用）"""
        for key, btn in self.color_btns.items():
            self._paint_swatch(btn, self.cfg.get(key, "#FFFFFF"))
        for key, ck in self.color_checks.items():
            ck.blockSignals(True)
            ck.setChecked(bool(self.cfg.get(key, False)))
            ck.blockSignals(False)
        if self.fill_slider is not None:
            v = int(self.cfg.get("fill_alpha", 110) or 0)
            self.fill_slider.blockSignals(True)
            self.fill_slider.setValue(v)
            self.fill_slider.blockSignals(False)
            self.fill_label.setText(str(v))
        if getattr(self, "face_slider", None) is not None:
            v2 = int(self.cfg.get("off_face_alpha", 242) or 0)
            self.face_slider.blockSignals(True)
            self.face_slider.setValue(v2)
            self.face_slider.blockSignals(False)
            self.face_label.setText(str(v2))

    # ---------- 值 ---------- #
    def _val_of(self, key):
        pct = self.cfg.get("kb_center_pct") or [62, 88]
        pos = self.cfg.get("kb_pos") or [0, 0]
        if key == "_cx":
            return float(pct[0])
        if key == "_cy":
            return float(pct[1])
        if key == "_px":
            return float(pos[0])
        if key == "_py":
            return float(pos[1])
        return float(self.cfg.get(key, {"kb_scale": 1.0, "kb_scale_x": 1.0,
                                        "kb_scale_y": 1.0}.get(key, 0.0)) or 0.0)

    def _on_slider(self, *_a):
        if getattr(self, "kb_locked", False):
            self._sync_kb_ui()
            return
        pct = list(self.cfg.get("kb_center_pct") or [62, 88])
        pos = list(self.cfg.get("kb_pos") or [0, 0])
        for key, s in self.sliders.items():
            w, div, _name = self.vals[key]
            v = s.value() / float(div)
            if key == "_cx":
                pct[0] = v
            elif key == "_cy":
                pct[1] = v
            elif key in ("kb_scale", "kb_scale_x", "kb_scale_y"):
                self.cfg[key] = v
            elif key == "_px":
                pos[0] = v
            elif key == "_py":
                pos[1] = v
            else:
                self.cfg[key] = v
            mult = self.SPINTYPE.get(key, (1.0, 0, ""))[0]
            sp = self.spins.get(key)
            if sp is not None:                 # 数字框跟着滑杆走（别再反过来触发一遍）
                sp.blockSignals(True)
                sp.setValue(v * mult)
                sp.blockSignals(False)
        self.cfg["kb_center_pct"] = pct
        self.cfg["kb_pos"] = pos
        self._timer.start()
        self._arm_place_commit()

    def _on_spin(self, key, val):
        if getattr(self, "kb_locked", False):
            self._sync_kb_ui()
            return
        """数字框里直接敲数值：把滑杆挪过去，再走滑杆那套（缩放/斜切按倍数存）"""
        mult, _dec, _suffix = self.SPINTYPE.get(key, (1.0, 0, ""))
        div = dict((k, d) for k, _n, _lo, _hi, d in self.SLIDERS).get(key, 1)
        raw = float(val) / (mult or 1.0)
        s = self.sliders.get(key)
        if s is not None:
            s.blockSignals(True)
            s.setValue(int(round(raw * div)))
            s.blockSignals(False)
        self._on_slider()

    def _sync_kb_ui(self):
        """按 config 里现有值把滑杆 / 数字框拨回去（锁着被误拖时用）"""
        for key, s in getattr(self, "sliders", {}).items():
            mult = self.SPINTYPE.get(key, (1.0, 0, ""))[0]
            div = dict((k, d) for k, _n, _lo, _hi, d in self.SLIDERS).get(key, 1)
            v = self._val_of(key)
            s.blockSignals(True)
            s.setValue(int(round(v * div)))
            s.blockSignals(False)
            sp = self.spins.get(key)
            if sp is not None:
                sp.blockSignals(True)
                sp.setValue(v * mult)
                sp.blockSignals(False)

    def _on_layer(self, _v):
        self.cfg["kb_layer"] = "below" if self.chk_below.isChecked() else "above"
        self.refresh()
        self._arm_place_commit()

    # ---------- 画面 ---------- #
    def rebuild(self):
        """重出平面键盘（改样式才需要），摆放每次重算"""
        self.flat_off = G.render_keyboard(self.cfg)
        self.flat_on = G.render_keyboard(self.cfg, [self.demo.currentText() or "q"])
        self.refresh()

    def refresh(self):
        if self.flat_off is None:
            return
        info = G.place_info(self.flat_off.size, self.cfg)
        board = G.place_board(self.flat_on, info)
        self._board = board                 # 留着做「鼠标点到键盘没」的判定
        self._compose(board)

    def _compose(self, board):
        """把「键盘层 + 人物层」按叠放顺序合成整幅，交给预览（refresh 和松手平移都走这儿）"""
        # 立绘被换成别的分辨率时（例如高清版 3200×3840）先对齐到键盘画布，否则 alpha_composite 会报尺寸不符
        if self.art is not None and self.art.size != board.size:
            self.art = self.art.resize(board.size, Image.LANCZOS)
        if self.chk_art.isChecked() and self.art is not None:
            if self.chk_below.isChecked():
                comp = Image.alpha_composite(board, self.art.copy())
            else:
                comp = Image.alpha_composite(self.art.copy(), board)
        else:
            comp = Image.alpha_composite(Image.new("RGBA", board.size, (255, 255, 255, 255)), board)
        self._comp = comp
        self.preview.set_pixmap(pil_to_pixmap(comp))
        # 给拖动用的两层（人物钉死，只有键盘跟着走）
        art_pm = None
        if self.chk_art.isChecked() and self.art is not None:
            art_pm = pil_to_pixmap(self.art)
        self.preview.set_layers(art_pm, pil_to_pixmap(board), self.chk_below.isChecked())

    # ---------- 左键拖键盘 ---------- #
    def kb_hit(self, x, y):
        """画布坐标这一点是不是落在键盘上（键帽之间有几像素缝，所以看一圈邻居）"""
        b = getattr(self, "_board", None)
        if b is None:
            return False
        xi, yi = int(round(x)), int(round(y))
        R = 6
        if xi < -R or yi < -R or xi >= b.width + R or yi >= b.height + R:
            return False
        a = b.getchannel("A")
        x0, y0 = max(0, xi - R), max(0, yi - R)
        x1, y1 = min(b.width, xi + R + 1), min(b.height, yi + R + 1)
        if x1 <= x0 or y1 <= y0:
            return False
        return a.crop((x0, y0, x1, y1)).getextrema()[1] > 24

    def drag_start(self):
        if getattr(self, "kb_locked", False) or not self.kb_drag_allowed():
            return
        self._drag_pos0 = [float(v) for v in (self.cfg.get("kb_pos") or [0, 0])]
        # 拖动时不做整幅重绘（一次要 1 秒，会卡），先把当前整幅存下来，按位移平移展示
        self._drag_base = getattr(self, "_comp", None)
        self._drag_board = getattr(self, "_board", None)
        # 记得键盘现在占画布哪一块：拖的时候不许把它推出画布（推出去就成了「键盘不见了」）
        b = self._drag_board
        if b is not None:
            self._drag_bbox = b.getchannel("A").getbbox() or (0, 0, b.width, b.height)
            self._drag_size = (b.width, b.height)
        else:
            self._drag_bbox = None
            self._drag_size = None

    def _clamp_kb_pos(self, px, py):
        """把 kb_pos 夹住：整块键盘（含描边光晕）必须还在画布内，否则画面里就看不到键盘了"""
        p0 = getattr(self, "_drag_pos0", [0.0, 0.0])
        bb = getattr(self, "_drag_bbox", None)
        wh = getattr(self, "_drag_size", None)
        if not bb or not wh:
            return float(px), float(py)
        W, H = wh
        lo_x, hi_x = -float(bb[0]), float(W - bb[2])
        lo_y, hi_y = -float(bb[1]), float(H - bb[3])
        if lo_x > hi_x:
            lo_x = hi_x = (lo_x + hi_x) / 2.0
        if lo_y > hi_y:
            lo_y = hi_y = (lo_y + hi_y) / 2.0
        dx = min(max(float(px) - p0[0], lo_x), hi_x)
        dy = min(max(float(py) - p0[1], lo_y), hi_y)
        return p0[0] + dx, p0[1] + dy

    def drag_kb(self, px, py):
        if getattr(self, "kb_locked", False):
            return
        """拖的时候只改 kb_pos（px）：滑杆跟着走，画面里只有键盘平移（人物不动）"""
        px, py = self._clamp_kb_pos(px, py)      # 不许拖出画布
        self.cfg["kb_pos"] = [round(float(px), 1), round(float(py), 1)]
        for key, val in (("_px", px), ("_py", py)):
            s = self.sliders.get(key)
            sp = self.spins.get(key)
            if s is not None:
                s.blockSignals(True)
                s.setValue(int(round(float(val))))
                s.blockSignals(False)
            if sp is not None:
                sp.blockSignals(True)
                sp.setValue(float(val))
                sp.blockSignals(False)
        if self.preview.board_pm is None:
            self.refresh()
            return
        self.preview.set_board_offset(px - self._drag_pos0[0], py - self._drag_pos0[1])

    def drag_kb_end(self):
        """松手：键盘就停在拖到的地方——先按位移把底图挪过去（画面不跳回原位），
           稍后再按新 kb_pos 精确重算一遍（place_board 要 1 秒，放在松手后跑不卡手）"""
        if not self.kb_drag_allowed():      # 非管理员：松手什么都不做
            try:
                self.preview.clear_layers()
            except Exception:
                pass
            return
        p0 = getattr(self, "_drag_pos0", [0.0, 0.0])
        px, py = [float(v) for v in (self.cfg.get("kb_pos") or [0, 0])]
        dx = int(round(px - float(p0[0])))
        dy = int(round(py - float(p0[1])))
        b = getattr(self, "_board", None)
        if (dx or dy) and b is not None:
            nb = Image.new("RGBA", b.size, (0, 0, 0, 0))
            nb.paste(b, (dx, dy))
            self._board = nb
            self._compose(nb)               # 立刻显示在新位置
        self.preview.clear_layers()
        self._drag_base = None
        self._drag_board = None
        self.mark_dirty()
        # 精确重算（子像素也对得上），连拖时只留最后一次
        try:
            if getattr(self, "_recomp_timer", None) is not None:
                self._recomp_timer.stop()
        except Exception:
            pass
        self._recomp_timer = QTimer(self)
        self._recomp_timer.setSingleShot(True)
        self._recomp_timer.timeout.connect(self.refresh)
        self._recomp_timer.start(320)
        # 松手 1.4 秒没再拖 → 把这次拖到的坐标真正写进 map.json / 键盘底图
        self._apply_timer.start(1400)

    def _auto_apply_pos(self):
        """拖完自动应用：位置没变就什么都不做，变了就落盘（桌宠会热更一次）"""
        cur = [float(v) for v in (self.cfg.get("kb_pos") or [0, 0])]
        old = list(getattr(self, "_applied_pos", cur))
        if abs(cur[0] - old[0]) < 0.5 and abs(cur[1] - old[1]) < 0.5:
            return
        b = getattr(self, "_board", None)
        if b is not None:
            bb = b.getchannel("A").getbbox()
            if not bb or (bb[2] - bb[0]) < 24 or (bb[3] - bb[1]) < 12:
                # 键盘被推到画布外了：落到文件里就会「键盘消失」，宁可不动
                self.win_status.setText("键盘已经出画布了，这次不写盘——把它拖回画面里再松手")
                self.cfg["kb_pos"] = list(old)
                self.refresh()
                return
        self.commit_place()

    def mark_dirty(self):
        px, py = [float(v) for v in (self.cfg.get("kb_pos") or [0, 0])]
        try:
            self.win_status.setText("键盘停在 左右 %.0f / 上下 %.0f px —— 停手 1.4 秒自动写进文件"
                                    "（也可以点「应用到桌面」）" % (px, py))
        except Exception:
            pass

    def _arm_place_commit(self):
        """（已停用）以前这里会在松手 0.7 秒后自动落盘，桌宠热更导致一卡一卡，现在改成手动点按钮"""
        self.mark_dirty()

    def commit_place(self):
        px, py = [float(v) for v in (self.cfg.get("kb_pos") or [0, 0])]
        b = getattr(self, "_board", None)
        if b is not None:                      # 键盘整块在画布外就别写盘了（写进去 = 桌宠上「键盘不见」）
            bb = b.getchannel("A").getbbox()
            if not bb or (bb[2] - bb[0]) < 24 or (bb[3] - bb[1]) < 12:
                self.win_status.setText("键盘跑到画布外面了，没写盘——把它拖回画面里再来")
                QMessageBox.warning(self, "写摆放失败", "键盘整块在画布外，写进去桌宠上会看不到键盘。\n先把它拖回画面里。")
                return False
        QApplication.setOverrideCursor(Qt.WaitCursor)
        try:
            G.commit_place(OUT, dict(self.cfg), demo_key=self.demo.currentText())
        except Exception as e:
            QApplication.restoreOverrideCursor()
            QMessageBox.warning(self, "写摆放失败", str(e))
            return False
        finally:
            try:
                QApplication.restoreOverrideCursor()
            except Exception:
                pass
        self.win_status.setText("摆放已写进 map.json + 整块键盘底图：左右 %.0f / 上下 %.0f px"
                                "（重启桌宠后可见）" % (px, py))
        self._applied_pos = [px, py]
        return True

    # ---------- 按钮 ---------- #
    def commit_and_restart(self):
        """应用摆放 + 重启桌宠（只杀 pet.py 那个 pythonw，编辑器自己不受影响）"""
        if not self.commit_place():
            return
        import subprocess
        d = str(PET_DIR)
        ps = ("Get-CimInstance Win32_Process -Filter \"Name='pythonw.exe'\" | "
              "Where-Object { $_.CommandLine -like '*pet.py*' } | "
              "ForEach-Object { Stop-Process -Id $_.ProcessId -Force }; "
              "Start-Sleep -Seconds 2; "
              "Start-Process -FilePath '%s\\.venv\\Scripts\\pythonw.exe' "
              "-ArgumentList 'pet.py','--slot','girl','--pos','right' -WorkingDirectory '%s'" % (d, d))
        try:
            subprocess.Popen(["powershell", "-NoProfile", "-WindowStyle", "Hidden", "-Command", ps])
            self.win_status.setText("已应用摆放，正在重启桌宠……")
        except Exception as e:
            QMessageBox.warning(self, "重启失败", str(e))

    def do_gen(self):
        overrides = dict(self.cfg)
        overrides["demo_key"] = self.demo.currentText()
        overrides["demo_set"] = [self.demo.currentText()]
        try:
            _out, n = G.gen(OUT, overrides)
        except Exception as e:
            QMessageBox.warning(self, "生成失败", str(e))
            return
        QMessageBox.information(self, "好了", "已重出 %d 颗键 + 整块键盘，参数写进 config.json" % n)

    def do_reset(self):
        # 有 config.initial.json 就以它为"初始值"（用户定的那一套），没有才吃写死的默认
        snap = OUT / "config.initial.json"
        if snap.exists():
            try:
                self.cfg.update(json.loads(snap.read_text(encoding="utf-8")))
            except Exception:
                pass
        else:
            self.cfg.update({"kb_rotate": 0.0, "kb_scale": 0.42, "kb_scale_x": 1.0,
                             "kb_scale_y": 1.0, "kb_shear": 0.0, "kb_pos": [0, 0],
                             "kb_center_pct": [62.0, 88.0], "kb_layer": "below"})
        for key, s in self.sliders.items():
            _lab, div, _name = self.vals[key]
            s.blockSignals(True)
            s.setValue(int(round(self._val_of(key) * div)))
            s.blockSignals(False)
        self.chk_below.setChecked(True)
        self._on_slider()


def main():
    # 界面语言：--lang en / --lang=en / 环境变量 MOCO_LANG / 桌宠配置里的 lang，都没有就中文
    lang = I18N.current()
    app = QApplication(sys.argv)
    I18N.install(app)                  # 之后再建控件，中文原文会自动换成当前语言
    w = Win()
    w.show()
    if "--shot" in sys.argv:
        def shot():
            _tag = "" if lang == "zh" else "_" + lang
            w.grab().save(str(PET_DIR / "_grid" / ("editor_shot%s_i18n.png" % _tag)))
            app.quit()
        QTimer.singleShot(1500, shot)
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
