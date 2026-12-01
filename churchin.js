// Inside the Starry Wisdom church (P.1.7): the nave buried in dust, the ankh on the altar where the cross should be, the
// vestry with the forbidden books, the record book in cipher and the hidden door in the shelving. One finished Blender
// scene (models/src/build_churchin.py) rendered from two cameras at a man's eye with the same turn (nave, vestry; each its
// own lens) and once more with the
// book gone and the door open (vestry_open), projected on the room's own model (models/web/churchin/churchin.glb), a
// tilt-shift diorama the pointer is the lens of, as on the moor.
//
// The page drives it through st (all 0 to 1 unless said):
//   reveal   the cellar's dark melting away like ink, on the beat (0 black, 1 the nave)
//   move     from the nave to the vestry (one straight move, the turn never changing)
//   cue      what calls, throbbing on each pulse until observed: 1 the cipher book, 2 (in the nave) the way on to the
//            vestry, 3 the open hidden door; points().cue is where it is; pulse: the heartbeat, set by the page
//   take     the cipher book drawn off the shelf and up toward the eye
//   read     the book open and filling the screen with the shifting cipher; it closes and fades as read goes 1 -> 0 is
//            not used: the page runs read 0 -> 1 and the module closes the book over its last fifth
//   door     the hidden door swinging open (events 'click' as it starts, 'grind' just after)
//   descend  the twisting, motion-blurred way down the spiral stair (the loading room for the vault)
// Hovering a forbidden tome (once st.move is 1 and nothing else is open) zooms it up open big (Necronomicon pages),
// wavering, then shuts it back: event 'tome' (its index) as it opens, 'tomeShut' as it closes.
import * as THREE from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { MeshoptDecoder } from 'three/addons/libs/meshopt_decoder.module.js';
import { mergeGeometries } from 'three/addons/utils/BufferGeometryUtils.js';
import { LENS_GLSL, lensUniforms, setLensCamera, makeFocus } from './lens.js?v=b100';

const BASE = 'models/web/churchin/';
const SHIFT_ROOM = .045;   // the pointer's shift, as a share of the view kept free round it (about 2% of the frame)
const TOMES = ['forbidden_necronomicon', 'forbidden_eibon', 'forbidden_unaussprechlichen', 'forbidden_goules'];
const TOME_DUR = 3.2;      // seconds: up and open (.25), held wavering, shut and back (.3)
const ss = (x, a, b) => THREE.MathUtils.smoothstep(x, a, b);
// the doorway in the vestry's oak screen, as the nave's camera (a man standing in the aisle inside the doors) sees it
// between the piers: the way on to the vestry (Blender (-23.9, 7.1, 1.5); three's (x, z, -y))
const WAY = new THREE.Vector3(-23.9, 1.5, -7.1);

export function createChurchIn(canvas, { onEvent } = {}) {
  const mobile = matchMedia('(pointer: coarse)').matches;
  const renderer = new THREE.WebGLRenderer({ canvas, antialias: false, powerPreference: 'high-performance' });
  renderer.debug.checkShaderErrors = false;   // (Safari on the phone threw on an empty shader log; skipping the check is faster too)
  renderer.setPixelRatio(Math.min(devicePixelRatio || 1, mobile ? 1.5 : 2));
  let W = 1, H = 1;
  const scene = new THREE.Scene(); renderer.setClearColor(0x000000, 1);
  const camera = new THREE.PerspectiveCamera(21.2, 16 / 9, .05, 200); camera.matrixAutoUpdate = false;
  const st = { rise: 0, approach: 0, reveal: 0, move: 0, cue: 0, pulse: 0, take: 0, read: 0, door: 0, descend: 0 };
  const emit = (e, a) => { if (onEvent) onEvent(e, a); };

  // the renders, each laid on the room from its own camera; where a camera did not see a surface, the other's
  const mkDepth = () => { const r = new THREE.WebGLRenderTarget(2048, 1152); r.depthTexture = new THREE.DepthTexture(2048, 1152); r.depthTexture.type = THREE.UnsignedIntType; return r; };
  const naveRT = mkDepth(), vestRT = mkDepth();
  const paintU = { navePaint: { value: null }, naveDepth: { value: naveRT.depthTexture }, naveVP: { value: new THREE.Matrix4() }, navePos: { value: new THREE.Vector3() },
    vestPaint: { value: null }, openPaint: { value: null }, vestDepth: { value: vestRT.depthTexture }, vestVP: { value: new THREE.Matrix4() }, vestPos: { value: new THREE.Vector3() },
    vestK: { value: 0 }, openK: { value: 0 }, held: { value: 0 }, dim: { value: 1 }, magK: { value: 1 }, magV: { value: 1 }, glow: { value: 0 }, glowPos: { value: new THREE.Vector3() } };
  const roomMat = new THREE.ShaderMaterial({ uniforms: paintU,
    vertexShader: `attribute vec3 rest; attribute float own; varying vec3 vW, vR; varying float vOwn; void main() { vec4 w = modelMatrix * vec4(position, 1.0); vW = w.xyz; vR = rest; vOwn = own; gl_Position = projectionMatrix * viewMatrix * w; }`,
    fragmentShader: `uniform sampler2D navePaint, naveDepth, vestPaint, openPaint, vestDepth; uniform mat4 naveVP, vestVP; uniform vec3 navePos, vestPos, glowPos;
      uniform float vestK, openK, magK, magV, glow, held, dim; varying vec3 vW, vR; varying float vOwn;
      vec4 lay(sampler2D p, sampler2D d, mat4 vp, float feather) {
        vec4 c = vp * vec4(vR, 1.0); if (c.w <= 0.0) return vec4(0.0); vec3 n = c.xyz / c.w; vec2 uv = n.xy * .5 + .5;
        if (uv.x < 0.0 || uv.x > 1.0 || uv.y < 0.0 || uv.y > 1.0) return vec4(0.0);
        vec2 e = min(uv, 1.0 - uv); float k = smoothstep(0.0, feather, min(e.x, e.y)) * step(n.z * .5 + .5, texture2D(d, uv).r + .0012);
        return vec4(texture2D(p, uv).rgb, k);
      }
      void main() {
        float dv = max(distance(vW, cameraPosition), 1e-4);
        vec4 a = lay(navePaint, naveDepth, naveVP, .02);
        vec3 col = mix(vec3(.02, .018, .016), a.rgb, a.a);
        float mag = distance(vR, navePos) / dv * magK;
        if (vestK > 0.0) {
          vec4 b = lay(vestPaint, vestDepth, vestVP, .08);
          // the pieces that move (the door, the book) wear the closed render's own pixels of themselves; the rest of the
          // room takes the open plate once the door is opening, the well behind it dark in the plate
          if (openK > 0.0 && vOwn < .5) { vec4 o = lay(openPaint, vestDepth, vestVP, .08); b.rgb = mix(b.rgb, o.rgb, openK); }
          float k = b.a * vestK; col = mix(col, b.rgb, k); mag = mix(mag, distance(vR, vestPos) / dv * magV, k);
        }
        // the cipher book calling: a dim red-gold breath of light round it on the beat
        if (glow > 0.0) col += vec3(1.0, .5, .22) * glow * .55 * exp(-pow(distance(vW, glowPos) / .28, 2.0));
        // the record book in the hand: its own oxblood leather and brass, lit warm from the vestry's slit of light
        if (vOwn > 1.5 && held > 0.0) {
          vec3 nn = normalize(cross(dFdx(vW), dFdy(vW)));
          float lam = max(dot(nn, normalize(vec3(.4, .7, .6))), 0.0) * .8 + .2;
          float grain = fract(sin(dot(floor(vR * 300.0), vec3(12.9898, 78.233, 37.719))) * 43758.5453);
          vec3 own = vec3(.34, .1, .06) * (.85 + .3 * grain) * lam + vec3(.9, .55, .25) * pow(lam, 8.0) * .25;
          col = mix(col, own, held);
        }
        gl_FragColor = vec4(col * dim, min(.95, mag / 8.0));
      }` });

  const depthOnly = new THREE.MeshBasicMaterial({ colorWrite: false });
  let held = null;
  // dust in the air, live over the renders: motes drifting in the light that comes in (the low sun through the apse's
  // empty lancet down the nave, the narrow beam onto the ankh, the slit across the vestry's shelves), all but invisible
  // outside it. Three's coordinates: Blender (x, y, z) is (x, z, -y)
  const SHAFTS = [
    { o: new THREE.Vector3(-37, 5.6, 0), d: new THREE.Vector3(.99, -.12, -.07), r: .9, len: 30, c: new THREE.Color(1, .72, .45), n: 1400 },
    { o: new THREE.Vector3(-23.9, 16.5, 5.2), d: new THREE.Vector3(-30.45, 3.6, 0).sub(new THREE.Vector3(-23.9, 16.5, 5.2)).normalize(), r: .5, len: 14.5, c: new THREE.Color(1, .78, .5), n: 700 },
    { o: new THREE.Vector3(-26.6, 3.9, -9.8), d: new THREE.Vector3(-30.42, 1.4, -6.9).sub(new THREE.Vector3(-26.6, 3.9, -9.8)).normalize(), r: .35, len: 5.4, c: new THREE.Color(1, .66, .4), n: 600 } ];
  const motes = (() => {
    const N = SHAFTS.reduce((a, x) => a + x.n, 0), pos = new Float32Array(N * 3), seed = new Float32Array(N * 4); let i = 0;
    const t1 = new THREE.Vector3(), t2 = new THREE.Vector3(), v = new THREE.Vector3();
    for (const [k, sh] of SHAFTS.entries()) {
      t1.set(0, 1, 0).cross(sh.d).normalize(); t2.copy(sh.d).cross(t1).normalize();
      for (let j = 0; j < sh.n; j++, i++) {
        const a = Math.random() * 6.283, rr = sh.r * Math.sqrt(Math.random()) * 1.3;
        v.copy(sh.o).addScaledVector(sh.d, Math.random() * sh.len).addScaledVector(t1, Math.cos(a) * rr).addScaledVector(t2, Math.sin(a) * rr);
        pos.set([v.x, v.y, v.z], i * 3); seed.set([Math.random(), Math.random(), k, .5 + Math.random()], i * 4);
      }
    }
    const geo = new THREE.BufferGeometry(); geo.setAttribute('position', new THREE.BufferAttribute(pos, 3)); geo.setAttribute('seed', new THREE.BufferAttribute(seed, 4));
    const u = { time: { value: 0 }, px: { value: 1 }, amount: { value: 1 },
      so: { value: SHAFTS.map(x => x.o) }, sd: { value: SHAFTS.map(x => x.d) }, sr: { value: SHAFTS.map(x => x.r) }, sc: { value: SHAFTS.map(x => x.c) } };
    const mat = new THREE.ShaderMaterial({ uniforms: u, transparent: true, depthWrite: false,
      blending: THREE.CustomBlending, blendSrc: THREE.OneFactor, blendDst: THREE.OneFactor, blendSrcAlpha: THREE.ZeroFactor, blendDstAlpha: THREE.OneFactor,
      vertexShader: `attribute vec4 seed; uniform float time, px, amount; uniform vec3 so[3], sd[3], sc[3]; uniform float sr[3]; varying vec3 vC;
        void main() {
          vec3 p = position + vec3(sin(time * (.11 + seed.x * .2) + seed.y * 6.28), sin(time * (.07 + seed.y * .15) + seed.x * 6.28) * .6 - .1 * fract(time * .01 + seed.x), cos(time * (.09 + seed.x * .17) + seed.y * 4.0)) * .22;
          int k = int(seed.z + .5); vec3 o = k == 0 ? so[0] : k == 1 ? so[1] : so[2], d = k == 0 ? sd[0] : k == 1 ? sd[1] : sd[2], c = k == 0 ? sc[0] : k == 1 ? sc[1] : sc[2];
          float r = k == 0 ? sr[0] : k == 1 ? sr[1] : sr[2];
          vec3 q = p - o; float along = dot(q, d); float off = length(q - d * along);
          float lit = 1.0 - smoothstep(r * .6, r * 1.1, off);
          vec4 mv = modelViewMatrix * vec4(p, 1.0); gl_Position = projectionMatrix * mv;
          float sz = clamp(px * (1.2 + seed.w * 1.4) * 14.0 / max(1.0, -mv.z), .8, 6.0);
          gl_PointSize = sz;
          vC = c * lit * amount * (.5 + .5 * sin(time * (1.1 + seed.x * 2.0) + seed.y * 30.0)) * .55;
        }`,
      fragmentShader: `varying vec3 vC; void main() { vec2 q = gl_PointCoord * 2.0 - 1.0; float r = dot(q, q); if (r > 1.0) discard; gl_FragColor = vec4(vC * exp(-r * 3.0), 0.0); }` });
    const pts = new THREE.Points(geo, mat); pts.frustumCulled = false; pts.renderOrder = 5;
    return { pts, u, geo, mat };
  })();
  scene.add(motes.pts);
  let cams = null, door = null, cipher = null, cipherRest = null; const tomes = [];
  const loader = new GLTFLoader(); loader.setMeshoptDecoder(MeshoptDecoder);
  const AV = '?' + (new URL(import.meta.url).searchParams.toString() || 'v=a1');
  const keyed = u => /^(data|blob):/.test(u) || u.includes('?') ? u : u + AV;
  const json = u => fetch(keyed(u)).then(r => r.json());
  const tex = (u, srgb = false) => new THREE.TextureLoader().loadAsync(keyed(u)).then(t => { t.minFilter = THREE.LinearFilter; t.generateMipmaps = false; if (srgb) t.colorSpace = THREE.NoColorSpace; return t; });
  const owned = [];   // textures and geometries freed on dispose
  // the pages (Codex's) are loaded after the room, never holding up the first frame
  // (the owner: "make sure all the different books you can open on that shelf have diff images") each tome its own spread:
  // the Necronomicon, the Book of Eibon, Unaussprechlichen Kulten, Cultes des Goules
  const opt = u => tex(u).catch(() => null);
  const pagesLoad = () => Promise.all([opt(BASE + 'necro_spread.webp'), opt(BASE + 'necro_spread2.webp'), opt(BASE + 'cipher_spread.webp'), opt(BASE + 'cipher_glyphs.webp'),
    opt(BASE + 'tome_unaussprechlichen.webp'), opt(BASE + 'tome_goules.webp')]);

  const ready = Promise.all([loader.loadAsync(keyed(BASE + 'churchin.glb')), json(BASE + 'nave_camera.json'), json(BASE + 'vestry_camera.json'),
    tex(BASE + 'nave_render.webp'), tex(BASE + 'vestry_render.webp'), tex(BASE + 'vestry_open_render.webp').catch(() => null)]).then(([g, nj, vj, np, vp, op]) => {
    paintU.navePaint.value = np; paintU.vestPaint.value = vp; paintU.openPaint.value = op || vp; owned.push(np, vp, op);
    const room = g.scene; room.updateMatrixWorld(true);
    const moving = ['hidden_door', 'cipher_book', ...TOMES];
    const isMoving = o => { for (let x = o; x; x = x.parent) if (moving.includes(x.name)) return x.name; return null; };
    const list = [], drop = [];
    room.traverse(o => {
      if (!o.isMesh) return;
      if (isMoving(o)) {
        const a = o.geometry.attributes.position, r = new Float32Array(a.count * 3), v = new THREE.Vector3();
        for (let i = 0; i < a.count; i++) { v.fromBufferAttribute(a, i).applyMatrix4(o.matrixWorld); r[i * 3] = v.x; r[i * 3 + 1] = v.y; r[i * 3 + 2] = v.z; }
        o.geometry.setAttribute('rest', new THREE.BufferAttribute(r, 3)); o.geometry.setAttribute('own', new THREE.BufferAttribute(new Float32Array(a.count).fill(isMoving(o) === 'cipher_book' ? 2 : 1), 1));
        o.material = roomMat; return;
      }
      const geo = o.geometry.index ? o.geometry.toNonIndexed() : o.geometry.clone();
      const out = new THREE.BufferGeometry(), a = geo.attributes.position, f = new Float32Array(a.count * 3);
      for (let i = 0; i < a.count; i++) for (let c = 0; c < 3; c++) f[i * 3 + c] = a.getComponent(i, c);
      out.setAttribute('position', new THREE.BufferAttribute(f, 3)); geo.dispose();
      out.applyMatrix4(o.matrixWorld); out.setAttribute('rest', out.attributes.position.clone()); out.setAttribute('own', new THREE.BufferAttribute(new Float32Array(a.count), 1));
      list.push(out); drop.push(o);
    });
    for (const o of drop) { o.parent.remove(o); o.geometry.dispose(); }
    const merged = mergeGeometries(list, false); list.forEach(x => x.dispose()); owned.push(merged);
    const roomMesh = new THREE.Mesh(merged, roomMat); roomMesh.matrixAutoUpdate = false; roomMesh.frustumCulled = false;
    scene.add(roomMesh);
    // the moving pieces, in their places
    const lift = name => { const o = room.getObjectByName(name); if (!o) return null; o.updateMatrixWorld(true); const m = o.matrixWorld.clone(); scene.add(o);
      m.decompose(o.position, o.quaternion, o.scale); o.traverse(x => { if (x.isMesh) x.frustumCulled = false; });
      const bb = new THREE.Box3().setFromObject(o); return { o, q: o.quaternion.clone(), p: o.position.clone(), c: bb.getCenter(new THREE.Vector3()), r: bb.getSize(new THREE.Vector3()).length() / 2 }; };
    door = lift('hidden_door'); cipher = lift('cipher_book'); if (cipher) cipherRest = cipher.p.clone();
    // (the owner: "couple of the books i interact with are a bit too far to the left cut into the bookshelf") Eibon and the
    // Cultes des Goules stand against the post between the bays: moved along the shelf clear of it
    const SHIFT = { forbidden_eibon: -.07, forbidden_goules: -.07 };
    for (const [n, dz] of Object.entries(SHIFT)) { const o = room.getObjectByName(n); if (o) { o.position.z += dz; o.updateMatrixWorld(true); } }
    TOMES.forEach((n, i) => { const t = lift(n); if (t) tomes.push(Object.assign(t, { i, name: n, t: -1, was: false })); });
    const cam = j => ({ pos: new THREE.Vector3().fromArray(j.position), q: new THREE.Quaternion().fromArray(j.quaternion), P: new THREE.Matrix4().fromArray(j.projectionMatrix), j });
    cams = { nave: cam(nj), vest: cam(vj) };
    motes.pts.visible = false;
    // what each render's camera saw, as depth, once (the door and the book shut, as they were rendered)
    for (const [c, rtD, vpU, posU] of [[cams.nave, naveRT, paintU.naveVP, paintU.navePos], [cams.vest, vestRT, paintU.vestVP, paintU.vestPos]]) {
      const v = new THREE.Matrix4().compose(c.pos, c.q, new THREE.Vector3(1, 1, 1)).invert(); vpU.value.multiplyMatrices(c.P, v); posU.value.copy(c.pos);
      const dc = new THREE.PerspectiveCamera(); dc.matrixAutoUpdate = false; dc.matrixWorld.compose(c.pos, c.q, new THREE.Vector3(1, 1, 1)); dc.matrixWorldInverse.copy(v);
      dc.projectionMatrix.copy(c.P); dc.projectionMatrixInverse.copy(c.P).invert();
      // depth only (a plain material: the room's own samples these very depth targets, which would be a feedback loop)
      scene.overrideMaterial = depthOnly; renderer.setRenderTarget(rtD); renderer.render(scene, dc); renderer.setRenderTarget(null); scene.overrideMaterial = null;
    }
    motes.pts.visible = true;
    if (cipher) paintU.glowPos.value.copy(cipher.c);
    // the ledger itself (bake_ledger.py: the measured model, its leather, tooling, bands, brass and pages baked), shown in
    // the hand in place of the shelf's painted one; lit warm from the vestry's slit and the room's dim fill
    loader.loadAsync(keyed(BASE + 'ledger.glb')).then(lg => {
      held = lg.scene; held.visible = false; scene.add(held);
      held.traverse(x => { if (x.isMesh) { x.frustumCulled = false; owned.push(x.geometry, x.material, x.material.map, x.material.roughnessMap); x.material.envMapIntensity = 0;
        // drawn into the room's target, which is shown as is: encode its light here, and alpha 0 (not the painting)
        x.material.onBeforeCompile = sh => { sh.fragmentShader = sh.fragmentShader.replace('#include <colorspace_fragment>', '#include <colorspace_fragment>\n gl_FragColor = vec4(pow(max(gl_FragColor.rgb, 0.0), vec3(1.0 / 2.2)), 0.0);'); }; } });
      const key = new THREE.DirectionalLight(0xffc896, 2.6); key.position.set(-26, 6, -3); key.target.position.copy(cipher ? cipher.c : new THREE.Vector3());
      scene.add(key, key.target, new THREE.HemisphereLight(0x8a7a6a, 0x1a1210, .9));
    }).catch(() => {});
    pagesLoad().then(([n1, n2, cs, gl, n3, n4]) => { lensU.tome1.value = n1; lensU.tome2.value = n2; lensU.tome3.value = n3 || n1; lensU.tome4.value = n4 || n2; lensU.cipherPage.value = cs; lensU.glyphs.value = gl;
      owned.push(...[n1, n2, cs, gl, n3, n4].filter(Boolean)); });
    resize();
  });

  // the frame: the room with its depth, then the lens, the ink, the pages and the stair, in one pass
  const rt = new THREE.WebGLRenderTarget(1, 1); rt.depthTexture = new THREE.DepthTexture(1, 1); rt.depthTexture.type = THREE.UnsignedIntType;
  const lensU = { tColor: { value: rt.texture }, tDepth: { value: rt.depthTexture }, res: { value: new THREE.Vector2(1, 1) }, blurPx: { value: 10 }, fzTex: { value: null }, dof: { value: .6 },
    time: { value: 0 }, reveal: { value: 0 }, ...lensUniforms(),
    tome1: { value: null }, tome2: { value: null }, tome3: { value: null }, tome4: { value: null }, cipherPage: { value: null }, glyphs: { value: null },
    pageK: { value: 0 }, pageOpen: { value: 0 }, pageRect: { value: new THREE.Vector4(.5, .5, 0, 0) }, pageWhich: { value: 0 }, pageTrip: { value: 0 },
    cue: { value: 0 }, cuePx: { value: new THREE.Vector3() }, descend: { value: 0 }, down: { value: 0 } };
  const lens = new THREE.Mesh(new THREE.PlaneGeometry(2, 2), new THREE.ShaderMaterial({ uniforms: lensU, depthTest: false, depthWrite: false,
    vertexShader: `varying vec2 vUv; void main() { vUv = uv; gl_Position = vec4(position.xy, 0.0, 1.0); }`,
    fragmentShader: `#include <packing>
      uniform sampler2D tColor, tDepth, fzTex, tome1, tome2, tome3, tome4, cipherPage, glyphs; uniform vec2 res; uniform float blurPx, dof, time, reveal, pageK, pageOpen, pageWhich, pageTrip, cue, descend, down;
      uniform vec4 pageRect; uniform vec3 cuePx; varying vec2 vUv;
      float hF(vec2 p) { return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453); }
      float nF(vec2 p) { vec2 i = floor(p), f = fract(p); f = f * f * (3.0 - 2.0 * f); return mix(mix(hF(i), hF(i + vec2(1, 0)), f.x), mix(hF(i + vec2(0, 1)), hF(i + vec2(1, 1)), f.x), f.y); }
      float fbm(vec2 p) { float a = .5, s = 0.0; for (int i = 0; i < 5; i++) { s += a * nF(p); p = p * 2.03 + 1.7; a *= .5; } return s; }
      ${LENS_GLSL}
      // the room through the miniature's lens
      vec3 roomAt(vec2 uv) {
        float fd = texture2D(fzTex, vec2(.5)).x;
        float blur = lensCoc(lensDepth(tDepth, uv), fd, dof);
        float mag = texture2D(tColor, uv).a * 8.0; blur = max(blur, smoothstep(1.7, 3.2, mag) * .85);
        float turn = hF(gl_FragCoord.xy) * 6.2831853;
        return blur < .02 ? texture2D(tColor, uv).rgb : lensGather(tColor, tDepth, uv, min(1.0, blur), 1.0 / res * blur * blurPx, fd, dof, turn);
      }
      void main() {
        vec3 col = down > .5 ? pow(texture2D(tColor, vUv).rgb, vec3(1.0 / 2.2)) : roomAt(vUv);
        vec2 p = vec2(vUv.x * res.x, (1.0 - vUv.y) * res.y);
        // the cipher book calling: a warm throb round it on each beat
        if (cue > 0.0) { float d = length(p - cuePx.xy), gr = max(cuePx.z, 26.0); col += vec3(1.0, .55, .25) * cue * .6 * exp(-d * d / (gr * gr)); }
        // the pages: a book come up open big, Necronomicon or cipher, wavering; opening from its spine, shutting back
        if (pageK > 0.0) {
          vec2 q = (vUv - pageRect.xy) / max(pageRect.zw, vec2(1e-4)) + .5;       // 0-1 across the open spread
          float sp = abs(q.x - .5) * 2.0;                                         // 0 at the spine, 1 at the fore-edges
          float open = pageOpen;
          // a page seen opening: its half squeezed toward the spine by the boards' angle
          float qx = .5 + sign(q.x - .5) * min(1.0, sp / max(open, .02)) * .5;
          float wob = pageTrip * (.012 * sin(q.y * 18.0 + time * 3.1) + .008 * sin(q.y * 41.0 - time * 5.3));
          vec2 tq = vec2(qx + wob, q.y + pageTrip * .01 * sin(q.x * 23.0 + time * 2.3));
          float inside = step(0.0, q.y) * step(q.y, 1.0) * step(sp, open);
          vec3 pg = pageWhich < .5 ? texture2D(tome1, tq).rgb : pageWhich < 1.5 ? texture2D(tome2, tq).rgb : pageWhich < 2.5 ? texture2D(cipherPage, tq).rgb
            : pageWhich < 3.5 ? texture2D(tome3, tq).rgb : texture2D(tome4, tq).rgb;
          if (pageWhich > 1.5 && pageTrip > 0.0) {
            // the cipher alive: glyphs of the invented script swim up out of the page and change, red-black, breathing
            vec2 cell = floor(tq * vec2(14.0, 9.0)), f = fract(tq * vec2(14.0, 9.0));
            float pick = floor(hF(cell + floor(time * (1.5 + hF(cell) * 3.0))) * 64.0);
            vec2 gu = (vec2(mod(pick, 8.0), 7.0 - floor(pick / 8.0)) + f) / 8.0;
            float gA = texture2D(glyphs, gu).a * step(.35, hF(cell * 1.7 + 3.0));
            float throb = .55 + .45 * sin(time * 4.0 + hF(cell) * 6.28);
            pg = mix(pg, vec3(.35, .02, .01) * (.6 + .8 * throb), gA * pageTrip);
            pg = mix(pg, pg.bgr * vec3(1.2, .7, .7), pageTrip * .25 * sin(time * 1.3) * sin(time * 1.3));
          }
          pg *= 1.0 - .55 * smoothstep(.9, 1.0, sp) - .35 * (1.0 - smoothstep(.0, .08, sp));   // shadow in the gutter and at the edges
          col = mix(col * (1.0 - .6 * pageK), pg, inside * pageK);
        }
        // the way down: into the doorway (dimming), then the stair streaking by: a zoom-and-turn blur of what is drawn,
        // dark at the edges, black at the bottom
        if (descend > 0.0) {
          float sp = down > .5 ? .6 : descend * 1.5;
          vec2 c = vUv - .5; vec3 acc = vec3(0.0);
          for (int i = 0; i < 14; i++) { float k = float(i) / 14.0; float a2 = sp * .09 * k; mat2 R = mat2(cos(a2), -sin(a2), sin(a2), cos(a2));
            vec3 tc = texture2D(tColor, clamp(R * c * (1.0 - sp * .12 * k) + .5, .001, .999)).rgb; acc += down > .5 ? pow(tc, vec3(1.0 / 2.2)) : tc; }
          col = mix(col, acc / 14.0, smoothstep(0.0, .15, descend));
          col *= 1.0 - .7 * smoothstep(.25, .8, length(c * vec2(res.x / res.y, 1.0)));
          col *= down > .5 ? smoothstep(.38, .48, descend) : 1.0 - smoothstep(.26, .38, descend);
          col *= 1.0 - smoothstep(.9, 1.0, descend);
        }
        // the cellar's dark melting off like ink: black that thins and crawls away in fronds, from the middle out
        if (reveal < 1.0) {
          vec2 c = (vUv - .5) * vec2(res.x / res.y, 1.0);
          float n = fbm(vUv * 5.0 + vec2(time * .05, -time * .08)) * .55 + fbm(vUv * 17.0 - time * .1) * .25 + length(c) * .55;
          float edge = reveal * 1.45;
          float ink = 1.0 - smoothstep(edge - .06, edge, n);
          col = mix(col, vec3(0.0), clamp(1.0 - ink, 0.0, 1.0));
        }
        gl_FragColor = vec4(col, 1.0);
      }` }));
  const focusT = makeFocus(renderer);
  // the way down: the newel stair behind the door, its own small scene (built when the descent begins, freed with the
  // rest): stone treads winding round a newel inside a round stone well, a warm guttering light carried down with the
  // view, everything past it black
  let stair = null;
  const buildStair = () => {
    const sc2 = new THREE.Scene(); sc2.fog = new THREE.FogExp2(0x000000, .32);
    const tl = new THREE.TextureLoader(), ld = n => { const t = tl.load(keyed(BASE + n)); t.wrapS = t.wrapT = THREE.RepeatWrapping; t.colorSpace = THREE.SRGBColorSpace; return t; };
    const stoneT = ld('stair_stone.webp'), wallT = ld('stair_wall.webp'); wallT.repeat.set(6, 14);
    const stoneM = new THREE.MeshStandardMaterial({ map: stoneT, roughness: .95, color: 0x9a9082 });
    const wallM = new THREE.MeshStandardMaterial({ map: wallT, roughness: 1, color: 0x6d655a, side: THREE.BackSide });
    const N = 90, rise = .19, da = Math.PI * 2 / 18, Rr = .95, rn = .12;
    const shape = new THREE.Shape(); shape.moveTo(rn, 0); shape.lineTo(Rr, 0); shape.absarc(0, 0, Rr, 0, da + .02, false); shape.lineTo(rn * Math.cos(da), rn * Math.sin(da)); shape.closePath();
    const tread = new THREE.ExtrudeGeometry(shape, { depth: .2, bevelEnabled: true, bevelThickness: .015, bevelSize: .015, bevelSegments: 2, curveSegments: 6 });
    tread.rotateX(-Math.PI / 2);
    const inst = new THREE.InstancedMesh(tread, stoneM, N); const mt = new THREE.Matrix4();
    for (let i = 0; i < N; i++) { mt.makeRotationY(i * da).setPosition(0, -i * rise, 0); inst.setMatrixAt(i, mt); }
    const newel = new THREE.Mesh(new THREE.CylinderGeometry(rn + .01, rn + .01, N * rise + 4, 20), stoneM); newel.position.y = -N * rise / 2;
    const well = new THREE.Mesh(new THREE.CylinderGeometry(Rr + .03, Rr + .03, N * rise + 4, 40, 1, true), wallM); well.position.y = -N * rise / 2;
    const torch = new THREE.PointLight(0xffa25a, 18, 7, 1.4);
    sc2.add(inst, newel, well, torch, new THREE.AmbientLight(0x2a2014, 1.2));
    const cam2 = new THREE.PerspectiveCamera(70, W / H, .03, 40);
    stair = { sc2, cam2, torch, own: [tread, stoneM, wallM, stoneT, wallT, newel.geometry, well.geometry, inst] };
  };
  const stairStep = (t) => {
    if (!stair) buildStair();
    const { cam2, torch, sc2 } = stair;
    const turns = 2.6 * t, a = -turns * Math.PI * 2, y = -turns * 18 * .19 + 1.5, r = .58;
    cam2.position.set(r * Math.cos(a), y, r * Math.sin(a));
    cam2.lookAt(.45 * Math.cos(a - .75), y - 1.15, .45 * Math.sin(a - .75)); cam2.rotateZ(.12 * Math.sin(t * 9));
    cam2.aspect = W / H; cam2.updateProjectionMatrix();
    torch.position.copy(cam2.position); torch.position.y += .25; torch.intensity = 17 + 5 * Math.sin(time * 13) * Math.sin(time * 7.3);
    renderer.setRenderTarget(rt); renderer.clear(); renderer.render(sc2, cam2);
  };
  const post = new THREE.Scene(); post.add(lens); const flat = new THREE.OrthographicCamera(-1, 1, 1, -1, 0, 1);

  const windowFor = () => {
    const aS = W / H, aP = 16 / 9; let hx, hy;
    if (aS < aP) { hy = 1 / (1 + SHIFT_ROOM); hx = hy * aS / aP; } else { hx = 1 / (1 + SHIFT_ROOM); hy = hx * aP / aS; }
    return { hx, hy };
  };
  const resize = () => {
    W = canvas.clientWidth || innerWidth; H = canvas.clientHeight || innerHeight;
    renderer.setSize(W, H, false); const pr = renderer.getPixelRatio();
    rt.setSize(Math.round(W * pr), Math.round(H * pr)); lensU.res.value.set(W * pr, H * pr);
    lensU.blurPx.value = 14 * Math.min(W, H) / 800 * pr;
  };
  addEventListener('resize', resize); resize();

  const view = { x: 0, y: 0 }, look = { x: 0, y: 0 }, focusAt = new THREE.Vector2(.5, .5);
  let pointerActive = false, time = 0, doorWas = 0, tomeOpen = -1, cueAt = null;   // cueAt: where what calls is on screen
  // a render's pixel back into the room: the point its camera saw there (on the far plane's ray, at the focus distance)
  const fromPx = (j, px) => { const c = j === cams.nave.j ? cams.nave : cams.vest, ndc = new THREE.Vector3(px[0] / j.width * 2 - 1, 1 - px[1] / j.height * 2, .5);
    const inv = c.P.clone().invert(), v = ndc.applyMatrix4(inv).normalize(), d = j === cams.nave.j ? 30 : 6.4;
    return v.multiplyScalar(d / Math.max(.2, -v.z)).applyQuaternion(c.q).add(c.pos); };
  const scr = v => { const c = v.clone().project(camera); return { x: (c.x * .5 + .5) * W, y: (-c.y * .5 + .5) * H, z: c.z }; };
  const pxPerM = (v) => { const vz = v.clone().applyMatrix4(camera.matrixWorldInverse); return Math.abs(camera.projectionMatrix.elements[5]) * H / 2 / Math.max(.05, -vz.z); };

  const render = dt => {
    if (!cams) return;
    time += dt; lensU.time.value = time; motes.u.time.value = time; motes.u.px.value = renderer.getPixelRatio() * Math.min(1.4, Math.max(.7, Math.min(W, H) / 800));
    const idleX = Math.sin(time * .17) * .55, idleY = Math.sin(time * .11 + 1.3) * .35, e = 1 - Math.exp(-dt * 4);
    view.x += ((pointerActive ? look.x : idleX) - view.x) * e; view.y += ((pointerActive ? look.y : idleY) - view.y) * e;
    // the move, nave to vestry: the distance to the shelves shrinking by the same share each moment; then, going down,
    // on into the hidden doorway
    const m = st.move, R = cams.nave.pos.distanceTo(cams.vest.pos);
    // the move: the view pushes in on the nave toward the vestry's screen (staying where the nave's render saw), a blink
    // of dark, then the vestry, settling back the last little way; then, going down, on into the hidden doorway
    const fwdV = new THREE.Vector3(0, 0, -1).applyQuaternion(cams.vest.q);
    // (from the man's eye in the aisle the nave is a zoom on the screen's doorway between the piers, the eye standing
    // still, so nothing opens up that the render never saw behind the piers and the pews)
    const push = ss(m, 0, .5), zk = m < .5 ? 1 + 2.4 * push * push : 1;
    const pos = m < .5 ? cams.nave.pos.clone() : cams.vest.pos.clone().addScaledVector(fwdV, .5 * (1 - ss(m, .5, 1)) - 1.2 * st.approach);   // approach: walking up to the shelf from the cellar
    paintU.dim.value = m < .5 ? 1 - ss(m, .36, .5) : ss(m, .5, .66);
    if (st.descend > 0 && door) { const into = door.c.clone().add(new THREE.Vector3(.4, -.3, 0)); pos.lerp(into, ss(st.descend, 0, .35) * .8); }
    const d = pos.distanceTo(cams.vest.pos) + 4, n = Math.max(.05, Math.min(1, d * .05)), f = R + 60;
    // each render's own lens (the nave's wider, a man standing in the room; the vestry's longer), switched in the blink
    const P = (m < .5 ? cams.nave : cams.vest).P.clone(), pe = P.elements; pe[10] = -(f + n) / (f - n); pe[14] = -2 * f * n / (f - n);
    camera.matrixWorld.compose(pos, cams.vest.q, new THREE.Vector3(1, 1, 1)); camera.matrixWorldInverse.copy(camera.matrixWorld).invert();
    const win = windowFor(), foc = (m < .5 ? cams.nave : cams.vest).j.focus || [1280, 720];
    const lx = 1 - win.hx * (1 + SHIFT_ROOM), ly = 1 - win.hy * (1 + SHIFT_ROOM);
    const cx = Math.max(-lx, Math.min(lx, (panX || 0) * lx)) + view.x * win.hx * SHIFT_ROOM, cy = -view.y * win.hy * SHIFT_ROOM;
    const T = new THREE.Matrix4().set(1 / win.hx, 0, 0, -cx / win.hx, 0, 1 / win.hy, 0, -cy / win.hy, 0, 0, 1, 0, 0, 0, 0, 1);
    if (zk > 1) {   // the zoom: about the doorway, which drifts to the middle as it grows
      const w = WAY.clone().applyMatrix4(paintU.naveVP.value);
      T.premultiply(new THREE.Matrix4().set(zk, 0, 0, w.x * (1 - push - zk), 0, zk, 0, w.y * (1 - push - zk), 0, 0, 1, 0, 0, 0, 0, 1));
    }
    camera.projectionMatrix.copy(T.multiply(P)); camera.projectionMatrixInverse.copy(camera.projectionMatrix).invert(); camera.near = n; camera.far = f;
    // which render: the nave's until well into the move, the vestry's from there (it sees the shelves far sharper)
    paintU.vestK.value = m >= .5 ? 1 : 0;
    paintU.openK.value = ss(st.door, .02, .25);
    const pr = renderer.getPixelRatio();
    paintU.magK.value = (H * pr / 1440) / win.hy; paintU.magV.value = paintU.magK.value;
    // the door: swung in about its hinge, 82 degrees; the click as it gives, the grind of the stone behind
    if (door) { door.o.quaternion.copy(door.q).multiply(new THREE.Quaternion().setFromAxisAngle(new THREE.Vector3(0, 1, 0), -1.43 * ss(st.door, .05, 1))); }
    if (st.door > 0 && doorWas <= 0) emit('click');
    if (st.door > .05 && doorWas <= .05) emit('grind');
    doorWas = st.door;
    // the cipher book: drawn out of the row and up toward the eye as it is taken; gone once it is open in the hands
    if (cipher) {
      paintU.held.value = ss(st.take, .02, .2);
      const t = ss(st.take, 0, 1), toEye = pos.clone().sub(cipherRest).multiplyScalar(.55 * t);
      cipher.o.position.copy(cipherRest).add(new THREE.Vector3(.18 * ss(st.take, 0, .3), .05 * t, 0)).add(toEye);
      cipher.o.quaternion.copy(cipher.q).multiply(new THREE.Quaternion().setFromAxisAngle(new THREE.Vector3(0, 1, 0), -1.35 * ss(st.take, .1, .7)));
      cipher.o.visible = st.read < .05 && st.take < .98 && st.rise < .05;
      if (held) { held.visible = cipher.o.visible && st.take > .03; held.position.copy(cipher.o.position); held.quaternion.copy(cipher.o.quaternion); if (held.visible) cipher.o.visible = false; }
      const c = scr(cipher.o.position.clone().add(new THREE.Vector3(0, .2, 0)));
      const on = st.cue === 1 ? 1 : 0;
      lensU.cue.value = on * st.pulse; lensU.cuePx.value.set(c.x * pr, c.y * pr, pxPerM(cipher.o.position) * .25 * pr);
      paintU.glow.value = on * st.pulse;
      cueAt = st.cue === 1 ? c : null;
    }
    // (the owner: "when im in the window something should be pulsing i interact with next") the other things that call,
    // each throbbing on the heartbeat until the pointer rests on it: in the nave the way on to the vestry (2), in the
    // vestry once the book is gone the open hidden door (3)
    { const p = st.cue === 2 ? WAY.clone() : st.cue === 3 && door ? door.c.clone() : null;
      if (p) { const c = scr(p); cueAt = c; lensU.cue.value = st.pulse; lensU.cuePx.value.set(c.x * pr, c.y * pr, Math.max(34, Math.min(W, H) * .05) * pr); }
      else if (st.cue !== 1) cueAt = null; }
    st.pulse *= Math.exp(-dt * 2.2);
    // the pages
    tomeStep(dt, pr);
    lensU.descend.value = st.descend;
    lensU.reveal.value = st.reveal;
    // the focus: where the pointer rests (or the middle when left alone)
    // left alone, the render's own subject (its camera's focus point: the nave's aisle by the chancel, the shelves)
    const fj = (m < .5 ? cams.nave : cams.vest).j, ff = fj.focus ? scr(fromPx(fj, fj.focus)) : { x: W / 2, y: H / 2 };
    const fx = pointerActive ? (look.x + 1) * .5 : ff.x / W, fy = pointerActive ? (1 - look.y) * .5 : 1 - ff.y / H;
    focusAt.x += (fx - focusAt.x) * (1 - Math.exp(-dt * 8)); focusAt.y += (fy - focusAt.y) * (1 - Math.exp(-dt * 8));
    const down = st.descend > .38;
    if (down) stairStep((st.descend - .38) / .62); else { renderer.setRenderTarget(rt); renderer.clear(); renderer.render(scene, camera); }
    lensU.down.value = down ? 1 : 0;
    focusT.update(rt.depthTexture, focusAt, camera, dt, 5); lensU.fzTex.value = focusT.texture.value; setLensCamera(lensU, camera); lensU.lensFar.value = f * 2;
    renderer.setRenderTarget(null); renderer.render(post, flat);
  };

  // a forbidden tome under the pointer, or the cipher book being read: the spread up big on screen
  const CIPHER_H = .8;   // the open cipher's height on screen, as cipher.js lays its magic
  const tomeStep = (dt, pr) => {
    const px = (look.x + 1) * .5 * W, py = (1 - (look.y + 1) * .5) * H;
    let k = 0, open = 0, trip = 0, which = 0, rect = null;
    if (st.rise > 0) {
      // (the owner: "dont let the book dissapear. dont fill the entrie fucking screen do the same thing the other books do")
      // the cipher book comes up off its shelf open, as the tomes do, to most of the screen with the room dim round it, and
      // goes back to its place after
      const c = scr(cipherRest), up = st.rise; k = up; open = ss(up, .35, 1); which = 2;
      const asp = W / H, h = CIPHER_H * up + .02, w = Math.min(.95, h * 1.6 / asp), cxN = c.x / W, cyN = 1 - c.y / H;
      rect = [cxN + (.5 - cxN) * up, cyN + (.5 - cyN) * up, w, h];
    }
    else if (st.read > 0) {
      // the cipher: opens over the first fifth, alive in the middle, shuts and fades over the last fifth
      const a = st.read; k = ss(a, 0, .08) * (1 - ss(a, .92, 1)); open = ss(a, .02, .2) * (1 - ss(a, .8, .95)); trip = ss(a, .15, .35) * (1 - ss(a, .75, .9)); which = 2;
      const asp = W / H, h = .92, w = Math.min(.96, h * 1.6 / asp);
      rect = [.5, .5, w, h];
    }
    for (const t of tomes) {
      const c = scr(t.c), r = Math.max(18, pxPerM(t.c) * t.r * .8);
      const over = pointerActive && st.move >= 1 && st.read <= 0 && st.take <= 0 && Math.hypot(px - c.x, (H - py) - c.y) < r;
      if (over && !t.was && t.t < 0 && tomeOpen < 0) { t.t = 0; tomeOpen = t.i; emit('tome', t.i); }
      t.was = over;
      if (t.t >= 0) {
        const tPrev = t.t; t.t += dt / TOME_DUR; const a = Math.min(1, t.t);
        if (tPrev < .78 && t.t >= .78) emit('tomeShut', t.i);
        const up = ss(a, 0, .2) * (1 - ss(a, .82, 1));
        k = up; open = ss(a, .1, .3) * (1 - ss(a, .7, .86)); trip = ss(a, .25, .4) * (1 - ss(a, .65, .78)); which = [0, 1, 3, 4][t.i] ?? 0;   // 2 is the cipher's
        const asp = W / H, h = .88 * up + .02, w = Math.min(.95, h * 1.6 / asp);
        const cxN = c.x / W, cyN = 1 - c.y / H;
        rect = [cxN + (.5 - cxN) * up, cyN + (.5 - cyN) * up, w, h];
        t.o.visible = up < .05;
        if (t.t >= 1) { t.t = -1; tomeOpen = -1; t.o.visible = true; }
      }
    }
    lensU.pageK.value = k; lensU.pageOpen.value = open; lensU.pageTrip.value = trip; lensU.pageWhich.value = which;
    if (rect) lensU.pageRect.value.set(...rect);
  };

  const setPointer = (x, y) => { pointerActive = true; look.x = x; look.y = y; };
  // where the things to observe are on screen now (CSS pixels), for the page's hold ring
  const points = () => {
    if (!cams) return {};
    const o = {};
    if (cipher) o.cipher = scr(cipher.o.position.clone().add(new THREE.Vector3(0, .2, 0)));
    if (door) o.door = scr(door.c);
    o.tomes = tomes.map(t => scr(t.c));
    o.vestry = scr(WAY);
    if (cueAt) o.cue = { x: cueAt.x, y: cueAt.y };
    return o;
  };
  const dispose = () => {
    removeEventListener('resize', resize);
    scene.traverse(o => { if (o.geometry) o.geometry.dispose(); });
    for (const t of owned) if (t && t.dispose) t.dispose();
    motes.geo.dispose(); motes.mat.dispose(); roomMat.dispose(); lens.material.dispose(); lens.geometry.dispose(); focusT.dispose();
    for (const r of [rt, naveRT, vestRT]) r.dispose();
    if (stair) for (const x of stair.own) if (x.dispose) x.dispose();
    renderer.dispose();
  };

  // (the owner, on the phone: "let the camera drag") a tall screen shows a slice of the render; a finger dragging pans
  // across the whole width (-1 left edge, 1 right edge); 0 keeps the framing as it was
  var panX = 0; const setPan = x => { panX = Math.max(-1, Math.min(1, x)); };
  return { setPan, st, ready, render, setPointer, points, dispose, renderer, camera, scene, _dbg: { paintU, lensU, roomMat, rt } };
}
