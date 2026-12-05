# CLAUDE GAGE：Clawd スプライト刷新 — 引き継ぎ書

Claude のデザインキャンバスで決めた新しい Clawd（体型・表情・アニメ）を、Linux で動いている CLAUDE GAGE（`index.html`）に組み込むための指示書。

## 同梱ファイル

| ファイル | 中身 |
|---|---|
| `clawd_sprites.mjs` | 生成器。箱で組んだ 3D の Clawd にポーズをつけ、遠近感なしで 28×22 マスに写して文字列にする。キャンバスと同じコード |
| `clawd_sprites.js` | 生成物。`window.CLAWD3D = {…}`。そのまま `<script>` で読める（約 300KB） |
| `clawd_sprites.json` | 同じ中身の JSON 版。サーバー側で使うならこちら |
| `clawd_sprites_preview.png` | 全アニメ・全コマの一覧（左＝正面、右＝水平 3/4 右向き）。形の確認用 |

再生成: `node clawd_sprites.mjs > clawd_sprites.js`（`--json` で JSON）。生成物は手で編集しない。

## 決まったこと

- **体型**: 胴 12×8（奥行き 8）、左右に腕 2×2、足 1×3 が 4 本（横一列）、目は縦長 1×2。丸い 2×2 の目は「びっくり」だけ。
- **マス**: 28×22。中身は下寄せで、足の先が最下行。左右は中央寄せ。
- **角度は 3 つ**
  - `side`（水平 3/4、右向き）… **歩いているとき**。左向きは各行を左右反転（いまの `ctx.scale(-1,1)` の仕組みでよい）
  - `front`（正面）… **止まっているとき**。表情・道具・状態のアニメはすべてこちら
  - `top`（見下ろし 40°/25°）… 使いどころ未定。候補は SESSION パネル上部の立ち絵。今回は組み込まなくてよい
- **振り向き**: 歩き → 止まる で `turnF`、止まる → 歩き出す で `turnS` を 1 回だけ再生してからつなぐ。

## CLAWD3D の形

```js
CLAWD3D = {
  size: { w: 28, h: 22 },
  palette: { O: '#d97757', o: '#b5603f', D: '#2a1f1b', … },   // 1 文字 = 1 色、'.' は透明
  views: {
    front: { yaw: 0,  pitch: 0, anims: { idle: [{ ms: 1400, rows: [ '....', … 22 行 ] }, …], … }, faces: { normal: rows, … } },
    side:  { yaw: 35, pitch: 0, … },
    top:   { yaw: 40, pitch: -25, … }
  },
  cards: [{ key, title, tag, trigger, desc, use: 'front' | 'side' | 'turn' }, …]  // アニメの説明
}
```

どの view にも 30 個すべてのアニメが入っている。`turnF` / `turnS` だけはコマごとに回転角が変わる特別なアニメなので、front と side で中身は同じ。

## index.html の改修

### 1. 読み込みと焼き付け

- `index.html` がどう配信されているか（`/api/status` を返すサーバーが静的ファイルも返せるか）を先に確認する。返せるなら `clawd_sprites.js` を同じ場所に置いて `<script src>`。無理なら `index.html` に埋め込む。
- いまの `bake(grid)` は 16×14 決め打ち（`SW`, `SH`）。W×H を受け取る形にして、起動時に `front` と `side` の全コマを offscreen canvas に焼く（2 view × 129 コマ、各 28×22 なので軽い）。
- 色は `CLAWD3D.palette` を使う。いまの `PAL` は冬眠 3 態と更新係がまだ使うので残す。

### 2. 大きさ・床・当たり判定

- `SW`/`SH` は歩く住人（critter）だけ 28/22 に分ける（例 `CW`, `CH`）。冬眠 3 態（`SLEEP`/`BURIED`/`CLAM`）と更新係（イーゼル・クジラ）は今回は 16×14 のまま。
- 新しい体は胴が 12 マスなので、同じ `SCALE` だと前より 1.5 倍大きく見える。`resize()` の `SCALE` 計算を調整して、見た目の大きさを前と同じくらいにする（目安 ×2/3）。
- いまのスプライトは足の下に空き 2 行があるが、新しいほうは最下行が足。`floorY` の計算と、ラベル・吹き出し・選択リングの位置を合わせ直す。
- `c.hit` は 28×22 の全体ではなく、中身のある範囲で取る。焼くときに全コマを合わせた外接矩形を求めておくとよい。
- サブエージェントの子 Clawd（`SUBSCALE`）も新しいスプライトに替える。歩くあいだは `side.walk`、止まったら `front.idle`。

### 3. アニメの再生

住人ごとに「いま流しているアニメ」を持つ。

```js
c.anim = { view: 'front', key: 'idle', t0: performance.now(), once: false, then: null };
// 経過時間からコマを選ぶ。once のアニメは最後まで行ったら then に切り替える
```

1 回だけ流すもの: `turnF`, `turnS`, `done`, `sleep`, `compact`, `press`, `commit`, `pillow`。ほかはループ。

### 4. 状態 → アニメの対応

いまのセッション情報（`s.state`, `s.last_tool`, `s.proc_status`, `s.age`, `s.compact_age`, `s.ctx_tokens`, `s.talk_to`）で決める。上にあるものほど優先。

| 条件 | アニメ（view） |
|---|---|
| 移動中（`|c.x - c.tx| >= 2`） | `walk`（side）。歩き出す直前に `turnS`、止まった直後に `turnF` |
| `talk_to` で会話中（いまの `mateId`） | 相手のほうを向いて `idle`（side） |
| `compact_age < 300` になった瞬間 | `compact` を 1 回（いまのキラキラ演出の置き換え） |
| `/compact` を送ってから終わるまで（`doCompact()` の後） | `press` |
| busy のまま 5 分無音（いまの `stuck` 判定） | `stuck`（いまの 💦 の置き換え） |
| working ＋ `last_tool` | 下の表 |
| working でツールなし | `think`。`s.age > 60` くらいなら `mug`（長考） |
| working → idle になった瞬間 | `done` を 1 回 |
| idle ＋ `ctx_tokens > 150000` | `full` |
| idle | `idle` |
| idle → sleep（冬眠）になる瞬間 | `sleep` を 1 回流してから、いまの貝殻表示へ。夜（23〜6 時）は `pillow` |

`last_tool` → アニメ:

| last_tool | アニメ |
|---|---|
| Read | `read` |
| Grep | `grep` |
| Glob | `glob` |
| Bash | `bash`（長く続くなら `timer`） |
| Edit | `edit` |
| Write | `write` |
| NotebookEdit | `notebook` |
| TodoWrite | `todo` |
| Agent / Task | `agent` |
| Skill | `skill` |
| WebFetch | `web` |
| WebSearch | `wsearch` |
| `mcp__` で始まるもの | `mcp` |
| それ以外 | `bash`（いまの 🔧 と同じ扱い） |

**サーバー側の情報が足りないもの**（今回はアニメだけ用意。判定は後回しでよい）

- `ask`（許可待ち）… 承認待ちかどうかが `/api/status` に無い
- `wrench`（エラー）… 直前のツールが失敗したかどうかが無い
- `commit`（git commit）… Bash の中身（コマンド）が無い

### 5. 既存の演出との整理

- ⚙実況（ツール名の文字）は道具のアニメと重なるので、トグルは残しつつ既定 OFF でよい。
- 💦（困り検知）は `stuck` アニメに、compact 後のキラキラ粒は `compact` アニメに置き換え。吹き出し・💬・ラベル・選択リングはそのまま。

## できあがりの確認

- どの状態でも目は縦長 1×2、足は 4 本で床に着いている（ジャンプ中を除く）。
- 左右に歩くと向きが反転し、止まると振り向いてから正面で待機する。
- `last_tool` を変えると持ち物が変わる。
- スマホ縦持ちのレイアウトで、床の位置・SESSION パネルの追従・タップの当たり判定が崩れない。
- 貝殻（冬眠 3 態）と更新係はいままでどおり表示される。

## 未決（今回はやらない）

- 見下ろし（`top`）の使い道
- 冬眠 3 態・更新係（イーゼル）・クジラの新しい体型への描き直し
- おしゃべり専用のアニメ（口ぱく・うなずき）
- 許可待ち・エラー・commit をサーバー側で判定する仕組み
