// The cipher cracked (P.1.12, the owner: "the bookshelf that you approach to look at the books and crack the cipher do a
// better job of telling this story with animation on the pages like some harry potter type magic"; the story: "He cracks
// the cipher. It is Aklo, and tells of the Haunter woken by gazing into the stone, and of the stone's history back to dark
// Yuggoth."). Drawn over churchin.js's read view of the cipher ledger, the same picture in the same place (its rect: 92%
// of the height, 1.6 wide, centred; its gutter and edge shading), so it takes over with no jump. Then the magic, all a
// function of st.t (0..1, the page tweens it over 14 s), so any moment can be drawn again:
//   .03  the Aklo glyphs stir and glow red in the paper                                        onEvent('glow')
//   .12  they lift off it one by one, the paper left clean, and swirl over the spread
//   .30  they stream into an unseen pen, which writes English in period ink, line by line:     onEvent('ink')
//        the left page the Haunter, woken by gazing into the stone; under it the stone drawn,
//        many-faced, a red pulse in it; the right page its history back to dark Yuggoth, and
//        Yuggoth's black towers drawn under it
//   .72  a winged black shape with a three-lobed burning eye (the Haunter's silhouette, from
//        build_haunter.py's mask) bleeds out over both pages
//   .86  until the pages go dark, and then all of it                                           onEvent('dark')
// The floating glyphs shift with the pointer (about 2% of the frame, near ones more), the paper does not.
//
// createCipher(canvas, { bookImg, pages, onEvent }) -> { st, render(dt), setPointer(x, y), dispose(), ready }
//   bookImg  the spread (URL or loaded image), 1600 x 1000 (models/web/churchin/cipher_spread.webp)
//   pages    optional [[TL, TR, BR, BL] left, [..] right] in the image's pixels; measured from the picture if null
export function createCipher(canvas, opts = {}) {
  const {
    bookImg = 'models/web/churchin/cipher_spread.webp', pages = null, onEvent = () => {}, spreadH = .92,
    glyphsImg = 'models/web/churchin/cipher_glyphs.webp', maskImg = 'models/web/church2/haunter_mask_0.webp',
    maskEye = [1269, 529],               // the three-lobed eye in that mask's frame (2560 x 1440; build_haunter.py pose 0)
    fontUrl = 'fonts/cormorant-italic-400.woff2',
  } = opts;
  const ctx = canvas.getContext('2d');
  const st = { t: 0 };
  let time = 0, alive = true, lastT = 0;
  const look = { x: 0, y: 0 }, lookS = { x: 0, y: 0 };
  const ss = (x, a, b) => { const k = Math.min(1, Math.max(0, (x - a) / (b - a))); return k * k * (3 - 2 * k); };
  const cl = (x, a = 0, b = 1) => Math.min(b, Math.max(a, x));
  const rnd = (s => () => (s = (s * 16807) % 2147483647) / 2147483647)(1877);
  const IW = 1600, IH = 1000;
  // the two pages in the picture (measured on cipher_spread.webp): the text block's margins sit inside these
  const PG = pages || [[[22, 14], [790, 8], [793, 992], [26, 988]], [[808, 8], [1582, 16], [1588, 986], [806, 992]]];
  const box = q => ({ x0: Math.max(q[0][0], q[3][0]), x1: Math.min(q[1][0], q[2][0]), y0: Math.max(q[0][1], q[1][1]), y1: Math.min(q[2][1], q[3][1]) });
  const LP = box(PG[0]), RP = box(PG[1]);
  const mk = (w, h) => { const c = document.createElement('canvas'); c.width = w; c.height = h; return c; };
  const loadImg = src => (typeof src !== 'string') ? Promise.resolve(src) :
    new Promise((ok, no) => { const im = new Image(); im.decoding = 'async'; im.onload = () => ok(im); im.onerror = no; im.src = src; });

  // ------------------------------------------------------------------ what is written: the Aklo made English
  const HAND = 'CipherHand, Cormorant, Georgia, serif';
  const LEFT = { head: 'Of the Shining Trapezohedron', lines: [
    'Who looks long into the stone is shown',
    'the gulfs beyond the stars, and other worlds;',
    'and in his looking he wakes the Haunter',
    'of the Dark, the messenger of the stone,',
    'which comes to him who gazes. It will not',
    'bear the light: a single lamp keeps it off.',
    'But when the light fails, it comes,',
    'and what it takes is not returned.'] };
  const RIGHT = { head: 'and of its Coming hither', lines: [
    'It was shaped on dark Yuggoth, before ever',
    'the Old Ones came to earth, and they bore it',
    'hither. The crinoid things kept it, and the',
    'serpent-men of Valusia, and they of Lemuria.',
    'In Egypt Nephren-Ka built it a temple',
    'without windows, and his name was struck',
    'from every stone. It slept in the ruins',
    'until it was dug up and came at last',
    'to Providence, to the Starry Wisdom.'] };
  const PITCH = 51.5, FS = 34, FSH = 42;
  // the schedule of the hand: [t0, t1] for each thing written or drawn
  const S = { glow: [.03, .14], lift: [.12, .27], left: [.30, .45], stone: [.44, .53], right: [.52, .67], towers: [.65, .73],
    haunter: [.72, .88], dark: [.86, .97] };
  const items = [];                    // {kind:'text'|'path', t0, t1, ...} in the order the hand goes

  // ------------------------------------------------------------------ the pictures, as ink strokes in the page's pixels
  // the stone: a many-faced trapezohedron, a little turned, under the left page's text
  const stonePic = (() => {
    const cx = (LP.x0 + LP.x1) / 2, cy = 775, R = 130, n = 7, tilt = .32, turn = .4;
    const P3 = [];
    const top = [0, -1.25, 0], bot = [0, 1.25, 0];
    const ring = (y, off) => Array.from({ length: n }, (_, i) => { const a = (i + off) / n * Math.PI * 2 + turn; return [Math.cos(a), y, Math.sin(a)]; });
    const r1 = ring(-.28, 0), r2 = ring(.28, .5);
    const proj = p => { const y = p[1] * Math.cos(tilt) - p[2] * Math.sin(tilt), z = p[1] * Math.sin(tilt) + p[2] * Math.cos(tilt); return [cx + p[0] * R, cy + y * R, z]; };
    const T = proj(top), B = proj(bot), A = r1.map(proj), Bq = r2.map(proj);
    const segs = [];
    for (let i = 0; i < n; i++) {                                    // the kites: apex - upper ring - lower ring - next upper
      const j = (i + 1) % n;
      segs.push([T, A[i], Bq[i], A[j]]);
      segs.push([B, Bq[i], A[j]]);
    }
    const faces = [];
    for (let i = 0; i < n; i++) { const j = (i + 1) % n; faces.push({ q: [T, A[i], Bq[i], A[j]], z: (A[i][2] + Bq[i][2] + A[j][2]) / 3 });
      faces.push({ q: [B, Bq[i], A[j], Bq[j]], z: (Bq[i][2] + A[j][2] + Bq[j][2]) / 3 }); }
    return { segs: segs.map(s => s.map(p => [p[0], p[1]])), faces, cx, cy, R };
  })();
  // Yuggoth: black windowless towers terraced up from a plain of pitch, a cyclopean bridge, a dim sun low behind
  const towerPic = (() => {
    const x0 = RP.x0 + 70, x1 = RP.x1 - 60, gy = 955, segs = [], fills = [];
    const r = (s => () => (s = (s * 48271) % 2147483647) / 2147483647)(7);
    const sun = []; for (let i = 0; i <= 40; i++) { const a = Math.PI + i / 40 * Math.PI; sun.push([x0 + (x1 - x0) * .7 + Math.cos(a) * 95, gy - 150 + Math.sin(a) * 95]); }
    segs.push(sun);
    let x = x0 + 10;
    while (x < x1 - 40) {
      const w = 34 + r() * 46, h = 120 + r() * 230, tiers = 2 + Math.floor(r() * 3), pts = [[x, gy]];
      let cx = x, cw = w, y = gy;
      for (let k = 0; k < tiers; k++) {
        const th = h / tiers; y -= th;
        pts.push([cx, y]); const inset = cw * (.12 + r() * .12); cx += inset; cw -= inset * 2; pts.push([cx, y]);
      }
      pts.push([cx + cw / 2, y - 18 - r() * 30]); pts.push([cx + cw, y]);
      for (let k = tiers - 1; k >= 0; k--) { const yy = gy - h / tiers * k - h / tiers; const back = pts[1 + k * 2]; pts.push([x + w - (back[0] - x), yy]); pts.push([x + w - (back[0] - x), yy + h / tiers]); }
      pts.push([x + w, gy]);
      segs.push(pts); fills.push(pts);
      x += w + 10 + r() * 28;
    }
    const bx = x0 + (x1 - x0) * .38, bw = 210, arch = []; for (let i = 0; i <= 24; i++) { const a = Math.PI + i / 24 * Math.PI; arch.push([bx + bw / 2 + Math.cos(a) * bw / 2, gy - 40 + Math.sin(a) * 52]); }
    segs.push([[bx - 20, gy - 70], [bx + bw + 20, gy - 70]]); segs.push(arch);
    segs.push([[x0 - 20, gy], [x1 + 20, gy]]);
    for (let i = 0; i < 9; i++) { const yy = gy + 6 + i * 3.5; segs.push([[x0 + r() * 80, yy], [x1 - r() * 80, yy]]); }   // the black river's hatching
    return { segs, fills };
  })();
  const pathLen = segs => segs.reduce((s, pl) => s + pl.slice(1).reduce((a, p, i) => a + Math.hypot(p[0] - pl[i][0], p[1] - pl[i][1]), 0), 0);

  // ------------------------------------------------------------------ prepared canvases
  let book, paperPatch, inkRed, inkGlow, textInk, textHot, glyphSprites = [], halo, haunter, PART = [];
  const prep = async () => {
    const [bk, gl, mk_] = await Promise.all([loadImg(bookImg), loadImg(glyphsImg), loadImg(maskImg).catch(() => null)]);
    try { const ff = new FontFace('CipherHand', `url(${fontUrl})`, { style: 'normal' }); await ff.load(); document.fonts.add(ff); } catch (e) { /* the fallback serif */ }
    book = mk(IW, IH); book.getContext('2d').drawImage(bk, 0, 0, IW, IH);
    const bd = book.getContext('2d').getImageData(0, 0, IW, IH).data;
    // the paper under the ink: the page's lightest tone round each point (a max filter at 1/10 size), smoothed back up
    const sw = 160, sh = 100, sm = mk(sw, sh), smx = sm.getContext('2d');
    smx.drawImage(book, 0, 0, sw, sh);
    let d = smx.getImageData(0, 0, sw, sh);
    for (let it = 0; it < 2; it++) {
      const o = new Uint8ClampedArray(d.data);
      for (let y = 0; y < sh; y++) for (let x = 0; x < sw; x++) {
        let best = 0, bi = 0;
        for (let dy = -1; dy <= 1; dy++) for (let dx = -1; dx <= 1; dx++) {
          const xx = Math.min(sw - 1, Math.max(0, x + dx)), yy = Math.min(sh - 1, Math.max(0, y + dy)), i = (yy * sw + xx) * 4, l = d.data[i] + d.data[i + 1] + d.data[i + 2];
          if (l > best) { best = l; bi = i; }
        }
        const i = (y * sw + x) * 4; o[i] = d.data[bi]; o[i + 1] = d.data[bi + 1]; o[i + 2] = d.data[bi + 2];
      }
      d = new ImageData(o, sw, sh);
    }
    smx.putImageData(d, 0, 0);
    const paper = mk(IW, IH), px = paper.getContext('2d'); px.imageSmoothingQuality = 'high'; px.drawImage(sm, 0, 0, IW, IH);
    const pd = px.getImageData(0, 0, IW, IH).data;
    // the ink: where the page is darker than its paper; strong strokes (the glyphs) wholly, the faint ruling hardly
    const pp = px.createImageData(IW, IH), ir = px.createImageData(IW, IH);
    const inkPts = [];
    for (let i = 0, n = IW * IH; i < n; i++) {
      const j = i * 4, lb = bd[j] + bd[j + 1] + bd[j + 2], lp = pd[j] + pd[j + 1] + pd[j + 2] + 1;
      const xi = i % IW, yi = (i / IW) | 0;
      const inPage = (xi > LP.x0 + 34 && xi < LP.x1 - 30 && yi > LP.y0 + 30 && yi < LP.y1 - 36) || (xi > RP.x0 + 30 && xi < RP.x1 - 34 && yi > RP.y0 + 30 && yi < RP.y1 - 36);
      const dark = (lp - lb) / lp, a = inPage ? cl((dark - .16) / .22) : 0;     // the script only, not the worn edges and stains
      pp.data[j] = pd[j]; pp.data[j + 1] = pd[j + 1]; pp.data[j + 2] = pd[j + 2]; pp.data[j + 3] = a * 255;
      ir.data[j] = 255; ir.data[j + 1] = 70; ir.data[j + 2] = 30; ir.data[j + 3] = a * 255;
      if (a > .8 && (i % 7) === 0) inkPts.push(i);
    }
    paperPatch = mk(IW, IH); paperPatch.getContext('2d').putImageData(pp, 0, 0);
    inkRed = mk(IW, IH); inkRed.getContext('2d').putImageData(ir, 0, 0);
    inkGlow = mk(IW / 8, IH / 8); { const g = inkGlow.getContext('2d'); g.imageSmoothingQuality = 'high'; g.drawImage(inkRed, 0, 0, IW / 8, IH / 8); }
    // the glyphs that lift: 64 sprites of the script, red, and one soft halo
    const gs = gl.width / 8;
    for (let k = 0; k < 64; k++) {
      const c = mk(72, 72), g = c.getContext('2d');
      g.drawImage(gl, (k % 8) * gs, Math.floor(k / 8) * gs, gs, gs, 0, 0, 72, 72);
      g.globalCompositeOperation = 'source-in'; g.fillStyle = '#ff5a2a'; g.fillRect(0, 0, 72, 72);
      glyphSprites.push(c);
    }
    halo = mk(64, 64); { const g = halo.getContext('2d'), rg = g.createRadialGradient(32, 32, 0, 32, 32, 32);
      rg.addColorStop(0, 'rgba(255,140,70,.9)'); rg.addColorStop(.35, 'rgba(255,70,20,.35)'); rg.addColorStop(1, 'rgba(255,40,0,0)'); g.fillStyle = rg; g.fillRect(0, 0, 64, 64); }
    // the English, set once: dark iron-gall ink, and the same red-gold for the wet stroke behind the pen
    textInk = mk(IW, IH); textHot = mk(IW, IH);
    const layout = (pg, txt, t0, t1) => {
      const g = textInk.getContext('2d'), h = textHot.getContext('2d');
      const all = [];
      const set = (s, x, y, size, centre) => {
        for (const c of [g, h]) { c.font = `italic 400 ${size}px ${HAND}`; c.textBaseline = 'alphabetic'; }
        const w = g.measureText(s).width, xx = centre ? x - w / 2 : x;
        g.fillStyle = 'rgba(30,17,10,.96)'; g.fillText(s, xx, y);
        h.fillStyle = 'rgba(255,150,60,1)'; h.fillText(s, xx, y);
        all.push({ x0: xx, x1: xx + w, y, top: y - size * .95, bot: y + size * .38, size });
      };
      set(txt.head, (pg.x0 + pg.x1) / 2, 96, FSH, true);
      txt.lines.forEach((s, i) => set(s, pg.x0 + 58, 160 + i * PITCH, FS, false));
      const tot = all.reduce((s, l) => s + (l.x1 - l.x0) + 90, 0);
      let a = t0;
      for (const l of all) { const dt = (t1 - t0) * ((l.x1 - l.x0) + 90) / tot; items.push({ kind: 'text', t0: a, t1: a + dt * .86, l }); a += dt; }
    };
    layout(LP, LEFT, S.left[0], S.left[1]);
    items.push({ kind: 'path', t0: S.stone[0], t1: S.stone[1], segs: stonePic.segs, len: pathLen(stonePic.segs) });
    layout(RP, RIGHT, S.right[0], S.right[1]);
    items.push({ kind: 'path', t0: S.towers[0], t1: S.towers[1], segs: towerPic.segs, len: pathLen(towerPic.segs) });
    // the Haunter: its silhouette (white in the mask) as ink, the part above the pillar, its eye where the render has it
    if (mk_) {
      const W2 = mk_.width, H2 = mk_.height, cut = Math.round(H2 * .9);
      const c = mk(W2, cut), g = c.getContext('2d'); g.drawImage(mk_, 0, 0);
      const md = g.getImageData(0, 0, W2, cut);
      let x0 = W2, x1 = 0, y0 = cut, y1 = 0;
      for (let y = 0; y < cut; y++) for (let x = 0; x < W2; x++) {
        // (the owner: "why the fuck is the bottom of it faded out cut off") the whole figure down to where it stands, and below
        // that it runs off in drips of ink of every length, never a straight edge
        const drip = H2 * (.015 + .07 * Math.abs(Math.sin(x * .021 + 1.3) * Math.sin(x * .0077))), foot = H2 * .8;
        const j = (y * W2 + x) * 4, a = md.data[j] * cl((foot + drip - y) / (H2 * .006));
        md.data[j] = 14; md.data[j + 1] = 8; md.data[j + 2] = 6; md.data[j + 3] = a;
        if (a > 40) { if (x < x0) x0 = x; if (x > x1) x1 = x; if (y < y0) y0 = y; if (y > y1) y1 = y; }
      }
      g.putImageData(md, 0, 0);
      haunter = { c, x0, y0, w: x1 - x0, h: y1 - y0, eye: [W2 * maskEye[0] / 2560 - x0, H2 * maskEye[1] / 1440 - y0] };
    }
    // the lifting glyphs: one for every few strokes of the script, from where the ink is
    const N = 280;
    for (let k = 0; k < N; k++) {
      const i = inkPts[Math.floor(rnd() * inkPts.length)], ox = i % IW, oy = Math.floor(i / IW);
      PART.push({ ox, oy, g: Math.floor(rnd() * 64), L: S.lift[0] + (S.lift[1] - S.lift[0] - .05) * (.55 * ox / IW + .45 * rnd()),
        r: 230 + rnd() * 300, w: (rnd() < .5 ? 1 : -1) * 0, ph: rnd() * Math.PI * 2, sz: 22 + rnd() * 22, depth: .4 + rnd() * .9,
        A: S.left[0] + (S.towers[1] - S.left[0]) * (k + rnd() * .5) / N, fl: rnd() * 6 });
    }
  };
  const ready = prep();

  // ------------------------------------------------------------------ where the pen is at a moment
  const pathAt = (segs, len, p) => {
    let want = len * p;
    for (const pl of segs) for (let i = 1; i < pl.length; i++) {
      const a = pl[i - 1], b = pl[i], L = Math.hypot(b[0] - a[0], b[1] - a[1]);
      if (want <= L) return [a[0] + (b[0] - a[0]) * want / Math.max(L, 1e-6), a[1] + (b[1] - a[1]) * want / Math.max(L, 1e-6)];
      want -= L;
    }
    const pl = segs[segs.length - 1]; return pl[pl.length - 1];
  };
  const nibAt = t => {
    let last = items[0];
    for (const it of items) {
      if (t < it.t0) return headOf(last, 1);
      last = it;
      if (t <= it.t1) return headOf(it, (t - it.t0) / (it.t1 - it.t0));
    }
    return headOf(last, 1);
  };
  const headOf = (it, p) => it.kind === 'text' ? [it.l.x0 + (it.l.x1 - it.l.x0) * cl(p), it.l.y - it.l.size * .35 + Math.sin(p * 40) * 3] : pathAt(it.segs, it.len, cl(p));

  // ------------------------------------------------------------------ drawing
  let W = 1, H = 1, dpr = 1;
  const fit = () => {
    dpr = Math.min(2, window.devicePixelRatio || 1);
    const w = canvas.clientWidth || innerWidth, h = canvas.clientHeight || innerHeight;
    if (w !== W || h !== H || canvas.width !== Math.round(w * dpr)) { W = w; H = h; canvas.width = Math.round(w * dpr); canvas.height = Math.round(h * dpr); }
  };
  // churchin's read view: the spread 92% of the height, 1.6 wide (to 96% of the width), centred, the picture stretched to it
  const rect = () => { const asp = W / H, h = spreadH, w = Math.min(.96, h * 1.6 / asp); const rw = w * W, rh = h * H; return { x0: (W - rw) / 2, y0: (H - rh) / 2, sx: rw / IW, sy: rh / IH, rw, rh }; };
  const toPage = R => ctx.setTransform(dpr * R.sx, 0, 0, dpr * R.sy, dpr * R.x0, dpr * R.y0);
  const strokePart = (segs, len, p, wdt, col) => {
    let want = len * p;
    ctx.strokeStyle = col; ctx.lineWidth = wdt; ctx.lineCap = 'round'; ctx.lineJoin = 'round';
    ctx.beginPath();
    for (const pl of segs) {
      if (want <= 0) break;
      ctx.moveTo(pl[0][0], pl[0][1]);
      for (let i = 1; i < pl.length; i++) {
        const a = pl[i - 1], b = pl[i], L = Math.hypot(b[0] - a[0], b[1] - a[1]);
        if (want >= L) { ctx.lineTo(b[0], b[1]); want -= L; } else { const f = want / L; ctx.lineTo(a[0] + (b[0] - a[0]) * f, a[1] + (b[1] - a[1]) * f); want = 0; break; }
      }
    }
    ctx.stroke();
  };
  const fired = new Set();
  const fire = (name, at, t) => { if (t >= at && lastT < at && !fired.has(name)) { fired.add(name); onEvent(name); } if (t < at) fired.delete(name); };

  const render = (dt = 1 / 60) => {
    if (!alive || !book) return;
    time += dt;
    fit();
    const t = cl(st.t);
    fire('glow', S.glow[0] + .01, t); fire('ink', S.left[0], t); fire('dark', S.dark[0] + .01, t);
    lastT = t;
    lookS.x += (look.x - lookS.x) * (1 - Math.exp(-dt * 4)); lookS.y += (look.y - lookS.y) * (1 - Math.exp(-dt * 4));
    ctx.setTransform(1, 0, 0, 1, 0, 0); ctx.clearRect(0, 0, canvas.width, canvas.height);
    const R = rect();
    const fadeIn = ss(t, 0, .025);
    // the page, as churchin has it
    toPage(R);
    ctx.globalAlpha = fadeIn; ctx.globalCompositeOperation = 'source-over';
    ctx.drawImage(book, 0, 0);
    // the glyphs stirring: the ink breathing red, shivering in place
    const glow = ss(t, S.glow[0], S.glow[1]) * (1 - ss(t, S.lift[0] + .04, S.lift[1]));
    const erase = ss(t, S.lift[0], S.lift[1] - .02);
    if (erase > 0) { ctx.globalAlpha = fadeIn * erase; ctx.drawImage(paperPatch, 0, 0); }
    if (glow > 0) {
      const beat = .65 + .35 * Math.sin(time * 5.2);
      ctx.globalAlpha = fadeIn * glow * .85 * (1 - erase);
      ctx.drawImage(inkRed, Math.sin(time * 9.1) * 1.4 * glow, Math.cos(time * 7.3) * 1.1 * glow);
      ctx.globalCompositeOperation = 'lighter';
      ctx.globalAlpha = fadeIn * glow * beat * .45;
      ctx.drawImage(inkGlow, 0, 0, IW, IH);
      ctx.globalCompositeOperation = 'source-over';
    }
    // the written English: whole lines, the line under the pen up to the pen, the wet ink behind it still hot
    let nib = null;
    for (const it of items) {
      if (t < it.t0) continue;
      const p = cl((t - it.t0) / (it.t1 - it.t0));
      if (it.kind === 'text') {
        const l = it.l, x = l.x0 + (l.x1 - l.x0) * p + (p < 1 ? 0 : 40), top = l.top - 6, hh = l.bot - l.top + 12, x0 = l.x0 - 30;
        ctx.globalAlpha = fadeIn; ctx.drawImage(textInk, x0, top, Math.max(1, x - x0), hh, x0, top, Math.max(1, x - x0), hh);
        const hot = 1 - ss(t, it.t1, it.t1 + .05);
        if (hot > 0) for (let k = 0; k < 5; k++) {
          const a = Math.max(x0, x - 34 * (k + 1)), b = x - 34 * k;
          if (b <= a) continue;
          ctx.globalAlpha = fadeIn * hot * (.75 - k * .14); ctx.drawImage(textHot, a, top, b - a, hh, a, top, b - a, hh);
        }
        if (p < 1) nib = headOf(it, p);
      } else {
        const fillK = it.segs === towerPic.segs ? ss(t, it.t1 - .01, it.t1 + .04) : 0;
        if (fillK > 0) {
          ctx.globalAlpha = fadeIn * fillK * .9; ctx.fillStyle = 'rgb(28,18,12)';
          for (const f of towerPic.fills) { ctx.beginPath(); ctx.moveTo(f[0][0], f[0][1]); for (const q of f) ctx.lineTo(q[0], q[1]); ctx.closePath(); ctx.fill(); }
        }
        ctx.globalAlpha = fadeIn;
        strokePart(it.segs, it.len, p, 2.6, 'rgba(40,24,15,.92)');
        ctx.save(); ctx.translate(.8, .6); ctx.globalAlpha = fadeIn * .4; strokePart(it.segs, it.len, p, 1.2, 'rgba(40,24,15,.8)'); ctx.restore();
        if (p < 1) nib = headOf(it, p);
      }
    }
    // the stone's red pulse, once it is drawn: the faces lit from inside, the far ones dimmer, on a slow heartbeat
    const sk = ss(t, S.stone[1] - .01, S.stone[1] + .03) * (1 - ss(t, S.haunter[0] + .06, S.haunter[1]));
    if (sk > 0) {
      const ph = (time * .9) % 1, beat = Math.exp(-ph * 9) + .6 * Math.exp(-Math.max(0, ph - .16) * 11) * (ph > .16 ? 1 : 0);
      ctx.globalCompositeOperation = 'source-over';
      for (const f of stonePic.faces) {
        ctx.globalAlpha = fadeIn * sk * (.18 + .5 * beat) * (f.z > 0 ? .45 : 1);
        ctx.fillStyle = 'rgb(190,20,10)'; ctx.beginPath(); ctx.moveTo(f.q[0][0], f.q[0][1]); for (const q of f.q) ctx.lineTo(q[0], q[1]); ctx.closePath(); ctx.fill();
      }
      ctx.globalCompositeOperation = 'lighter'; ctx.globalAlpha = fadeIn * sk * (.25 + .55 * beat);
      ctx.drawImage(halo, stonePic.cx - stonePic.R * 1.6, stonePic.cy - stonePic.R * 1.6, stonePic.R * 3.2, stonePic.R * 3.2);
      ctx.globalCompositeOperation = 'source-over';
    }
    // the Haunter bleeding out over both pages, its eye burning, until the pages are dark
    const hk = ss(t, S.haunter[0], S.haunter[1]);
    if (hk > 0 && haunter) {
      const sc = (.28 + .6 * hk + .45 * ss(t, S.dark[0], 1)) * (IW * .92) / haunter.w;
      const ex = IW / 2, ey = 360 - 60 * hk;
      const dx = ex - haunter.eye[0] * sc, dy = ey - haunter.eye[1] * sc;
      for (let k = 0; k < 3; k++) {                                   // the edge of it soaking into the paper
        const s2 = sc * (1 + k * .012);
        ctx.globalAlpha = fadeIn * ss(hk, 0, .35) * (k === 0 ? .96 : .25);
        ctx.drawImage(haunter.c, haunter.x0, haunter.y0, haunter.w, haunter.h, ex - (haunter.eye[0]) * s2, ey - haunter.eye[1] * s2, haunter.w * s2, haunter.h * s2);
      }
      const em = ss(hk, .3, .7) * (.75 + .25 * Math.sin(time * 3.1));
      ctx.globalCompositeOperation = 'lighter';
      for (let q = 0; q < 3; q++) {
        // three lobes round a point, each a hot core in its own glow
        const a = Math.PI / 2 + q * Math.PI * 2 / 3, r = 7 + 9 * hk, lx = ex + Math.cos(a) * r, ly = ey - Math.sin(a) * r;
        ctx.globalAlpha = fadeIn * em * .8; ctx.drawImage(halo, lx - 13, ly - 13, 26, 26);
        ctx.globalAlpha = fadeIn * em; ctx.drawImage(halo, lx - 5, ly - 5, 10, 10); ctx.drawImage(halo, lx - 5, ly - 5, 10, 10);
      }
      ctx.globalAlpha = fadeIn * em * .5; ctx.drawImage(halo, ex - 60, ey - 60, 120, 120);
      ctx.globalCompositeOperation = 'source-over';
      void dx; void dy;
    }
    // the pages darkening from the middle out, black ink drowning them
    const dk = ss(t, S.dark[0], S.dark[1]);
    if (dk > 0) {
      const rg = ctx.createRadialGradient(IW / 2, 420, 0, IW / 2, 420, 100 + dk * 1300);
      rg.addColorStop(0, `rgba(4,2,2,${Math.min(1, dk * 1.6)})`); rg.addColorStop(.75, `rgba(4,2,2,${dk})`); rg.addColorStop(1, 'rgba(4,2,2,0)');
      ctx.globalAlpha = fadeIn; ctx.fillStyle = rg; ctx.fillRect(-20, -20, IW + 40, IH + 40);
    }
    // churchin's shading of the spread: dark in the gutter and at the fore-edges
    ctx.globalAlpha = fadeIn;
    const sh = ctx.createLinearGradient(0, 0, IW, 0);
    const s_ = u => `rgba(0,0,0,${u})`;
    sh.addColorStop(0, s_(.55)); sh.addColorStop(.025, s_(.27)); sh.addColorStop(.05, s_(0));
    sh.addColorStop(.46, s_(0)); sh.addColorStop(.48, s_(.12)); sh.addColorStop(.5, s_(.35)); sh.addColorStop(.52, s_(.12)); sh.addColorStop(.54, s_(0));
    sh.addColorStop(.95, s_(0)); sh.addColorStop(.975, s_(.27)); sh.addColorStop(1, s_(.55));
    ctx.fillStyle = sh; ctx.fillRect(0, 0, IW, IH);
    // the glyphs in the air, over everything on the page: lifted, swirling, streaming into the pen; they move with the pointer
    ctx.setTransform(1, 0, 0, 1, 0, 0);
    const par = { x: -lookS.x * .02 * W, y: lookS.y * .02 * H };
    for (const q of PART) {
      if (t < q.L || t > q.A) continue;
      const u = t - q.L;
      const lift = ss(u, 0, .035);
      const ang = Math.atan2(q.oy - 500, q.ox - 800) + u * 26 * (q.depth > .85 ? 1 : .85) + q.ph * .15;
      const orb = [800 + Math.cos(ang) * q.r * 1.35, 470 + Math.sin(ang) * q.r * .72];
      const sw_ = ss(u, .02, .1);
      let x = q.ox + (orb[0] - q.ox) * sw_, y = q.oy - 40 * lift + (orb[1] - q.oy) * sw_;
      let s = q.sz * (1 + .7 * lift * q.depth), a = lift;
      const into = ss(t, q.A - .03, q.A);
      if (into > 0) { const n = nibAt(q.A); x += (n[0] - x) * into; y += (n[1] - y) * into; s *= 1 - .8 * into; a *= 1 - into * .6; }
      const X = R.x0 + x * R.sx + par.x * q.depth * lift, Y = R.y0 + y * R.sy + par.y * q.depth * lift, SS = s * R.sy;
      const fl = .75 + .25 * Math.sin(time * 6 + q.fl);
      ctx.globalCompositeOperation = 'lighter';
      ctx.globalAlpha = fadeIn * a * .22 * fl;
      ctx.drawImage(halo, (X - SS) * dpr, (Y - SS) * dpr, SS * 2 * dpr, SS * 2 * dpr);
      ctx.globalCompositeOperation = 'source-over';
      ctx.globalAlpha = fadeIn * a * fl;
      ctx.drawImage(glyphSprites[q.g], (X - SS / 2) * dpr, (Y - SS / 2) * dpr, SS * dpr, SS * dpr);
    }
    // the pen: a point of light where the hand writes, a few sparks off it
    if (nib) {
      const X = R.x0 + nib[0] * R.sx, Y = R.y0 + nib[1] * R.sy, s = 26 * R.sy;
      ctx.globalCompositeOperation = 'lighter';
      ctx.globalAlpha = fadeIn * (.7 + .3 * Math.sin(time * 23));
      ctx.drawImage(halo, (X - s) * dpr, (Y - s) * dpr, 2 * s * dpr, 2 * s * dpr);
      for (let k = 0; k < 4; k++) {
        const a = time * 7 + k * 1.7, r = (8 + 6 * Math.sin(time * 11 + k)) * R.sy;
        ctx.globalAlpha = fadeIn * .5; ctx.drawImage(halo, (X + Math.cos(a) * r - 4) * dpr, (Y + Math.sin(a) * r - 10 * R.sy - 4) * dpr, 8 * dpr, 8 * dpr);
      }
      ctx.globalCompositeOperation = 'source-over';
    }
    // and at the end all of it dark
    const all = ss(t, .92, 1);
    if (all > 0) { const R = rect(); ctx.setTransform(dpr, 0, 0, dpr, 0, 0); ctx.globalAlpha = all; ctx.fillStyle = '#000'; ctx.fillRect(R.x0, R.y0, R.rw, R.rh); }   // the pages only: the room stays round them
    ctx.globalAlpha = 1;
  };

  const setPointer = (x, y) => { look.x = x; look.y = y; };
  const dispose = () => {
    alive = false;
    for (const c of [book, paperPatch, inkRed, inkGlow, textInk, textHot, halo, haunter && haunter.c, ...glyphSprites]) if (c) { c.width = c.height = 0; }
    glyphSprites = []; PART = [];
    ctx.setTransform(1, 0, 0, 1, 0, 0); ctx.clearRect(0, 0, canvas.width, canvas.height);
  };
  const corner = () => { fit(); const R = rect(); return { fx: (R.x0 + R.rw * .94) / W, fy: (R.y0 + R.rh * .9) / H }; };
  return { st, render, setPointer, dispose, ready, corner };
}
