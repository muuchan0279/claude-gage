#!/usr/bin/env python3
"""CLAUDE GAGE DESKTOP — デスクトップの上をClawdがとことこ歩く透明ウィジェット。

データ源はCLAUDE GAGE本体(:8902)の/api/status。貝殻は出さない(起きてる子だけ放牧)。
pixel-neon-widget作法のうち、枠・タイトルバーは意図的に無し(透明放牧が目的)。
奥行きトグル/位置永続/xcb起動は作法準拠。操作は右クリックメニュー。
"""
import json
import os
import subprocess
import sys
import urllib.error
import urllib.request

from PySide6.QtCore import Qt, QTimer, QThread, Signal, QPoint
from PySide6.QtGui import QPainter, QPixmap, QColor, QFont, QTransform, QCursor, QIcon, QActionGroup, QFontMetrics
from PySide6.QtWidgets import QApplication, QWidget, QMenu, QMessageBox, QInputDialog, QLineEdit

try:
    from update_keeper import Keeper  # 右端に住む更新係(UPDATE STATION)。ローカル専用・公開リポジトリには無い
except ImportError:
    class Keeper:
        """更新係の部品が無いとき用の空っぽ(何も描かない・幅0)。"""
        panel = None

        def __init__(self, *a):
            pass

        def set(self, *a):
            pass

        def width(self):
            return 0

        def paint(self, *a):
            pass

        def contains(self, *a):
            return False
from clawd3d import (Clawd3D, tool_anim, draw_bubble, bubble_font, plain_text,  # 新Clawd 28×22(sprites/clawd3d/)
                     BUB_TAIL, BUB_SH, BUB_PADY, wrap_text)

API = "http://localhost:8902/api/status?shells="
SHELL_STATES = ("sleep", "buried", "clam")
STATE_DIR = os.path.expanduser("~/.config/claude-gage-desktop")
STATE = os.path.join(STATE_DIR, "state.json")

# ── 公式Clawdスプライト(claudeバイナリのCLAWD_FRAMES/CLAWD_PALそのまま) ──
PAL = {"O": "#d97757", "D": "#2a1f1b", "E": "#e98fa2", "F": "#7d848a",
       "P": "#e8b93c", "W": "#d9a066", "G": "#4a4a4a"}
WRITE_A = [
    "................", "................", "................", "..OOOOOOOO......",
    "..OOOOOOOO......", "..OODOODOO......", "..OODOODOO......", "..OOOOOOOOOEFPWG",
    "..OOOOOOOO......", "..OOOOOOOO......", "...OO..OO.......", "...OO..OO.......",
    "................", "................"]
WRITE_B = [
    "................", "..............WG", ".............P..", "..OOOOOOOO..P...",
    "..OOOOOOOO.F....", "..OODOODOOE.....", "..OODOODOOO.....", "..OOOOOOOO......",
    "..OOOOOOOO......", "..OOOOOOOO......", "...OO..OO.......", "...OO..OO.......",
    "................", "................"]
IDLE_A = [r.replace("E", ".").replace("F", ".").replace("P", ".")
           .replace("W", ".").replace("G", ".") for r in WRITE_A]
BLINK = [r.replace("D", "O") if i in (5, 6) else r for i, r in enumerate(IDLE_A)]
# 更新係の顔(UPDATE STATION): くつろぎ=目を細める / 居眠り=横長の閉じ目
SQUINT = [r.replace("D", "O") if i == 5 else r for i, r in enumerate(IDLE_A)]
SLEEPY = list(SQUINT)
SLEEPY[6] = "..OODDODDO......"
# キョロキョロ(目玉だけ左右にずらす)
LOOK_L = [r.replace("OODOODOO", "ODOODOOO") if i in (5, 6) else r
          for i, r in enumerate(IDLE_A)]
LOOK_R = [r.replace("OODOODOO", "OOODOODO") if i in (5, 6) else r
          for i, r in enumerate(IDLE_A)]
# 冬眠3態(Web版と同じドット)
PAL.update({"S": "#8a5a3b", "w": "#f0e0c0", "s": "#c9a06a"})
SLEEP = list(IDLE_A)
SLEEP[5] = SLEEP[5].replace("D", "O")
SLEEP[6] = "..ODDOODDO......"
BURIED = [
    "................", "................", "................", "................",
    "..OOOOOOOO......", "..OOOOOOOO......", "..ODDOODDO......", "..OOOOOOOO......",
    "ssssssssssssssss", "sswsssswsssswsss", "ssssssssssssssss", "................",
    "................", "................"]
CLAM = [
    "................", "................", "................", "....wwwwwww.....",
    "...wsssssssw....", "..wsswsswsssw...", "..wsswsswsswsw..", "..ssssssssssss..",
    "..SSSSSSSSSSSS..", "...SSSSSSSSSS...", "....SSSSSSSS....", "................",
    "................", "................"]
# ── DeepSeekクジラ(dshセッション=species:"whale"。正本=sprites/deepseek-whale/whale.py) ──
# 文字はClawdパレットと衝突しないよう翻字: 原本W(潮の明)→V / w(潮の減光)→U
PAL.update({"B": "#4d6bfe", "N": "#3450d4", "L": "#a8c4ff",
            "K": "#1a1e3c", "V": "#d9f7ff", "U": "#7fa8ff"})
WHALE_FRONT = [
    "................", "................", "................", "................",
    "...BBBBBBBB.....", "..BBBBBBBBBB....", "..BBVBBBBVBB....", "..BBKBBBBKBB....",
    ".BBBBBBBBBBBB...", ".BBBLLLLLLBB.B..", "..BLLLLLLLLBBB..", "...LLLLLLLLNBB..",
    "................", "................"]
# まばたき=目のハイライトを体色に・瞳を腹色の水平線に(消滅させない)
WHALE_FRONT_BLINK = [r.replace("V", "B") if i == 6 else (r.replace("K", "L") if i == 7 else r)
                     for i, r in enumerate(WHALE_FRONT)]
WHALE_WRITE_A = list(WHALE_FRONT)   # working=潮吹き(Clawdの鉛筆に相当)
WHALE_WRITE_A[2] = "......V........."
WHALE_WRITE_A[3] = "......V........."
WHALE_WRITE_B = list(WHALE_FRONT)
WHALE_WRITE_B[1] = "....V...V......."
WHALE_WRITE_B[2] = ".....V.V........"
WHALE_WRITE_B[3] = "......U........."
WHALE_SIDE = [                       # 左向き。歩行(横移動)中だけ使う
    "................", "................", "................", "............B.B.",
    "............BBB.", "..BBBBBBB....B..", ".BBBBBBBBBB.NB..", ".BVBBBBBBBBNNB..",
    ".BKBBBBBBBBNB...", ".BBLLLLLLBBB....", ".BLLLLLLLLB.....", "..LLLLLLLL......",
    "................", "................"]
WHALE_SIDE_BLINK = [r.replace("V", "B") if i == 7 else (r.replace("K", "L") if i == 8 else r)
                    for i, r in enumerate(WHALE_SIDE)]
# クジラ冬眠3態(Clawdのsleep/buried/clamに対応。clam相当=爆睡しすぎて苔むした島になる)
PAL.update({"g": "#2e7d4f"})  # 苔・草
WHALE_SLEEP = [r.replace("V", "B") if i == 6 else (r.replace("K", "L") if i == 7 else r)
               for i, r in enumerate(WHALE_FRONT)]  # =閉じ目(Zzzは描画側)
WHALE_BURIED = [
    "................", "................", "................", "................",
    "...BBBBBBBB.....", "..BBBBBBBBBB....", "..BBLBBBBLBB..B.", "..BBBBBBBBBB.BB.",
    "ssssssssssssssss", "sswsssswsssswsss", "ssssssssssssssss", "................",
    "................", "................"]
WHALE_ISLAND = [
    "................", "................", ".........B..B...", ".........BBBB...",
    "...g..g...BB....", "..ggggggggBB....", ".ssssssssssss...", ".sswssssswsss...",
    ".SSSSSSSSSSSS...", "..SSSSSSSSSS....", "................", "................",
    "................", "................"]

SW, SH = 16, 14
SCALE, SUBSCALE = 4, 2
# 新Clawd(歩く住人とサブエージェント)。胴12マス(旧8)なので倍率は約2/3で見た目を揃える
CW, CH = 28, 22
# 吹き出しの大きさ(右クリックで選ぶ・state.json の bubble_size)。[キー, 名前, 1行の字数, 最大行数, 出ている秒数]
# 行数は頭の上に入る分まで自動で減らす。「特大」は入るだけ
BUBBLE_SIZES = [("small", "小(3行)", 16, 3, 10), ("medium", "中(5行)", 20, 5, 15),
                ("large", "大(8行)", 24, 8, 20), ("full", "特大(入るだけ)", 28, 99, 25)]
CSC, SUBCSC = 3, 2

TOOL_ICON = {"Bash": "⚙", "Read": "📖", "Edit": "✏️", "Write": "📝", "WebFetch": "🌐",
             "WebSearch": "🌐", "Agent": "🐣", "Task": "🐣", "Grep": "🔍", "Glob": "🔍"}


def bake(grid, scale):
    pm = QPixmap(SW * scale, SH * scale)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    for y, row in enumerate(grid):
        for x, ch in enumerate(row):
            if ch in PAL:
                p.fillRect(x * scale, y * scale, scale, scale, QColor(PAL[ch]))
    p.end()
    return pm


# メニュー用ドット絵アイコン(絵文字はxcbのQMenuでもQPainterでも描けない=自前ドットが確実)
ICON_PAL = {"W": "#e8e8e8", "D": "#3a3a4a", "B": "#4aa3ff", "G": "#2e7d4f"}
ICON_SKULL = [
    "..WWWWWW..", ".WWWWWWWW.", "WWWWWWWWWW", "WWDDWWDDWW", "WWDDWWDDWW",
    "WWWWWWWWWW", ".WWWDDWWW.", ".WWWWWWWW.", "..W.WW.W..", "..W.WW.W.."]
ICON_GLOBE = [
    "..BBBBBB..", ".BBGGBBBB.", "BBGGGGBBBB", "BGGGGBBGGB", "BGGGBBBGGB",
    "BBGGBBGGGB", "BBBBBGGGGB", "BBBGGGGBBB", ".BBBBGGBB.", "..BBBBBB.."]
ICON_PEN = [
    "......WWW.", ".....WWWWW", "....WWWWW.", "...WWWWW..", "..WWWWW...",
    ".WWWWW....", "WWWWW.....", "WDWW......", "WDD.......", "WW........"]
ICON_TERM = [
    "WWWWWWWWWW", "WDDDDDDDDW", "WDGGDDDDDW", "WDDGGDDDDW", "WDGGDDDDDW",
    "WDDDDGGGDW", "WDDDDDDDDW", "WWWWWWWWWW", "....WW....", "..WWWWWW.."]
ICON_ZIP = [
    "....WW....", "...WWWW...", "..WWWWWW..", "....WW....", "..........",
    "BBBBBBBBBB", "..........", "....WW....", "..WWWWWW..", "...WWWW..."]
_ICON_CACHE = {}


def pix_icon(key, grid, px=20):
    if key not in _ICON_CACHE:
        n = len(grid)
        cell = max(1, px // n)
        pm = QPixmap(cell * n, cell * n)
        pm.fill(Qt.transparent)
        p = QPainter(pm)
        for y, row in enumerate(grid):
            for x, ch in enumerate(row):
                if ch in ICON_PAL:
                    p.fillRect(x * cell, y * cell, cell, cell, QColor(ICON_PAL[ch]))
        p.end()
        _ICON_CACHE[key] = QIcon(pm)
    return _ICON_CACHE[key]


def load_state():
    try:
        with open(STATE) as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def save_state(st):
    os.makedirs(STATE_DIR, exist_ok=True)
    with open(STATE, "w") as f:
        json.dump(st, f)


class Poller(QThread):
    data = Signal(list)
    upd = Signal(object)   # 更新係(UPDATE STATION)の軽い版

    def __init__(self, widget):
        super().__init__(widget)
        self.widget = widget

    def run(self):
        while not self.isInterruptionRequested():
            want_shells = getattr(self.widget, "show_shells", False)
            try:
                with urllib.request.urlopen(API + ("10" if want_shells else "0"),
                                            timeout=5) as r:
                    d = json.load(r)
                keep = ("working", "idle") + (SHELL_STATES if want_shells else ())
                self.data.emit([s for s in d["sessions"] if s["state"] in keep])
                self.upd.emit({"update": d.get("update"), "jobs": d.get("jobs")})
            except Exception:
                self.data.emit(None)  # 接続断=前回の子を維持
            self.msleep(3000)


class Gage(QWidget):
    def __init__(self):
        super().__init__()
        self.state = load_state()
        self._on_top = bool(self.state.get("on_top", False))
        depth = Qt.WindowStaysOnTopHint if self._on_top else Qt.WindowStaysOnBottomHint
        self.setWindowFlags(Qt.FramelessWindowHint | depth)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setWindowTitle("CLAUDE GAGE DESKTOP")

        self.show_shells = bool(self.state.get("show_shells", False))
        self.spr = {
            "writeA": bake(WRITE_A, SCALE), "writeB": bake(WRITE_B, SCALE),
            "idle": bake(IDLE_A, SCALE), "blink": bake(BLINK, SCALE),
            "squint": bake(SQUINT, SCALE), "sleepy": bake(SLEEPY, SCALE),
            "lookL": bake(LOOK_L, SCALE), "lookR": bake(LOOK_R, SCALE),
            "idle_s": bake(IDLE_A, SUBSCALE),
            "writeA_s": bake(WRITE_A, SUBSCALE), "writeB_s": bake(WRITE_B, SUBSCALE),
            "sleep": bake(SLEEP, SUBSCALE + 1), "buried": bake(BURIED, SUBSCALE + 1),
            "clam": bake(CLAM, SUBSCALE + 1),
            # DeepSeekクジラ(dsh組)
            "w_idle": bake(WHALE_FRONT, SCALE), "w_blink": bake(WHALE_FRONT_BLINK, SCALE),
            "w_writeA": bake(WHALE_WRITE_A, SCALE), "w_writeB": bake(WHALE_WRITE_B, SCALE),
            "w_side": bake(WHALE_SIDE, SCALE), "w_side_blink": bake(WHALE_SIDE_BLINK, SCALE),
            "w_sleep": bake(WHALE_SLEEP, SUBSCALE + 1),
            "w_buried": bake(WHALE_BURIED, SUBSCALE + 1),
            "w_clam": bake(WHALE_ISLAND, SUBSCALE + 1),  # クジラのclam相当=島
        }
        self.mirror = {k: v.transformed(QTransform().scale(-1, 1))
                       for k, v in self.spr.items()}
        self.c3 = Clawd3D(CSC, SUBCSC)
        self.tool_talk = bool(self.state.get("tool_talk", False))
        self.bubble_size = self.state.get("bubble_size", "small")
        if self.bubble_size not in {b[0] for b in BUBBLE_SIZES}:
            self.bubble_size = "small"

        scr = QApplication.primaryScreen().availableGeometry()
        w = self.state.get("size", [scr.width() - 120, 150])
        self.resize(*w)
        pos = self.state.get("pos")
        if pos:
            self.move(*pos)
        else:
            self.move(scr.x() + 60, scr.y() + scr.height() - self.height())

        self.critters = {}
        self.t = 0.0
        self.edit_mode = False
        self.font_label = QFont("JetBrainsMono Nerd Font", 8)
        self.font_bubble = bubble_font()

        self.keeper = Keeper(self, SCALE, self.spr)
        self.poller = Poller(self)
        self.poller.data.connect(self.reconcile)
        self.poller.upd.connect(self.keeper.set)
        self.poller.start()
        self.anim = QTimer(self)
        self.anim.timeout.connect(self.step)
        self.anim.start(33)
        self._save_timer = QTimer(self)
        self._save_timer.setSingleShot(True)
        self._save_timer.timeout.connect(self._save_geo)

    # ── データ同期 ──
    def reconcile(self, sessions):
        if sessions is None:
            return
        import random
        ms = self.t * 1000
        seen = set()
        for s in sessions:
            seen.add(s["id"])
            c = self.critters.get(s["id"])
            if not c:
                c = {"x": 40 + random.random() * max(40, self.width() - 160),
                     "tx": 0, "dir": 1, "phase": random.random() * 100, "seed": random.random() * 5000,
                     "sess": s, "bubble": "", "bubble_until": 0, "subs": {},
                     "commit_ts": s.get("commit_ts")}   # 初見のcommitは祝わない
                c["tx"] = c["x"]
                self.critters[s["id"]] = c
            else:
                if s.get("last_text") and c["sess"].get("last_text") != s["last_text"]:
                    # 大きい吹き出し用に全文(サーバの last_text は160字で切ってある)。出ている秒数も大きさしだい
                    c["bubble"] = s.get("last_text_full") or s["last_text"]
                    c["bubble_until"] = self.t + self._bubble_spec()[4]
                prev = c["sess"]["state"]
                c["dozing"] = False
                if s.get("species") != "whale":
                    # git commit した瞬間=ハンコをぽん(commit_ts が変わったら1回)
                    if (s.get("commit_ts") and s["commit_ts"] != c.get("commit_ts")
                            and not self._once_active(c)):
                        self._once(c, "commit", True)
                    # 許可/入力ダイアログ待ちになった瞬間=ひとこと
                    if s.get("proc_status") == "waiting" and c["sess"].get("proc_status") != "waiting":
                        c["bubble"] = ("許可まってるよ" if s.get("waiting_for") == "permission prompt"
                                       else "返事まってるよ")
                        c["bubble_until"] = self.t + 6
                    # ひと仕事おわった瞬間(working→idle)=やりきったジャンプ
                    if prev == "working" and s["state"] == "idle" and not self._once_active(c):
                        self._once(c, "done", True)
                    # 起きてる→冬眠(貝殻表示ON時): おやすみを流しきってから貝殻の列へ
                    if prev not in SHELL_STATES and s["state"] in SHELL_STATES:
                        self._once(c, "pillow" if self._night() else "sleep", True)
                        c["doze_until"] = c["once"]["end"]
                    if prev in SHELL_STATES and s["state"] not in SHELL_STATES:
                        c["doze_until"] = 0
            # compact直後: 一度だけスッキリ祝い(ぎゅっ→ぽん+吹き出し)
            if (s.get("compact_age") is not None and s["compact_age"] < 300
                    and not c.get("compacted")):
                first = "compacted" not in c
                c["compacted"] = True
                c["bubble"] = f'✨スッキリ!{s.get("compact_saved_k", 0)}k軽くなった'
                c["bubble_until"] = self.t + 8
                c["press_until"] = 0
                if not first and s.get("species") != "whale":
                    self._once(c, "compact", True)
            elif s.get("compact_age") is None:
                c["compacted"] = False
            c["commit_ts"] = s.get("commit_ts")
            c["sess"] = s
        for sid in list(self.critters):
            if sid in seen:
                continue
            c = self.critters[sid]
            # 貝殻OFFだと冬眠した子はリストから消える→消える前に「おやすみ」を流しきる
            if (c["sess"].get("species") != "whale" and c["sess"]["state"] not in SHELL_STATES
                    and not c.get("dozing")):
                c["dozing"] = True
                self._once(c, "pillow" if self._night() else "sleep", True)
                c["doze_until"] = c["once"]["end"]
                c["mate"] = None
            elif not c.get("dozing"):
                del self.critters[sid]
        # セッション間会話(SendMessage)のペアを双方向リンク化(受信側にはtalk_toが無い)
        for c in self.critters.values():
            c["mate"] = None
        for s in sessions:
            tid = s.get("talk_to")
            if not tid or s["state"] in SHELL_STATES:
                continue
            a, b = self.critters.get(s["id"]), self.critters.get(tid)
            if a and b and b["sess"]["state"] not in SHELL_STATES:
                a["mate"], b["mate"] = tid, s["id"]

    # ── 新Clawdのアニメ管理(1回もの/冬眠の入り) ──
    def _once(self, c, key, block):
        ms = self.t * 1000
        c["once"] = {"key": key, "t0": ms, "end": ms + self.c3.total(key), "block": block}

    def _once_active(self, c):
        o = c.get("once")
        return bool(o and self.t * 1000 < o["end"])

    @staticmethod
    def _night():
        import time
        h = time.localtime().tm_hour
        return h >= 23 or h < 6

    def _is_shell(self, c):
        return c["sess"]["state"] in SHELL_STATES and not c.get("doze_until", 0) > self.t * 1000

    def _cx(self, c):
        if c["sess"].get("species") == "whale":
            return c["x"] + SW * SCALE / 2
        return c["x"] + CW * CSC / 2

    # ── パーソナルスペース ──
    def _gap(self):
        """体どうしの間(x は 28マスの箱の左端なので、体の幅+12px 離す)。会話ペアは別。"""
        bx0, bx1, _ = self.c3.body
        return (bx1 - bx0) * CSC + 12

    def _personal_wall(self):
        """右の壁: 更新係がいればその体の 24px 手前、いなければ帯の右端。"""
        kw = self.keeper.width()
        if kw > 0:
            return (self.width() - kw + 24) - 24 - self.c3.body[1] * CSC   # width-kw+24 = 更新係の左端
        return self.width() - CW * CSC - 20

    def _free_spot(self, others, center, spread, x_max):
        """center±spread の中から、ほかの子(いる所と向かっている所)から離れた場所を選ぶ。だめなら center。"""
        import random
        gap = self._gap()
        for _ in range(8):
            x = min(max(center + (random.random() - 0.5) * 2 * spread, 20), x_max)
            if all(abs(o["x"] - x) >= gap and abs(o["tx"] - x) >= gap for o in others):
                return x
        return min(max(center, 20), x_max)

    def _yield_space(self, c, others, x_max):
        """止まっている子どうしが重なっていたら、ID が大きい方だけが一度だけ横へよける(押し合いにしない)。"""
        gap = self._gap()
        o = next((o for o in others if abs(o["x"] - c["x"]) < gap and abs(o["x"] - o["tx"]) < 2
                  and c["sess"]["id"] > o["sess"]["id"]), None)
        if o is None:
            return False
        side = (1 if c["x"] < self.width() / 2 else -1) if c["x"] == o["x"] else (1 if c["x"] > o["x"] else -1)
        x = o["x"] + side * (gap + 4)
        if x < 20 or x > x_max:
            x = o["x"] - side * (gap + 4)          # 壁ならもう片方へ
        if x < 20 or x > x_max:
            return False
        if any(p is not o and abs(p["x"] - x) < gap for p in others):
            return False                           # 行った先も混んでたらあきらめる
        c["tx"] = x
        return True

    # ── アニメ ──
    def step(self):
        import random
        self.t += 0.033
        ms = self.t * 1000
        # 「おやすみ」を流しきった子(リストから消えた冬眠組)を片付ける
        for sid in [k for k, c in self.critters.items() if c.get("dozing") and ms >= c.get("doze_until", 0)]:
            del self.critters[sid]
        # 縄張り制: 画面幅を頭数で等分し、各自が自分のスロット内をうろつく
        # (押し合い方式は相互に目標を書き換え合ってプルプル震えるのでやめた)
        walkers = [c for c in self.critters.values() if not self._is_shell(c)]
        if walkers:
            span = max(1.0, self.width() - CW * CSC - 40 - self.keeper.width())
            n = len(walkers)
            for idx, c in enumerate(sorted(walkers, key=lambda c: c["x"])):
                c["slot"] = 20 + span * (idx + 0.5) / n
                c["slot_half"] = max(30.0, span / n / 2 - 10)
        bx0, bx1, _ = self.c3.body
        body_w = bx1 - bx0
        for c in walkers:
            s = c["sess"]
            c["phase"] += 0.016
            mate = self.critters.get(c.get("mate") or "")
            whale = s.get("species") == "whale"
            o = c.get("once")
            blocking = bool(not whale and o and o["block"] and ms < o["end"])
            c["near"] = False
            asking = bool(s.get("alive") and s.get("proc_status") == "waiting")   # 許可/入力ダイアログ待ち
            # パーソナルスペース: 更新係のイーゼルの手前 24px が右の壁。入り込んでいたら仕事中でも外へ出る
            x_max = self._personal_wall()
            others = [o for o in walkers if o is not c and o.get("mate") != s["id"]
                      and c.get("mate") != o["sess"]["id"]]
            if not blocking and not c.get("dozing") and c["x"] > x_max + 1:
                c["tx"] = x_max - 6       # 止まりしろ(2px手前で止まる)ぶん奥まで入れる
            elif (s["state"] == "working" or blocking or asking or s["state"] in SHELL_STATES
                    or c.get("dozing")):
                c["tx"] = c["x"]  # 執筆中は机から動かない(が、子の更新は下で続ける)
                if not blocking and not c.get("dozing"):
                    self._yield_space(c, others, x_max)
            elif mate:
                # 会話中: 相手のそばへ寄って向かい合う(縄張りより優先)
                D = (SW * SCALE + 6) if whale else (body_w * CSC + 10)
                if abs(c["x"] - mate["x"]) > D + 8:
                    c["tx"] = mate["x"] + (-D if c["x"] < mate["x"] else D)
                else:
                    c["tx"] = c["x"]
                    c["near"] = True
                    c["dir"] = 1 if mate["x"] >= c["x"] else -1
            else:
                if abs(c["x"] - c["slot"]) > c["slot_half"]:
                    # 縄張りの外に居る=中へ帰る(一度だけ設定→着くまで歩く。毎フレーム再設定しない)
                    if abs(c["tx"] - c["slot"]) > c["slot_half"]:
                        c["tx"] = self._free_spot(others, c["slot"], 20, x_max)
                elif abs(c["x"] - c["tx"]) < 2:
                    if not self._yield_space(c, others, x_max) and random.random() < 0.004:
                        c["tx"] = self._free_spot(others, c["slot"], 0.8 * c["slot_half"], x_max)
            c["tx"] = min(max(c["tx"], 20), max(20, x_max))
            moving = abs(c["x"] - c["tx"]) >= 2
            if not whale and not blocking:
                # 止まる→歩き出す で turnS、歩き→止まる で turnF を1回だけ挟む
                if moving and not c.get("was_moving"):
                    self._once(c, "turnS", False)
                elif not moving and c.get("was_moving") and not c["near"]:
                    self._once(c, "turnF", False)
            c["was_moving"] = c["moving"] = moving
            if moving:
                c["dir"] = 1 if c["tx"] > c["x"] else -1
                o = c.get("once")
                hold = (not whale and o and o["key"] == "turnS"
                        and ms < o["t0"] + self.c3.turn_hold)
                if not hold:
                    c["x"] += c["dir"] * 0.35
            # 子エージェント(中心座標で持つ。旧実装はworking親でcontinueして一切表示されないバグだった)
            d = c["dir"] or 1
            pw = body_w * CSC if not whale else SW * SCALE
            step = body_w * SUBCSC + 6
            for k, sub in enumerate(s.get("subagents", [])):
                target = self._cx(c) - d * (pw / 2 + 6 + (k + 0.5) * step)
                ch = c["subs"].setdefault(sub["id"], {"x": target - d * 8, "dir": d,
                                                      "seed": random.random() * 5000, "pop": self.t})
                dx = target - ch["x"]
                ch["x"] += dx * 0.05
                ch["walking"] = abs(dx) > 1.5
                if ch["walking"]:
                    ch["dir"] = 1 if dx > 0 else -1
            live = {x["id"] for x in s.get("subagents", [])}
            for sid in list(c["subs"]):
                if sid not in live:
                    del c["subs"][sid]
        self.update()

    # ── 描画 ──
    def paintEvent(self, ev):
        import math
        p = QPainter(self)
        p.setRenderHint(QPainter.SmoothPixmapTransform, False)
        # 貝殻ゾーン(表示中のみ底1段)。歩く床はその分せり上がる
        shell_sc = SUBSCALE + 1
        shells = [c for c in self.critters.values() if self._is_shell(c)]
        shell_zone = (SH * shell_sc + 4) if shells else 0
        floor = self.height() - SH * SCALE - 34 - shell_zone
        shell_row_w = len(shells) * (SW * shell_sc + 10) - 10 if shells else 0
        shell_x0 = max(8, (self.width() - shell_row_w) // 2)  # センター寄せ
        shell_bubbles = []
        for k, c in enumerate(sorted(shells, key=lambda c: c["sess"]["age"])):
            sx = shell_x0 + k * (SW * shell_sc + 10)
            sy = self.height() - SH * shell_sc - 2
            skey = c["sess"]["state"]
            if c["sess"].get("species") == "whale":
                skey = "w_" + skey  # クジラ版冬眠(w_sleep/w_buried/w_clam=島)
            p.drawPixmap(sx, sy, self.spr[skey])
            c["hit"] = (sx, sy, SW * shell_sc, SH * shell_sc)
            if c["sess"]["state"] == "sleep":
                p.setFont(self.font_label)
                p.setPen(QColor("#9a9ab8"))
                p.drawText(sx + SW * shell_sc - 4, sy - 2, "z" * (int(self.t) % 3 + 1))
            if c["bubble_until"] > self.t and c["bubble"]:
                # 貝殻は列に並んだ位置(sx)が本当の居場所。c["x"] は眠る前に歩いてた所なので使わない。
                # 上の段の住人に隠れないよう、描くのは住人のあと(shell_bubbles)
                shell_bubbles.append((c, sy, sx + SW * shell_sc / 2, SW * shell_sc / 2))
        # 働いてる子(オレンジラベル)を後に描く=手前に来る。灰色は奥
        ordered = sorted((c for c in self.critters.values() if c not in shells),
                         key=lambda c: c["sess"]["state"] == "working")
        foot = floor + 12 * SCALE        # 足の先の高さ(旧16×14の足の位置・クジラ/更新係と共通)
        ms = self.t * 1000
        for i, c in enumerate(ordered):
            s = c["sess"]
            working = s["state"] == "working"
            stuck = bool(s.get("alive") and s.get("proc_status") == "busy" and s.get("age", 0) > 300)
            asking = bool(s.get("alive") and s.get("proc_status") == "waiting")
            if s.get("species") == "whale":
                y = floor
                # dsh組=クジラ。常駐は正面、横移動中だけ横向き(原画は左向き→右歩きはミラー)
                walking = (not working) and abs(c["x"] - c["tx"]) >= 2
                if walking:
                    key = "w_side_blink" if int(self.t * 8) % 30 == 0 else "w_side"
                    pm = self.spr[key] if c["dir"] < 0 else self.mirror[key]
                else:
                    if working:
                        wc = int(self.t * 2.5 + c["phase"] * 10) % 22
                        if wc >= 20:
                            key = "w_blink" if wc == 21 else "w_idle"  # 潮を止めて一息
                        else:
                            key = "w_writeA" if int(self.t * 3.5) % 2 else "w_writeB"
                    else:
                        key = "w_blink" if int(self.t * 8) % 30 == 0 else "w_idle"
                    pm = self.spr[key]
                p.drawPixmap(int(c["x"]), y, pm)
                c["top"] = y
                c["hit"] = (c["x"] - 6, y - 14, SW * SCALE + 12, SH * SCALE + 30)
            else:
                # 新Clawd: 歩き/会話=水平3/4(side)、止まってるあいだ=正面(front)。上ほど優先
                o = c.get("once")
                view, mir, loop = "front", False, True
                if o and ms < o["end"]:
                    key, el, loop = o["key"], ms - o["t0"], False
                    mir = key in ("turnF", "turnS") and c["dir"] < 0
                else:
                    if c.get("moving"):
                        key, view, mir = "walk", "side", c["dir"] < 0
                    elif c.get("near"):
                        key, view, mir = "idle", "side", c["dir"] < 0
                    elif asking:
                        key = "ask"                          # 許可待ち=「？」の札
                    elif c.get("press_until", 0) > self.t:
                        key = "press"                        # /compact を送ってから終わるまで
                    elif stuck:
                        key = "stuck"
                    elif working and s.get("tool_error"):
                        key = "wrench"                       # 直前のツールが失敗
                    elif working:
                        key = tool_anim(s)
                    elif (s.get("ctx_tokens") or 0) > 150000:
                        key = "full"
                    else:
                        key = "idle"
                    if key == "think" and c["bubble_until"] > self.t and c["bubble"]:
                        key = "idle"                         # しゃべってる間は泡を出さない(吹き出しは1つだけ)
                    if c.get("cur") != view + key:
                        c["cur"] = view + key
                        c["cur_t0"] = ms - (c.get("seed", 0) if key == "idle" else 0)
                    el = ms - c["cur_t0"]
                A = self.c3.big[view].get(key) or self.c3.big["front"]["idle"]
                p.drawPixmap(int(c["x"]), int(foot - CH * CSC), A.at(el, loop, mir))
                bx0, bx1, by0 = self.c3.body
                top = foot - (CH - by0) * CSC
                c["top"] = top
                c["hit"] = (c["x"] + bx0 * CSC - 6, top - 10, (bx1 - bx0) * CSC + 12, foot - top + 24)
            cx = self._cx(c)
            # サブエージェント(歩く=side.walk / 止まる=正面。作業中の子は鉛筆)
            for k, sub in enumerate(s.get("subagents", [])):
                ch = c["subs"].get(sub["id"])
                if not ch:
                    continue
                walking = ch.get("walking", False)
                SA = (self.c3.small["side"]["walk"] if walking else
                      self.c3.small["front"]["write" if sub["state"] == "working" else "idle"])
                born = max(0.0, 1 - (self.t - ch.get("pop", 0)) / 0.5)   # 産まれた瞬間ぴょこん
                p.drawPixmap(int(ch["x"] - CW * SUBCSC / 2), int(foot - CH * SUBCSC - born * 10),
                             SA.at(self.t * 1000 + ch["seed"], True, walking and ch["dir"] < 0))
            # ラベル
            p.setFont(self.font_label)
            p.setPen(QColor("#ff5555" if stuck else "#ffb300" if asking else
                            "#d97757" if working else "#9a9ab8"))
            # ラベル: 幅に収まるよう「…」省略(枠クリップで頭が欠けるのを防ぐ)+2段互い違い
            fm = p.fontMetrics()
            box_w = SW * SCALE + 100
            label = fm.elidedText(s.get("title") or "", Qt.ElideRight, box_w)
            p.drawText(int(cx - box_w / 2), foot + 2 * SCALE + 2 + (14 if i % 2 else 0),
                       box_w, 14, Qt.AlignHCenter, label)
            # ツール実況(既定OFF=持ち物で分かる。右クリックで切替)
            if self.tool_talk and working and s.get("last_tool") and c["bubble_until"] <= self.t:
                p.setPen(QColor("#9a9ab8"))
                p.drawText(int(cx - 62), int(c["top"]) - 16, 124, 14, Qt.AlignHCenter,
                           f'{TOOL_ICON.get(s["last_tool"], "🔧")} {s["last_tool"]}')
            # セッション間会話中: そばまで来てたらペアの間にドット吹き出し(絵文字はQtで描けない)
            mate = self.critters.get(c.get("mate") or "")
            if mate and s["id"] < c["mate"] and abs(c["x"] - mate["x"]) < CW * CSC + 40:
                mx = int((cx + self._cx(mate)) / 2)
                my = int(c["top"]) - 14 - int(math.sin(self.t * 2.5) * 2)
                p.fillRect(mx - 10, my, 20, 12, QColor("#ffffff"))
                p.fillRect(mx - 2, my + 12, 4, 3, QColor("#ffffff"))
                on = int(self.t * 2) % 3  # 「…」が順に灯る
                for k in range(3):
                    p.fillRect(mx - 6 + k * 5, my + 5, 3, 3,
                               QColor("#3a3a4a" if k <= on else "#c8c8d8"))
            # 吹き出し
            if c["bubble_until"] > self.t and c["bubble"]:
                self._draw_bubble(p, c, c["top"])
        for c, sy, cx, half in shell_bubbles:
            self._draw_bubble(p, c, sy, cx=cx, half=half)
        # 右端の更新係(イーゼルつき)
        self.keeper.paint(p, floor)
        # 編集モード: 帯の輪郭+右下グリップ+サイズを可視化(CROSS HOTBAR方式)
        if self.edit_mode:
            from PySide6.QtGui import QPen
            pen = QPen(QColor("#00e5ff"), 2, Qt.DashLine)
            p.setPen(pen)
            p.drawRect(1, 1, self.width() - 2, self.height() - 2)
            p.setPen(QPen(QColor("#00e5ff"), 1))
            w, h = self.width(), self.height()
            for off in (5, 10, 15):
                p.drawLine(w - off, h - 3, w - 3, h - off)
            p.setFont(self.font_label)
            p.drawText(8, 16, f"📐 {w}x{h}  右下ドラッグ=サイズ / 中ドラッグ=移動 / 右クリックで終了")
        p.end()

    def _draw_bubble(self, p, c, y, cx=None, half=None):
        """でぃーぷしぃくちゃんと同じ吹き出し(本体は clawd3d.draw_bubble・更新係と共通)。"""
        _, _, chars, max_lines, _ = self._bubble_spec()
        # 頭の上に入る行数まで減らす(入りきらなければ最低3行で横に出す)
        fm = QFontMetrics(self.font_bubble)
        lh = fm.height() + 1
        fit = int((y - BUB_TAIL - BUB_SH - 4 - 2 * BUB_PADY) // lh)
        n = max(3, min(max_lines, fit))
        # 字数ではなく実際の幅で折り返す(全角 chars 字ぶんの幅・禁則つき)
        lines = wrap_text(plain_text(c["bubble"]), fm, fm.horizontalAdvance("あ" * chars), n)
        bx0, bx1, _ = self.c3.body
        if half is None:
            half = (bx1 - bx0) * CSC / 2 if c["sess"].get("species") != "whale" else SW * SCALE / 2
        draw_bubble(p, lines, self._cx(c) if cx is None else cx, y, half,
                    self.width(), self.height(), self.font_bubble)

    # ── 操作 ──
    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton:
            pos = e.position()
            if self.edit_mode:
                wh = self.windowHandle()
                near_r = pos.x() > self.width() - 24
                near_b = pos.y() > self.height() - 24
                if wh is not None:
                    if near_r and near_b:
                        wh.startSystemResize(Qt.BottomEdge | Qt.RightEdge)
                    elif near_r:
                        wh.startSystemResize(Qt.RightEdge)
                    elif near_b:
                        wh.startSystemResize(Qt.BottomEdge)
                    else:
                        wh.startSystemMove()
                return
            if self.keeper.contains(pos):
                self.keeper.open_panel()
                return
            for c in self.critters.values():
                hit = c.get("hit")
                if not hit:
                    continue
                hx, hy, hw, hh = hit
                if hx <= pos.x() <= hx + hw and hy <= pos.y() <= hy + hh:
                    s = c["sess"]
                    age = s["age"]
                    ago = (f"{age}秒前" if age < 90 else f"{age//60}分前" if age < 5400
                           else f"{age//3600}時間前" if age < 129600 else f"{age//86400}日前")
                    c["bubble"] = f'{s.get("title", "")} · {ago}'
                    c["bubble_until"] = self.t + 4
                    return
            wh = self.windowHandle()
            if wh is not None and wh.startSystemMove():
                return

    def contextMenuEvent(self, e):
        m = QMenu(self)
        target = self._critter_at(e.pos())
        if target is None and self.keeper.contains(e.pos()):
            self.keeper.add_menu(m)
        elif target is not None:
            s = target["sess"]
            title = (s.get("title") or s["id"][:8])[:24]
            # 各Claudeが名乗る台帳名(muu-xx)。話しかけた時の照合用に常に見せる
            agent = s.get("proc_name") or ""
            hdr = m.addAction(f"{title}  =  {agent}" if agent else title)
            hdr.setEnabled(False)
            m.addSeparator()
            whale = s.get("species") == "whale"
            if not whale:  # クジラ(dsh)はterminal/close APIの対象外(:3080のWeb UIが本体)
                term_label = ("ターミナルで開く" if s["state"] not in SHELL_STATES
                              else "復活してターミナルで開く")
                m.addAction(pix_icon("term", ICON_TERM), f"「{title}」を{term_label}",
                            lambda sess=s: self._open_terminal(sess))
            else:
                m.addAction(pix_icon("globe", ICON_GLOBE), f"「{title}」をdshで開く(:3080)",
                            lambda: os.system("xdg-open http://127.0.0.1:3080/ >/dev/null 2>&1 &"))
            m.addAction(pix_icon("pen", ICON_PEN), f"「{title}」に名前を付ける",
                        lambda sess=s: self._rename_session(sess))
            if s.get("can_say"):  # /compact注入はエサやり口(tmux)がある子だけ
                m.addAction(pix_icon("zip", ICON_ZIP), f"「{title}」をcompactする",
                            lambda sess=s: self._compact_session(sess))
            if s["state"] not in SHELL_STATES:
                if whale:  # dshにプロセスは無い→「引退」=台帳で冬眠コースへ(dsh側で動けば自動復帰)
                    m.addAction(pix_icon("skull", ICON_SKULL), f"「{title}」を引退させる",
                                lambda sid=s["id"], t=title: self._retire_whale(sid, t))
                else:
                    m.addAction(pix_icon("skull", ICON_SKULL), f"「{title}」を終了する",
                                lambda sid=s["id"], t=title: self._close_session(sid, t))
            m.addSeparator()
        m.addAction("▲ 最前面にする" if not self._on_top else "▼ 最背面に戻す",
                    self._toggle_depth)
        tool_act = m.addAction("ツール名の実況を出す", self._toggle_tool_talk)
        tool_act.setCheckable(True)
        tool_act.setChecked(self.tool_talk)
        size_menu = m.addMenu("吹き出しの大きさ")
        group = QActionGroup(size_menu)
        for key, label, *_ in BUBBLE_SIZES:
            act = size_menu.addAction(label, lambda k=key: self._set_bubble_size(k))
            act.setCheckable(True)
            act.setChecked(key == self.bubble_size)
            group.addAction(act)
        shell_act = m.addAction("貝殻(冬眠中)も出す", self._toggle_shells)
        shell_act.setCheckable(True)
        shell_act.setChecked(self.show_shells)
        edit_act = m.addAction("帯の編集モード(サイズ/位置)", self._toggle_edit)
        edit_act.setCheckable(True)
        edit_act.setChecked(self.edit_mode)
        m.addAction(pix_icon("globe", ICON_GLOBE), "Web版の水槽を開く",
                    lambda: os.system("xdg-open http://localhost:8902/ >/dev/null 2>&1 &"))
        m.addSeparator()
        m.addAction("✕ 放牧をやめる", self.close)
        m.exec(QCursor.pos())

    def _critter_at(self, pos):
        for c in self.critters.values():
            hit = c.get("hit")
            if not hit:
                continue
            hx, hy, hw, hh = hit
            if hx <= pos.x() <= hx + hw and hy <= pos.y() <= hy + hh:
                return c
        return None

    def _open_terminal(self, sess):
        try:
            req = urllib.request.Request(
                "http://localhost:8902/api/open_terminal",
                data=json.dumps({"id": sess["id"]}).encode(),
                headers={"Content-Type": "application/json"}, method="POST")
            with urllib.request.urlopen(req, timeout=25) as r:
                d = json.load(r)
            c = self.critters.get(sess["id"])
            if c is not None:
                c["bubble"] = {"attach": "タブに出た!", "focus": "ここだよ!",
                               "resume": "おはよう…!"}.get(d.get("via"), "開いた!")
                c["bubble_until"] = self.t + 4
        except urllib.error.HTTPError as ex:
            msg = ex.read().decode("utf-8", "replace")
            try:
                msg = json.loads(msg).get("error", msg)
            except ValueError:
                pass
            QMessageBox.warning(self, "ターミナルで開く", f"開けなかった:\n{msg}")
        except Exception as ex:
            QMessageBox.warning(self, "ターミナルで開く", f"サーバーに届かなかった:\n{ex}")

    def _rename_session(self, sess):
        # QInputDialogだとpip版PySide6にfcitxプラグインが無く日本語が打てない
        # (システムプラグインはQt_6.11_PRIVATE_APIのABI不一致で移植も不可)。
        # → システムQtのkdialogに外注すればIMEが確実に効く
        cur = sess.get("nick", "")
        auto = sess.get("auto_title") or sess["id"][:8]
        try:
            r = subprocess.run(
                ["kdialog", "--title", "CLAUDE GAGE — 名前を付ける",
                 "--inputbox", f"この子の名前(空欄で自動タイトルに戻す)\n自動タイトル: {auto}", cur],
                capture_output=True, text=True, timeout=300)
        except FileNotFoundError:
            name, ok = QInputDialog.getText(self, "名前を付ける",
                                            "この子の名前(日本語入力は不可かも):",
                                            QLineEdit.Normal, cur)
            if not ok:
                return
            r = None
        except subprocess.TimeoutExpired:
            return
        if r is not None:
            if r.returncode != 0:  # キャンセル
                return
            name = r.stdout.rstrip("\n")
        name = name.strip()[:40]
        try:
            req = urllib.request.Request(
                "http://localhost:8902/api/rename",
                data=json.dumps({"id": sess["id"], "name": name}).encode(),
                headers={"Content-Type": "application/json"}, method="POST")
            with urllib.request.urlopen(req, timeout=5) as r:
                json.load(r)
            sess["title"] = name or sess.get("auto_title") or sess["id"][:8]
            sess["nick"] = name
            c = self.critters.get(sess["id"])
            if c is not None:
                c["bubble"] = f"{name}になった!" if name else "名前が消えた…"
                c["bubble_until"] = self.t + 4
            self.update()
        except Exception as ex:
            QMessageBox.warning(self, "名前を付ける", f"サーバーに届かなかった:\n{ex}")

    def _compact_session(self, sess):
        title = (sess.get("title") or sess["id"][:8])[:24]
        ctx = sess.get("ctx_tokens", 0)
        ans = QMessageBox.question(
            self, "compactする",
            f"「{title}」に /compact を流し込む?\n"
            f"(いまのコンテキストは約{ctx//1000}kトークン。数分かかることがある)",
            QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
        if ans != QMessageBox.Yes:
            return
        try:
            req = urllib.request.Request(
                "http://localhost:8902/api/say",
                data=json.dumps({"id": sess["id"], "text": "/compact"}).encode(),
                headers={"Content-Type": "application/json"}, method="POST")
            with urllib.request.urlopen(req, timeout=15) as r:
                json.load(r)
            c = self.critters.get(sess["id"])
            if c is not None:
                c["bubble"] = "ぎゅ〜っ…🗜(数分かかるよ)"
                c["bubble_until"] = self.t + 6
                c["press_until"] = self.t + 600   # 終わるまでプレス機(compact_boundaryで解除)
        except urllib.error.HTTPError as ex:
            msg = ex.read().decode("utf-8", "replace")
            try:
                msg = json.loads(msg).get("error", msg)
            except ValueError:
                pass
            QMessageBox.warning(self, "compactする", f"流し込めなかった:\n{msg}")
        except Exception as ex:
            QMessageBox.warning(self, "compactする", f"サーバーに届かなかった:\n{ex}")

    def _retire_whale(self, sid, title):
        ans = QMessageBox.question(
            self, "クジラの引退",
            f"「{title}」を引退させる?\n\nその場で眠り、時が経つと苔むした島になる。\n"
            "dshでまた話しかければ自動で目を覚ます。",
            QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
        if ans != QMessageBox.Yes:
            return
        try:
            req = urllib.request.Request(
                "http://localhost:8902/api/whale_retire",
                data=json.dumps({"id": sid}).encode(),
                headers={"Content-Type": "application/json"}, method="POST")
            with urllib.request.urlopen(req, timeout=5) as r:
                json.load(r)
            c = self.critters.get(sid)
            if c is not None:
                c["bubble"] = "おやすみ…🌊"
                c["bubble_until"] = self.t + 4
        except Exception as ex:
            QMessageBox.warning(self, "クジラの引退", f"失敗した…: {ex}")

    def _close_session(self, sid, title):
        ans = QMessageBox.question(
            self, "セッション終了",
            f"「{title}」を終了する?\n\n記録は残るので、あとで貝殻から復活できる。",
            QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
        if ans != QMessageBox.Yes:
            return
        try:
            req = urllib.request.Request(
                "http://localhost:8902/api/close",
                data=json.dumps({"id": sid}).encode(),
                headers={"Content-Type": "application/json"}, method="POST")
            with urllib.request.urlopen(req, timeout=5) as r:
                json.load(r)
            c = self.critters.get(sid)
            if c is not None:
                c["bubble"] = "おやすみ…💤"
                c["bubble_until"] = self.t + 4
        except urllib.error.HTTPError as ex:
            msg = ex.read().decode("utf-8", "replace")
            try:
                msg = json.loads(msg).get("error", msg)
            except ValueError:
                pass
            QMessageBox.warning(self, "セッション終了", f"終了できなかった:\n{msg}")
        except Exception as ex:
            QMessageBox.warning(self, "セッション終了", f"サーバーに届かなかった:\n{ex}")

    def _toggle_edit(self):
        self.edit_mode = not self.edit_mode
        self.setCursor(Qt.SizeAllCursor if self.edit_mode else Qt.ArrowCursor)

    def _bubble_spec(self):
        return next(b for b in BUBBLE_SIZES if b[0] == self.bubble_size)

    def _set_bubble_size(self, key):
        self.bubble_size = key
        self.state["bubble_size"] = key
        save_state(self.state)
        self.update()

    def _toggle_tool_talk(self):
        self.tool_talk = not self.tool_talk
        self.state["tool_talk"] = self.tool_talk
        save_state(self.state)

    def _toggle_shells(self):
        self.show_shells = not self.show_shells
        if not self.show_shells:
            for sid in [k for k, c in self.critters.items()
                        if c["sess"]["state"] in SHELL_STATES]:
                del self.critters[sid]
        self.state["show_shells"] = self.show_shells
        save_state(self.state)

    def _toggle_depth(self):
        self._on_top = not self._on_top
        geo = self.geometry()
        self.setWindowFlag(Qt.WindowStaysOnTopHint, self._on_top)
        self.setWindowFlag(Qt.WindowStaysOnBottomHint, not self._on_top)
        self.setGeometry(geo)
        self.show()
        self.state["on_top"] = self._on_top
        save_state(self.state)

    def moveEvent(self, e):
        self._save_timer.start(500)

    def resizeEvent(self, e):
        self._save_timer.start(500)

    def _save_geo(self):
        self.state["pos"] = [self.x(), self.y()]
        self.state["size"] = [self.width(), self.height()]
        save_state(self.state)

    def closeEvent(self, e):
        self._save_geo()
        if self.keeper.panel is not None:
            self.keeper.panel.close()
        self.poller.requestInterruption()
        self.poller.wait(4000)
        e.accept()


if __name__ == "__main__":
    app = QApplication(sys.argv)
    app.setApplicationName("claude-gage-desktop")
    app.setDesktopFileName("claude-gage-desktop")
    g = Gage()
    g.show()
    sys.exit(app.exec())
