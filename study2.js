// Blake's study, remade from scratch: console 17's clay room (models/web/study2/study.glb) with ONE painting laid on it from
// the camera it was painted over (wide_camera), so the room is solid 3D under one picture. The church in the stone becomes
// the church in the glass of the field glasses' left eyepiece; then one continuous move straight out, the camera's turn
// never changing, from the eyepiece (close_camera) all the way to the whole room as a tilt-shift diorama (wide_camera).
// Close to the glasses they are their own 3D model in a deep macro blur that hides the painting's magnification; out at
// the diorama the pointer is the lens, as on the moor: a small shift and the focus racked to where it rests.
import * as THREE from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { MeshoptDecoder } from 'three/addons/libs/meshopt_decoder.module.js';
import { mergeGeometries } from 'three/addons/utils/BufferGeometryUtils.js';
import { LENS_GLSL, lensUniforms, setLensCamera, makeFocus } from './lens.js?v=b100';

const BASE = 'models/web/study2/';
// what the pointer can wake in the study: each does its little thing and settles back exactly as painted. a: 0 to 1
// through the animation; each returns a turn (axis, angle) and a lift (m), in the piece's own place
const ease = x => { x = Math.max(0, Math.min(1, x)); return x * x * (3 - 2 * x); };
const bump = (a, t0, t1) => Math.sin(Math.PI * ease((a - t0) / (t1 - t0)));     // 0 up to 1 and back to 0 between t0 and t1
const E = new THREE.Euler(), Q = new THREE.Quaternion();
const turn = (n, x, y, z) => { if (n) n.o.quaternion.copy(n.q).multiply(Q.setFromEuler(E.set(x, y, z))); };
const PIECES = [
  // the cat: wakes, lifts its head high and looks round, its ears twitch, a big slow swish of the tail, a long stretch
  // with its front paws out and a yawn, then curls back down as it was. While it plays it is the 3D cat in black fur
  { name: 'cat', dur: 3.4, anim: (a, J, P) => {
    if (P.rig) { P.rig(a); return; }
    if (P.fur) P.fur(Math.min(1, a / .06, (1 - a) / .06));
    const head = J('cat_head'), lift = bump(a, .02, .9), stretch = bump(a, .42, .82);
    turn(head, 0, .9 * Math.sin(a * 2.4 * Math.PI) * bump(a, .08, .45), 1.0 * lift + .5 * stretch);
    if (head) head.o.position.copy(head.p).add(new THREE.Vector3(.05 * lift + .07 * stretch, .1 * lift, 0));
    turn(J('cat_ear_l'), .7 * bump(a, .1, .17) + .7 * bump(a, .26, .33), 0, 0);
    turn(J('cat_ear_r'), -.7 * bump(a, .14, .21) - .7 * bump(a, .3, .37), 0, 0);
    const m = J('cat_muzzle'); if (m) m.o.scale.copy(m.s).multiply(new THREE.Vector3(1, 1 + 1.4 * bump(a, .5, .74), 1));
    const b = J('cat_body'); if (b) { b.o.scale.copy(b.s).multiply(new THREE.Vector3(1 + .75 * stretch, 1 + .25 * lift - .2 * stretch, 1)); b.o.position.copy(b.p).add(new THREE.Vector3(0, .04 * lift, 0)); }
    for (const pw of ['cat_paw_l', 'cat_paw_r']) { const n = J(pw); if (n) n.o.position.copy(n.p).add(new THREE.Vector3(.16 * stretch, 0, 0)); }
    turn(J('cat_tail'), 0, 1.6 * Math.sin(a * 2.5 * Math.PI) * bump(a, .02, .98), .9 * bump(a, .05, .9));
  } },
  // the tall clock: its hands spin round, a soft chime, its little door swings open on the pendulum swinging, then
  // closes, and the hands come back to their hour
  { name: 'clock', dur: 3.4, chimes: [.3, .5], anim: (a, J, P) => {
    for (const [h, f] of [['clock_hand_0', 1], ['clock_hand_1', 3]]) turn(J(h), -Math.PI * 2 * f * ease(a / .3), 0, 0);
    const open = bump(a, .28, .94);
    if (P.door) P.door.rotation.y = -1.9 * open;
    if (P.open) P.open(open);
    const pd = J('clock_pendulum'); if (pd) turn(pd, .28 * Math.sin(a * 12 * Math.PI) * Math.min(1, open * 2), 0, 0);
    P.own(a > 0 && a < 1);
  } },
  // the loose page lifts high on a draught, turns over in the air and floats back down, rocking, to lie as it was
  { name: 'desk_page', dur: 3.0, anim: (a, J) => {
    const n = J('desk_page'); if (!n) return;
    const up = Math.sin(Math.PI * Math.min(1, a / .9)) ** 1.3, side = Math.sin(Math.PI * a) * (1 - .4 * a);
    n.o.position.copy(n.p).add(new THREE.Vector3(-.1 * up, .75 * up, .28 * side + .06 * Math.sin(a * 5 * Math.PI) * up));
    turn(n, .5 * Math.sin(a * 5 * Math.PI) * up, .8 * up, .9 * up + .3 * Math.sin(a * 6 * Math.PI) * up);
  } },
];
const GLASS_R = .0126;          // the eyepiece's glass, its radius in metres (measured on the close render)
const SHIFT_ROOM = .045;        // the pointer's shift, as a share of the view kept free round it (about 2% of the frame)
// the church as the page holds it (lab3d.js churchFrame): covering the screen a little larger than it, held at the top
const CHURCH_ZOOM = 1.05, CHURCH_SHIFT = .02, CHURCH_FOCUS = .5;   // as the page and the lab frame the church in the stone

// variant 'dead' (the owner: "zoom out to blakes study first. this time its changed. no more cat. fire is out. Blake found
// dead at his desk"): the same room in console 11's renders of it so (wide_dead_*, far_dead_*), the cat never wakes, and
// the diary on the desk (study_dead.json) is where the page's pulse sits: diaryScreen()
export function createStudy(canvas, { onEvent, variant } = {}) {
  const V = variant === 'dead';
  const mobile = matchMedia('(pointer: coarse)').matches;
  const renderer = new THREE.WebGLRenderer({ canvas, antialias: false, powerPreference: 'high-performance' });
  renderer.debug.checkShaderErrors = false;   // (Safari on the phone threw on an empty shader log; skipping the check is faster too)
  renderer.setPixelRatio(Math.min(devicePixelRatio || 1, mobile ? 1.5 : 2));
  let W = 1, H = 1;
  const scene = new THREE.Scene(); renderer.setClearColor(0x000000, 0);   // clear alpha 0: nothing there counts as the room, not the glasses
  const camera = new THREE.PerspectiveCamera(21.2, 16 / 9, .01, 60); camera.matrixAutoUpdate = false;
  // out: the move out of the eyepiece to the diorama, 0 to 1
  // cue: the field glasses calling (they throb on each heartbeat); pulse: the heartbeat, set by the page; warp: the
  // eyepiece's glass bending out past the screen's edges, 0 to 1
  const st = { out: 0, cue: 0, pulse: 0, warp: 0 };

  // the painting, laid on the room from its camera; where that camera did not see a surface, the clay, dim
  const wideVP = new THREE.Matrix4(), wideDepthRT = new THREE.WebGLRenderTarget(2048, 1152);
  wideDepthRT.depthTexture = new THREE.DepthTexture(2048, 1152); wideDepthRT.depthTexture.type = THREE.UnsignedIntType;
  // and, once it is painted, the far painting (far_camera, the end of the move out: the whole room with the house round
  // it), laid where the wide one does not reach, its edge feathered into it
  const farVP = new THREE.Matrix4(), farDepthRT = new THREE.WebGLRenderTarget(2048, 1152);
  farDepthRT.depthTexture = new THREE.DepthTexture(2048, 1152); farDepthRT.depthTexture.type = THREE.UnsignedIntType;
  const paintU = { cutOn: { value: 0 }, cutInv: { value: new THREE.Matrix4() }, paint: { value: null }, wideDepth: { value: wideDepthRT.depthTexture }, wideVP: { value: wideVP }, widePos: { value: new THREE.Vector3() }, magK: { value: 1 },
    farPaint: { value: null }, farDepth: { value: farDepthRT.depthTexture }, farVP: { value: farVP }, hasFar: { value: 0 }, farK: { value: 0 } };
  const roomMat = new THREE.ShaderMaterial({ uniforms: paintU,
    vertexShader: `attribute vec3 rest; varying vec3 vW, vN, vR; void main() { vec4 w = modelMatrix * vec4(position, 1.0); vW = w.xyz; vR = rest; vN = normalize(mat3(modelMatrix) * normal); gl_Position = projectionMatrix * viewMatrix * w; }`,
    fragmentShader: `uniform sampler2D paint, wideDepth, farPaint, farDepth; uniform mat4 wideVP, farVP, cutInv; uniform float cutOn; uniform vec3 widePos; uniform float magK, hasFar, farK; varying vec3 vW, vN, vR;
      void main() {
        // the clock's case front, inside the door's frame, while the door stands open
        if (cutOn > .5) { vec3 l = (cutInv * vec4(vW, 1.0)).xyz; if (l.x > .1 && l.x < .1205 && l.y > .65 && l.y < 1.47 && abs(l.z) < .12) discard; }
        vec4 c = wideVP * vec4(vR, 1.0); vec3 n = c.xyz / c.w; vec2 uv = n.xy * .5 + .5; float z = n.z * .5 + .5;
        // how many screen pixels each of the painting's pixels covers here (alpha, eighths), so the lens keeps it soft
        float mag = distance(vR, widePos) / max(distance(vW, cameraPosition), 1e-4) * magK;
        float inside = step(0.0, uv.x) * step(uv.x, 1.0) * step(0.0, uv.y) * step(uv.y, 1.0) * step(0.0, c.w);
        float seen = inside * step(z, texture2D(wideDepth, uv).r + .0004);
        vec3 clay = vec3(.07, .055, .045) * (.35 + .65 * max(dot(normalize(vN), normalize(vec3(-.5, .8, .3))), 0.0));
        if (inside > .5) { clay = vec3(0.0); for (int i = 0; i < 8; i++) { float an = float(i) * .785398; clay += texture2D(paint, clamp(uv + vec2(cos(an), sin(an) * 1.78) * .012, .001, .999)).rgb; } clay *= .1; }
        vec3 col = clay; float fseen = 0.0; vec3 fcol = clay;
        if (hasFar > .5) {
          vec4 cf = farVP * vec4(vR, 1.0); vec3 nf = cf.xyz / cf.w; vec2 uf = nf.xy * .5 + .5;
          float inF = step(0.0, uf.x) * step(uf.x, 1.0) * step(0.0, uf.y) * step(uf.y, 1.0) * step(0.0, cf.w);
          fseen = inF * step(nf.z * .5 + .5, texture2D(farDepth, uf).r + .0004); fcol = texture2D(farPaint, uf).rgb;
          col = mix(clay, fcol, fseen);
        }
        vec2 ed = min(uv, 1.0 - uv); float feather = hasFar > .5 ? smoothstep(0.0, .03, min(ed.x, ed.y)) : 1.0;
        vec3 outc = mix(col, texture2D(paint, uv).rgb, seen * feather * (1.0 - farK * fseen));
        gl_FragColor = vec4(outc, min(.95, mag / 8.0));   // alpha under 1: the room
      }` });
  // the field glasses up close are their own: dark lacquered brass and leather, catching the window's light along their
  // edges; out in the room they wear the painting like everything else
  const glassesU = { near: { value: 1 } };
  const glassesMat = new THREE.ShaderMaterial({ uniforms: { ...paintU, ...glassesU },
    vertexShader: `varying vec3 vW, vN; void main() { vec4 w = modelMatrix * vec4(position, 1.0); vW = w.xyz; vN = normalize(mat3(modelMatrix) * normal); gl_Position = projectionMatrix * viewMatrix * w; }`,
    fragmentShader: `uniform sampler2D paint, wideDepth; uniform mat4 wideVP; uniform float near; varying vec3 vW, vN;
      void main() {
        vec4 c = wideVP * vec4(vW, 1.0); vec2 uv = c.xy / c.w * .5 + .5;
        vec3 v = normalize(cameraPosition - vW), nn = normalize(vN); if (dot(nn, v) < 0.0) nn = -nn;
        float lit = max(dot(nn, normalize(vec3(-.75, .45, .5))), 0.0), rim = pow(1.0 - max(dot(nn, v), 0.0), 3.0);
        // black leather over brass: dark, with the window's warm light along the edges facing it
        vec3 own = vec3(.05, .04, .032) * (.6 + .8 * lit) + vec3(.75, .52, .3) * pow(lit, 4.0) * .35 + vec3(.6, .42, .26) * rim * .5;
        gl_FragColor = vec4(mix(texture2D(paint, uv).rgb, own, near), 1.0);   // alpha 1: the glasses
      }` });

  let eye = new THREE.Vector3(), eyeL = new THREE.Vector3(), cams = null, glassesNodes = [];
  const loader = new GLTFLoader(); loader.setMeshoptDecoder(MeshoptDecoder);
  // every asset carries the build's key (this module's own ?v=), so a browser never mixes stale files with new ones
  const AV = '?' + (new URL(import.meta.url).searchParams.toString() || 'v=a1');
  const keyed = u => /^(data|blob):/.test(u) || u.includes('?') ? u : u + AV;
  const json = u => fetch(keyed(u)).then(r => r.json());
  const tex = u => new THREE.TextureLoader().loadAsync(keyed(u)).then(t => { t.minFilter = THREE.LinearFilter; t.generateMipmaps = false; return t; });
  // the field glasses' own model (17's, textured: brass, leather, the eyecups, the glass), placed in the room already
  const glassesLoad = loader.loadAsync(keyed('models/web/study_glasses.glb')).catch(() => null);
  const hoverLoad = loader.loadAsync(keyed('models/web/study_hover.glb')).catch(() => null);
  const catLoad = loader.loadAsync(keyed('models/web/study_cat.glb')).catch(() => null);
  // the same two renders with the cat gone (only a box round the cat differs), shown while the live cat is up; loaded
  // only once the room is ready, so they never hold up the first frame
  const spare = [];   // textures swapped in and out, freed with the rest
  const nocatLoad = () => Promise.all([tex(BASE + 'wide_nocat_paint_2x.webp').catch(() => null), tex(BASE + 'far_nocat_paint.webp').catch(() => null)]);
  const farLoad = Promise.all([json(BASE + 'far_camera.json'), (V ? tex(BASE + 'far_dead_paint.webp').catch(() => tex(BASE + 'far_paint.webp')) : tex(BASE + 'far_paint.webp'))]).catch(() => null);
  const deadLoad = V ? json(BASE + 'study_dead.json').catch(() => null) : Promise.resolve(null);
  const ready = Promise.all([loader.loadAsync(keyed(BASE + 'study.glb')), json(BASE + 'wide_camera.json'), json(BASE + 'close_camera.json'), (V ? tex(BASE + 'wide_dead_paint_2x.webp').catch(() => tex(BASE + 'wide_paint_2x.webp')) : tex(BASE + 'wide_paint_2x.webp')), glassesLoad, farLoad, hoverLoad, deadLoad]).then(([g, wj, cj, paint, gg, far, hv, dj]) => {
    paintU.paint.value = paint;
    const room = g.scene; room.updateMatrixWorld(true);
    const fg = room.getObjectByName('field_glasses'), ec = room.getObjectByName('eyepiece_center');
    if (ec) ec.getWorldPosition(eye);
    // the room, all of it that never moves, merged into one draw; the glasses kept apart under their own material
    const inGlasses = o => { for (let p = o; p; p = p.parent) if (p === fg) return true; return false; };
    const list = [], drop = [];
    const pieceRoots = PIECES.map(p => room.getObjectByName(p.name)).filter(Boolean);
    const inPiece = o => { for (let x = o; x; x = x.parent) if (pieceRoots.includes(x)) return true; return false; };
    room.traverse(o => {
      if (!o.isMesh) return;
      if (fg && inGlasses(o)) { o.material = glassesMat; glassesNodes.push(o); return; }
      if (inPiece(o)) {
        const r = new Float32Array(o.geometry.attributes.position.count * 3), v = new THREE.Vector3(), a = o.geometry.attributes.position;
        for (let i = 0; i < a.count; i++) { v.fromBufferAttribute(a, i).applyMatrix4(o.matrixWorld); r[i * 3] = v.x; r[i * 3 + 1] = v.y; r[i * 3 + 2] = v.z; }
        o.geometry.setAttribute('rest', new THREE.BufferAttribute(r, 3)); o.material = roomMat; return;
      }
      const geo = o.geometry.index ? o.geometry.toNonIndexed() : o.geometry.clone();
      const out = new THREE.BufferGeometry();
      for (const n of ['position', 'normal']) { const a = geo.attributes[n]; if (!a) continue; const f = new Float32Array(a.count * 3);
        for (let i = 0; i < a.count; i++) for (let c = 0; c < 3; c++) f[i * 3 + c] = a.getComponent(i, c); out.setAttribute(n, new THREE.BufferAttribute(f, 3)); }
      geo.dispose(); if (!out.attributes.normal) out.computeVertexNormals();
      out.applyMatrix4(o.matrixWorld); out.setAttribute('rest', out.attributes.position.clone());
      list.push(out); drop.push(o);
    });
    for (const o of drop) { o.parent.remove(o); o.geometry.dispose(); }
    const merged = mergeGeometries(list, false); list.forEach(x => x.dispose());
    const roomMesh = new THREE.Mesh(merged, roomMat); roomMesh.matrixAutoUpdate = false;
    scene.add(roomMesh);
    deadInfo = { dj, wj, roomMesh };
    // the pieces that move, still in their places in the room
    for (const p of PIECES) { const o = room.getObjectByName(p.name); if (!o) continue;
      const parent = o.parent; o.updateMatrixWorld(true); const m = o.matrixWorld.clone(); scene.add(o); o.matrixAutoUpdate = true;
      m.decompose(o.position, o.quaternion, o.scale); p.node = o; p.rest = new Map();
      o.traverse(x => { if (x.name) p.rest.set(x.name, { o: x, q: x.quaternion.clone(), p: x.position.clone(), s: x.scale.clone() }); });
      p.J = name => p.rest.get(name); p.P = { own: () => {} };
      if (p.name === 'clock') clockExtras(p, o);
      if (p.name === 'cat' && hv) catFur(p, o, hv.scene);
      if (p.name === 'cat') catLoad.then(cg => cg && catRig(p, o, cg));
      const bb = new THREE.Box3().setFromObject(o); p.centre = bb.getCenter(new THREE.Vector3()); p.radius = Math.max(.05, bb.getSize(new THREE.Vector3()).length() / 2); }
    if (gg) {
      // the textured glasses in place of the clay ones; up close they are themselves, lit by the window and the room;
      // out in the room they wear the painting like everything else
      const tg = gg.scene; scene.add(tg); tg.updateMatrixWorld(true);
      const e2 = tg.getObjectByName('eyepiece_center'); if (e2) e2.getWorldPosition(eye);
      tg.traverse(o => { if (!o.isMesh) return; const m = o.material;
        m.onBeforeCompile = sh => {
          Object.assign(sh.uniforms, { paint: paintU.paint, wideVP: paintU.wideVP, near: glassesU.near });
          sh.vertexShader = 'varying vec3 vWp;\n' + sh.vertexShader.replace('#include <worldpos_vertex>', '#include <worldpos_vertex>\n vWp = (modelMatrix * vec4(transformed, 1.0)).xyz;');
          sh.fragmentShader = 'uniform sampler2D paint; uniform mat4 wideVP; uniform float near; varying vec3 vWp;\n' + sh.fragmentShader.replace('#include <colorspace_fragment>', `
            { vec4 c = wideVP * vec4(vWp, 1.0); vec3 pc = texture2D(paint, c.xy / c.w * .5 + .5).rgb; gl_FragColor.rgb = mix(pow(pc, vec3(2.2)), gl_FragColor.rgb, near); gl_FragColor.a = 1.0; }
            #include <colorspace_fragment>`);
        };
        m.needsUpdate = true; });
      // the window's low warm light from the west, and the room's own glow round them
      const sun = new THREE.DirectionalLight(0xffc89a, 2.4); sun.position.copy(eye).add(new THREE.Vector3(-.92, .26, .3).multiplyScalar(5)); sun.target.position.copy(eye);
      scene.add(sun, sun.target, new THREE.HemisphereLight(0x8a6a50, 0x1a120c, .6));
      scene.environment = roomEnv();
    } else if (fg) scene.add(fg);
    if (gg && fg) fg.parent && fg.parent.remove(fg);
    fg && fg.updateMatrixWorld(true);
    // the two cameras: the same turn, the close one at the eyepiece and the wide one out at the diorama
    const cam = j => ({ pos: new THREE.Vector3().fromArray(j.position), q: new THREE.Quaternion().fromArray(j.quaternion), P: new THREE.Matrix4().fromArray(j.projectionMatrix), j });
    cams = { wide: cam(wj), close: cam(cj) };
    // the one painting is laid from its own camera: the far one (the end of the move out: the whole room with the house
    // round it) once it is painted, until then the wide one
    let src = cams.wide;
    if (far) { const [fj, fp] = far, P = fj.projectionMatrix ? new THREE.Matrix4().fromArray(fj.projectionMatrix) : cams.wide.P.clone();
      if (!fj.projectionMatrix) { const e = P.elements, n = fj.near, f = fj.far; e[10] = -(f + n) / (f - n); e[14] = -2 * f * n / (f - n); }
      cams.far = { pos: new THREE.Vector3().fromArray(fj.position), q: new THREE.Quaternion().fromArray(fj.quaternion), P, j: fj };
      const fv = new THREE.Matrix4().compose(cams.far.pos, cams.far.q, new THREE.Vector3(1, 1, 1)).invert(); farVP.multiplyMatrices(P, fv);
      const fd = new THREE.PerspectiveCamera(); fd.matrixAutoUpdate = false; fd.matrixWorld.compose(cams.far.pos, cams.far.q, new THREE.Vector3(1, 1, 1)); fd.matrixWorldInverse.copy(fv);
      fd.projectionMatrix.copy(P); fd.projectionMatrixInverse.copy(P).invert();
      { const _dm = new THREE.MeshBasicMaterial({ colorWrite: false }); scene.overrideMaterial = _dm; renderer.setRenderTarget(farDepthRT); renderer.render(scene, fd); renderer.setRenderTarget(null); scene.overrideMaterial = null; _dm.dispose(); }   // depth only: the room's own material reads this very depth (Safari drops the draw)
      paintU.farPaint.value = fp; paintU.hasFar.value = 1; }
    cams.end = cams.far || src;
    const wv = new THREE.Matrix4().compose(src.pos, src.q, new THREE.Vector3(1, 1, 1)).invert();
    wideVP.multiplyMatrices(src.P, wv); paintU.widePos.value.copy(src.pos);
    // what the painting's camera saw, as depth, once
    const dc = new THREE.PerspectiveCamera(); dc.matrixAutoUpdate = false; dc.matrixWorld.compose(src.pos, src.q, new THREE.Vector3(1, 1, 1)); dc.matrixWorldInverse.copy(wv);
    dc.projectionMatrix.copy(src.P); dc.projectionMatrixInverse.copy(src.P).invert();
    { const _dm = new THREE.MeshBasicMaterial({ colorWrite: false }); scene.overrideMaterial = _dm; renderer.setRenderTarget(wideDepthRT); renderer.render(scene, dc); renderer.setRenderTarget(null); scene.overrideMaterial = null; _dm.dispose(); }   // depth only: the room's own material reads this very depth (Safari drops the draw)
    // the move: from the eyepiece out along the line through the wide camera, to the painting's own camera
    eyeL.copy(eye);
    path.R = cams.wide.pos.distanceTo(eye) / cams.close.pos.distanceTo(eye);
    const END = END_ASKED || cams.end.pos.distanceTo(eye) / cams.wide.pos.distanceTo(eye);
    path.kEnd = 1 + Math.log(END) / Math.log(path.R);
    resize();
  });

  // what the glasses' brass and glass reflect: a dim warm room with the bright windows to the west
  function roomEnv() {
    const es = new THREE.Scene();
    es.add(new THREE.Mesh(new THREE.SphereGeometry(5, 32, 16), new THREE.ShaderMaterial({ side: THREE.BackSide,
      vertexShader: `varying vec3 d; void main() { d = normalize(position); gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0); }`,
      fragmentShader: `varying vec3 d; void main() {
        float win = pow(max(dot(d, normalize(vec3(-.92, .26, .3))), 0.0), 8.0);
        gl_FragColor = vec4(vec3(.06, .045, .035) + vec3(.25, .17, .1) * smoothstep(-.2, .6, d.y) + vec3(3.0, 1.9, 1.1) * win, 1.0); }` })));
    const pm = new THREE.PMREMGenerator(renderer), t = pm.fromScene(es, .02).texture; pm.dispose();
    es.traverse(o => { if (o.geometry) o.geometry.dispose(); if (o.material) o.material.dispose(); });
    return t;
  }

  // the frame: the room drawn with its depth, then the lens (the focus and the miniature's band) and the glass, in one pass
  const rt = new THREE.WebGLRenderTarget(1, 1); rt.texture.colorSpace = THREE.SRGBColorSpace; rt.depthTexture = new THREE.DepthTexture(1, 1); rt.depthTexture.type = THREE.UnsignedIntType;
  const lensU = { tColor: { value: rt.texture }, tDepth: { value: rt.depthTexture }, church: { value: null }, res: { value: new THREE.Vector2(1, 1) },
    near: { value: .01 }, far: { value: 60 }, focusZ: { value: 1 }, atRoom: { value: 0 }, macro: { value: 0 }, focusUv: { value: new THREE.Vector2(.5, .5) }, band: { value: 0 }, blurPx: { value: 10 }, fzTex: { value: null }, dof: { value: .45 }, time: { value: 0 }, fireOn: { value: 0 }, fireZ: { value: 1 }, firePx: { value: new THREE.Vector3() }, ...lensUniforms(),
    eyePx: { value: new THREE.Vector3(0, 0, 1) }, csize: { value: new THREE.Vector2(1, 1) }, csc: { value: 1 }, cmid: { value: new THREE.Vector2() }, cshift: { value: new THREE.Vector2() }, churchA: { value: 1 }, throb: { value: 0 }, warp: { value: 0 } };
  const lens = new THREE.Mesh(new THREE.PlaneGeometry(2, 2), new THREE.ShaderMaterial({ uniforms: lensU, depthTest: false, depthWrite: false,
    vertexShader: `varying vec2 vUv; void main() { vUv = uv; gl_Position = vec4(position.xy, 0.0, 1.0); }`,
    fragmentShader: `#include <packing>
      uniform sampler2D tColor, tDepth, church, fzTex; uniform float dof, time, fireOn, fireZ; uniform vec3 firePx; uniform vec2 res, focusUv, csize, cmid, cshift; uniform vec3 eyePx; uniform float throb, warp, near, far, focusZ, atRoom, macro, band, blurPx, csc, churchA; varying vec2 vUv;
      float viewZ(vec2 p) { return -perspectiveDepthToViewZ(texture2D(tDepth, p).x, near, far); }
      float hF(vec2 p) { return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453); }
      float nF(vec2 p) { vec2 i = floor(p), f = fract(p); f = f * f * (3.0 - 2.0 * f); return mix(mix(hF(i), hF(i + vec2(1, 0)), f.x), mix(hF(i + vec2(0, 1)), hF(i + vec2(1, 1)), f.x), f.y); }
      float fbmF(vec2 p) { float a = .5, s = 0.0; for (int i = 0; i < 4; i++) { s += a * nF(p); p = p * 2.03 + 1.7; a *= .5; } return s; }
      ${LENS_GLSL}
      void main() {
        float z = viewZ(vUv), fz = mix(focusZ, viewZ(focusUv), atRoom);
        // coming out of the glasses: out of focus by how far in front of or behind the eyepiece, as a share of it (so up
        // close the room is a deep blur); on the diorama, the miniature's lens in 3D (lens.js): the upright plane in focus
        // square to the camera's heading, everything as far along the ground as the point pointed at sharp top to bottom
        float fd = texture2D(fzTex, vec2(.5)).x;
        float blur = mix(smoothstep(.02, .5, abs(z - fz) / fz), lensCoc(lensDepth(tDepth, vUv), fd, dof), atRoom);
        // close to the glasses, everything but the glasses is deep in the blur (the painting is far too magnified there)
        float ga = texture2D(tColor, vUv).a, glasses = step(.97, ga), mag = ga * 8.0;
        blur = max(blur, macro * (1.0 - glasses));
        blur = max(blur, smoothstep(1.7, 3.2, mag) * (1.0 - glasses) * .85);
        vec2 px = 1.0 / res * blur * blurPx;
        float turn = fract(sin(dot(gl_FragCoord.xy, vec2(12.9898, 78.233))) * 43758.5453) * 6.2831853;
        vec3 col;
        if (atRoom > .5) col = blur < .02 ? texture2D(tColor, vUv).rgb : lensGather(tColor, tDepth, vUv, min(1.0, blur), px, fd, dof, turn);
        else { vec3 soft = vec3(0.0);
          for (int i = 0; i < 32; i++) { float a = float(i) * 2.39996323 + turn, r = sqrt((float(i) + .5) / 32.0); soft += texture2D(tColor, vUv + px * r * vec2(cos(a), sin(a))).rgb; }
          col = mix(texture2D(tColor, vUv).rgb, soft / 32.0, min(1.0, blur * 1.5)); }
        // the eyepiece's glass: the church in it, as the page held it, growing smaller with the glass
        vec2 p = vec2(vUv.x * res.x, (1.0 - vUv.y) * res.y);
        float R = eyePx.z * (1.0 + 4.0 * warp * warp);
        float d = length(p - eyePx.xy), inG = 1.0 - smoothstep(R - 1.5, R + .5, d);
        if (inG > 0.0 && churchA > 0.0) {
          float rr = min(1.0, d / max(R, 1.0)), bulge = .45 * sin(3.14159 * warp);
          vec2 pw = eyePx.xy + (p - eyePx.xy) * (1.0 - bulge * (1.0 - rr * rr));
          vec2 ip = (pw - eyePx.xy - cshift) / csc + cmid;
          vec2 cu = vec2(ip.x / csize.x, 1.0 - ip.y / csize.y);
          vec3 ch = texture2D(church, clamp(cu, .001, .999)).rgb;
          // past the painting's edge the glass is dark, the church's sky going down into it
          vec2 out2 = max(-cu, cu - 1.0) * csize / max(csize.x, csize.y);
          ch *= 1.0 - smoothstep(-.03, .02, max(out2.x, out2.y));
          ch *= 1.0 - .35 * smoothstep(.75, 1.0, rr) * (1.0 - warp);                       // the glass darkening to its rim
          ch += vec3(.9, .85, .8) * .05 * smoothstep(.5, .0, length((p - eyePx.xy) / eyePx.z - vec2(-.35, -.4)));   // a soft reflection
          col = mix(col, ch, inG * churchA);
        }
        // the field glasses calling: a warm throb of light round them on each heartbeat
        if (throb > 0.0) { float gr = min(max(eyePx.z * 6.0, 34.0), 160.0) * (1.0 + .25 * throb); col += vec3(1.0, .62, .32) * throb * .9 * exp(-d * d / (gr * gr)); }
        // the fire in the grate, always burning (the owner): flames licking up off the logs, flickering, and their light
        // breathing on the hearth round them; hidden by anything standing in front of the firebox
        if (fireOn > 0.0 && firePx.z > 2.0) {
          vec2 q = (p - firePx.xy) / firePx.z;              // in metres at the fire, y down
          float front = fireZ - viewZ(vUv);
          float vis = smoothstep(-.25, -.05, -front) * fireOn;
          if (vis > 0.0 && abs(q.x) < .45 && q.y < .12 && q.y > -.55) {
            vec2 fq = vec2(q.x * 7.0, -q.y * 5.0);
            float rise = time * 1.7, n = fbmF(vec2(fq.x, fq.y - rise)) * .7 + fbmF(vec2(fq.x * 2.1 + 3.0, fq.y * 1.7 - rise * 1.6)) * .35;
            float shape = (1.0 - smoothstep(.12, .4, abs(q.x) + (-q.y) * .35)) * smoothstep(.12, .02, q.y);
            float h = clamp((-q.y) / (.42 * (.75 + .5 * n)), 0.0, 1.0);
            float flame = smoothstep(.35, .75, n * shape * (1.15 - h));
            vec3 fc = mix(vec3(1.0, .85, .45), vec3(.95, .3, .05), h) * (1.2 - .4 * h);
            col = mix(col, max(col, fc), flame * vis);
            col += vec3(1.0, .55, .22) * flame * .25 * vis;
          }
          float flick = .75 + .25 * sin(time * 9.1) * sin(time * 5.3 + 1.0) + .1 * sin(time * 17.0);
          col += vec3(1.0, .5, .2) * .12 * flick * fireOn * exp(-dot(q * vec2(1.0, 1.6), q * vec2(1.0, 1.6)) / .5) * smoothstep(-.4, .0, -front + .3);
        }
        gl_FragColor = vec4(col, 1.0);
      }` }));
  const focusT = makeFocus(renderer);
  const post = new THREE.Scene(); post.add(lens); const flat = new THREE.OrthographicCamera(-1, 1, 1, -1, 0, 1);

  // the move ends on the same straight line at the far render's camera, 0.88 times the painting's distance (the owner:
  // "zoomed in more by default dont zoom out so much its pretty in there", then "if u already did do more"): the room's
  // inside fills the frame, its wall tops at the edges, still a miniature from above
  const END_ASKED = +new URLSearchParams(location.search).get('end') || 0;
  const path = { R: 146, k0: 0, kEnd: 1 };
  // the view's window into the painting's lens: the screen's shape inside 16:9, with room kept round it for the shift
  const windowFor = () => {
    const aS = W / H, aP = 16 / 9; let hx, hy;
    if (aS < aP) { hy = 1 / (1 + SHIFT_ROOM); hx = hy * aS / aP; } else { hx = 1 / (1 + SHIFT_ROOM); hy = hx * aP / aS; }
    return { hx, hy };
  };
  let church = null, churchFrame = null; const churchShift0 = new THREE.Vector2();
  const setChurchFrame = () => {
    const iw = church.image.naturalWidth || church.image.width, ih = church.image.naturalHeight || church.image.height;
    const sc = Math.max(W / iw, H / ih) * CHURCH_ZOOM, hh = (H / 2 + CHURCH_SHIFT * H) / sc;
    lensU.csize.value.set(iw, ih); path.cmid0 = Math.max(hh, Math.min(ih - hh, CHURCH_FOCUS * ih)); lensU.cmid.value.set(iw / 2, path.cmid0);
    path.csc = sc;
    // a picture with its own framing (the next scene's first frame): its scale and middle as that scene has them
    if (churchFrame) { const f = churchFrame(iw, ih); path.csc = f.sc; path.cmid0 = f.my; lensU.cmid.value.set(f.mx, f.my); }
  };
  const resize = () => {
    W = canvas.clientWidth || innerWidth; H = canvas.clientHeight || innerHeight;
    renderer.setSize(W, H, false); const pr = renderer.getPixelRatio();
    rt.setSize(Math.round(W * pr), Math.round(H * pr)); lensU.res.value.set(W * pr, H * pr);
    lensU.blurPx.value = 14 * Math.min(W, H) / 800 * pr;
    if (cams) {
      // the move starts where the glass's circle reaches past the screen's corners
      const win = windowFor(), tanH = Math.tan(cams.close.j.fov * Math.PI / 360) * win.hy;
      const dStart = GLASS_R / (tanH * Math.hypot(1, W / H) * 1.02), d1 = cams.close.pos.distanceTo(eye);
      path.k0 = Math.log(dStart / d1) / Math.log(path.R);   // the same rate of growth as the rest of the move
    }
    if (church) setChurchFrame();
  };
  addEventListener('resize', resize); resize();

  // where the camera is along the move: k from k0 (the glass filling the screen) to 1 (the diorama), the distance to the
  // eyepiece growing by the same share each moment
  const posAt = k => {
    const u = (Math.pow(path.R, k) - 1) / (path.R - 1);
    return cams.close.pos.clone().lerp(cams.wide.pos, u);
  };
  const view = { x: 0, y: 0 }, look = { x: 0, y: 0 }, focusAt = new THREE.Vector2(.5, .5);
  let pointerActive = false, time = 0;
  const v3 = new THREE.Vector3();

  // the church in the stone, as the page holds it, and where the pointer had shifted it (px)
  const setChurch = (el, shift = { x: 0, y: 0 }, frame = null) => {
    churchFrame = frame;
    if (church) church.dispose();
    church = new THREE.Texture(el); church.colorSpace = THREE.NoColorSpace; church.minFilter = THREE.LinearFilter; church.generateMipmaps = false; church.needsUpdate = true;
    lensU.church.value = church; churchShift0.set(shift.x, shift.y); setChurchFrame();
  };

  const render = dt => {
    if (!cams) return;
    time += dt;
    const idleX = Math.sin(time * .17) * .55, idleY = Math.sin(time * .11 + 1.3) * .35, ease = 1 - Math.exp(-dt * 4);
    view.x += ((pointerActive ? look.x : idleX) - view.x) * ease; view.y += ((pointerActive ? look.y : idleY) - view.y) * ease;
    const k = path.k0 + (path.kEnd - path.k0) * st.out, pos = posAt(k);
    // the lens: the painting's own, its near and far set for where the camera is; the window slides from the eyepiece
    // (mid-screen at the start) to the painting's composition, with the pointer's shift inside it
    const d = pos.distanceTo(eye), n = Math.max(.004, d * .3), f = d + 40;
    // the glasses look out of the west window (close camera's turn); coming out, the view turns to the room's (the wide's),
    // eased so it settles before the room is seen whole
    const tw = THREE.MathUtils.smoothstep(st.out, .04, .55), qNow = cams.close.q.clone().slerp(cams.wide.q, tw);
    const P = cams.close.P.clone(), e = P.elements, ew = cams.wide.P.elements; for (const i of [0, 5, 8, 9]) e[i] += (ew[i] - e[i]) * tw;
    e[10] = -(f + n) / (f - n); e[14] = -2 * f * n / (f - n);
    camera.matrixWorld.compose(pos, qNow, new THREE.Vector3(1, 1, 1)); camera.matrixWorldInverse.copy(camera.matrixWorld).invert();
    const eyeN = eye.clone().applyMatrix4(camera.matrixWorldInverse).applyMatrix4(P);
    const win = windowFor(), wj = cams.end.j, foc = wj.focus || [wj.width / 2, wj.height / 2];
    const lx = 1 - win.hx * (1 + SHIFT_ROOM), ly = 1 - win.hy * (1 + SHIFT_ROOM);
    const cEnd = new THREE.Vector2(Math.max(-lx, Math.min(lx, foc[0] / wj.width * 2 - 1 + (panX || 0) * 2 * lx)), Math.max(-ly, Math.min(ly, 1 - foc[1] / wj.height * 2)));
    const s = THREE.MathUtils.smoothstep(st.out, .3, 1);
    const cx = eyeN.x + (cEnd.x - eyeN.x) * s + view.x * win.hx * SHIFT_ROOM * s, cy = eyeN.y + (cEnd.y - eyeN.y) * s - view.y * win.hy * SHIFT_ROOM * s;
    const T = new THREE.Matrix4().set(1 / win.hx, 0, 0, -cx / win.hx, 0, 1 / win.hy, 0, -cy / win.hy, 0, 0, 1, 0, 0, 0, 0, 1);
    camera.projectionMatrix.copy(T.multiply(P)); camera.projectionMatrixInverse.copy(camera.projectionMatrix).invert();
    camera.near = n; camera.far = f;
    // the glasses are their own model up close, the painting's once they are small in the room
    glassesU.near.value = 1 - THREE.MathUtils.smoothstep(d, .4, 2.5);
    // the glass on screen: its centre and radius in the frame's pixels
    const pr = renderer.getPixelRatio();
    v3.copy(eye).applyMatrix4(camera.matrixWorldInverse); const zc = -v3.z;
    const q = eye.clone().project(camera), ex = (q.x * .5 + .5) * W, ey = (-q.y * .5 + .5) * H;
    const rPx = GLASS_R / (zc * Math.tan(cams.close.j.fov * Math.PI / 360) * win.hy) * H / 2;
    lensU.eyePx.value.set(ex * pr, ey * pr, rPx * pr);
    if (church) {
      if (path.r0 == null || st.out === 0) path.r0 = rPx;
      // as the glass bends out, what is in it comes to the page's own framing of it, centred, the rim going past the screen
      const we = st.warp * st.warp * (3 - 2 * st.warp), rF = rPx + (path.r0 - rPx) * we, g = rF / path.r0;
      lensU.eyePx.value.set((ex + (W / 2 - ex) * we) * pr, (ey + (H / 2 - ey) * we) * pr, rPx * pr);
      // the church keeps covering the glass as it shrinks: in the first moments of the move it eases from the page's
      // own framing (so the hand-over is exact) to filling the circle
      const cover = 2 * rF / Math.min(lensU.csize.value.x, lensU.csize.value.y), sc = path.csc * g;
      const tc = THREE.MathUtils.smoothstep(st.out, 0, .08) * (1 - we);
      lensU.csc.value = sc * Math.pow(Math.max(1, cover / sc), tc) * pr;
      lensU.cmid.value.y = path.cmid0 + (lensU.csize.value.y / 2 - path.cmid0) * tc; lensU.cshift.value.set(churchShift0.x * g * pr, churchShift0.y * g * pr);
      // a few pixels across, the glass is the painting's own again
      lensU.churchA.value = THREE.MathUtils.smoothstep(rPx, 3, 12);
      lensU.warp.value = st.warp;
    }
    // the focus: on the eyepiece while the view comes out of it; on the diorama, where the pointer rests (or the
    // painting's own subject when it is left alone), with the miniature's band
    const atRoom = THREE.MathUtils.smoothstep(st.out, .75, 1);
    const fx = pointerActive ? (look.x + 1) * .5 : ex / W, fy = pointerActive ? (1 - look.y) * .5 : 1 - ey / H;
    focusAt.x += (fx - focusAt.x) * (1 - Math.exp(-dt * 8)); focusAt.y += (fy - focusAt.y) * (1 - Math.exp(-dt * 8));
    lensU.focusUv.value.set(ex / W + (focusAt.x - ex / W) * atRoom, (1 - ey / H) + (focusAt.y - (1 - ey / H)) * atRoom);
    lensU.band.value = atRoom; lensU.near.value = n; lensU.far.value = f;
    st.pulse *= Math.exp(-dt * 2.2); lensU.throb.value = st.cue * st.pulse;
    eyeAt.x = ex; eyeAt.y = ey;
    // the fire's place on screen (the logs in the grate, three.js: x .85, y .33, z 1.98) and its size: pixels per metre there
    { const fp = new THREE.Vector3(.85, .3, 1.99), vz = fp.clone().applyMatrix4(camera.matrixWorldInverse), c = fp.clone().project(camera);
      const pr2 = renderer.getPixelRatio(), ppm = Math.abs(camera.projectionMatrix.elements[5]) * H * pr2 / 2 / Math.max(.05, -vz.z);
      lensU.firePx.value.set((c.x * .5 + .5) * W * pr2, (1 - (c.y * .5 + .5)) * H * pr2, c.z < 1 && -vz.z > 0 ? ppm : 0); lensU.fireZ.value = -vz.z;
      lensU.time.value = time; lensU.fireOn.value = V ? 0 : THREE.MathUtils.smoothstep(st.out, .25, .5); }   // (dead: the fire is out)
    if (cams.far) {                                         // all the far render's by the rest, which is its own camera
      // a far camera nearer than the wide one sees all the way in: hand over early, close by the desk where the macro
      // blur hides the two renders crossing, so nothing is ever doubled out in the room
      const dw = cams.wide.pos.distanceTo(eye), de = cams.far.pos.distanceTo(eye);
      const [a0, a1] = de > dw ? [dw * 1.02, dw + (de - dw) * .97] : [de * .3, de * .42];
      paintU.farK.value = THREE.MathUtils.smoothstep(d, a0, a1); }
    paintU.magK.value = (H * pr / (paintU.paint.value.image.height || 2880)) / win.hy;
    animate(dt);
    lensU.atRoom.value = atRoom; lensU.focusZ.value = zc; lensU.macro.value = 1 - THREE.MathUtils.smoothstep(d, .25, 1.6);
    // up close the blur is a macro lens's: far wider, so the painting behind the glasses is only colour and light
    lensU.blurPx.value = 14 * Math.min(W, H) / 800 * pr * (1 + 4 * (1 - THREE.MathUtils.smoothstep(d, .08, 1.2)));
    renderer.setRenderTarget(rt); renderer.render(scene, camera);
    focusT.update(rt.depthTexture, lensU.focusUv.value, camera, dt, 5); lensU.fzTex.value = focusT.texture.value; setLensCamera(lensU, camera); lensU.lensFar.value = f * 2;
    renderer.setRenderTarget(null); renderer.render(post, flat);
  };

  const setPointer = (x, y) => { pointerActive = true; look.x = x; look.y = y; };
  // the point of the move where the glass's circle is a given share of the screen's height across (for the way back in:
  // it stops with the rim in view, and the glass bends out from there)
  const outAtRim = share => {
    const win = windowFor(), tanH = Math.tan(cams.close.j.fov * Math.PI / 360) * win.hy, fwd = new THREE.Vector3(0, 0, -1).applyQuaternion(cams.close.q);
    const rimAt = o => { const k = path.k0 + (path.kEnd - path.k0) * o, z = eye.clone().sub(posAt(k)).dot(fwd); return GLASS_R / (z * tanH) * H / 2 * 2 / H; };
    let a = 0, b = 1; for (let i = 0; i < 40; i++) { const m = (a + b) / 2; if (rimAt(m) > share) a = m; else b = m; } return (a + b) / 2;
  };
  // where the eyepiece is on screen this frame (CSS pixels)
  const eyeAt = { x: 0, y: 0 };
  // the diary: a ray from the far camera (or the wide) through its pixel onto the room, once, then on the screen each time
  let deadInfo = null, diary = null;
  const spotAt = {};
  const diaryScreen = (key = 'diary') => {
    let diary = spotAt[key];
    if (!diary && deadInfo && deadInfo.dj && cams) { const d = deadInfo.dj[key] || {}, f = d.far && cams.far ? ['far', d.far] : d.wide ? ['wide', d.wide] : null;
      if (f) { const c = cams[f[0]], pc = new THREE.PerspectiveCamera(); pc.matrixAutoUpdate = false; pc.matrixWorld.compose(c.pos, c.q, new THREE.Vector3(1, 1, 1));
        pc.matrixWorldInverse.copy(pc.matrixWorld).invert(); pc.projectionMatrix.copy(c.P); pc.projectionMatrixInverse.copy(c.P).invert();
        const ray = new THREE.Raycaster(); ray.setFromCamera(new THREE.Vector2(f[1][0] * 2 - 1, 1 - f[1][1] * 2), pc);
        const hit = ray.intersectObject(deadInfo.roomMesh, false)[0]; diary = spotAt[key] = hit ? hit.point : null; } }
    if (!diary) return null; const q = diary.clone().project(camera); return { x: (q.x * .5 + .5) * W, y: (-q.y * .5 + .5) * H };
  };
  // the cat in fur: 17's model of the same cat (its meshes match the clay's, node for node), black fur lit by the room;
  // its fur fades in over the painted cat as it wakes and out again as it curls back
  function catFur(p, cat, hs) {
    let fur = null; hs.traverse(x => { if (x.isMesh && x.material && /fur/.test(x.material.name)) fur = x.material; });
    if (!fur) return;
    fur.color.setRGB(.13, .11, .1); fur.roughness = .6; fur.envMapIntensity = 1.4; fur.metalness = 0; if ('sheen' in fur) { fur.sheen = .6; fur.sheenColor.setRGB(.5, .4, .32); fur.sheenRoughness = .5; }
    const furU = { furK: { value: 0 } };
    fur.onBeforeCompile = sh => {
      Object.assign(sh.uniforms, { paint: paintU.paint, wideVP: paintU.wideVP, furK: furU.furK });
      sh.vertexShader = 'attribute vec3 rest; varying vec3 vRp;\n' + sh.vertexShader.replace('#include <worldpos_vertex>', '#include <worldpos_vertex>\n vRp = rest;');
      sh.fragmentShader = 'uniform sampler2D paint; uniform mat4 wideVP; uniform float furK; varying vec3 vRp;\n' + sh.fragmentShader.replace('#include <colorspace_fragment>', `
        { vec4 c = wideVP * vec4(vRp, 1.0); vec3 pc = texture2D(paint, c.xy / c.w * .5 + .5).rgb; gl_FragColor.rgb = mix(pow(pc, vec3(2.2)), gl_FragColor.rgb, furK); gl_FragColor.a = 0.0; }
        #include <colorspace_fragment>`);
    };
    fur.needsUpdate = true;
    const meshes = []; cat.traverse(x => { if (x.isMesh) meshes.push(x); });
    p.P.fur = k => { furU.furK.value = k; for (const x of meshes) x.material = k > 0 ? fur : roomMat; };
    p.P.own = () => {};
  }
  // the cat itself (console 15: clay, Rigify, five actions): asleep it is the render's cat; woken it is this black cat,
  // which wakes, stands, takes a long stretch with its tail swishing, lies back down and curls up as it was. At either
  // end it wears the render's own pixels of itself (the plate with the cat, laid on from the render's camera, the same
  // pose), so the swap to and from the no-cat plate cannot be seen; in between it is black fur lit like the render:
  // the floor lamp's warm light from above, the fire's orange from the hearth, a soft sheen at its edges
  function catRig(p, stand, cg) {
    const cat = cg.scene; scene.add(cat); cat.visible = false;
    const fur = new THREE.MeshPhysicalMaterial({ color: 0x0e0b09, roughness: .7, metalness: 0, sheen: .5, sheenColor: new THREE.Color(.14, .095, .07), sheenRoughness: .45, envMapIntensity: .25 });
    const catU = { plateK: { value: 1 }, catWide: { value: null }, catFar: { value: null } };
    fur.onBeforeCompile = sh => {
      Object.assign(sh.uniforms, catU, { wideVP: paintU.wideVP, farVP: paintU.farVP, farK: paintU.farK });
      sh.vertexShader = 'varying vec3 vCw;\n' + sh.vertexShader.replace('#include <worldpos_vertex>', '#include <worldpos_vertex>\n vCw = (modelMatrix * vec4(transformed, 1.0)).xyz;');
      sh.fragmentShader = 'uniform sampler2D catWide, catFar; uniform mat4 wideVP, farVP; uniform float plateK, farK; varying vec3 vCw;\n' + sh.fragmentShader.replace('#include <colorspace_fragment>', `
        { vec4 a_ = wideVP * vec4(vCw, 1.0); vec3 pc = texture2D(catWide, a_.xy / a_.w * .5 + .5).rgb;
          vec4 b_ = farVP * vec4(vCw, 1.0); vec3 fc = texture2D(catFar, b_.xy / b_.w * .5 + .5).rgb;
          pc = mix(pc, fc, farK);
          // this pass writes its colour as is (no sRGB encode on the way out), as the room's plate is: so the fur's light,
          // worked out linear, is encoded here (and graded to the render's cat), and the render's pixels go in untouched
          gl_FragColor.rgb = mix(pow(max(gl_FragColor.rgb, 0.0), vec3(1.0 / 2.2)) * vec3(.72, .58, .66), pc, plateK); gl_FragColor.a = 0.0; }
        #include <colorspace_fragment>`);
    };
    cat.traverse(x => { if (x.isMesh) { x.material = fur; x.frustumCulled = false; } });
    // the room's light on it, only while it is up (nothing else in the room is lit by these): three's coordinates
    // from the Blender scene (x, z, -y): the floor lamp's bulb, the fire in the grate
    const lamp = new THREE.PointLight(0xffb070, 0, 4, 2); lamp.position.set(1.05, 1.42, .1);
    const fire = new THREE.PointLight(0xff7a30, 0, 5, 2); fire.position.set(.85, .42, 2.0);
    scene.add(lamp, fire);
    const mixer = new THREE.AnimationMixer(cat), act = {}; for (const c of cg.animations) { const a = mixer.clipAction(c); a.play(); a.enabled = true; a.setEffectiveWeight(0); act[c.name] = { a, d: c.duration }; }
    const standMeshes = []; stand.traverse(x => { if (x.isMesh) standMeshes.push(x); });
    // the sequence: wake, stand, stretch, stand back down, curl back up (the last two played backwards)
    const SEQ = [['wake', 1], ['stand', 1], ['stretch', 1], ['stand', -1], ['wake', -1]].filter(([n]) => act[n]);
    const total = SEQ.reduce((t, [n]) => t + act[n].d, 0) + .4;
    p.dur = total;
    // it lies still for .2 s at each end: there the render's pixels give way to the fur (and come back), and the room
    // keeps the plate with the cat (its shadow on the rug) until it moves
    const STILL = .2 / total, FADE = STILL;
    p.P.rig = a => {
      const on = a > 0 && a < 1, moving = a > STILL && a < 1 - STILL; cat.visible = on; for (const x of standMeshes) x.visible = !on;
      if (nocat) paintU.paint.value = moving ? nocat : paintMain;
      if (farNocat) paintU.farPaint.value = moving ? farNocat : farMain;
      const k = 1 - Math.min(1, a / FADE, (1 - a) / FADE); catU.plateK.value = nocat ? Math.max(0, Math.min(1, k)) : 0;
      catU.catWide.value = paintMain; catU.catFar.value = farMain || paintMain;
      lamp.intensity = on ? .9 : 0; fire.intensity = on && !V ? .6 : 0;
      let t = a * total - .2; for (const k in act) act[k].a.setEffectiveWeight(0);
      if (t < 0) t = 0;
      for (const [n, dir] of SEQ) { const d = act[n].d; if (t <= d || n === SEQ[SEQ.length - 1][0] && dir === SEQ[SEQ.length - 1][1]) { const A = act[n].a; A.setEffectiveWeight(1); A.time = dir > 0 ? Math.min(t, d) : Math.max(0, d - Math.min(t, d)); break; } t -= d; }
      if (act.tail_swish) { const A = act.tail_swish.a; A.setEffectiveWeight(on ? 1 - catU.plateK.value : 0); A.time = (a * total) % act.tail_swish.d; }
      mixer.update(0);
    };
    // the no-cat plates (1.7 MB) only for a viewer who goes for the cat: fetched when the pointer first comes near it,
    // uploaded to the GPU at once so the swap never stalls; until then the live cat plays over the render
    let nocat = null, farNocat = null, paintMain = paintU.paint.value, farMain = paintU.farPaint.value, asked = false;
    p.P.prefetch = () => {
      if (asked) return; asked = true;
      // the live cat is drawn, not rendered: 4x MSAA on the room's target from now on, so its outline is as soft as the
      // render's (only for a viewer who goes for the cat)
      if (renderer.capabilities.isWebGL2 && !rt.samples) { rt.samples = 4; rt.dispose(); }
      ready.then(nocatLoad).then(([w, f]) => {
        if (!w || !f) return;
        renderer.initTexture(w); renderer.initTexture(f);
        spare.push(w, f, paintU.paint.value, paintU.farPaint.value); nocat = w; farNocat = f; paintMain = paintU.paint.value; farMain = paintU.farPaint.value;
      });
    };
  }
  // the clock's door, which the painting shows shut: a panel over the case's front wearing the painting's own pixels of
  // it, hung on its edge; behind it, when it opens, the dark inside of the case and the pendulum, brass. While the clock
  // plays, its hands and pendulum are their own brass; at rest the painting's again
  function clockExtras(p, clock) {
    clock.updateMatrixWorld(true);
    const hinge = new THREE.Group(); hinge.position.set(.1235, 1.06, .12); clock.add(hinge);
    const g = new THREE.BoxGeometry(.004, .82, .24); g.translate(0, 0, -.12);
    const door = new THREE.Mesh(g, roomMat); hinge.add(door); hinge.updateMatrixWorld(true);
    const a = g.attributes.position, r = new Float32Array(a.count * 3), v = new THREE.Vector3();
    for (let i = 0; i < a.count; i++) { v.fromBufferAttribute(a, i).applyMatrix4(door.matrixWorld); r.set([v.x, v.y, v.z], i * 3); }
    g.setAttribute('rest', new THREE.BufferAttribute(r, 3));
    // the inside of the case: dark wood, seen through the open front
    const wood = new THREE.MeshStandardMaterial({ color: 0x3a2214, roughness: .7, metalness: 0, side: THREE.BackSide });
    const ig = new THREE.BoxGeometry(.19, .82, .24); const inside = new THREE.Mesh(ig, wood);
    inside.position.set(.015, 1.06, 0); inside.visible = false; clock.add(inside);
    const glow = new THREE.PointLight(0xe8a060, 0, 1.2, 2); glow.position.set(.09, 1.3, .05); clock.add(glow);   // made now, lit only while open
    const brass = new THREE.MeshStandardMaterial({ color: 0xd9a24a, metalness: .65, roughness: .28, emissive: 0x3a2408 });
    const own = [];
    clock.traverse(x => { if (x.isMesh && /clock_(hand|pendulum|weight)/.test(x.name + (x.parent ? ' ' + x.parent.name : ''))) own.push([x, x.material]); });
    const inv = new THREE.Matrix4();
    p.P = { door: hinge, inside, own: on => { for (const [x, m] of own) x.material = on ? brass : m; },
      open: k => { inside.visible = k > .005; glow.intensity = .55 * Math.min(1, k * 3); paintU.cutOn.value = k > .005 ? 1 : 0; paintU.cutInv.value.copy(inv.copy(clock.matrixWorld).invert()); } };
  }
  // the pointer resting on a piece wakes it, once the room is at rest; it must leave and come back to wake it again
  const qa = new THREE.Quaternion(), qb = new THREE.Quaternion(), ax = new THREE.Vector3();
  const animate = dt => {
    const px = (look.x + 1) * .5 * W, py = (look.y + 1) * .5 * H;
    for (const p of PIECES) {
      if (!p.node || (V && p.name === 'cat')) continue;
      const c = p.centre.clone().project(camera), cx = (c.x * .5 + .5) * W, cy = (-c.y * .5 + .5) * H;
      const e = p.centre.clone().add(new THREE.Vector3().setFromMatrixColumn(camera.matrixWorld, 0).multiplyScalar(p.radius)).project(camera);
      const r = Math.max(16, Math.abs((e.x - c.x) * .5 * W) * .55);   // inside the thing itself, not its neighbours
      const over = pointerActive && st.out >= 1 && Math.hypot(px - cx, py - cy) < r;
      if (p.P && p.P.prefetch && pointerActive && st.out > .9 && Math.hypot(px - cx, py - cy) < r * 3) p.P.prefetch();
      if (over && !p.was && p.t < 0) p.t = 0;
      p.was = over;
      if (p.t >= 0) {
        const tPrev = p.t; p.t += dt / p.dur; const a = Math.min(1, p.t);
        for (const c of p.chimes || []) if (tPrev < c && p.t >= c && onEvent) onEvent('chime');
        for (const r of p.rest.values()) { r.o.quaternion.copy(r.q); r.o.position.copy(r.p); r.o.scale.copy(r.s); }
        if (p.t >= 1) { p.t = -1; p.anim(1, p.J, p.P); for (const r of p.rest.values()) { r.o.quaternion.copy(r.q); r.o.position.copy(r.p); r.o.scale.copy(r.s); } p.P.own(false); if (p.P.door) { p.P.door.rotation.y = 0; p.P.open(0); } if (p.P.fur) p.P.fur(0); }
        else p.anim(a, p.J, p.P);
      }
    }
  };
  for (const p of PIECES) { p.t = -1; p.was = false; }
  const dispose = () => {
    removeEventListener('resize', resize);
    scene.traverse(o => { if (o.geometry) o.geometry.dispose(); for (const m of [].concat(o.material || [])) { for (const k in m) if (m[k] && m[k].isTexture) m[k].dispose(); m.dispose(); } });
    if (scene.environment) scene.environment.dispose();
    roomMat.dispose(); glassesMat.dispose(); lens.geometry.dispose(); lens.material.dispose();
    for (const t of new Set([...spare, paintU.paint.value, paintU.farPaint.value])) if (t) t.dispose(); if (church) church.dispose();
    wideDepthRT.dispose(); farDepthRT.dispose(); rt.dispose(); focusT.dispose(); renderer.dispose(); renderer.forceContextLoss();
  };

  // (the owner, on the phone: "let the camera drag") a tall screen shows a slice of the render; a finger dragging pans
  // across the whole width (-1 left edge, 1 right edge); 0 keeps the framing as it was
  var panX = 0; const setPan = x => { panX = Math.max(-1, Math.min(1, x)); };
  return { setPan, st, ready, render, setPointer, setChurch, dispose, renderer, camera, scene, pieces: PIECES, outAtRim, eyeScreen: () => ({ x: eyeAt.x, y: eyeAt.y }), diaryScreen, mouthScreen: () => diaryScreen('mouth'), get eye() { return eye; } };
}
