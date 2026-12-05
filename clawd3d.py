"""新Clawd(3D参照モデルを28×22に写したもの)をQtで焼いて流すための小道具。

原本=sprites/clawd3d/clawd_sprites.mjs(生成器)。ここが読むのは生成物の clawd_sprites.json。
Web版(index.html)と同じ「状態→アニメ」の決め方をPythonで持つ。
"""
import json
import os

from PySide6.QtCore import Qt, QRectF, QPointF
from PySide6.QtGui import QPainter, QPixmap, QColor, QTransform, QPen, QFont

HERE = os.path.dirname(os.path.abspath(__file__))
JSON = os.path.join(HERE, "sprites", "clawd3d", "clawd_sprites.json")

# 1回だけ流すもの(press は /compact 待ちのあいだループさせる)
ONCE = {"turnF", "turnS", "done", "sleep", "compact", "commit", "pillow"}
TOOL_ANIM = {"Read": "read", "Grep": "grep", "Glob": "glob", "Bash": "bash", "Edit": "edit",
             "MultiEdit": "edit", "Write": "write", "NotebookEdit": "notebook", "TodoWrite": "todo",
             "Agent": "agent", "Task": "agent", "Skill": "skill", "WebFetch": "web", "WebSearch": "wsearch"}


def tool_anim(s):
    tl = s.get("last_tool") or ""
    age = s.get("age", 0)
    if not tl:
        return "mug" if age > 60 else "think"          # ツールなし=考え中(長いと長考)
    if tl == "Bash":
        return "timer" if age > 45 else "bash"
    if tl.startswith("mcp__"):
        return "mcp"
    return TOOL_ANIM.get(tl, "bash")


class Anim:
    """1本のアニメ: frames=[(at_ms, ms, {False: pixmap, True: 左右反転})], total=ms"""
    __slots__ = ("frames", "total")

    def __init__(self, frames, total):
        self.frames, self.total = frames, total

    def at(self, el_ms, loop=True, mirror=False):
        m = (el_ms % self.total) if loop else min(max(el_ms, 0), self.total - 1)
        fr = self.frames[0]
        for f in self.frames:
            if m >= f[0]:
                fr = f
            else:
                break
        return fr[2][mirror]


class Clawd3D:
    def __init__(self, scale, sub_scale):
        with open(JSON, encoding="utf-8") as f:
            d = json.load(f)
        self.W, self.H = d["size"]["w"], d["size"]["h"]   # 最下行=足の先
        self.pal = {k: QColor(v) for k, v in d["palette"].items()}
        self.scale, self.sub_scale = scale, sub_scale
        self.big, self.small = {}, {}                      # [view][key] -> Anim
        flip = QTransform().scale(-1, 1)
        for view in ("front", "side"):
            self.big[view], self.small[view] = {}, {}
            for key, frames in d["views"][view]["anims"].items():
                for store, sc in ((self.big, scale), (self.small, sub_scale)):
                    out, acc = [], 0
                    for fr in frames:
                        pm = self._bake(fr["rows"], sc)
                        out.append((acc, fr["ms"], {False: pm, True: pm.transformed(flip)}))
                        acc += fr["ms"]
                    store[view][key] = Anim(out, acc)
        # 正面の表情(止め絵)。更新係の「全部OFF」=sleepy など
        self.faces = {k: self._bake(rows, scale) for k, rows in d["views"]["front"].get("faces", {}).items()}
        # 当たり判定・選択用の「体」の外接(待機と歩きの全コマ・左右反転ぶんも含む)
        x0, x1, y0 = self.W, 0, self.H
        for view in ("front", "side"):
            for key in ("idle", "walk"):
                for fr in d["views"][view]["anims"][key]:
                    for y, row in enumerate(fr["rows"]):
                        for x, ch in enumerate(row):
                            if ch in self.pal:
                                x0 = min(x0, x, self.W - 1 - x)
                                x1 = max(x1, x + 1, self.W - x)
                                y0 = min(y0, y)
        self.body = (x0, x1, y0)
        self.turn_hold = self.big["front"]["turnS"].frames[4][0]   # 歩き出す前に向き直るあいだは止まる

    def _bake(self, rows, sc):
        pm = QPixmap(self.W * sc, self.H * sc)
        pm.fill(Qt.transparent)
        p = QPainter(pm)
        for y, row in enumerate(rows):
            for x, ch in enumerate(row):
                col = self.pal.get(ch)
                if col is not None:
                    p.fillRect(x * sc, y * sc, sc, sc, col)
        p.end()
        return pm

    def total(self, key):
        return self.big["front"][key].total


# ── 吹き出し(でぃーぷしぃくちゃん DS-CHAN WIDGET の bubble.py と同じ見た目・GAGE用に約2/3) ──
# クリームの地+濃い茶の丸い枠+右下の影+しっぽは丸2つ(頭へ向かって小さくなる)。住人も更新係もこれを使う
BUB_CREAM, BUB_INK, BUB_SUB, BUB_SHADOW = QColor("#fffaf0"), QColor("#2a1f1b"), QColor("#5a4038"), QColor("#14161b")
BUB_BORDER, BUB_R, BUB_SH, BUB_TAIL = 2, 10, 3, 20
BUB_PADX, BUB_PADY = 11, 7


def plain_text(t):
    """吹き出し用に Markdown の記号を外す(**太字** `コード` [リンク](url) 見出しの# 箇条書きの- など)。"""
    import re
    t = re.sub(r"```.*?```", " ", str(t or ""), flags=re.S)
    t = re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", t)
    t = re.sub(r"^\s{0,3}(#{1,6}|[-*+]|\d+\.|>)\s+", "", t, flags=re.M)
    t = re.sub(r"(\*\*|__|~~|`)", "", t)
    return " ".join(t.split())


# 行の頭に来てはいけない字(禁則)。前の行のおしりへぶら下げる
NO_HEAD = set("、。，．,.・：；:;！？!?）)」』】〕〉》ー～…ぁぃぅぇぉっゃゅょゎァィゥェォッャュョヮヵヶ")


def wrap_text(text, fm, width, max_lines):
    """実際の字の幅(fm.horizontalAdvance)で width に収まるよう折り返す。行の頭に句読点などを置かない。
    max_lines を超えたら最後の行を「…」で終える。"""
    lines, cur = [], ""
    for ch in text:
        if cur and fm.horizontalAdvance(cur + ch) > width:
            if ch in NO_HEAD:                     # 禁則: はみ出してもこの行のおしりにぶら下げる
                cur += ch
                continue
            lines.append(cur)
            cur = "" if ch == " " else ch
        else:
            cur += ch
    if cur:
        lines.append(cur)
    if len(lines) > max_lines:
        last = lines[max_lines - 1]
        while last and fm.horizontalAdvance(last + "…") > width:
            last = last[:-1]
        lines = lines[:max_lines - 1] + [last + "…"]
    return lines


def bubble_font():
    f = QFont("DotGothic16")
    f.setPixelSize(12)
    return f


def draw_bubble(p, lines, cx, top, half, W, H, font=None, sub_lines=False):
    """lines を吹き出しで描く。cx=頭の中心x / top=頭のてっぺんy / half=体の半幅(横に出すとき用)。
    頭上に入れば上に、入らなければ横に出してしっぽの丸を頭へ向ける。sub_lines=2行目以降を薄い色に。"""
    p.setFont(font or bubble_font())
    fm = p.fontMetrics()
    lh = fm.height() + 1
    bw = max(fm.horizontalAdvance(l) for l in lines) + 2 * BUB_PADX
    bh = len(lines) * lh + 2 * BUB_PADY
    by = top - bh - BUB_TAIL - BUB_SH
    if by >= 2:
        # 頭上: しっぽの付け根を頭の少し左に置き、丸が右下(頭)へ下りていく
        tx = cx - 8
        bx = min(max(2, tx - 26), W - bw - BUB_SH - 2)
        tx = min(max(tx, bx + BUB_R + 4), bx + bw - BUB_R - 12)
        tail = [(QPointF(tx, by + bh + 7), 4.5), (QPointF(tx + 6, by + bh + 15), 2.8)]
    else:
        right = cx + half + 22 + bw <= W - BUB_SH - 2
        bx = cx + half + 22 if right else max(2, cx - half - 22 - bw)
        by = max(2, min(top + 6, H - bh - BUB_SH - 2))
        ty = by + bh / 2 + 4
        tail = ([(QPointF(bx - 8, ty), 4.0), (QPointF(bx - 17, ty + 4), 2.5)] if right else
                [(QPointF(bx + bw + 8, ty), 4.0), (QPointF(bx + bw + 17, ty + 4), 2.5)])
    body = QRectF(bx, by, bw, bh)
    p.save()
    p.setRenderHint(QPainter.Antialiasing, True)
    p.setPen(Qt.NoPen)
    p.setBrush(BUB_SHADOW)                                   # 影 → 本体
    p.drawRoundedRect(body.translated(BUB_SH, BUB_SH), BUB_R, BUB_R)
    p.setPen(QPen(BUB_INK, BUB_BORDER))
    p.setBrush(BUB_CREAM)
    p.drawRoundedRect(body, BUB_R, BUB_R)
    for ctr, r in tail:                                      # しっぽの丸
        p.drawEllipse(ctr, r, r)
    p.setRenderHint(QPainter.Antialiasing, False)
    p.setBrush(Qt.NoBrush)
    for i, l in enumerate(lines):
        p.setPen(BUB_SUB if (sub_lines and i) else BUB_INK)
        p.drawText(int(bx + BUB_PADX), int(by + BUB_PADY + fm.ascent() + i * lh), l)
    p.restore()
