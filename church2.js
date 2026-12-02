// The church on Federal Hill, as Blake's field glasses show it: console 17's clay (models/web/church2/church.glb) with ONE
// painting laid on it from the camera it was painted over (wide_camera), a tilt-shift diorama the pointer is the lens of,
// as on the moor. Things wake under the pointer (the crow on the fence, the stray cat on the wall, the loose shutter,
// the shop sign) and settle back exactly as painted. The way in: the gap in the fence calls; resting on it, the view
// moves in (one continuous move, its turn never changing) through the gap, up the rubble, along the weeds to the open
// cellar window; resting on that, the sash swings in and the view goes in and down into the dark.
import * as THREE from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { MeshoptDecoder } from 'three/addons/libs/meshopt_decoder.module.js';
import { mergeGeometries } from 'three/addons/utils/BufferGeometryUtils.js';
import { LENS_GLSL, lensUniforms, setLensCamera, makeFocus } from './lens.js?v=b100';

const BASE = 'models/web/church2/';
const SHIFT_ROOM = .045;   // the pointer's shift, as a share of the view kept free round it (about 2% of the frame)

const ease = x => { x = Math.max(0, Math.min(1, x)); return x * x * (3 - 2 * x); };
const ss_ = (x, a, b) => a > b ? 1 - THREE.MathUtils.smoothstep(x, b, a) : THREE.MathUtils.smoothstep(x, a, b);   // from a to b, either way
// the zoom into the cellar window is the lens: LENS_Z times narrower at its end, onto the painted window's dark (WIN_N: the
// wide camera's NDC of the painting's pixel 2703, 1632 of 5120 x 2880), the rush (a radial blur from it) over its last stretch
let LENS_Z = 40, WIN_N = [.0559, -.1333], RUSH = .75;
const bump = (a, t0, t1) => Math.sin(Math.PI * ease((a - t0) / (t1 - t0)));
const E = new THREE.Euler(), Q = new THREE.Quaternion();
const turn = (n, x, y, z) => { if (n) n.o.quaternion.copy(n.q).multiply(Q.setFromEuler(E.set(x, y, z))); };
// what the pointer can wake: each a little scene, a from 0 to 1, moving the piece's nodes from their rest (J(name) gives
// { o, q, p, s }); afterwards every node is put back exactly
// the small pieces (crow, cat, shutter, sign) read only close in; at the 290 m diorama they are a few pixels, so there the
// things that wake are the SPOTS below, drawn by the lens over the painting
const CLOSE_PIECES = false;
const PIECES = [
  // the crow on the fence: two hops, a caw (its beak opens, its head jerks), then it flaps off up and round in a loop and
  // lands back on its post
  { name: 'crow', dur: 3.4, caw: .22, anim: (a, J) => {
    const c = J('crow'); if (!c) return;
    const hop = Math.abs(Math.sin(Math.PI * Math.min(1, a / .1))) * .25 * (a < .1 ? 1 : 0) + Math.abs(Math.sin(Math.PI * Math.min(1, Math.max(0, a - .1) / .1))) * .25 * (a >= .1 && a < .2 ? 1 : 0);
    const fly = ease((a - .32) / .6), loop = Math.sin(Math.PI * fly);
    const ang = fly * Math.PI * 2;
    c.o.position.copy(c.p).add(new THREE.Vector3(Math.sin(ang) * 5 * loop, hop + 6 * loop, (1 - Math.cos(ang)) * 2.5 * loop));
    turn(c, 0, fly * Math.PI * 2, -.4 * loop);
    turn(J('crow_head'), 0, 0, .7 * bump(a, .2, .3));
    const flap = Math.sin(a * 60) * bump(a, .3, .97);
    turn(J('crow_wing_l'), 1.1 * flap + .6 * bump(a, .3, .97), 0, 0);
    turn(J('crow_wing_r'), -1.1 * flap - .6 * bump(a, .3, .97), 0, 0);
  } },
  // the stray cat on the wall: looks up and round, a big swish of its tail, and settles
  { name: 'stray_cat', dur: 2.8, anim: (a, J) => {
    turn(J('stray_cat_head'), 0, 1.1 * Math.sin(a * 2 * Math.PI) * bump(a, .05, .85), .5 * bump(a, .05, .85));
    turn(J('stray_cat_tail'), 1.4 * Math.sin(a * 3 * Math.PI) * bump(a, 0, 1), 0, .8 * bump(a, .05, .95));
    const b = J('stray_cat_body'); if (b) b.o.scale.copy(b.s).multiply(new THREE.Vector3(1, 1 + .15 * bump(a, .1, .5), 1));
  } },
  // the loose shutter: a gust swings it wide, it bangs back softly twice, and hangs as it was
  { name: 'shutter_loose', dur: 2.6, bangs: [.42, .7], anim: (a, J) => {
    const s = J('shutter_loose'); if (!s) return;
    const sw = a < .42 ? 1.3 * Math.sin(Math.PI * a / .42) : a < .7 ? .5 * Math.sin(Math.PI * (a - .42) / .28) : .15 * Math.sin(Math.PI * (a - .7) / .3);
    turn(s, 0, -sw, 0);
  } },
  // the shop sign: swings on its bracket, back and forth, slower and slower
  { name: 'shop_sign', dur: 3.0, anim: (a, J) => {
    turn(J('shop_sign'), .7 * Math.sin(a * 6 * Math.PI) * (1 - a) ** 1.4 * Math.min(1, a * 8), 0, 0);
  } },
  // (the cellar window's casement stands open, in the render and in the model alike: nothing swings, nothing doubles)
];

// where they are, as pixels of the 2560 x 1440 painting (found in the room by a ray from its camera)
// (the owner: "one of the houses have smoke come out of the chimney when i mouse over. make another shoot fireworks. have
// another have a chimney sweep pop out and explode into dust") three chimney tops in the block beside the churchyard
const SPOT_PX = { chimney: [1829, 930], window: [1594, 521], fire: [2162, 806], sweep: [1940, 760] };
const FLOCK = 26;
const FW_AT = [0, .16, .3], FW_UP = .12;   // the rockets' launches and their climbs, as shares of the fireworks' run

export function createChurch(canvas, { onEvent } = {}) {
  const mobile = matchMedia('(pointer: coarse)').matches;
  const renderer = new THREE.WebGLRenderer({ canvas, antialias: false, powerPreference: 'high-performance' });
  renderer.debug.checkShaderErrors = false;   // (Safari on the phone threw on an empty shader log; skipping the check is faster too)
  renderer.setPixelRatio(Math.min(devicePixelRatio || 1, mobile ? 1.5 : 2));
  let W = 1, H = 1;
  const scene = new THREE.Scene(); renderer.setClearColor(0x000000, 0);
  const camera = new THREE.PerspectiveCamera(21.2, 16 / 9, 1, 600); camera.matrixAutoUpdate = false;
  // in: the move from the diorama through the fence gap and along the path to the cellar window, 0 to 1; enter: the sash
  // swinging in and the view going in and down into the dark, 0 to 1; cue: what calls (0 none, 1 the gap, 2 the window);
  // pulse: the heartbeat, set by the page
  const st = { in: 0, enter: 0, zoom: 0, cue: 0, cueK: 0, pulse: 0, settle: 1 };   // settle: the lens coming on after the landing, 0 to 1

  // the painting, laid on the clay from its camera; where that camera did not see a surface, the painting round it, softly
  const wideVP = new THREE.Matrix4(), depthRT = new THREE.WebGLRenderTarget(2048, 1152);
  depthRT.depthTexture = new THREE.DepthTexture(2048, 1152); depthRT.depthTexture.type = THREE.UnsignedIntType;
  const mkDepth = () => { const r = new THREE.WebGLRenderTarget(2048, 1152); r.depthTexture = new THREE.DepthTexture(2048, 1152); r.depthTexture.type = THREE.UnsignedIntType; return r; };
  const gapRT = mkDepth(), celRT = mkDepth(), cel2RT = mkDepth(), midRT = mkDepth(), mid2RT = mkDepth();
  const paintU = { paint: { value: null }, wideDepth: { value: depthRT.depthTexture }, wideVP: { value: wideVP }, widePos: { value: new THREE.Vector3() }, magK: { value: 1 },
    // the close paintings at the two stops of the way in: the gap and the cellar window (laid only near them)
    gapPaint: { value: null }, gapDepth: { value: gapRT.depthTexture }, gapVP: { value: new THREE.Matrix4() }, gapW: { value: 0 },
    celPaint: { value: null }, celDepth: { value: celRT.depthTexture }, celVP: { value: new THREE.Matrix4() }, celW: { value: 0 },
    // the closer cellar render, 60% of the way in to the window: sharper as the view goes through
    cel2Paint: { value: null }, cel2Depth: { value: cel2RT.depthTexture }, cel2VP: { value: new THREE.Matrix4() }, cel2W: { value: 0 }, cel2Pos: { value: new THREE.Vector3() },
    midPaint: { value: null }, midDepth: { value: midRT.depthTexture }, midVP: { value: new THREE.Matrix4() }, midW: { value: 0 },
    mid2Paint: { value: null }, mid2Depth: { value: mid2RT.depthTexture }, mid2VP: { value: new THREE.Matrix4() }, mid2W: { value: 0 }, mid2Pos: { value: new THREE.Vector3() },
    gapPos: { value: new THREE.Vector3() }, celPos: { value: new THREE.Vector3() }, midPos: { value: new THREE.Vector3() }, magC: { value: 1 },
    // the cellar render graded to the sunset painting it comes in over (the render is cooler and its sash paler)
    celGain: { value: new THREE.Vector3(.93, .91, 1.03) },   // measured: the painting over the far render, blurred, median
    // (the owner: "hlaf the building is like ai sloped away with holes in it") the far render replaces only a soft circle
    // round the window (winO, maskR metres), so there is one window and the painted church round it stays whole
    winO: { value: new THREE.Vector3() }, maskR: { value: 1.6 } };
  const roomMat = new THREE.ShaderMaterial({ uniforms: paintU,
    vertexShader: `attribute vec3 rest; varying vec3 vW, vN, vR; void main() { vec4 w = modelMatrix * vec4(position, 1.0); vW = w.xyz; vR = rest; vN = normalize(mat3(modelMatrix) * normal); gl_Position = projectionMatrix * viewMatrix * w; }`,
    fragmentShader: `uniform sampler2D paint, wideDepth, gapPaint, gapDepth, celPaint, celDepth, cel2Paint, cel2Depth, midPaint, midDepth, mid2Paint, mid2Depth; uniform mat4 wideVP, gapVP, celVP, cel2VP, midVP, mid2VP; uniform vec3 widePos, gapPos, celPos, cel2Pos, midPos, mid2Pos; uniform vec3 celGain, winO; uniform float maskR; uniform float magK, magC, gapW, celW, cel2W, midW, mid2W; varying vec3 vW, vN, vR;
      // a close painting here: its colour, and how much of it lands (inside its frame, on the surface its camera saw), feathered at its edge
      vec4 layClose(sampler2D p, sampler2D d, mat4 vp) {
        vec4 c = vp * vec4(vR, 1.0); if (c.w <= 0.0) return vec4(0.0); vec3 n = c.xyz / c.w; vec2 uv = n.xy * .5 + .5;
        if (uv.x < 0.0 || uv.x > 1.0 || uv.y < 0.0 || uv.y > 1.0) return vec4(0.0);
        vec2 e = min(uv, 1.0 - uv); float k = smoothstep(0.0, .14, min(e.x, e.y)); float zz = n.z * .5 + .5, seen = step(zz, texture2D(d, uv).r + .0005 + 3.0 * fwidth(zz));
        // what its camera didn't see (behind the open sash, past an edge, as the view moves): a soft blur of the same
        // render there, never the wide painting's own version of the thing showing through as a ghost
        vec3 lc = texture2D(p, uv).rgb;
        if (seen < .5) { lc = vec3(0.0); for (int i = 0; i < 8; i++) { float an = float(i) * .785398; lc += texture2D(p, clamp(uv + vec2(cos(an), sin(an) * 1.78) * .03, .001, .999)).rgb; } lc *= .125; }
        return vec4(lc, k);
      }
      void main() {
        vec4 c = wideVP * vec4(vR, 1.0); vec3 n = c.xyz / c.w; vec2 uv = n.xy * .5 + .5; float z = n.z * .5 + .5;
        // how many screen pixels each of the painting's pixels covers here (alpha, eighths), so the lens keeps it soft
        float mag = distance(vR, widePos) / max(distance(vW, cameraPosition), 1e-4) * magK;
        float inside = step(0.0, uv.x) * step(uv.x, 1.0) * step(0.0, uv.y) * step(uv.y, 1.0) * step(0.0, c.w);
        float seen = inside * step(z, texture2D(wideDepth, uv).r + .00015 + 3.0 * fwidth(z));   // (the owner: "its like broken up") the bias grows with the surface's slope on screen, else close in the test flickers row by row into dark stripes
        vec3 near = vec3(.05, .035, .03);
        if (inside > .5) { near = vec3(0.0); for (int i = 0; i < 8; i++) { float an = float(i) * .785398; near += texture2D(paint, clamp(uv + vec2(cos(an), sin(an) * 1.78) * .01, .001, .999)).rgb; } near *= .1; }
        vec3 col = mix(near, texture2D(paint, uv).rgb, seen);
        // each close painting over it, the sharper ones last; the magnification carried is that of what shows, so the lens
        // softens any painting seen past about twice its own size
        float dv = max(distance(vW, cameraPosition), 1e-4);
        // the gap's slot now holds the cellar window's farthest render (50 m), laid first, under the nearer ones
        if (gapW > 0.0) { vec4 g = layClose(gapPaint, gapDepth, gapVP); float k = g.a * gapW; col = mix(col, g.rgb * celGain, k); mag = mix(mag, distance(vR, gapPos) / dv * magC, k); }
        if (midW > 0.0) { vec4 g = layClose(midPaint, midDepth, midVP); float k = g.a * midW * (1.0 - smoothstep(maskR * .55, maskR, distance(vR, winO))); col = mix(col, g.rgb * celGain, k); mag = mix(mag, distance(vR, midPos) / dv * magC, k); }
        if (mid2W > 0.0) { vec4 g = layClose(mid2Paint, mid2Depth, mid2VP); float k = g.a * mid2W; col = mix(col, g.rgb * celGain, k); mag = mix(mag, distance(vR, mid2Pos) / dv * magC, k); }
        if (celW > 0.0) { vec4 g = layClose(celPaint, celDepth, celVP); float k = g.a * celW; col = mix(col, g.rgb * celGain, k); mag = mix(mag, distance(vR, celPos) / dv * magC, k); }
        if (cel2W > 0.0) { vec4 g = layClose(cel2Paint, cel2Depth, cel2VP); float k = g.a * cel2W; col = mix(col, g.rgb * celGain, k); mag = mix(mag, distance(vR, cel2Pos) / dv * magC, k); }
        gl_FragColor = vec4(col, min(.95, mag / 8.0));
      }` });

  let cams = null; const marks = {};
  // the spots' state: t from 0 to 1 while one plays, -1 at rest; was: the pointer on it last frame
  const spots = { flock: { t: -1, was: false, dur: 8 }, puff: { t: -1, was: false, dur: 4.6 }, light: { t: -1, was: false, dur: 3.4 },
    fire: { t: -1, was: false, dur: 5.2 }, sweep: { t: -1, was: false, dur: 3.4 } };
  const birdSeed = Array.from({ length: FLOCK }, (_, i) => ({ a: i / FLOCK * 6.283 + Math.sin(i * 7.1), r: .75 + .5 * ((i * 37) % 11) / 11, h: ((i * 53) % 13) / 13, f: 7 + (i % 5), d: ((i * 17) % 9) / 9 * .08 }));
  const loader = new GLTFLoader(); loader.setMeshoptDecoder(MeshoptDecoder);
  // every asset carries the build's key (this module's own ?v=), so a browser never mixes stale files with new ones
  const AV = '?' + (new URL(import.meta.url).searchParams.toString() || 'v=a1');
  const keyed = u => /^(data|blob):/.test(u) || u.includes('?') ? u : u + AV;
  const json = u => fetch(keyed(u)).then(r => r.json());
  const tex = (u, mip) => new THREE.TextureLoader().loadAsync(keyed(u)).then(t => { t.minFilter = mip ? THREE.LinearMipmapLinearFilter : THREE.LinearFilter; t.generateMipmaps = !!mip; t.anisotropy = mip ? 8 : 1; return t; });
  // (the owner: "the window is 2 imgs in the church still ... just make it one fast zoom that fades to black"; "there is a
  // gap in the fence scedne still i think delete that") no gap. Then ("zoom into church cellar window is still really
  // shitty") the one window is drawn all the way in by renders of the one Blender scene on the zoom's own line (out 50 m
  // in the gap's old slot, far 18, mid 8, the window 2.8, through it 1.3), so it is never the painting magnified to mush
  const none = () => Promise.resolve(null);
  const opt = f => (f.endsWith('.json') ? json(BASE + f) : tex(BASE + f, true)).catch(() => null);   // the renders are seen small too (the far one from the diorama itself): mipmapped
  // (the zoom is the lens into the painted window: the renders of the other window are not loaded)
  const ready = Promise.all([loader.loadAsync(keyed(BASE + 'church.glb')), json(BASE + 'wide_camera.json'), tex(BASE + 'wide_paint_2x.webp'), none(), opt('cellar_camera.json'),
    null, null, opt('cellarfar_camera.json'), null, opt('cellarmid_camera.json'), null, opt('cellar2_camera.json'), null]).then(([g, wj, paint, gj, cj, gp, cp, mj, mp, m2j, m2p, c2j, c2p]) => {
    if (mj) stopCams.mid = new THREE.Vector3().fromArray(mj.position); if (m2j) stopCams.mid2 = new THREE.Vector3().fromArray(m2j.position);
    if (gj) stopCams.gap = new THREE.Vector3().fromArray(gj.position); if (cj) stopCams.cellar = new THREE.Vector3().fromArray(cj.position);
    paintU.paint.value = paint;
    const room = g.scene; room.updateMatrixWorld(true);
    for (const n of ['fence_gap', 'cellar_window_open']) { const o = room.getObjectByName(n); if (o) marks[n] = o.getWorldPosition(new THREE.Vector3()); }
    const pieceRoots = PIECES.map(p => room.getObjectByName(p.name)).filter(Boolean);
    const inPiece = o => { for (let x = o; x; x = x.parent) if (pieceRoots.includes(x)) return true; return false; };
    const list = [], drop = [];
    room.traverse(o => {
      if (!o.isMesh) return;
      if (inPiece(o)) {
        const a = o.geometry.attributes.position, r = new Float32Array(a.count * 3), v = new THREE.Vector3();
        for (let i = 0; i < a.count; i++) { v.fromBufferAttribute(a, i).applyMatrix4(o.matrixWorld); r[i * 3] = v.x; r[i * 3 + 1] = v.y; r[i * 3 + 2] = v.z; }
        o.geometry.setAttribute('rest', new THREE.BufferAttribute(r, 3)); o.material = roomMat; return;
      }
      const geo = o.geometry.index ? o.geometry.toNonIndexed() : o.geometry.clone(), out = new THREE.BufferGeometry();
      for (const n of ['position', 'normal']) { const at = geo.attributes[n]; if (!at) continue; const f = new Float32Array(at.count * 3);
        for (let i = 0; i < at.count; i++) for (let c = 0; c < 3; c++) f[i * 3 + c] = at.getComponent(i, c); out.setAttribute(n, new THREE.BufferAttribute(f, 3)); }
      geo.dispose(); if (!out.attributes.normal) out.computeVertexNormals();
      out.applyMatrix4(o.matrixWorld); out.setAttribute('rest', out.attributes.position.clone());
      list.push(out); drop.push(o);
    });
    for (const o of drop) { o.parent.remove(o); o.geometry.dispose(); }
    const merged = mergeGeometries(list, false); list.forEach(x => x.dispose());
    const mesh = new THREE.Mesh(merged, roomMat); mesh.matrixAutoUpdate = false; scene.add(mesh);
    for (const p of PIECES) { const o = room.getObjectByName(p.name); if (!o) continue;
      o.updateMatrixWorld(true); const m = o.matrixWorld.clone(); scene.add(o); o.matrixAutoUpdate = true; m.decompose(o.position, o.quaternion, o.scale);
      p.node = o; p.rest = new Map(); o.traverse(x => { if (x.name) p.rest.set(x.name, { o: x, q: x.quaternion.clone(), p: x.position.clone(), s: x.scale.clone() }); });
      p.J = name => p.rest.get(name); p.t = -1; p.was = false;
      const bb = new THREE.Box3().setFromObject(o); p.centre = bb.getCenter(new THREE.Vector3()); p.radius = Math.max(.3, bb.getSize(new THREE.Vector3()).length() / 2); }
    const P = new THREE.Matrix4().fromArray(wj.projectionMatrix);
    cams = { pos: new THREE.Vector3().fromArray(wj.position), q: new THREE.Quaternion().fromArray(wj.quaternion), P, j: wj };
    cams.fwd = new THREE.Vector3(0, 0, -1).applyQuaternion(cams.q);
    const wv = new THREE.Matrix4().compose(cams.pos, cams.q, new THREE.Vector3(1, 1, 1)).invert();
    wideVP.multiplyMatrices(P, wv); paintU.widePos.value.copy(cams.pos);
    const dc = new THREE.PerspectiveCamera(); dc.matrixAutoUpdate = false; dc.matrixWorld.compose(cams.pos, cams.q, new THREE.Vector3(1, 1, 1)); dc.matrixWorldInverse.copy(wv);
    dc.projectionMatrix.copy(P); dc.projectionMatrixInverse.copy(P).invert();
    { const _dm = new THREE.MeshBasicMaterial({ colorWrite: false }); scene.overrideMaterial = _dm; renderer.setRenderTarget(depthRT); renderer.render(scene, dc); renderer.setRenderTarget(null); scene.overrideMaterial = null; _dm.dispose(); }   // depth only: the room's own material reads this very depth (Safari drops the draw)
    // the spots' places in the room: the spire's axis (belfry to finial); the smoking chimney and the lit window by a ray
    // from the painting's camera through their pixels
    const find = n => { const o = room.getObjectByName(n) || scene.getObjectByName(n); return o ? o.getWorldPosition(new THREE.Vector3()) : null; };
    spots.spireBase = (find('spire_band') || new THREE.Vector3(1.65, 42.8, 0)).clone().setY(36);
    spots.spireTop = find('spire_finial') || new THREE.Vector3(1.65, 60.65, 0);
    const ray = new THREE.Raycaster();
    for (const [k, [x, y]] of Object.entries(SPOT_PX)) {
      ray.setFromCamera(new THREE.Vector2(x / wj.width * 2 - 1, 1 - y / wj.height * 2), dc);
      const hit = ray.intersectObject(mesh, false)[0]; spots[k === 'fire' || k === 'sweep' ? k + 'At' : k] = hit ? hit.point : null;
    }
    // the close paintings and what their cameras saw
    const lay = (j, tx, U, RT) => {
      const P = new THREE.Matrix4().fromArray(j.projectionMatrix), pos = new THREE.Vector3().fromArray(j.position), q = new THREE.Quaternion().fromArray(j.quaternion);
      const v = new THREE.Matrix4().compose(pos, q, new THREE.Vector3(1, 1, 1)).invert(); paintU[U + 'VP'].value.multiplyMatrices(P, v); paintU[U + 'Paint'].value = tx; paintU[U + 'Pos'].value.copy(pos);
      const c = new THREE.PerspectiveCamera(); c.matrixAutoUpdate = false; c.matrixWorld.compose(pos, q, new THREE.Vector3(1, 1, 1)); c.matrixWorldInverse.copy(v); c.projectionMatrix.copy(P); c.projectionMatrixInverse.copy(P).invert();
      { const _dm = new THREE.MeshBasicMaterial({ colorWrite: false }); scene.overrideMaterial = _dm; renderer.setRenderTarget(RT); renderer.render(scene, c); renderer.setRenderTarget(null); scene.overrideMaterial = null; _dm.dispose(); } };   // depth only: the room's own material reads this very depth (Safari drops the draw)
    if (gj && gp) lay(gj, gp, 'gap', gapRT);
    if (cj && cp) lay(cj, cp, 'cel', celRT);
    if (c2j && c2p) lay(c2j, c2p, 'cel2', cel2RT);
    if (mj && mp) lay(mj, mp, 'mid', midRT);
    if (m2j && m2p) lay(m2j, m2p, 'mid2', mid2RT);
    api.hasClose = !!cj;   // (the lens zoom needs only the window's place)
    buildPath(); makeBlades(mesh);
    { const rc = new THREE.Raycaster(); route.floor = Array.from({ length: 121 }, (_, i) => { const p = route.walk.getPointAt(i / 120); rc.set(p.clone().setY(p.y + 30), new THREE.Vector3(0, -1, 0));
        const h = rc.intersectObject(mesh, false)[0]; return h ? h.point.y : -1e9; });
      // the floor's highest point near each step, smoothed, so the lift over a mound is a gentle rise, not a jump
      const hi = route.floor.map((_, i) => Math.max(...route.floor.slice(Math.max(0, i - 12), i + 13)));
      route.floorS = hi.map((_, i) => { const w = hi.slice(Math.max(0, i - 8), i + 9); return w.reduce((a, b) => a + b, 0) / w.length; }); }
    resize();
  });

  // the way in: the camera keeps its turn the whole way. It comes straight in from the diorama to 17's gap camera (the gap
  // mid-frame, about 7 m back), then on past the gap, up over the rubble and along the weeds to 17's cellar camera (the open
  // window mid-frame); in through the window it goes on along its line of sight and down into the cellar
  const route = { curve: null, direct: true };
  const stopCams = {};
  function buildPath() {
    const gap = marks.fence_gap || new THREE.Vector3(7.22, 1.35, -22.5), win = marks.cellar_window_open || new THREE.Vector3(-8, 3.69, -9.8);
    route.gap = gap; route.win = win;
    const fwd = cams.fwd, back = (p, d) => p.clone().addScaledVector(fwd, -d);
    const G = stopCams.gap ? stopCams.gap.clone() : back(gap, 7), C = stopCams.cellar ? stopCams.cellar.clone() : back(win, 7);
    route.G = G; route.C = C;
    route.dG = gap.clone().sub(G).dot(fwd); route.dC = win.clone().sub(C).dot(fwd);
    // the first mid camera: back along the turn until the gap, the path and the window sit inside one frame
    let M = stopCams.mid ? stopCams.mid.clone() : null;
    if (!M) {
      const centre = gap.clone().lerp(win, .5).setY((gap.y + win.y) / 2 + .5), c = new THREE.PerspectiveCamera(); c.matrixAutoUpdate = false;
      for (let d = 8; d < 120; d += .5) {
        const pos = back(centre, d); c.matrixWorld.compose(pos, cams.q, new THREE.Vector3(1, 1, 1)); c.matrixWorldInverse.copy(c.matrixWorld).invert();
        const inF = p => { const q = p.clone().applyMatrix4(c.matrixWorldInverse).applyMatrix4(cams.P); return Math.abs(q.x) < .82 && Math.abs(q.y) < .82; };
        if (inF(gap) && inF(win) && inF(G.clone().addScaledVector(fwd, route.dG)) && inF(C.clone().addScaledVector(fwd, route.dC))) { M = pos; break; }
      }
      M = M || back(centre, 40);
    }
    route.M = M; route.dM = gap.clone().lerp(win, .5).sub(M).dot(fwd);
    // through the gap: just past the bent bars; then on and up over the rubble, along the path, to the window. Every step
    // of it moves forward along the view's own line (the camera never backs up)
    const P2 = gap.clone().addScaledVector(fwd, .6);
    const P3 = P2.clone().lerp(C, .5).add(new THREE.Vector3(0, 1.4, 0));
    route.P2 = P2; route.P3 = P3;
    route.walk = new THREE.CatmullRomCurve3([P2, P3, C], false, 'centripetal');
    // the second mid camera, on the plateau side: 7 m back along the turn from what the walk looks at halfway, as the gap
    // and cellar cameras stand from theirs, so the walk is carried at their own scale
    let M2 = stopCams.mid2 ? stopCams.mid2.clone() : null;
    if (!M2) M2 = route.walk.getPointAt(.5).addScaledVector(fwd, 2.5 + (route.dC - 2.5) * .5 - 7);
    route.M2 = M2;
    route.R = cams.pos.distanceTo(gap) / M.distanceTo(gap);
    route.curve = { points: [G, M, C] };
    // the forward check (logged once): each leg's step along the view's line
    route.fwdSteps = [M.clone().sub(cams.pos), G.clone().sub(M), P2.clone().sub(G), P3.clone().sub(P2), C.clone().sub(P3)].map(v => +v.dot(fwd).toFixed(2));
  }
  // where the camera stands, and the point it looks at (mid-frame), at a point of the way in:
  // .00-.30 the diorama down to the first mid camera (the gap, the path and the window in one frame)
  // .30-.48 pushing in to the gap
  // .48-.58 slipping through it, the bent bars sweeping past close
  // .58-1   on and up along the path to the open window
  const along = (t, enter) => {
    const fwd = cams.fwd, G = route.G, M = route.M, C = route.C;
    const glide = (A, B, u, dA, dB) => { const k = dA === dB ? u : (Math.pow(dB / dA, u) - 1) / (dB / dA - 1); return A.clone().lerp(B, k); };
    let pos, dAim;
    const d0 = route.gap.clone().sub(cams.pos).dot(fwd), dMg = route.gap.clone().sub(M).dot(fwd);
    // .00-.36 down to the mid camera; .36-.6 in to the gap; .6-.84 through the bars; .84-.92 the dash through the weeds
    // (a fast rush, nothing sharp); .92-1 slowing at the cellar window
    // (the owner: the way in just zooms into the cellar window, not through the fence) one straight move from the
    // diorama to the cellar window's camera, the rate of growth steady, the turn never changing
    // driven by st.zoom: no easing of its own (the page's one tween shapes it), so it never slows and starts again
    // (the owner: "zoom into church cellar window is still really shitty") one straight line from the diorama's camera
    // into the middle of the open window's dark (route.O, the opening as the cellar render shows it), the distance to it
    // shrinking at one steady rate the whole way, the opening held mid-frame; nothing lies on that line (raycast) and
    // the view never passes through the stone round the opening
    if (route.direct) {
      if (!route.O) { const tn = Math.tan(THREE.MathUtils.degToRad(cams.j.fov) / 2), dir = new THREE.Vector3(.036 * tn * 16 / 9, -.11 * tn, -1).applyQuaternion(cams.q);
        route.O = C.clone().addScaledVector(dir, route.dC / dir.dot(fwd)); route.L0 = route.O.distanceTo(cams.pos); route.D = route.O.clone().sub(cams.pos).normalize(); }
      // (the owner: "its still two fucking windows") the camera never leaves the diorama's place: the zoom is the lens's
      // (render(): LENS_Z), into the painted window only, so the painting can't part from the clay and no other window shows
      if (st.zoom > 0) return { aim: route.O.clone(), d: route.L0, pos: cams.pos.clone() };
      const z = .8 * ease(t) + .2 * (enter || 0), r = route.L0 * Math.pow(.25 / route.L0, z);
      pos = route.O.clone().addScaledVector(route.D, -r);
      return { aim: route.O.clone(), d: r, pos }; }
    else if (t < .36) { const u = ease(t / .36); pos = glide(cams.pos, M, u, d0, dMg); dAim = d0 + (route.dM - d0) * (1 - Math.pow(1 - u, 3)); }
    else if (t < .6) { const u = ease((t - .36) / .24); pos = glide(M, G, u, dMg, route.dG); dAim = route.dM + (route.dG - route.dM) * u; }
    else if (t < .84) { const u = ease((t - .6) / .24); pos = G.clone().lerp(route.P2, u); dAim = Math.max(2.5, route.dG - (route.dG + .6) * u + 3 * u); }
    else { // fast through the first half, slowing to arrive
      const x = (t - .84) / .16, k = Math.min(1, x < .5 ? x * 1.55 : .775 + (1 - Math.pow(1 - (x - .5) / .5, 2)) * .225);
      pos = route.walk.getPointAt(k); dAim = 2.5 + (route.dC - 2.5) * k;
      // never down into the ground: half a metre over it at least, eased so the lift is smooth
      if (route.floor) { const f = route.floorS[Math.round(k * 120)]; pos.y = Math.max(pos.y, f + 1.7); } }
    // in through the window: on along the line of sight, past the sill, and down into the dark
    // (straight along the line of sight through the middle of the open window; down only once through the wall)
    if (enter > 0) { const k = st.zoom > 0 ? enter : ease(enter), thru = route.dC / (route.dC + 1.6); pos.addScaledVector(fwd, (route.dC + 1.6) * k);
      pos.y -= 1.0 * ease((k - thru) / (1 - thru)); dAim = Math.max(.6, dAim - (route.dC + 1.6) * k); }
    return { aim: pos.clone().addScaledVector(fwd, dAim), d: dAim, pos };
  };
  const camJSON = (pos, dist, note) => { const n = Math.max(.5, dist * .3), f = dist * 3 + 30, P = cams.P.clone(), e = P.elements; e[10] = -(f + n) / (f - n); e[14] = -2 * f * n / (f - n);
    return { position: pos.toArray(), quaternion: cams.q.toArray(), fov: cams.j.fov, aspect: 16 / 9, width: 2560, height: 1440, near: n, far: f, projectionMatrix: P.toArray(), focus: [1280, 720], core: [0, 0, 2560, 1440], shiftSign: 'three', note }; };
  const mid2CameraJSON = () => camJSON(route.M2, 7,
    'church2 way in, second mid camera (plateau side): 7 m back on the wide turn from the middle of the walk from the fence gap over the rubble and up the trodden path to the open cellar window, as gap/cellar stand from theirs. Render the clay from it as gap/cellar/mid; one painting over it.');
  // the mid camera, as a painting camera (for 17 to render the clay from, 16 to paint over)
  const midCameraJSON = () => ({ position: route.M.toArray(), quaternion: cams.q.toArray(), fov: cams.j.fov, aspect: 16 / 9, width: 2560, height: 1440,
    near: Math.max(.5, route.dM * .35), far: route.dM * 3 + 30, projectionMatrix: (() => { const P = cams.P.clone(), e = P.elements, n = Math.max(.5, route.dM * .35), f = route.dM * 3 + 30; e[10] = -(f + n) / (f - n); e[14] = -2 * f * n / (f - n); return P.toArray(); })(),
    focus: [1280, 720], core: [0, 0, 2560, 1440], shiftSign: 'three',
    note: 'church2 way in, midway: far enough back on the wide turn to hold the fence gap and the open cellar window in one frame, the trodden path up the rubble between them. Render the clay from it as gap/cellar; one painting over it.' });

  // the weeds the dash brushes through: thin dark blades standing along the walk, back-lit by the sunset at their edges
  // and tips; only drawn while the view is down among them
  let blades = null;
  function makeBlades(ground) {
    const N = 700, geo = new THREE.PlaneGeometry(.06, 1, 1, 6); geo.translate(0, .5, 0);
    const mat = new THREE.ShaderMaterial({ side: THREE.DoubleSide, transparent: false,
      vertexShader: `attribute vec3 bend; varying float vY, vX; void main() { vY = uv.y; vX = uv.x; vec3 p = position; p.x *= 1.0 - .85 * uv.y; p.xz += bend.xy * uv.y * uv.y;
        gl_Position = projectionMatrix * modelViewMatrix * instanceMatrix * vec4(p, 1.0); }`,
      fragmentShader: `varying float vY, vX; void main() {
        vec3 c = vec3(.03, .025, .02) + vec3(.9, .45, .18) * pow(vY, 3.0) * .6 + vec3(1.0, .5, .2) * smoothstep(.35, .5, abs(vX - .5)) * (.25 + .5 * vY);
        gl_FragColor = vec4(c, .0); }` });
    blades = new THREE.InstancedMesh(geo, mat, N); blades.frustumCulled = false; blades.visible = false;
    const bend = new Float32Array(N * 3), m = new THREE.Matrix4(), q = new THREE.Quaternion(), rc = new THREE.Raycaster(), side = new THREE.Vector3().crossVectors(cams.fwd, new THREE.Vector3(0, 1, 0)).normalize();
    for (let i = 0; i < N; i++) {
      const u = Math.random(), near = i < N * .6;
      // the near ones just ahead of where the view is during the dash itself, so some always cross the lens
      const p = (near ? along(.857 + Math.pow(u, 1.7) * .1, 0).pos : route.walk.getPointAt(Math.min(1, u * 1.05))).addScaledVector(cams.fwd, near ? 1.1 + Math.random() * 1.9 : 1 + Math.random() * 3.5).addScaledVector(side, (Math.random() - .5) * (near ? 1.4 : 3.2));
      rc.set(p.clone().setY(p.y + 20), new THREE.Vector3(0, -1, 0)); const h = rc.intersectObject(ground, false)[0]; if (h) p.y = h.point.y;
      const hgt = (near ? .8 : .5) + Math.random() * .9;
      m.compose(p, q.setFromAxisAngle(new THREE.Vector3(0, 1, 0), Math.random() * 6.28), new THREE.Vector3(1, hgt, 1)); blades.setMatrixAt(i, m);
      bend.set([(Math.random() - .5) * .5, (Math.random() - .5) * .5, 0], i * 3);
    }
    geo.setAttribute('bend', new THREE.InstancedBufferAttribute(bend, 3)); scene.add(blades);
  }

  // the frame: the scene with its depth, then the lens (the focus and the miniature's band) and the cue's glow, in one pass
  const rt = new THREE.WebGLRenderTarget(1, 1); rt.texture.colorSpace = THREE.SRGBColorSpace; rt.depthTexture = new THREE.DepthTexture(1, 1); rt.depthTexture.type = THREE.UnsignedIntType;
  const lensU = { tColor: { value: rt.texture }, tDepth: { value: rt.depthTexture }, res: { value: new THREE.Vector2(1, 1) },
    near: { value: 1 }, far: { value: 600 }, focusUv: { value: new THREE.Vector2(.5, .5) }, band: { value: 1 }, blurPx: { value: 10 }, macro: { value: 0 }, fzTex: { value: null }, dof: { value: .2 }, ...lensUniforms(),
    cuePx: { value: new THREE.Vector3() }, throb: { value: 0 }, dark: { value: 0 }, amount: { value: 1 }, dash: { value: 0 }, streak: { value: new THREE.Vector2() }, rush: { value: 0 }, rushC: { value: new THREE.Vector2(.5, .5) },
    birds: { value: Array.from({ length: FLOCK }, () => new THREE.Vector4()) }, puff: { value: new THREE.Vector4() }, puff2: { value: new THREE.Vector4() }, puffT: { value: new THREE.Vector2() }, lamp: { value: new THREE.Vector4() }, curtain: { value: -1 },
    fw: { value: [0, 1, 2].map(() => new THREE.Vector4(0, 0, 0, -1)) }, fwS: { value: [0, 1, 2].map(() => new THREE.Vector4()) }, sweep: { value: new THREE.Vector4(0, 0, 0, -1) } };
  const lens = new THREE.Mesh(new THREE.PlaneGeometry(2, 2), new THREE.ShaderMaterial({ uniforms: lensU, depthTest: false, depthWrite: false,
    vertexShader: `varying vec2 vUv; void main() { vUv = uv; gl_Position = vec4(position.xy, 0.0, 1.0); }`,
    fragmentShader: `#include <packing>
      uniform sampler2D tColor, tDepth, fzTex; uniform vec2 res, focusUv; uniform vec3 cuePx; uniform float dof, near, far, band, blurPx, macro, throb, dark, amount, dash, rush; uniform vec2 streak, rushC; uniform vec4 birds[${FLOCK}]; uniform vec4 puff, puff2, lamp; uniform vec2 puffT; uniform float curtain; uniform vec4 fw[3], fwS[3], sweep; varying vec2 vUv;
      vec3 hsv(float h) { return clamp(abs(mod(h * 6.0 + vec3(0.0, 4.0, 2.0), 6.0) - 3.0) - 1.0, 0.0, 1.0); }
      float h21(vec2 p) { return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453); }
      float vnz(vec2 p) { vec2 i = floor(p), f = fract(p); f = f * f * (3.0 - 2.0 * f); return mix(mix(h21(i), h21(i + vec2(1, 0)), f.x), mix(h21(i + vec2(0, 1)), h21(i + vec2(1, 1)), f.x), f.y); }
      float fbm(vec2 p) { float a = .5, s = 0.0; for (int i = 0; i < 4; i++) { s += a * vnz(p); p = p * 2.1 + 3.7; a *= .5; } return s; }
      float seg(vec2 p, vec2 a, vec2 b) { vec2 pa = p - a, ba = b - a; float h = clamp(dot(pa, ba) / dot(ba, ba), 0.0, 1.0); return length(pa - ba * h); }
      float viewZ(vec2 p) { float d = texture2D(tDepth, p).x; return d >= 1.0 ? far : -perspectiveDepthToViewZ(d, near, far); }
      ${LENS_GLSL}
      void main() {
        // the lens: soft by how far in front of or behind the distance in focus a thing is, in 3D (never by its height
        // on the screen); close in (macro) the depth of field narrows further
        float z = lensDepth(tDepth, vUv), fz = texture2D(fzTex, vec2(.5)).x, dofNow = dof * mix(1.0, .45, macro);
        float blur = lensCoc(z, fz, dofNow);
        float mag = texture2D(tColor, vUv).a * 8.0;
        blur = max(blur, smoothstep(1.7, 3.2, mag) * .85);       // where the painting is magnified past about twice
        blur *= amount;
        vec2 px = 1.0 / res * blur * blurPx;
        float turn = fract(52.9829189 * fract(dot(gl_FragCoord.xy, vec2(.06711056, .00583715)))) * 6.2831853;   // interleaved gradient noise: the taps turn smoothly from pixel to pixel, no salt grain in the soft
        vec3 col = blur < .02 ? texture2D(tColor, vUv).rgb : lensGather(tColor, tDepth, vUv, min(1.0, blur), px, fz, dofNow, turn);
        // the dash: everything deep in the blur and smeared along the rush, the blades streaking past
        if (dash > 0.0) { vec3 acc = vec3(0.0); for (int i = 0; i < 20; i++) { float f = float(i) / 19.0 - .5; vec2 o = streak * f + px * 1.8 * vec2(cos(turn + f * 9.0), sin(turn + f * 9.0));
            acc += texture2D(tColor, vUv + o).rgb; } col = mix(col, acc / 20.0, dash); }
        // the rush: everything streaked in toward the window, the view flying in
        if (rush > 0.0) { vec3 acc = vec3(0.0); for (int i = 0; i < 24; i++) { float f = float(i) / 23.0; acc += texture2D(tColor, mix(vUv, rushC, f * .2 * rush)).rgb; }
          col = mix(col, acc / 24.0, min(1.0, rush * 1.4)); }
        vec2 pp = vec2(vUv.x * res.x, (1.0 - vUv.y) * res.y);
        // the lit window: first the curtain twitches across the light, then the light goes out to an unlit pane (dim blue-grey
        // glass with a faint sky in it, never black), a beat, and it comes back on
        if (lamp.w > 0.0 || curtain >= 0.0) { vec2 q = (pp - lamp.xy) / lamp.z; q.y -= .5; float inside = (1.0 - smoothstep(.36, .48, abs(q.x))) * (1.0 - smoothstep(.85, .98, abs(q.y)));   // the whole window, both its panes
          vec3 unlit = mix(vec3(.11, .13, .17), vec3(.24, .2, .22), smoothstep(.6, -.6, q.y)) * (.9 + .2 * smoothstep(.2, -.5, q.x - q.y * .3));
          col = mix(col, unlit, inside * lamp.w);
          if (curtain >= 0.0) { float edge = mix(-.55, .55, curtain); float drawn = smoothstep(edge + .06, edge - .06, q.x);   // the curtain's shadow sliding across
            col = mix(col, col * vec3(.45, .36, .3), inside * drawn * (1.0 - lamp.w) * .85); } }
        // smoke: a soft billowing puff, swelling, rising and drifting with the wind, fraying apart, warm on its sunset side
        for (int k = 0; k < 2; k++) { vec4 pf = k == 0 ? puff : puff2; if (pf.w > 0.0) {
          float age = k == 0 ? puffT.x : puffT.y; vec2 q = (pp - pf.xy) / pf.z;
          float n = fbm(q * 2.2 + vec2(age * 1.3, -age * 2.0) + float(k) * 5.0), body = exp(-dot(q, q) * 1.6);
          float dens = smoothstep(.32 + .38 * age, .85, n * 1.25 * body + body * .35) * pf.w;
          vec3 smoke = mix(vec3(.36, .31, .28), vec3(.6, .45, .34), smoothstep(.2, -.6, q.x + q.y * .4));   // lit from the low sun on one side
          col = mix(col, smoke, clamp(dens, 0.0, .8)); } }
        // the fireworks: each rocket a bright spark climbing with a fading trail, then a burst of coloured sparks spreading,
        // falling a little and twinkling out
        for (int i = 0; i < 3; i++) { vec4 f = fw[i]; if (f.w < 0.0) continue; vec4 fs = fwS[i];
          if (f.w < 1.0) { float u = 1.0 - (1.0 - f.w) * (1.0 - f.w); vec2 at = mix(fs.xy, f.xy, u);
            float d = length(pp - at), tr = seg(pp, mix(fs.xy, f.xy, max(0.0, u - .18)), at);
            col += vec3(1.0, .82, .55) * (exp(-d * d / (f.z * f.z * .004)) * 1.6 + exp(-tr * tr / (f.z * f.z * .0006)) * .35); }
          else { float age = f.w - 1.0, fade = pow(max(0.0, 1.0 - age / 1.4), 1.6);
            for (int k = 0; k < 28; k++) { float fk = float(k), hk = h21(vec2(fk, float(i) * 7.0 + fs.z * 13.0));
              float an = fk / 28.0 * 6.2831853 + hk * .4, sp = .65 + .35 * h21(vec2(fk * 1.7, float(i)));
              float rr = f.z * sp * (1.0 - exp(-age * 3.8));
              vec2 at = f.xy + vec2(cos(an), sin(an)) * rr + vec2(0.0, f.z * .35 * age * age);
              vec2 back = f.xy + vec2(cos(an), sin(an)) * rr * .82 + vec2(0.0, f.z * .35 * max(0.0, age - .06) * max(0.0, age - .06));
              float d = seg(pp, back, at), tw = .55 + .45 * sin(age * 40.0 + fk * 3.1);
              vec3 c = mix(hsv(fs.z + hk * .08), vec3(1.0, .95, .85), .25);
              col += c * fade * tw * (exp(-d * d / (f.z * f.z * .00035)) * 1.4); }
            float fl = exp(-age * 9.0); col += vec3(1.0, .85, .6) * fl * exp(-dot(pp - f.xy, pp - f.xy) / (f.z * f.z * .05)) * .8; } }
        // the chimney sweep: a small black figure, top hat and brush, popping up out of the chimney, waving the brush, then
        // bursting into a cloud of soot that spreads, sinks and thins away
        if (sweep.w >= 0.0) { float t = sweep.w, h = sweep.z; vec2 top = sweep.xy;
          if (t < .55) { float rise = 1.0 - pow(1.0 - min(1.0, t / .18), 3.0), wob = t > .18 ? sin((t - .18) * 40.0) * .12 : 0.0;
            vec2 q = (pp - top) / h; q.y += -1.2 + .9 * rise; q.x -= wob * (-q.y) * .3;   // (the owner) only his top half out: the lip cuts him at the waist
            float body = length(max(abs(q - vec2(0.0, -.35)) - vec2(.13, .32), 0.0)) - .04;
            float head = length(q - vec2(0.0, -.82)) - .13;
            float hat = length(max(abs(q - vec2(0.0, -1.03)) - vec2(.09, .1), 0.0)), brim = length(max(abs(q - vec2(0.0, -.94)) - vec2(.17, .015), 0.0));
            vec2 hand = vec2(.2, -.55), tip = hand + vec2(.25 + wob, -.75);
            float pole = seg(q, hand, tip) - .025, brush = length(q - tip) - .12 - .05 * sin(atan(q.y - tip.y, q.x - tip.x) * 9.0);
            float arm = seg(q, vec2(.08, -.55), hand) - .04, d = min(min(min(body, head), min(hat, brim)), min(min(pole, brush), arm));
            float ink = (1.0 - smoothstep(0.0, .05, d)) * step(pp.y, top.y);   // only above the chimney's lip
            col = mix(col, vec3(.025, .022, .02), ink); }
          if (t > .5) { float a = (t - .5) / .5; vec2 c0 = top - vec2(0.0, h * .9);
            vec2 q = (pp - c0 - vec2(h * .6 * a, h * .4 * a * a)) / (h * (.5 + 2.6 * pow(a, .5)));
            float n = fbm(q * 2.6 + vec2(a * 2.0, -a)), body = exp(-dot(q, q) * 1.5);
            float dens = smoothstep(.25 + .45 * a, .9, n * 1.3 * body + body * .4) * (1.0 - a * a);
            col = mix(col, mix(vec3(.34, .3, .27), vec3(.66, .56, .46), smoothstep(.3, -.5, q.x + q.y)), clamp(dens, 0.0, .9));   // dust, lit by the low sun
            for (int k = 0; k < 18; k++) { float fk = float(k), an = fk / 18.0 * 6.2831853 + h21(vec2(fk, 3.0)), sp = .6 + .8 * h21(vec2(fk, 9.0));
              vec2 at = c0 + vec2(cos(an), sin(an) * .7) * h * 2.4 * sp * (1.0 - exp(-a * 4.0)) + vec2(0.0, h * 1.4 * a * a);
              float d = length(pp - at); col = mix(col, vec3(.5, .43, .36), (1.0 - smoothstep(h * .03, h * .07, d)) * (1.0 - a)); } } }
        // the crows: small dark birds, wings beating
        for (int i = 0; i < ${FLOCK}; i++) { vec4 b = birds[i]; if (b.z <= 0.0) continue;
          vec2 q = (pp - b.xy) / b.z; if (dot(q, q) > 4.0) continue;
          float fl = sin(b.w) * .55, d = min(seg(q, vec2(-1.0, -fl), vec2(0.0, .1)), seg(q, vec2(1.0, -fl), vec2(0.0, .1)));
          col = mix(col, col * .55 + vec3(.2, .13, .09), (1.0 - smoothstep(.22, .4, d)) * .7);   // the low sun along their wings
          col = mix(col, vec3(.02, .018, .018), 1.0 - smoothstep(.1, .22, d)); }
        // what calls: a faint warm throb on each heartbeat
        if (throb > 0.0) { vec2 p = pp; float d = length(p - cuePx.xy), gr = cuePx.z * (1.0 + .2 * throb);
          col += vec3(1.0, .62, .32) * throb * .55 * exp(-d * d / (gr * gr)); }
        gl_FragColor = vec4(col * (1.0 - dark), 1.0);
      }` }));
  const focusT = makeFocus(renderer);
  const post = new THREE.Scene(); post.add(lens); const flat = new THREE.OrthographicCamera(-1, 1, 1, -1, 0, 1);

  const windowFor = () => {
    const aS = W / H, aP = 16 / 9; let hx, hy;
    if (aS < aP) { hy = 1 / (1 + SHIFT_ROOM); hx = hy * aS / aP; } else { hx = 1 / (1 + SHIFT_ROOM); hy = hx * aP / aS; }
    return { hx, hy };
  };
  // the window's centre at rest: the painting's composition, kept inside it with room for the shift
  const restCentre = () => {
    const win = windowFor(), wj = cams.j, foc = wj.focus || [wj.width / 2, wj.height / 2];
    const lx = 1 - win.hx * (1 + SHIFT_ROOM), ly = 1 - win.hy * (1 + SHIFT_ROOM);
    return { x: Math.max(-lx, Math.min(lx, foc[0] / wj.width * 2 - 1 + (panX || 0) * 2 * lx)), y: Math.max(-ly, Math.min(ly, 1 - foc[1] / wj.height * 2)), win };
  };
  // the landing's framing, for the eyepiece's glass to hold the same picture as this scene's first frame: the screen
  // pixels per painting pixel, and the painting point (pixels of an image iw x ih) at the screen's middle
  const frameFor = (iw, ih) => { const c = restCentre(); return { sc: W / (iw * c.win.hx), mx: (c.x + 1) / 2 * iw, my: (1 - c.y) / 2 * ih }; };

  const resize = () => {
    W = canvas.clientWidth || innerWidth; H = canvas.clientHeight || innerHeight;
    renderer.setSize(W, H, false); const pr = renderer.getPixelRatio();
    rt.setSize(Math.round(W * pr), Math.round(H * pr)); lensU.res.value.set(W * pr, H * pr);
    lensU.blurPx.value = 14 * Math.min(W, H) / 800 * pr;
  };
  addEventListener('resize', resize); resize();

  const view = { x: 0, y: 0 }, look = { x: 0, y: 0 }, focusAt = new THREE.Vector2(.5, .5);
  let pointerActive = false, time = 0; const cueAt = { x: 0, y: 0 };
  const toScreen = p => { const q = p.clone().project(camera); return { x: (q.x * .5 + .5) * W, y: (-q.y * .5 + .5) * H, z: q.z }; };

  const render = dt => {
    if (!cams) return;
    time += dt;
    const idleX = Math.sin(time * .17) * .55, idleY = Math.sin(time * .11 + 1.3) * .35, ez = 1 - Math.exp(-dt * 4);
    view.x += ((pointerActive ? look.x : idleX) - view.x) * ez; view.y += ((pointerActive ? look.y : idleY) - view.y) * ez;
    // the way in, one fast zoom (st.zoom 0 to 1): straight in to the cellar window (its first .8) and on through it (the
    // rest), the dark coming up over its second half
    if (st.zoom > 0) { st.in = Math.min(1, st.zoom / .8); st.enter = Math.max(0, (st.zoom - .8) / .2); }
    const a = along(st.in, st.enter), pos = a.pos;
    // the near plane well in front of anything on the way (a far near plane cut the ground away into a black band)
    const n = route.direct ? Math.max(.02, Math.min(a.d * .02, 20)) : st.in > .55 ? .02 : Math.max(.05, Math.min(a.d * .3, 200)), f = a.d + 500;
    const P = cams.P.clone(), e = P.elements; e[10] = -(f + n) / (f - n); e[14] = -2 * f * n / (f - n);
    camera.matrixWorld.compose(pos, cams.q, new THREE.Vector3(1, 1, 1)); camera.matrixWorldInverse.copy(camera.matrixWorld).invert();
    // the window slides from the painting's composition to centre on the point looked at as the view moves in
    const rc = restCentre(), win = rc.win, aimN = a.aim.clone().applyMatrix4(camera.matrixWorldInverse).applyMatrix4(P);
    const s = ease(st.in / .3), still = 1 - .7 * ease(st.in / .2);   // the pointer's shift stays, smaller, on the way in
    let cx = rc.x + (aimN.x - rc.x) * s + view.x * win.hx * SHIFT_ROOM * still, cy = rc.y + (aimN.y - rc.y) * s - view.y * win.hy * SHIFT_ROOM * still;
    // the lens zoom: the frame narrowing at one steady rate onto the painted window's dark (WIN_N, the painting's own
    // pixels), drawn to the middle of the screen by halfway
    let hx = win.hx, hy = win.hy;
    if (route.direct && st.zoom > 0) {
      const lz = Math.pow(LENS_Z, st.zoom), c = ease(st.zoom / .5);
      const bx = rc.x + view.x * win.hx * SHIFT_ROOM, by = rc.y - view.y * win.hy * SHIFT_ROOM;
      hx = win.hx / lz; hy = win.hy / lz;
      cx = WIN_N[0] + (bx - WIN_N[0]) / lz * (1 - c); cy = WIN_N[1] + (by - WIN_N[1]) / lz * (1 - c); }
    const T = new THREE.Matrix4().set(1 / hx, 0, 0, -cx / hx, 0, 1 / hy, 0, -cy / hy, 0, 0, 1, 0, 0, 0, 0, 1);
    camera.projectionMatrix.copy(T.multiply(P)); camera.projectionMatrixInverse.copy(camera.projectionMatrix).invert();
    camera.near = n; camera.far = f;
    const pr = renderer.getPixelRatio();
    paintU.magK.value = (H * pr / (paintU.paint.value.image.height || 2880)) / hy;
    paintU.magC.value = (H * pr / 1440) / hy;   // the close paintings are 1440 tall
    // each close painting holds only round its own stop, by where the view is along the way in, so its frame's edge
    // never crosses the screen: the gap's from the end of the move in until just past the gap, the cellar's for the last
    // stretch to the window and the way through it
    { const on = THREE.MathUtils.smoothstep(st.in, .3, .4);
      // the straight way in passes only the cellar's painting: the gap's and the mid ones' frames (made for the old path)
      // would cut hard edges across the view, so they stay off
      // the straight way in: each render comes in as the view reaches its camera (they all stand on the view's own path,
      // so from there on its frame covers the screen), the nearer and sharper over the farther
      // (the owner: "zoom into church cellar window is still really shitty") four renders of the one Blender scene stand
      // on the line into the window (far 18 m, mid 8 m, the window 2.8 m, through it 1.3 m); each comes in while the view
      // is still twice its distance off, before the one under it is magnified to mush, so the window is always drawn
      // at about its own pixels; graded to the sunset painting so the hand-off from the painting is no second picture
      if (route.direct) {
        const rNow = route.O ? pos.distanceTo(route.O) : 1e9, on = (P, far) => { const d = route.O ? P.distanceTo(route.O) : 1; return 1 - THREE.MathUtils.smoothstep(rNow, 1.1 * d, far * d); };
        // (the owner: "its tweo fucking different windows") ONE window: the far render's window is laid over the painting's from the
        // diorama on (it is the window the pulse calls from and the zoom goes into), so the painted one is never seen
        for (const k of ['gap', 'mid', 'mid2', 'cel', 'cel2']) paintU[k + 'W'].value = 0;   // (the renders' window is another window)
        if (route.O) paintU.winO.value.copy(route.O); paintU.maskR.value = 1e4;   // (no circle: the render comes in whole, under the rush)
        // (the owner: "lol wtf is this": the render's window in a round hole cut in the painted wall) the painting and the
        // renders are never seen side by side: the zoom rushes (a radial blur from the window) through the stretch where
        // the painting gives way to the far render, and comes out of it sharp on the render
        lensU.rush.value = st.zoom > 0 ? RUSH * ss_(st.zoom, .62, .9) : 0;
        { const wx = (WIN_N[0] - cx) / hx, wy = (WIN_N[1] - cy) / hy; lensU.rushC.value.set(wx * .5 + .5, wy * .5 + .5); }
        if (api._force.rush !== undefined) lensU.rush.value = api._force.rush; if (api._force.celW !== undefined) paintU.celW.value = api._force.celW; if (api._force.midW !== undefined) paintU.midW.value = api._force.midW; }
      else { if (paintU.gapPaint.value) paintU.gapW.value = on; if (paintU.celPaint.value) paintU.celW.value = on; if (paintU.midPaint.value) paintU.midW.value = on; if (paintU.mid2Paint.value) paintU.mid2W.value = on; } }
    animate(dt); spotsPlay(dt, pr);
    // the focus: where the pointer rests at the diorama (or the painting's subject); on the way in, the point looked at
    // at the window (the rest and the first of the way through) the focus sits on the wall's plane beside the opening, so
    // the stone round it is sharp and only what lies beyond goes soft
    const jamb = route.win ? route.win.clone().add(new THREE.Vector3(.1, -.36, -.06)) : a.aim, atWin = ease((st.in - .85) / .15) * (1 - ease((st.enter - .25) / .2));
    const tgt0 = toScreen(a.aim), tgtJ = toScreen(jamb), tgt = { x: tgt0.x + (tgtJ.x - tgt0.x) * atWin, y: tgt0.y + (tgtJ.y - tgt0.y) * atWin }, atRest = 1 - ease(st.in / .08);
    const fx = pointerActive && atRest > .5 ? (look.x + 1) * .5 : tgt.x / W, fy = pointerActive && atRest > .5 ? (1 - look.y) * .5 : 1 - tgt.y / H;
    focusAt.x += (fx - focusAt.x) * (1 - Math.exp(-dt * 8)); focusAt.y += (fy - focusAt.y) * (1 - Math.exp(-dt * 8));
    lensU.focusUv.value.copy(focusAt); lensU.near.value = n; lensU.far.value = f;
    // the dash: from the bars to the window, the rush blur up and down again; the weeds drawn while down among them
    const dash = route.direct ? 0 : bump(st.in, .83, .985), mv = toScreen(along(Math.min(1, st.in + .02), 0).aim), mv0 = toScreen(a.aim);
    lensU.dash.value = dash; lensU.streak.value.set((mv.x - mv0.x) / W, -(mv.y - mv0.y) / H).multiplyScalar(dash * 6).clampLength(0, .05);
    if (blades) blades.visible = !route.direct && st.in > .862 && st.in < .975;
    lensU.band.value = 1 - .6 * ease(st.in / .5); lensU.macro.value = ease((st.in - .3) / .2) * (1 - .8 * atWin); lensU.dof.value = .2 * (1 + 3.2 * atWin);
    // the one fast zoom stays sharp round the window the whole way (the miniature's narrow focus made the buttresses
    // beside the line of sight into screen-filling brown blurs)
    if (st.zoom > 0) { lensU.macro.value = 0; lensU.dof.value = .2; }   // the lens zoom: the diorama's own depth of field, the window sharp
    // what calls, and its throb on the heartbeat
    st.pulse *= Math.exp(-dt * 2.2); st.cueK += ((st.cue ? 1 : 0) - st.cueK) * (1 - Math.exp(-dt * 2));
    const cp = st.cue === 2 ? route.win : route.gap;
    if (cp) { const c = toScreen(cp); cueAt.x = c.x; cueAt.y = c.y; lensU.cuePx.value.set(c.x * pr, c.y * pr, (st.cue === 2 && st.in > .5 ? 60 : 26) * pr * Math.min(W, H) / 900); }
    lensU.throb.value = st.cueK * st.pulse; lensU.amount.value = ease(st.settle); lensU.dark.value = st.zoom > 0 ? ease((st.zoom - .8) / .2) : ease((st.enter - .62) / .36);
    renderer.setRenderTarget(rt); renderer.render(scene, camera);
    focusT.update(rt.depthTexture, focusAt, camera, dt, 5); lensU.fzTex.value = focusT.texture.value; setLensCamera(lensU, camera); lensU.lensFar.value = f * 2;
    renderer.setRenderTarget(null); renderer.render(post, flat);
  };

  // the pointer resting on a piece wakes it, at the diorama; it must leave and come back to wake it again
  const animate = dt => {
    const px = (look.x + 1) * .5 * W, py = (look.y + 1) * .5 * H, atRest = st.in <= 0;
    for (const p of PIECES) {
      if (!p.node) continue;
      if (!p.manual) {
        const c = p.centre.clone().project(camera), cx = (c.x * .5 + .5) * W, cy = (-c.y * .5 + .5) * H;
        const e = p.centre.clone().add(new THREE.Vector3().setFromMatrixColumn(camera.matrixWorld, 0).multiplyScalar(p.radius)).project(camera);
        const r = Math.max(14, Math.abs((e.x - c.x) * .5 * W) * .8);
        const over = pointerActive && atRest && CLOSE_PIECES && Math.hypot(px - cx, py - cy) < r;
        if (over && !p.was && p.t < 0) p.t = 0;
        p.was = over;
      }
      if (p.t >= 0 || p.manual) {
        const tPrev = p.t; if (!p.manual) p.t += dt / p.dur; const a = p.manual ? p.k || 0 : Math.min(1, p.t);
        if (p.caw != null && tPrev < p.caw && p.t >= p.caw && onEvent) onEvent('caw');
        for (const b of p.bangs || []) if (tPrev < b && p.t >= b && onEvent) onEvent('bang');
        for (const r of p.rest.values()) { r.o.quaternion.copy(r.q); r.o.position.copy(r.p); r.o.scale.copy(r.s); }
        if (!p.manual && p.t >= 1) p.t = -1; else p.anim(a, p.J);
      }
    }
  };

  // the spots: the pointer on the spire (anywhere along it), on the smoking chimney, on the lit window, at the diorama
  const spotsPlay = (dt, pr) => {
    const px = (look.x + 1) * .5 * W, py = (look.y + 1) * .5 * H, atRest = st.in <= 0 && pointerActive;
    const sb = spots.spireBase && toScreen(spots.spireBase), stp = spots.spireTop && toScreen(spots.spireTop);
    const segD = (a, b) => { const ax = px - a.x, ay = py - a.y, bx = b.x - a.x, by = b.y - a.y, h = Math.max(0, Math.min(1, (ax * bx + ay * by) / (bx * bx + by * by))); return Math.hypot(ax - bx * h, ay - by * h); };
    const ch = spots.chimney && toScreen(spots.chimney), wn = spots.window && toScreen(spots.window);
    const unit = Math.min(W, H) / 900;   // a pixel of the frame at 900 tall
    const fi = spots.fireAt && toScreen(spots.fireAt), sw = spots.sweepAt && toScreen(spots.sweepAt);
    const hits = { flock: sb && stp && segD(sb, stp) < 22 * unit, puff: ch && Math.hypot(px - ch.x, py - ch.y) < 18 * unit, light: wn && Math.hypot(px - wn.x, py - wn.y) < 16 * unit,
      fire: fi && Math.hypot(px - fi.x, py - fi.y) < 18 * unit, sweep: sw && Math.hypot(px - sw.x, py - sw.y) < 18 * unit };
    for (const k of Object.keys(hits)) { const s = spots[k], over = atRest && hits[k];
      if (over && !s.was && s.t < 0) { s.t = 0; if (k === 'flock' && onEvent) onEvent('caw'); if (k === 'fire') s.hue = Math.random(); }
      s.was = over; if (s.t >= 0) { const tp = s.t; s.t += dt / s.dur; if (k === 'flock' && onEvent) for (const c of [.3, .5, .69]) if (tp < c && s.t >= c) onEvent('caw');
        if (k === 'fire' && onEvent) for (const c of FW_AT) { if (tp < c && s.t >= c) onEvent('rocket'); if (tp < c + FW_UP && s.t >= c + FW_UP) onEvent('burst'); }
        if (k === 'sweep' && onEvent) { if (tp <= 0 && s.t > 0) onEvent('pop'); if (tp < .5 && s.t >= .5) onEvent('poof'); }
        if (s.t >= 1) s.t = -1; } }
    // the flock (the owner: "they NEVER land up there ... fly from away from it towrds it, around it, and then suddenly
    // scatter out and smaller away. not on it"): in from far off, each from its own side, closing on the spire; round it
    // in a loose ring, never nearer than a few metres; then all at once they burst outward and up, shrinking into the sky
    const U = lensU, f = spots.flock;
    for (let i = 0; i < FLOCK; i++) {
      const b = birdSeed[i], v = U.birds.value[i];
      if (f.t < 0 || !sb) { v.z = 0; continue; }
      const a = f.t - b.d * .5;   // each a little behind the next coming in; the scatter is all at once
      if (a <= 0) { v.z = 0; continue; }
      const base = spots.spireBase, R0 = (7 + 6 * b.r) * 1.1, hy = base.y - 6 + 16 * b.h, spin = b.r > 1 ? 1 : -1;
      const T1 = .32, T2 = .68;   // in, round, scatter
      const ringAt = u => { const an = b.a + spin * u * 3.4; return new THREE.Vector3(base.x + Math.cos(an) * R0, hy + 2 * Math.sin(u * 9 + i), base.z + Math.sin(an) * R0); };
      let w, size = 1;
      if (a < T1) { const u = a / T1, k = 1 - Math.pow(1 - u, 2), an = b.a - spin * .9;
        const far = new THREE.Vector3(base.x + Math.cos(an) * 95, hy + 4 + 8 * b.h, base.z + Math.sin(an) * 95);
        w = far.lerp(ringAt(0), k); size = Math.min(1, u * 5); }
      else if (f.t < T2) w = ringAt((a - T1) / (T2 - T1));
      else { const s = (f.t - T2) / (1 - T2), p0 = ringAt((T2 - b.d * .5 - T1) / (T2 - T1)), out = p0.clone().sub(base).setY(0).normalize();
        const burst = 1 - Math.pow(1 - s, 3);   // sudden: fastest at the start
        w = p0.addScaledVector(out, 110 * burst * (.7 + .5 * b.r)).add(new THREE.Vector3(0, 14 * burst * (.3 + b.h), 0));
        size = Math.pow(1 - s, 1.6); }
      if (size <= .02) { v.z = 0; continue; }
      const q = toScreen(w); v.set(q.x * pr, q.y * pr, 6.5 * unit * pr * size * (.85 + .3 * b.h), time * b.f * (f.t >= T2 ? 3 : 2) + i);
    }
    // the chimney's cough: a big round puff rising and spreading, then a smaller one, both thinning away
    const pf = spots.puff;
    for (const [k, delay] of [['puff', 0], ['puff2', .22]]) {
      const v = U[k].value; const a = pf.t < 0 ? -1 : (pf.t - delay) / (1 - delay);
      if (a <= 0 || a >= 1 || !ch) { v.w = 0; continue; }
      const top = spots.chimney.clone().add(new THREE.Vector3(5 * a * a, 1.5 + 14 * Math.pow(a, .75), -2.5 * a * a)), q = toScreen(top);
      v.set(q.x * pr, q.y * pr, (9 + 40 * Math.pow(a, .6)) * unit * pr * (k === 'puff' ? 1 : .7), Math.min(1, a * 5) * (1 - a * a));
      U.puffT.value[k === 'puff' ? 'x' : 'y'] = a;
    }
    // the fireworks: three rockets from the house, a little apart, each climbing then bursting high over it
    const ft = spots.fire;
    for (let i = 0; i < 3; i++) {
      const v = U.fw.value[i], vs = U.fwS.value[i], ts = ft.t < 0 || !fi ? -1 : (ft.t - FW_AT[i]) * ft.dur, up = FW_UP * ft.dur;
      // w: 0..1 the climb, then 1 + the burst's age in seconds (to 1.4)
      const bt = ts < 0 ? -1 : ts < up ? ts / up : 1 + (ts - up);
      if (bt < 0 || bt > 2.4) { v.w = -1; continue; }
      const base = spots.fireAt, top = toScreen(base.clone().add(new THREE.Vector3((i - 1) * 5, 17 + 4 * i, (1 - i) * 2)));
      v.set(top.x * pr, top.y * pr, 62 * unit * pr * (1 - .12 * i), bt); vs.set(fi.x * pr, fi.y * pr, (ft.hue + i * .31) % 1, 0);
    }
    // the sweep: up out of the chimney, the brush waving, then gone in a burst of soot
    const sp = spots.sweep, svu = U.sweep.value;
    if (sp.t < 0 || !sw) svu.w = -1; else svu.set(sw.x * pr, (sw.y + 8 * unit) * pr, 24 * unit * pr, sp.t);   // down into the chimney's mouth, so he comes up out of it
    // the light: the curtain twitches across, out, a beat, back on
    const lt = spots.light, lv = U.lamp.value;
    if (lt.t < 0 || !wn) lv.w = 0;
    else { const a = lt.t, off = ease((a - .22) / .1) * (1 - ease((a - .74) / .14));
      lv.set(wn.x * pr, wn.y * pr, 9 * unit * pr, off);
      // the curtain: twitches part way across and back, then is drawn right across just before the light goes
      U.curtain.value = a < .22 ? .35 * bump(a, 0, .12) + ease((a - .13) / .09) : a < .74 ? 1 : 1 - ease((a - .86) / .12); }
    if (lt.t < 0) U.curtain.value = -1;
  };
  const setPointer = (x, y) => { pointerActive = true; look.x = x; look.y = y; };
  const dispose = () => {
    removeEventListener('resize', resize);
    scene.traverse(o => { if (o.geometry) o.geometry.dispose(); });
    roomMat.dispose(); lens.geometry.dispose(); lens.material.dispose(); if (paintU.paint.value) paintU.paint.value.dispose();
    if (blades) { blades.geometry.dispose(); blades.material.dispose(); } depthRT.dispose(); gapRT.dispose(); celRT.dispose(); cel2RT.dispose(); midRT.dispose(); mid2RT.dispose(); for (const k of ['gapPaint', 'celPaint', 'cel2Paint', 'midPaint', 'mid2Paint']) if (paintU[k].value) paintU[k].value.dispose(); rt.dispose(); focusT.dispose(); renderer.dispose(); renderer.forceContextLoss();
  };

  // (the owner, on the phone: "let the camera drag") a tall screen shows a slice of the render; a finger dragging pans
  // across the whole width (-1 left edge, 1 right edge); 0 keeps the framing as it was
  var panX = 0; const setPan = x => { panX = Math.max(-1, Math.min(1, x)); };
  const api = { setPan, st, ready, render, setPointer, dispose, frameFor, hasClose: false, pieces: PIECES, spots, toScreen: p => toScreen(p), camera, renderer, cueScreen: () => ({ x: cueAt.x, y: cueAt.y }), route, along, scene, cams: () => cams, midCameraJSON, mid2CameraJSON, _force: {}, _dbg: { paintU, lensU }, _tune: (z, n, r) => { if (z) LENS_Z = z; if (n) WIN_N = n; if (r !== undefined) RUSH = r; } };
  return api;
}
