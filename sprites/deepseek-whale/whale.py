#!/usr/bin/env python3
# DeepSeekクジラ — CLAUDE GAGE仲間用 16x14文字グリッド(Clawd規格)
# 接地=y11(Clawdの足と同じ)。左向き。working=潮吹き2コマ。
from PIL import Image
import os

OUT = os.path.dirname(os.path.abspath(__file__))

PAL = {
    "B": "#4d6bfe",  # DeepSeek青(主)
    "N": "#3450d4",  # 暗青(影・尾の付け根)
    "L": "#a8c4ff",  # 腹の明
    "D": "#2a1f1b",  # 目(Clawdと共通)
    "V": "#d9f7ff",  # 潮(明)・目のハイライト
    "U": "#7fa8ff",  # 潮(減光)
    "K": "#1a1e3c",  # 目(近黒紺。D=#2a1f1bは暗背景で穴に見える=つっこみP1)
}

# ── IDLE(基本形) ──────────────────────────────
# 左向き。頭が左・尾が右上に持ち上がる。腹はy10-11で接地。
IDLE = [
    "................",  # 0
    "................",  # 1
    "................",  # 2
    "............B.B.",  # 3  尾びれV字(2つの先端)
    "............BBB.",  # 4  尾びれ付け根
    "..BBBBBBB....B..",  # 5  背中はじまり/尾柄
    ".BBBBBBBBBB.NB..",  # 6  尾柄
    ".BVBBBBBBBBNNB..",  # 7  目上段(ハイライト白)+尾の接続
    ".BKBBBBBBBBNB...",  # 8  目下段(近黒紺)
    ".BBLLLLLLBBB....",  # 9
    ".BNLLLLLLLB.....",  # 10 口(N)+腹(明)
    "..LLLLLLLL......",  # 11 接地行
    "................",  # 12
    "................",  # 13
]

def set_px(grid, pts, ch):
    g = list(grid)
    for x, y in pts:
        g[y] = g[y][:x] + ch + g[y][x+1:]
    return g

# ── FRONT(正面・常駐用。Clawdと同じ向き) ──────────
FRONT = [
    "................",  # 0
    "................",  # 1
    "................",  # 2
    "................",  # 3
    "...BBBBBBBB.....",  # 4  頭のてっぺん
    "..BBBBBBBBBB....",  # 5
    "..BBVBBBBVBB....",  # 6  目上段(ハイライト白)
    "..BBKBBBBKBB....",  # 7  目下段(近黒紺)
    ".BBBBBBBBBBBB...",  # 8  胸びれ(体色・低め)
    ".BBBLLLLLLBB.B..",  # 9  腹はじまり+尾びれ先端
    "..BLLLLLLLLBBB..",  # 10 腹+尾びれ(口は入れない=むーちゃん指定)
    "...LLLLLLLLNBB..",  # 11 接地行+足元に巻いた尾(N=体との継ぎ目)
    "................",  # 12
    "................",  # 13
]


# ── 冬眠3態(Clawd sleep/buried/clam対応。clam相当=爆睡しすぎて苔むした島) ──
PAL.update({"S": "#8a5a3b", "w": "#f0e0c0", "s": "#c9a06a",  # 砂・岩(Clawd貝殻と共通)
            "g": "#2e7d4f"})                                  # 苔・草
WHALE_SLEEP = [r.replace("V", "B") if i == 6 else (r.replace("K", "L") if i == 7 else r)
               for i, r in enumerate(FRONT)]  # 閉じ目。Zzzは表示側が出す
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


def build_frames():
    """横向き(移動用)。目=ハイライト白+近黒紺の縦2px / 閉じ目=腹色の水平線"""
    idle = list(IDLE)
    blink = set_px(set_px(idle, [(2, 7)], "B"), [(2, 8)], "L")
    # working=潮吹き2コマ(噴気孔=背中の左寄り x4)
    work_a = set_px(idle, [(4, 3), (4, 4)], "V")
    work_b = set_px(idle, [(2, 2), (6, 2), (3, 3), (5, 3)], "V")
    work_b = set_px(work_b, [(4, 4)], "U")
    return {"idle": idle, "blink": blink, "work_a": work_a, "work_b": work_b}


def build_front_frames():
    """正面(常駐用・Clawdと同じ向き)。目2つ x=4,9"""
    idle = list(FRONT)
    blink = set_px(set_px(idle, [(4, 6), (9, 6)], "B"), [(4, 7), (9, 7)], "L")
    # 潮吹き=頭頂中央 x6-7
    work_a = set_px(idle, [(6, 3), (6, 2)], "V")
    work_b = set_px(idle, [(4, 1), (8, 1), (5, 2), (7, 2)], "V")
    work_b = set_px(work_b, [(6, 3)], "U")
    return {"idle": idle, "blink": blink, "work_a": work_a, "work_b": work_b}

def render(grid, scale=10, bg=(24, 22, 38)):
    im = Image.new("RGB", (16 * scale, 14 * scale), bg)
    px = im.load()
    for y, row in enumerate(grid):
        for x, ch in enumerate(row):
            if ch in PAL:
                c = tuple(int(PAL[ch][i:i+2], 16) for i in (1, 3, 5))
                for dy in range(scale):
                    for dx in range(scale):
                        px[x*scale+dx, y*scale+dy] = c
    return im

def save_view(frames, prefix, scale=10):
    n = len(frames)
    strip = Image.new("RGB", (16*scale*n + scale*(n-1), 14*scale), (24, 22, 38))
    for i, (name, g) in enumerate(frames.items()):
        im = render(g, scale)
        im.save(f"{OUT}/{prefix}_{name}.png")
        strip.paste(im, (i * (16*scale + scale), 0))
    strip.save(f"{OUT}/{prefix}_strip.png")
    # 1x実寸ストリップ(GAGE実表示の確認用)
    one = Image.new("RGB", (16*n + (n-1)*2, 14), (24, 22, 38))
    for i, g in enumerate(frames.values()):
        one.paste(render(g, 1), (i * 18, 0))
    one.save(f"{OUT}/{prefix}_strip_1x.png")


if __name__ == "__main__":
    save_view(build_frames(), "side")
    save_view(build_front_frames(), "front")
    print("ok: side+front")
