"""新Clawd(3D参照モデルを28×22に写したもの)をQtで焼いて流すための小道具。

原本=sprites/clawd3d/clawd_sprites.mjs(生成器)。ここが読むのは生成物の clawd_sprites.json。
Web版(index.html)と同じ「状態→アニメ」の決め方をPythonで持つ。
"""
import json
import os

from PySide6.QtCore import Qt
from PySide6.QtGui import QPainter, QPixmap, QColor, QTransform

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
