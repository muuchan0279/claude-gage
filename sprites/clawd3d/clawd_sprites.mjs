#!/usr/bin/env node
// clawd_sprites.mjs — CLAUDE GAGE の Clawd スプライト生成器
//
// Claude のデザインキャンバス「表情とアニメ v3（3D から）」と同じコード。
// 箱で組んだ 3D の Clawd にポーズをつけ、遠近感なしで 28×22 マスに写して文字列にする。
//
// 使い方:
//   node clawd_sprites.mjs              > clawd_sprites.js    （window.CLAWD3D を定義する JS）
//   node clawd_sprites.mjs --json       > clawd_sprites.json
//
// 出力の形:
//   CLAWD3D = {
//     size: { w: 28, h: 22 },
//     palette: { O: '#d97757', ... },          // 1 文字 = 1 色。'.' は透明
//     views: {
//       front: { yaw: 0,  pitch: 0,   anims: { idle: [{ ms, rows: [22 本の 28 文字] }, ...], ... }, faces: { normal: rows, ... } },
//       side:  { yaw: 35, pitch: 0,   ... },   // 右向き。左向きは各行を左右反転して使う
//       top:   { yaw: 40, pitch: -25, ... }    // 見下ろし。使いどころは未定
//     },
//     cards: [{ key, title, tag, trigger, desc, use: 'front'|'side'|'turn' }, ...]
//   }
//   turnF / turnS（振り向き）は回転角がコマごとに変わる特別なアニメ。どの view にも入っていて、
//   front と side の中身は同じ（見下ろしなしの 35° ↔ 0°）。
//
// 足は横一列・目は縦長 1×2。目・口などの「模様」は中心 1 点を写して 1 マスに置くので、斜めでも太らない。

function lib() {
    const COL = {
      O: '#d97757', o: '#b5603f', t: '#ec9a78', u: '#8f4a30', D: '#2a1f1b', E: '#e98fa2',
      c: '#7fd4ff', Y: '#ffe066', H: '#fffaf0', q: '#5a5a7a', B: '#4d6bfe', n: '#3fbf5f',
      G: '#7d848a', K: '#1a1e3c', g: '#39ff14', L: '#a8c4ff', S: '#8a5a3b',
      M: '#ff7ab8', w: '#f0e0c0', P: '#e8b93c'
    };
    const PRIO = { D: 1, E: 1, H: 1, Y: 1, g: 1, n: 1, q: 1, c: 1, L: 1 };
    const GW = 28, GH = 22;
    const rad = (a) => a * Math.PI / 180;
    const add = (a, b) => [a[0] + b[0], a[1] + b[1], a[2] + b[2]];
    const sub = (a, b) => [a[0] - b[0], a[1] - b[1], a[2] - b[2]];
    const mul = (a, k) => [a[0] * k, a[1] * k, a[2] * k];
    const cross = (a, b) => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]];
    const rx = (t) => { const c = Math.cos(t), s = Math.sin(t); return (p) => [p[0], p[1] * c - p[2] * s, p[1] * s + p[2] * c]; };
    const ry = (t) => { const c = Math.cos(t), s = Math.sin(t); return (p) => [p[0] * c + p[2] * s, p[1], -p[0] * s + p[2] * c]; };
    const ID = (p) => p;
    const BODY = { front: 'O', back: 'O', left: 'o', right: 'o', top: 't', bottom: 'u' };
    const box = (cx, cy, cz, w, h, d, cols, pivot, rot) => {
      const P = pivot || [0, 0, 0], R = rot || ID;
      const C = typeof cols === 'string' ? { front: cols, back: cols, left: cols, right: cols, top: cols, bottom: cols } : cols;
      const spec = [
        ['front', [cx, cy, cz + d / 2], [1, 0, 0], [0, 1, 0], w, h],
        ['back', [cx, cy, cz - d / 2], [-1, 0, 0], [0, 1, 0], w, h],
        ['right', [cx + w / 2, cy, cz], [0, 0, -1], [0, 1, 0], d, h],
        ['left', [cx - w / 2, cy, cz], [0, 0, 1], [0, 1, 0], d, h],
        ['top', [cx, cy - h / 2, cz], [1, 0, 0], [0, 0, 1], w, d],
        ['bottom', [cx, cy + h / 2, cz], [1, 0, 0], [0, 0, -1], w, d]
      ];
      return spec.map(([k, c, u, v, W, H]) => {
        const o0 = sub(sub(c, mul(u, W / 2)), mul(v, H / 2));
        return { o: add(P, R(sub(o0, P))), u: R(u), v: R(v), W, H, ch: C[k] };
      });
    };

    // ── 顔（胴の正面 12×8 マスの上に置く。[列, 行, 色]）──
    const D = (pts) => pts.map(([c, r]) => [c, r, 'D']);
    const F = {
      normal: D([[3, 2], [3, 3], [8, 2], [8, 3]]),
      blink: D([[2, 3], [3, 3], [8, 3], [9, 3]]),
      lookL: D([[2, 2], [2, 3], [7, 2], [7, 3]]),
      lookR: D([[4, 2], [4, 3], [9, 2], [9, 3]]),
      lookDR: D([[4, 3], [4, 4], [9, 3], [9, 4]]),
      up: D([[3, 1], [3, 2], [8, 1], [8, 2]]),
      happy: D([[3, 2], [2, 3], [4, 3], [8, 2], [7, 3], [9, 3]]).concat([[1, 5, 'E'], [2, 5, 'E'], [9, 5, 'E'], [10, 5, 'E']]),
      sleepy: D([[2, 3], [3, 3], [4, 3], [7, 3], [8, 3], [9, 3]]),
      yawn: D([[2, 3], [3, 3], [4, 3], [7, 3], [8, 3], [9, 3], [5, 5], [6, 5], [5, 6], [6, 6]]),
      worried: D([[3, 2], [3, 3], [8, 2], [8, 3], [4, 6], [5, 5], [6, 6], [7, 5]]),
      surprised: D([[2, 2], [3, 2], [2, 3], [3, 3], [8, 2], [9, 2], [8, 3], [9, 3], [5, 5], [6, 5], [5, 6], [6, 6]]),
      focus: D([[2, 3], [3, 3], [8, 3], [9, 3], [1, 1], [2, 1], [3, 2], [10, 1], [9, 1], [8, 2]])
    };

    // ── ポーズ → 面の一覧。足は横一列（z=0）──
    const LEGX = [-4.5, -2.5, 2.5, 4.5];
    const P = (o) => Object.assign({ dx: 0, dy: 0, sw: 1, sh: 1, sd: 1, legs: [0, 0, 0, 0], len: [3, 3, 3, 3], aL: [0, 0], aR: [0, 0], face: F.normal, ex: [], bb: [] }, o || {});
    const build = (p) => {
      const X = p.dx, w = 12 * p.sw, h = 8 * p.sh, d = 8 * p.sd;
      const bottom = 4 + p.dy, top = bottom - h;
      let f = box(X, bottom - h / 2, 0, w, h, d, BODY);
      LEGX.forEach((lx, i) => {
        const len = p.len[i];
        if (len > 0) f = f.concat(box(X + lx, bottom + len / 2, 0, 1, len, 1, BODY, [X + lx, bottom, 0], rx(rad(p.legs[i]))));
      });
      const ay = top + h * 5 / 8;
      [[-1, p.aL], [1, p.aR]].forEach(([s, a]) => {
        const ax = X + s * (w / 2 + 1), y = ay + a[0];
        f = f.concat(box(ax, y, 0, 2, 2, 2, BODY, [ax, y, 0], rx(rad(a[1]))));
      });
      // 目・口・ほっぺ・小物の模様は「点」として持つ。写すときは中心を 1 マスだけ塗る（斜めでも太らない）
      const dec = [];
      // 顔は胴がふくらんでも縮んでも 1 マス間隔のまま、胴の中心と上端にそろえる（間隔がのびると寄り目・離れ目に見える）
      p.face.forEach(([c, r, ch]) => {
        const y = top + r + 0.5;
        if (y < bottom) dec.push({ p: [X + c + 0.5 - 6, y, d / 2], ch });
      });
      p.ex.forEach(([cx, cy, cz, bw, bh, bd, cols]) => {
        if (bd <= 0.1) dec.push({ p: [X + cx, cy, cz - bd / 2], ch: cols });
        else f = f.concat(box(X + cx, cy, cz, bw, bh, bd, cols));
      });
      // 画面にそのまま貼る絵（吹き出しの丸など）: 体の一点に付いて動くが、角度で形が変わらない
      const bb = p.bb.map(([ax, ay, az, ox, oy, pat, ch]) => ({ p: [X + ax, ay + p.dy, az], ox, oy, pat, ch }));
      return { faces: f, dec, bb };
    };

    // ── 写し方（遠近感なし・1マスを 3×3 点で調べる）──
    const viewFn = (yaw, pitch) => { const A = ry(rad(yaw)), B = rx(rad(pitch)); return (q) => B(A(q)); };
    const project = (faces, V) => {
      const vis = [];
      faces.forEach((Fc) => {
        const n = V(cross(Fc.u, Fc.v));
        if (n[2] <= 1e-6) return;
        const q = [V(Fc.o), V(add(Fc.o, mul(Fc.u, Fc.W))), V(add(add(Fc.o, mul(Fc.u, Fc.W)), mul(Fc.v, Fc.H))), V(add(Fc.o, mul(Fc.v, Fc.H)))];
        const xs = q.map((p) => p[0]), ys = q.map((p) => p[1]);
        vis.push({ q, n, ch: Fc.ch, x0: Math.min(...xs), x1: Math.max(...xs), y0: Math.min(...ys), y1: Math.max(...ys) });
      });
      return vis;
    };
    const inside = (q, x, y) => {
      let sgn = 0;
      for (let k = 0; k < 4; k++) {
        const p = q[k], r = q[(k + 1) % 4];
        const cr = (r[0] - p[0]) * (y - p[1]) - (r[1] - p[1]) * (x - p[0]);
        if (Math.abs(cr) < 1e-9) continue;
        const sg = cr > 0 ? 1 : -1;
        if (!sgn) sgn = sg; else if (sg !== sgn) return false;
      }
      return true;
    };
    const SS = [1 / 6, 0.5, 5 / 6];
    // 吹き出しの丸: 小 1 マス → 中 2×2 → 大 4×4 の輪
    const BB_PAT = { s: ['#'], m: ['##', '##'], l: ['.##.', '#..#', '#..#', '.##.'] };
    const raster = (model, V, M) => {
      const vis = project(model.faces, V);
      const rows = [];
      for (let j = 0; j < GH; j++) {
        let row = '';
        for (let i = 0; i < GW; i++) {
          const X0 = i + M.ox, Y0 = j + M.oy;
          const cand = vis.filter((Fc) => Fc.x1 >= X0 && Fc.x0 <= X0 + 1 && Fc.y1 >= Y0 && Fc.y0 <= Y0 + 1);
          let ch = '.';
          if (cand.length) {
            const cnt = {};
            let filled = 0;
            SS.forEach((sy) => SS.forEach((sx) => {
              const X = X0 + sx, Y = Y0 + sy;
              let best = null, bz = -1e9;
              cand.forEach((Fc) => {
                if (!inside(Fc.q, X, Y)) return;
                const p0 = Fc.q[0], z = p0[2] - (Fc.n[0] * (X - p0[0]) + Fc.n[1] * (Y - p0[1])) / Fc.n[2];
                if (z > bz) { bz = z; best = Fc.ch; }
              });
              if (best) { cnt[best] = (cnt[best] || 0) + 1; filled++; }
            }));
            let pm = 0;
            Object.keys(cnt).forEach((k) => { if (PRIO[k] && cnt[k] >= 3 && cnt[k] > pm) { pm = cnt[k]; ch = k; } });
            if (!pm && filled >= 4) {
              let m = 0;
              Object.keys(cnt).forEach((k) => { if (cnt[k] > m) { m = cnt[k]; ch = k; } });
            }
          }
          row += ch;
        }
        rows.push(row.split(''));
      }
      // 模様: 正面向きの面に貼ってあるので、その面がこちらを向いていて手前に何もなければ 1 マス置く
      const nz = V([0, 0, 1])[2];
      if (nz > 0.05) {
        model.dec.forEach((dc) => {
          const q = V(dc.p);
          const i = Math.floor(q[0] - M.ox), j = Math.floor(q[1] - M.oy);
          if (i < 0 || i >= GW || j < 0 || j >= GH) return;
          let bz = -1e9;
          vis.forEach((Fc) => {
            if (q[0] < Fc.x0 || q[0] > Fc.x1 || q[1] < Fc.y0 || q[1] > Fc.y1 || !inside(Fc.q, q[0], q[1])) return;
            const p0 = Fc.q[0], z = p0[2] - (Fc.n[0] * (q[0] - p0[0]) + Fc.n[1] * (q[1] - p0[1])) / Fc.n[2];
            if (z > bz) bz = z;
          });
          if (bz > q[2] + 0.2) return;
          rows[j][i] = dc.ch;
        });
      }
      (model.bb || []).forEach((b) => {
        const q = V(b.p);
        const i0 = Math.floor(q[0] - M.ox) + b.ox, j0 = Math.floor(q[1] - M.oy) + b.oy;
        BB_PAT[b.pat].forEach((r, dj) => r.split('').forEach((c, di) => {
          const i = i0 + di, j = j0 + dj;
          if (c === '#' && i >= 0 && i < GW && j >= 0 && j < GH) rows[j][i] = b.ch;
        }));
      });
      return rows.map((r) => r.join(''));
    };
    const mapFor = (V) => {
      const vis = project(build(P()).faces, V);
      let x0 = 1e9, x1 = -1e9, y1 = -1e9;
      vis.forEach((Fc) => { x0 = Math.min(x0, Fc.x0); x1 = Math.max(x1, Fc.x1); y1 = Math.max(y1, Fc.y1); });
      return { ox: Math.round((x0 + x1) / 2 - GW / 2), oy: Math.ceil(y1 - 0.2) - GH };
    };
    const sh = (g, px) => {
      const out = [];
      for (let y = 0; y < g.length; y++) for (let x = 0; x < g[y].length; x++) {
        const c = COL[g[y][x]];
        if (c) out.push(((x + 1) * px) + 'px ' + ((y + 1) * px) + 'px 0 0 ' + c);
      }
      return out.length ? out.join(', ') : 'none';
    };

    // ── 小物 ──
    const cube = (x, y, z, ch) => [x, y, z, 1, 1, 1, ch];
    // 考え中の吹き出し: 頭の右上の角から、小 → 中 → 大の丸がだんだん上へ（[x, y, z, 横ずれ, 縦ずれ, 形, 色]）
    const BUBBLE = (k) => [[6, -4, 4, 0, -2, 's', 'H'], [6, -4, 4, 1, -5, 'm', 'H'], [6, -4, 4, 3, -10, 'l', 'H']].slice(0, k);
    const SWEAT = (y) => [[6.6, y, 3, 1, 2, 1, 'c']];
    const SPA = [cube(-9, -6, 2, 'Y'), cube(9, -5, 2, 'Y'), cube(10, 1, 2, 'H'), cube(-10, 0, 2, 'H')];
    const SPB = [cube(-8, -8, 1, 'H'), cube(10, -7, 1, 'Y'), cube(9, 3, 3, 'Y'), cube(-10, 2, 2, 'Y')];
    const ZZ = (k) => [cube(7, -3, 0, 'q'), cube(8.5, -5, 0, 'q'), cube(10, -7, 0, 'q')].slice(0, k);
    const DUST = [cube(0, 6.5, -6, 'q'), cube(-1.5, 6.5, -8, 'q')];
    const BOOK = (k) => [[5, 0.5, 5.2, 4, 3, 1, 'B'], [4.5, 0, 5.75, 1, 1, 0.1, 'H'], [5.5, 0, 5.75, 1, 1, 0.1, 'H'], [4.5, 1, 5.75, 1, 1, 0.1, 'H'], [5.5, 1, 5.75, 1, 1, 0.1, 'H'],
      k ? [5.5, 1, 5.82, 1, 1, 0.1, 'q'] : [4.5, 0, 5.82, 1, 1, 0.1, 'q']];
    const LENS = (cx) => [[cx, -1, 5.5, 3, 3, 0.5, 'G'], [cx, -1, 5.8, 1, 1, 0.1, 'L'], [cx - 1.5, 1.2, 5.5, 1, 2, 0.5, 'S']];
    const MON = { front: 'K', back: 'G', left: 'G', right: 'G', top: 'G', bottom: 'G' };
    const TERM = (k) => [[4.5, 3, 6.5, 5, 4, 1, MON], [4.5, 6, 6.5, 1, 2, 1, 'G']].concat(
      (k ? [[3, 2], [4, 2], [5, 2], [3, 3], [4, 3]] : [[3, 2], [4, 2], [3, 3]]).map(([x, y]) => [x + 0.5, y + 0.5, 7.05, 1, 1, 0.1, 'g']),
      k ? [[5.5, 3.5, 7.05, 1, 1, 0.1, 'H']] : []);
    const GLOBE = (k) => [[5, 0, 5.5, 3, 3, 3, 'B']].concat(
      (k ? [[5, -1], [6, 0], [4, 1]] : [[4, -1], [4, 0], [5, 1]]).map(([x, y]) => [x, y, 7.05, 1, 1, 0.1, 'n']));

    // ── 追加の小物（体の右側 x>6 で持つ。模様は [x, y, 面の手前, 1, 1, 0.1, 色] の点）──
    const dec = (x, y, z, ch) => [x, y, z, 1, 1, 0.1, ch];
    const shift = (list, dx) => list.map((e) => [e[0] + dx].concat(e.slice(1)));
    const CLIP = (k) => {
      const out = [[8, -0.5, 3, 4, 5, 0.5, 'S'], dec(7.5, -2.5, 3.3, 'G'), dec(8.5, -2.5, 3.3, 'G')];
      [-1.5, -0.5, 0.5, 1.5].forEach((y, i) => {
        out.push(dec(6.5, y, 3.3, i < k ? 'g' : 'q'), dec(7.5, y, 3.3, 'H'), dec(8.5, y, 3.3, 'H'));
      });
      return out;
    };
    const FLAG = (k) => [[8.5, -2.5, 1, 1, 7, 1, 'S']].concat(k
      ? [[10, -5, 1, 2, 2, 0.5, 'M'], [11.5, -4.5, 1, 1, 2, 0.5, 'M']]
      : [[10.5, -5, 1, 3, 2, 0.5, 'M']]);
    const SCROLL = (h, text) => {
      const out = [[8.5, -0.5 - h / 2 - 0.5, 3, 4, 1, 0.8, 'S'], [8.5, -0.5 + h / 2 + 0.5, 3, 4, 1, 0.8, 'S']];
      if (h > 0) out.push([8.5, -0.5, 3, 3, h, 0.4, 'w']);
      if (text) [[7.5, -1.5], [8.5, -1.5], [9.5, -1.5], [7.5, -0.5], [8.5, -0.5], [7.5, 0.5], [9.5, 0.5]].forEach(([x, y]) => out.push(dec(x, y, 3.25, 'q')));
      return out;
    };
    const BINO = (dx, glint) => shift([[-2, -1, 5, 2, 2, 2, 'K'], [2, -1, 5, 2, 2, 2, 'K'], [0, -1, 5, 2, 1, 1, 'G'],
      dec(-1.5, -1.5, 6.05, glint ? 'H' : 'L'), dec(2.5, -1.5, 6.05, 'L')], dx);
    const MAP = (open, mark) => {
      if (!open) return [[7, 0, 3, 2, 4, 0.3, 'w']];
      const out = [[8.5, 0, 3, 5, 4, 0.3, 'w']];
      [[6.5, -1.5, 'n'], [7.5, -1.5, 'n'], [6.5, -0.5, 'n'], [8.5, -1.5, 'B'], [8.5, -0.5, 'B'], [9.5, 0.5, 'B'], [10.5, 0.5, 'n'], [10.5, 1.5, 'n'], [9.5, 1.5, 'n']]
        .forEach(([x, y, c]) => out.push(dec(x, y, 3.2, c)));
      if (mark) out.push(dec(7.5, 0.5, 3.2, 'M'));
      return out;
    };
    const PENCIL = (px, flip) => flip
      ? [[px, -3.5, 4, 1, 1, 1, 'G'], [px, -1.5, 4, 1, 3, 1, 'P'], [px, 0.5, 4, 1, 1, 1, 'E']]
      : [[px, -3.5, 4, 1, 1, 1, 'E'], [px, -1.5, 4, 1, 3, 1, 'P'], [px, 0.5, 4, 1, 1, 1, 'G']];
    const PAPER = (xs) => [[8.5, 1.5, 3, 5, 3, 0.3, 'H']].concat(xs.map((x) => dec(x, 0.5, 3.2, 'q')));
    const NOTE = (xs) => {
      const out = [[8.5, 0.5, 3, 5, 5, 0.4, 'n']];
      for (let y = -1.5; y <= 2.5; y++) {
        out.push(dec(6.5, y, 3.25, 'G'));
        for (let x = 7.5; x <= 10.5; x++) out.push(dec(x, y, 3.25, 'H'));
      }
      xs.forEach((x) => out.push(dec(x, 0.5, 3.25, 'q')));
      return out;
    };
    const PLUG = (px, spark) => [[12.5, 0.5, 1.5, 1, 4, 3, 'H'], [px, 0.5, 2, 2, 2, 1, 'G'], [px + 1.5, 0, 2, 1, 1, 0.5, 'Y']]
      .concat(spark ? [cube(12.5, -2.5, 3, 'Y'), cube(11.5, -3.5, 3, 'H'), cube(13.5, -1.5, 3, 'Y')] : []);
    const QMARK = ['###', '..#', '.##', '...', '.#.'];
    const SIGN = (dx) => {
      const out = [[8.5, -2.5, 1, 1, 5, 1, 'S'], [8.5, -8.5, 1, 5, 7, 0.5, 'H']];
      QMARK.forEach((r, j) => r.split('').forEach((c, i) => { if (c === '#') out.push(dec(7.5 + i, -10.5 + j, 1.3, 'D')); }));
      return shift(out, dx);
    };
    const STAMP = (by, mark) => {
      const out = [[10.5, 1, 2, 3, 4, 0.3, 'H'], [10.5, by, 3.5, 3, 1, 1, 'M'], [10.5, by - 1.5, 3.5, 1, 2, 1, 'S']];
      if (mark) {
        [[9.5, 0.5], [10.5, 0.5], [11.5, 0.5], [9.5, 1.5], [10.5, 1.5], [11.5, 1.5]].forEach(([x, y]) => out.push(dec(x, y, 2.2, 'M')));
        out.push(cube(12.5, -1.5, 3, 'Y'), cube(8.5, -1.5, 3, 'H'));
      }
      return out;
    };
    const WATCH = (k, sweat) => {
      const tip = [[8.5, -1.5], [9.5, -0.5], [8.5, 0.5], [7.5, -0.5]][k];
      return [[8.5, -0.5, 3, 3, 3, 1, 'H'], [8.5, -2.5, 3, 1, 1, 1, 'G'], dec(8.5, -0.5, 3.55, 'D'), dec(tip[0], tip[1], 3.55, 'D')]
        .concat(sweat ? [[-6.6, -3, 3, 1, 2, 1, 'c']] : []);
    };
    const MUG = (k) => k === 2
      ? [[3.5, 1.5, 5, 3, 3, 2, 'H'], [5.5, 1.5, 5, 1, 1, 1, 'H']]
      : [[8.5, 0.5, 3, 3, 3, 2, 'H'], [10.5, 0.5, 3, 1, 1, 1, 'H']].concat(k
        ? [cube(9.5, -2.5, 3, 'q'), cube(8.5, -3.5, 3, 'q'), cube(9.5, -4.5, 3, 'q')]
        : [cube(8.5, -2.5, 3, 'q'), cube(9.5, -3.5, 3, 'q')]);
    const WRENCH = (o) => [[8.5 + o, -2, 3, 3, 1, 1, 'G'], [7.5 + o, -3, 3, 1, 1, 1, 'G'], [9.5 + o, -3, 3, 1, 1, 1, 'G'], [8.5 + o, 0.5, 3, 1, 4, 1, 'G']];
    const PRESS = (y) => [[0, y, 0, 14, 1, 10, 'G'], [0, (y - 0.5 - 15) / 2, 0, 2, y - 0.5 + 15, 2, 'G']];
    const PILLOW_SIDE = [[9.5, 0.5, 3, 3, 4, 2, 'w']];
    const PILLOW_HUG = (dy) => [[2, 2 + dy, 5, 6, 4, 2, 'w']];
    const PILLOW_FLOOR = [[9.5, 6, 0, 5, 2, 6, 'w']];

    // ── アニメ（[ポーズ, ミリ秒]）──
    const W1 = { legs: [28, -28, 28, -28], aL: [0, 20], aR: [0, -20] };
    const W2 = { legs: [-28, 28, -28, 28], aL: [0, -20], aR: [0, 20], ex: DUST };
    const SQUAT = { dy: 1, len: [2, 2, 2, 2], face: F.happy };
    const JUMP = { dy: -3, aL: [-3, 0], aR: [-3, 0], face: F.happy };
    const LIE = { dy: 3, len: [0, 0, 0, 0], face: F.blink };
    const ANIMS = {
      idle: [[P(), 1400], [P({ face: F.blink }), 120], [P(), 800], [P({ face: F.lookL }), 600], [P(), 200], [P({ face: F.lookR }), 600], [P(), 700], [P({ face: F.blink }), 120]],
      walk: [[P(), 130], [P(W1), 150], [P(), 130], [P(W2), 150]],
      think: [[P({ face: F.up }), 400], [P({ face: F.up, bb: BUBBLE(1) }), 350], [P({ face: F.up, bb: BUBBLE(2) }), 350], [P({ face: F.up, bb: BUBBLE(3) }), 700], [P({ face: F.blink, bb: BUBBLE(3) }), 120], [P({ face: F.up, bb: BUBBLE(3) }), 400]],
      stuck: [[P({ face: F.worried, ex: SWEAT(-3) }), 160], [P({ dx: 1, face: F.worried, ex: SWEAT(-2) }), 110], [P({ face: F.worried, ex: SWEAT(-1) }), 110], [P({ dx: -1, face: F.worried, ex: SWEAT(0) }), 110], [P({ face: F.worried }), 500]],
      done: [[P(), 400], [P(SQUAT), 160], [P(JUMP), 140], [P(Object.assign({}, JUMP, { ex: SPA })), 260], [P(SQUAT), 140], [P({ face: F.happy, ex: SPB }), 800]],
      sleep: [[P(), 600], [P({ face: F.yawn }), 700], [P({ face: F.sleepy }), 700], [P({ dy: 2, len: [1, 1, 1, 1], face: F.sleepy }), 600], [P(Object.assign({}, LIE, { ex: ZZ(1) })), 700], [P(Object.assign({}, LIE, { ex: ZZ(2) })), 700], [P(Object.assign({}, LIE, { ex: ZZ(3) })), 700]],
      compact: [[P(), 400], [P({ sw: 1.2, sh: 0.7, sd: 1.1, face: F.blink }), 300], [P({ sw: 0.8, sh: 1.3, sd: 0.9 }), 140], [P({ ex: SPA }), 220], [P({ ex: SPB }), 220]],
      full: [[P({ sw: 1.15, sd: 1.15, face: F.sleepy }), 700], [P({ sw: 1.3, sd: 1.3, face: F.sleepy }), 700], [P({ sw: 1.15, sd: 1.15, face: F.sleepy }), 700], [P({ sw: 1.3, sd: 1.3, face: F.sleepy, ex: SWEAT(-3) }), 700]],
      read: [[P({ face: F.lookDR, ex: BOOK(0) }), 320], [P({ face: F.lookDR, ex: BOOK(1) }), 320]],
      grep: [[P({ face: F.lookR, ex: LENS(5) }), 300], [P({ face: F.lookDR, ex: LENS(6) }), 300]],
      bash: [[P({ face: F.focus, ex: TERM(0) }), 300], [P({ face: F.focus, ex: TERM(1) }), 300]],
      web: [[P({ face: F.lookR, ex: GLOBE(0) }), 300], [P({ face: F.lookR, ex: GLOBE(1) }), 300]],
      todo: [[P({ face: F.lookR, ex: CLIP(0) }), 400], [P({ face: F.lookR, ex: CLIP(1) }), 300], [P({ face: F.lookR, ex: CLIP(2) }), 300], [P({ face: F.lookR, ex: CLIP(3) }), 300], [P({ face: F.happy, ex: CLIP(4) }), 700]],
      agent: [[P({ face: F.happy, aR: [-2, 0], ex: FLAG(0) }), 250], [P({ face: F.happy, aR: [-2, 0], ex: FLAG(1) }), 250]],
      skill: [[P({ face: F.lookR, ex: SCROLL(0, false) }), 400], [P({ face: F.lookR, ex: SCROLL(2, false) }), 150], [P({ face: F.lookR, ex: SCROLL(4, false) }), 300], [P({ face: F.lookDR, ex: SCROLL(4, true) }), 900]],
      wsearch: [[P({ face: F.normal, aL: [-2, 0], aR: [-2, 0], ex: BINO(0, false) }), 500], [P({ dx: 1, face: F.normal, aL: [-2, 0], aR: [-2, 0], ex: BINO(0, true) }), 500], [P({ face: F.normal, aL: [-2, 0], aR: [-2, 0], ex: BINO(0, false) }), 300], [P({ dx: -1, face: F.normal, aL: [-2, 0], aR: [-2, 0], ex: BINO(0, false) }), 500]],
      glob: [[P({ face: F.lookR, ex: MAP(false) }), 400], [P({ face: F.lookDR, ex: MAP(true, false) }), 400], [P({ face: F.lookDR, ex: MAP(true, true) }), 400], [P({ face: F.lookDR, ex: MAP(true, false) }), 400]],
      edit: [[P({ face: F.focus, ex: PAPER([6.5, 7.5, 8.5, 9.5]).concat(PENCIL(9.5, true)) }), 200], [P({ face: F.focus, ex: PAPER([6.5, 7.5, 8.5]).concat(PENCIL(10.5, true), [cube(10.5, 3.5, 4, 'q')]) }), 200], [P({ face: F.focus, ex: PAPER([6.5, 7.5, 8.5]).concat(PENCIL(9.5, true), [cube(10.5, 4.5, 4, 'q'), cube(11.5, 3.5, 4, 'q')]) }), 300]],
      write: [[P({ face: F.lookDR, ex: PAPER([]).concat(PENCIL(6.5)) }), 220], [P({ face: F.lookDR, ex: PAPER([6.5]).concat(PENCIL(7.5)) }), 220], [P({ face: F.lookDR, ex: PAPER([6.5, 7.5]).concat(PENCIL(8.5)) }), 220], [P({ face: F.lookDR, ex: PAPER([6.5, 7.5, 8.5]).concat(PENCIL(9.5)) }), 220], [P({ face: F.lookDR, ex: PAPER([6.5, 7.5, 8.5, 9.5]).concat(PENCIL(10.5)) }), 500]],
      notebook: [[P({ face: F.lookDR, ex: NOTE([]).concat(PENCIL(7.5)) }), 260], [P({ face: F.lookDR, ex: NOTE([7.5]).concat(PENCIL(8.5)) }), 260], [P({ face: F.lookDR, ex: NOTE([7.5, 8.5]).concat(PENCIL(9.5)) }), 260], [P({ face: F.lookDR, ex: NOTE([7.5, 8.5, 9.5]).concat(PENCIL(10.5)) }), 500]],
      mcp: [[P({ face: F.lookR, ex: PLUG(9, false) }), 500], [P({ face: F.focus, ex: PLUG(10, false) }), 250], [P({ face: F.happy, ex: PLUG(10, true) }), 600]],
      ask: [[P({ face: F.up, aR: [-2, 0], ex: SIGN(0) }), 350], [P({ face: F.up, aR: [-2, 0], ex: SIGN(1) }), 350]],
      commit: [[P({ face: F.focus, aR: [-2, 0], ex: STAMP(-3, false) }), 400], [P({ face: F.blink, ex: STAMP(1, false) }), 140], [P({ face: F.happy, aR: [-2, 0], ex: STAMP(-3, true) }), 700]],
      timer: [[P({ face: F.focus, ex: WATCH(0) }), 250], [P({ face: F.focus, ex: WATCH(1) }), 250], [P({ face: F.focus, ex: WATCH(2) }), 250], [P({ face: F.worried, ex: WATCH(3, true) }), 400]],
      mug: [[P({ face: F.sleepy, ex: MUG(0) }), 500], [P({ face: F.sleepy, ex: MUG(1) }), 500], [P({ face: F.blink, ex: MUG(2) }), 700]],
      wrench: [[P({ face: F.worried, ex: WRENCH(0) }), 400], [P({ face: F.worried, ex: WRENCH(1) }), 120], [P({ face: F.worried, ex: WRENCH(-1) }), 120], [P({ face: F.up, ex: WRENCH(0) }), 600]],
      press: [[P({ ex: PRESS(-9) }), 400], [P({ ex: PRESS(-5) }), 150], [P({ sw: 1.2, sh: 0.7, sd: 1.1, face: F.blink, ex: PRESS(-2.1) }), 300], [P({ sw: 0.8, sh: 1.3, sd: 0.9, ex: PRESS(-9) }), 140], [P({ ex: PRESS(-9).concat(SPA) }), 220], [P({ ex: PRESS(-9).concat(SPB) }), 220]],
      pillow: [[P({ face: F.yawn, ex: PILLOW_SIDE }), 600], [P({ face: F.sleepy, ex: PILLOW_HUG(0) }), 700], [P({ dy: 2, len: [1, 1, 1, 1], face: F.sleepy, ex: PILLOW_HUG(2) }), 600], [P(Object.assign({}, LIE, { ex: PILLOW_FLOOR.concat(ZZ(1)) })), 700], [P(Object.assign({}, LIE, { ex: PILLOW_FLOOR.concat(ZZ(2)) })), 700], [P(Object.assign({}, LIE, { ex: PILLOW_FLOOR.concat(ZZ(3)) })), 700]]
    };
    // 振り向き: コマごとに回転角を変える（[回転, ポーズ, ミリ秒]）。見下ろしの角度は選んだ角度のまま
    const TURNS = {
      turnF: [[35, P(), 400], [22, P(), 90], [10, P(), 90], [0, P(), 500], [0, P({ face: F.blink }), 120], [0, P(), 500]],
      turnS: [[0, P(), 600], [10, P(), 90], [22, P(), 90], [35, P(), 250], [35, P(W1), 150], [35, P(), 130], [35, P(W2), 150], [35, P(), 300]]
    };
    // [キー, 名前, 強化/NEW, いつ出すか, 説明, 使う角度 side=水平 / front=正面 / turn=つなぎ]
    const CARDS = [
      ['idle', '待機', '強化', 'idle', 'まばたきと、ときどきキョロキョロ。', 'front'],
      ['walk', '歩く', '強化', 'idle · 移動中', '足は横一列。前後に交互に振れて、腕も少しふる。後ろ足のあとに砂ぼこり。', 'side'],
      ['turnF', '振り向く', 'NEW', '歩き → 止まる', '止まったら、少しずつ回ってこっちを向く。最後にまばたき。', 'turn'],
      ['turnS', '歩き出す', 'NEW', '止まる → 歩き', '進む方向へ向き直って、そのまま歩き出す。', 'turn'],
      ['think', '考え中', 'NEW', 'working · ツール出力待ち', '目線が上へ。頭の右上に「。o ◯」と、だんだん大きくなる丸が出る。', 'front'],
      ['stuck', '困った', '強化', 'busy · 5分以上無音', '汗が顔の横をつたって、体がぶるっ。口は波線。', 'front'],
      ['done', 'やりきった', 'NEW', 'working → idle', 'しゃがんで、両手をあげてジャンプ。着地したら ^^ とキラキラ。', 'front'],
      ['sleep', 'ねむい → おやすみ', '強化', 'idle → sleep', 'あくび → うとうと → しゃがむ → 足をたたんで寝る。Zz が上へ。このあと貝殻の列へ。', 'front'],
      ['compact', 'ぎゅっ → ぽん', '強化', 'compact 直後', '横につぶれて、縦にのびて、もとに戻ってキラキラ。', 'front'],
      ['full', 'おなかいっぱい', 'NEW', 'context 150k 超', '胴がふくらんで、ゆっくり息をする。ときどき汗。', 'front'],
      ['read', 'Read', 'NEW', 'last_tool = Read', '本を前に持って、ページの行を目で追う。正面だと本が体の前に重なる。', 'front'],
      ['grep', 'Grep', 'NEW', 'Grep / Glob', '虫めがねを左右に動かしてさがす。', 'front'],
      ['bash', 'Bash', 'NEW', 'Bash', '小さな端末の前で、文字がカタカタ増える。', 'front'],
      ['web', 'WebFetch', 'NEW', 'WebFetch', '地球儀がくるっとまわる。', 'front'],
      ['wsearch', 'WebSearch', 'NEW', 'WebSearch', '双眼鏡をかまえて、左右を見わたす。', 'front'],
      ['glob', 'Glob', 'NEW', 'Glob', '地図を広げる。目印がチカチカ。', 'front'],
      ['write', 'Write', 'NEW', 'Write', '鉛筆で紙に1マスずつ書いていく。', 'front'],
      ['edit', 'Edit', 'NEW', 'Edit', '鉛筆をさかさにして、消しゴムでゴシゴシ。消しくずがぽろっ。', 'front'],
      ['notebook', 'NotebookEdit', 'NEW', 'NotebookEdit', 'リングノートに書きこむ。', 'front'],
      ['todo', 'TodoWrite', 'NEW', 'TodoWrite', 'クリップボードの項目がひとつずつ緑になって、最後ににっこり。', 'front'],
      ['agent', 'Agent / Task', 'NEW', 'Agent · Task', '旗をふって子 Clawd を呼ぶ。', 'front'],
      ['skill', 'Skill', 'NEW', 'Skill', '巻物をくるっと開いて読む。', 'front'],
      ['mcp', 'MCP ツール', 'NEW', 'mcp__*', 'プラグをコンセントに差して、ピカッ。', 'front'],
      ['ask', '許可待ち', 'NEW', '承認を待っている', '「?」の札をかかげて左右にふる。いちばん気づいてほしい状態。', 'front'],
      ['commit', 'git commit', 'NEW', 'Bash: git commit / push', 'はんこをポン。押したあとに印とキラッ。', 'front'],
      ['timer', 'テスト・ビルド中', 'NEW', '長めの Bash', 'ストップウォッチの針がまわる。長引くと汗。', 'front'],
      ['mug', '長考', 'NEW', '考え中が長い', 'マグカップの湯気がゆらゆら。ときどきすする。', 'front'],
      ['wrench', 'エラー', 'NEW', 'ツール失敗', 'スパナをかまえて、うーんと見上げる。', 'front'],
      ['press', 'compact（プレス機）', 'NEW', 'compact 中', '上からプレス板が下りてきてぎゅっ。上がるとのびて、キラキラ。', 'front'],
      ['pillow', '夜のおやすみ', 'NEW', '夜 · 冬眠前', 'まくらを抱えて、しゃがんで、まくらで寝る。', 'front']
    ];
    const FACES = [['normal', 'ふつう'], ['blink', 'まばたき'], ['lookL', '← 見る'], ['lookR', '→ 見る'], ['up', '上を見る'], ['happy', 'にっこり'], ['sleepy', 'ねむい'], ['worried', '困った'], ['surprised', 'びっくり'], ['focus', '集中']];
    // 0 = おすすめ（カードごとに水平か正面）
    const VIEWS = [['おすすめ', null, null], ['見下ろし 40° / 25°', 40, -25], ['水平 3/4', 35, 0], ['正面', 0, 0]];
    const USE_VIEW = { side: 2, front: 3, turn: 3 };
    const USE_LABEL = { side: '水平で使う', front: '正面で使う', turn: '水平 ↔ 正面' };

    const bakeView = (vi, mirror) => {
      const [, yaw, pitch] = VIEWS[vi];
      const V = viewFn(yaw, pitch), M = mapFor(V);
      const flip = (r) => (mirror ? r.map((s) => s.split('').reverse().join('')) : r);
      const R = (p) => flip(raster(build(p), V, M));
      const pack = (frames) => ({ frames, total: frames.reduce((a, f) => a + f.ms, 0) });
      const anims = {};
      Object.keys(ANIMS).forEach((k) => {
        anims[k] = pack(ANIMS[k].map(([p, ms]) => { const rows = R(p); return { ms, rows, big: sh(rows, 6), small: sh(rows, 2) }; }));
      });
      const MT = mapFor(viewFn(35, pitch));
      Object.keys(TURNS).forEach((k) => {
        anims[k] = pack(TURNS[k].map(([y, p, ms]) => { const rows = flip(raster(build(p), viewFn(y, pitch), MT)); return { ms, rows, big: sh(rows, 6), small: sh(rows, 2) }; }));
      });
      const faces = FACES.map(([k, label]) => { const rows = R(P({ face: F[k] })); return { key: k, label, rows, s: sh(rows, 5) }; });
      return { anims, faces };
    };
    return { bakeView, CARDS, VIEWS, USE_VIEW, USE_LABEL, COL };
}

const L = lib();
const VIEW_IDS = [['front', 3], ['side', 2], ['top', 1]];
const out = {
  size: { w: 28, h: 22 },
  palette: L.COL,
  views: {},
  cards: L.CARDS.map(([key, title, tag, trigger, desc, use]) => ({ key, title, tag, trigger, desc, use }))
};
for (const [id, vi] of VIEW_IDS) {
  const [, yaw, pitch] = L.VIEWS[vi];
  const B = L.bakeView(vi, false);
  const anims = {};
  for (const k of Object.keys(B.anims)) anims[k] = B.anims[k].frames.map((f) => ({ ms: f.ms, rows: f.rows }));
  const faces = {};
  for (const f of B.faces) faces[f.key] = f.rows;
  out.views[id] = { yaw, pitch, anims, faces };
}
const json = JSON.stringify(out);
if (process.argv.includes('--json')) process.stdout.write(json + '\n');
else process.stdout.write('// 生成物: node clawd_sprites.mjs > clawd_sprites.js （手で編集しない）\nwindow.CLAWD3D = ' + json + ';\n');
