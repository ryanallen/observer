// Blake's diary, open on his desk (the owner: "a book near him beating. hover over it to see doodles of ruths lab and
// notes revealing this info to us the player so we know ruth now knows shes watching in the dark he could feel it but
// didnt know why and maybe had flashes in his mind of that room ... the book should note its his diary and how he relates
// to ruth. mention something about how he cant let anyone know he wants to protect his grandaughter ruth or whatever so he
// plans to throw it in the water to be rid of it").
// The open diary (console 11's render, models/web/study2/diary_render.webp, its page corners in diary_camera.json) filling
// the screen; on its pages his pencilled entries come up line by line as if being written, and his doodles of Ruth's lab
// (console 10's, doodle_*.png) come up in the paper beside them. st.t 0 to 1 (the page tweens it); the pointer shifts it
// about 2%, as everywhere. createDiary(canvas, { bookImg, pages, doodles }) -> { st, render(dt), setPointer, dispose }
const LEFT = [
  ['Aug. 8th, 1935.', 1.15],
  ['R. H. Blake: his diary.', 1],
  ['', .5],
  ['It watches from the dark. Not the thing', 1],
  ['in the steeple: something farther off,', 1],
  ['looking back along the stone as I', 1],
  ['looked in. I cannot say why I know it.', 1],
  ['', .5],
  ['When I shut my eyes I see a room I have', 1],
  ['never stood in. Glass and wire, small', 1],
  ['lamps in rows, the stone hung in the air,', 1],
  ['and a woman alone in the dark before it.', 1],
];
const RIGHT = [
  ['Her name is Ruth. She is of my blood,', 1],
  ['a grandchild I shall never see, not yet', 1],
  ['born. It is she who watches, and she', 1],
  ['does not know what she wakes.', 1],
  ['', .5],
  ['No one must know of this. I will not', 1],
  ['let it find her.', 1],
  ['', .5],
  ['Tonight the stone goes into the bay,', 1],
  ['the deepest channel, where no light', 1],
  ['comes. Let it sleep there in the dark.', 1],
];
const ease = x => { x = Math.max(0, Math.min(1, x)); return x * x * (3 - 2 * x); };

export function createDiary(canvas, { bookImg, pages, doodles = [] } = {}) {
  const g = canvas.getContext('2d');
  const st = { t: 0 };
  const look = { x: 0, y: 0 }, view = { x: 0, y: 0 };
  let time = 0;
  // the page quads (fractions of the book picture), else a guess at an open book
  const P = pages || [[[.17, .12], [.49, .1], [.5, .92], [.18, .95]], [[.51, .1], [.83, .12], [.82, .95], [.5, .92]]];
  // the text and doodles drawn once onto a page-shaped canvas each (in the page's own flat space), then laid on the
  // page in perspective (two triangles), revealed by st.t
  // (the owner: "the sketces in the journel need blended better fuck your white bg on them") each doodle made pencil
  // only: its paper (however light) goes clear, its marks kept as graphite by how dark they are, so the diary's own paper
  // shows round and through them
  doodles = doodles.map(im => {
    if (!im || !im.width) return im;
    const c = document.createElement('canvas'); c.width = im.width; c.height = im.height; const x = c.getContext('2d'); x.drawImage(im, 0, 0);
    const d = x.getImageData(0, 0, c.width, c.height), p = d.data, L = new Float32Array(p.length / 4);
    for (let i = 0; i < L.length; i++) L[i] = (p[i * 4] * .3 + p[i * 4 + 1] * .59 + p[i * 4 + 2] * .11) * p[i * 4 + 3] / 255 + 255 * (1 - p[i * 4 + 3] / 255);
    const hist = new Uint32Array(256); for (const v of L) hist[Math.min(255, v | 0)]++;
    let acc = 0, white = 255; for (let v = 255; v >= 0; v--) { acc += hist[v]; if (acc > L.length * .35) { white = v; break; } }   // the paper: the light most of it is
    for (let i = 0; i < L.length; i++) { const a = Math.max(0, Math.min(1, (white - 8 - L[i]) / (white * .6))); p[i * 4] = 46; p[i * 4 + 1] = 40; p[i * 4 + 2] = 36; p[i * 4 + 3] = Math.round(255 * Math.pow(a, .85)); }
    x.putImageData(d, 0, 0); return c;
  });
  const PW = 900, PH = 1300;
  const pageCv = [0, 1].map(() => { const c = document.createElement('canvas'); c.width = PW; c.height = PH; return c; });
  const font = '"Cormorant", Georgia, serif';
  const lineH = 66, x0 = 70, y0 = 120;
  const lines = side => side ? RIGHT : LEFT;
  const totalChars = s => lines(s).reduce((n, [t]) => n + t.length, 0);
  // which doodle goes where on which page: [page, x, y, size]
  const SPOTS = [[0, 450, 1030, 420], [1, 235, 1040, 330], [1, 635, 1030, 370]];   // under the writing: the lab; the stone and Ruth side by side
  const drawPage = (side, u) => {
    const c = pageCv[side], x = c.getContext('2d'); x.clearRect(0, 0, PW, PH);
    // the writing: graphite, a little uneven; characters come up in order, the newest still wet-dark and settling
    let shown = Math.floor(u * totalChars(side)), y = y0;
    x.textBaseline = 'alphabetic';
    for (const [t, sz] of lines(side)) {
      x.font = `italic ${Math.round(46 * sz)}px ${font}`;
      let cx = x0;
      for (let i = 0; i < t.length; i++) {
        if (shown <= 0) break;
        const ch = t[i], w = x.measureText(ch).width;
        const fresh = shown < 6 ? shown / 6 : 1;
        x.fillStyle = `rgba(42,36,32,${.55 + .35 * fresh})`;
        x.save(); x.translate(cx, y + Math.sin(i * 1.7 + side * 3) * 1.2); x.rotate(Math.sin(i * .9) * .012); x.fillText(ch, 0, 0); x.restore();
        cx += w; shown--;
      }
      y += lineH * (sz > 1 ? 1.15 : 1) * (t ? 1 : .55);
    }
    // the doodles: as the writing reaches them, they come up in the paper, pencil multiplied into it
    SPOTS.forEach(([pg, dx, dy, ds], i) => {
      const im = doodles[i]; if (pg !== side || !im || !im.width) return;
      const a = ease((st.t - (.25 + .2 * i)) / .2); if (a <= 0) return;
      x.save(); x.globalAlpha = a * .85;
      const k = ds / Math.max(im.width, im.height); x.drawImage(im, dx - im.width * k / 2, dy - im.height * k / 2, im.width * k, im.height * k);
      x.restore();
    });
  };
  // a page canvas laid onto its quad (screen points) with two affine triangles
  const tri = (img, s0, s1, s2, d0, d1, d2) => {
    g.save(); g.beginPath(); g.moveTo(d0[0], d0[1]); g.lineTo(d1[0], d1[1]); g.lineTo(d2[0], d2[1]); g.closePath(); g.clip();
    const den = s0[0] * (s1[1] - s2[1]) + s1[0] * (s2[1] - s0[1]) + s2[0] * (s0[1] - s1[1]);
    const a = (d0[0] * (s1[1] - s2[1]) + d1[0] * (s2[1] - s0[1]) + d2[0] * (s0[1] - s1[1])) / den;
    const b = (d0[1] * (s1[1] - s2[1]) + d1[1] * (s2[1] - s0[1]) + d2[1] * (s0[1] - s1[1])) / den;
    const c = (d0[0] * (s2[0] - s1[0]) + d1[0] * (s0[0] - s2[0]) + d2[0] * (s1[0] - s0[0])) / den;
    const d = (d0[1] * (s2[0] - s1[0]) + d1[1] * (s0[0] - s2[0]) + d2[1] * (s1[0] - s0[0])) / den;
    const e = (d0[0] * (s1[0] * s2[1] - s2[0] * s1[1]) + d1[0] * (s2[0] * s0[1] - s0[0] * s2[1]) + d2[0] * (s0[0] * s1[1] - s1[0] * s0[1])) / den;
    const f = (d0[1] * (s1[0] * s2[1] - s2[0] * s1[1]) + d1[1] * (s2[0] * s0[1] - s0[0] * s2[1]) + d2[1] * (s0[0] * s1[1] - s1[0] * s0[1])) / den;
    g.transform(a, b, c, d, e, f); g.drawImage(img, 0, 0); g.restore();
  };
  const render = dt => {
    time += dt;
    const W = canvas.width, H = canvas.height;
    const ez = 1 - Math.exp(-dt * 4);
    view.x += (look.x - view.x) * ez; view.y += (look.y - view.y) * ez;
    g.setTransform(1, 0, 0, 1, 0, 0); g.clearRect(0, 0, W, H);
    const iw = bookImg ? bookImg.width : 1600, ih = bookImg ? bookImg.height : 900;
    const k = Math.max(W / iw, H / ih) * 1.05, ox = W / 2 - view.x * W * .02 - panAt(iw * k, W), oy = H / 2 - view.y * H * .02 - ih * k / 2;
    const S = f => [ox + f[0] * iw * k, oy + f[1] * ih * k];
    if (bookImg) g.drawImage(bookImg, ox, oy, iw * k, ih * k);
    else { g.fillStyle = '#d9cbb0'; for (const q of P) { g.beginPath(); q.forEach((f, i) => { const s = S(f); i ? g.lineTo(s[0], s[1]) : g.moveTo(s[0], s[1]); }); g.fill(); } }
    // the left page's writing first, then the right's
    const uL = ease(st.t / .5), uR = ease((st.t - .45) / .5);
    for (const [side, u] of [[0, uL], [1, uR]]) {
      drawPage(side, u);
      const q = P[side].map(S);
      tri(pageCv[side], [0, 0], [PW, 0], [PW, PH], q[0], q[1], q[2]);
      tri(pageCv[side], [0, 0], [PW, PH], [0, PH], q[0], q[2], q[3]);
    }
  };
  const setPointer = (x, y) => { look.x = x; look.y = y; };
  const dispose = () => { for (const c of pageCv) { c.width = c.height = 0; } };
  // the right page's bottom-right corner, a little in from the edge (fractions of the screen)
  const corner = () => {
    const W = canvas.width, H = canvas.height, iw = bookImg ? bookImg.width : 1600, ih = bookImg ? bookImg.height : 900;
    const k = Math.max(W / iw, H / ih) * 1.05, ox = W / 2 - view.x * W * .02 - panAt(iw * k, W), oy = H / 2 - view.y * H * .02 - ih * k / 2;
    const q = P[1], c = [(q[0][0] + q[1][0] + q[2][0] + q[3][0]) / 4, (q[0][1] + q[1][1] + q[2][1] + q[3][1]) / 4];
    const f = [q[2][0] + (c[0] - q[2][0]) * .14, q[2][1] + (c[1] - q[2][1]) * .12];
    return { fx: Math.max(.03, Math.min(.97, (ox + f[0] * iw * k) / W)), fy: Math.max(.03, Math.min(.97, (oy + f[1] * ih * k) / H)) };
  };
  // (the owner: "blakes book on mobile is brokein i cant read both pages and i cant pan") a finger drags it across, as
  // every scene pans on a phone
  // where the picture's middle goes: on a screen narrower than the book the pan runs from its left page's edge to its
  // right page's, never off it onto the desk
  const panAt = (iwk, W) => { const xs = P.flat().map(f => f[0] * iwk), bl = Math.min(...xs) - W * .03, br = Math.max(...xs) + W * .03;
    return br - bl > W ? bl + W / 2 + (panX + 1) / 2 * (br - bl - W) : iwk / 2; };
  let panX = 0; const setPan = x => { panX = Math.max(-1, Math.min(1, x)); };
  return { st, render, setPointer, dispose, corner, setPan };
}
