// The vault under the Starry Wisdom church: the room after the twisting stairs, rendered from one finished Blender
// scene (models/src/build_vault.py) and laid back on its own model from the render's camera (the render method). The
// seven-sided pillar, the seven chairs, the seven black statues, Lillibridge's bones in the corner; on the pillar the
// open box with the stone, live in 3D (models/web/box_cd.glb, stone.glb) so the stone can sink and the lid snap shut.
// The pointer is the lens, as on the moor: a small shift and the focus racked to where it rests.
//
// What the page drives (index.html): st.cue (1: the shine on Lillibridge's notebook throbs on the beat; 2: the stone
// throbs red), st.pulse (the heartbeat, set to 1 on each beat), st.notes (0 to 1: his notes zoom up from his lap to fill
// the screen) and st.notesOut (0 to 1: they fade away), st.red (0 to 1: the stone's light from its usual yellowish-white
// to red), st.dread (0 to 1: the pointer held on the stone; the screen shakes harder the longer it goes, blood vessels
// creep in from the edges), st.seal (0 to 1: the stone drops into the box and the lid snaps shut; onEvent('snap')),
// st.dark (0 to 1: everything goes dark). beatRate() and ringRate() give the heartbeat's speed and the hold ring's.
import * as THREE from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { MeshoptDecoder } from 'three/addons/libs/meshopt_decoder.module.js';
import { mergeGeometries } from 'three/addons/utils/BufferGeometryUtils.js';
import { LENS_GLSL, lensUniforms, setLensCamera, makeFocus } from './lens.js?v=b100';

const BASE = 'models/web/vault/';
const SHIFT_ROOM = .045;          // the pointer's shift, as a share of the view kept free round it (about 2% of the frame)
const OPEN = 1.92;                // the lid's panels fully open, radians about each hinge's own X (build_box_cd_web.py)
const ease = x => { x = Math.max(0, Math.min(1, x)); return x * x * (3 - 2 * x); };

export function createVault(canvas, { onEvent } = {}) {
  const mobile = matchMedia('(pointer: coarse)').matches;
  const renderer = new THREE.WebGLRenderer({ canvas, antialias: false, powerPreference: 'high-performance' });
  renderer.debug.checkShaderErrors = false;   // (Safari on the phone threw on an empty shader log; skipping the check is faster too)
  renderer.setPixelRatio(Math.min(devicePixelRatio || 1, mobile ? 1.5 : 2));
  renderer.outputColorSpace = THREE.SRGBColorSpace;
  let W = 1, H = 1;
  const scene = new THREE.Scene(); renderer.setClearColor(0x000000, 1);
  const camera = new THREE.PerspectiveCamera(50, 16 / 9, .1, 40); camera.matrixAutoUpdate = false;
  const st = { cue: 0, cueK: 0, pulse: 0, notes: 0, notesOut: 0, red: 0, dread: 0, seal: 0, dark: 0, settle: 1, shine: 0 };

  // ---- the room: its render laid on its model from the render's camera (base and red, without the box: the live box
  // stands in its place); where the camera saw no surface, the render round it, softly
  const depthRT = new THREE.WebGLRenderTarget(2048, 1152); depthRT.depthTexture = new THREE.DepthTexture(2048, 1152); depthRT.depthTexture.type = THREE.UnsignedIntType;
  const paintU = { base: { value: null }, red: { value: null }, redK: { value: 0 }, wideDepth: { value: depthRT.depthTexture }, wideVP: { value: new THREE.Matrix4() },
    widePos: { value: new THREE.Vector3() }, magK: { value: 1 }, glow: { value: 1 }, blood: { value: null }, bloodK: { value: 0 } };
  const roomMat = new THREE.ShaderMaterial({ uniforms: paintU, side: THREE.DoubleSide,
    vertexShader: `varying vec3 vW; void main() { vec4 w = modelMatrix * vec4(position, 1.0); vW = w.xyz; gl_Position = projectionMatrix * viewMatrix * w; }`,
    fragmentShader: `uniform sampler2D base, red, wideDepth, blood; uniform mat4 wideVP; uniform vec3 widePos; uniform float redK, magK, glow, bloodK; varying vec3 vW;
      // the blood (console 10's Blender pour and drain from the render's own camera, a video with its alpha) laid on the plate
      // where it is, so it moves with the room as the view shifts and goes through the same lens
      vec3 plate(vec2 uv) { vec3 p = mix(texture2D(base, uv).rgb, texture2D(red, uv).rgb, redK);
        // the video stacks the blood's colour (top half) over its alpha as grey (bottom half): WebGL on the iPhone loses a
        // video's own alpha (the room went black), a plain H.264 frame does not
        if (bloodK > 0.0) { vec3 bc = texture2D(blood, vec2(uv.x, .5 + uv.y * .5)).rgb; float ba = texture2D(blood, vec2(uv.x, uv.y * .5)).r;
          p = mix(p, bc, clamp(ba, 0.0, 1.0) * bloodK); }
        return p * glow; }
      void main() {
        vec4 c = wideVP * vec4(vW, 1.0); vec3 n = c.xyz / c.w; vec2 uv = n.xy * .5 + .5; float z = n.z * .5 + .5;
        float mag = distance(vW, widePos) / max(distance(vW, cameraPosition), 1e-4) * magK;
        float inside = step(0.0, uv.x) * step(uv.x, 1.0) * step(0.0, uv.y) * step(uv.y, 1.0) * step(0.0, c.w);
        float seen = inside * step(z, texture2D(wideDepth, uv).r + .0004);
        vec3 near = vec3(.02, .018, .016);
        if (inside > .5) { near = vec3(0.0); for (int i = 0; i < 8; i++) { float an = float(i) * .785398; near += plate(clamp(uv + vec2(cos(an), sin(an) * 1.78) * .012, .001, .999)); } near *= .1; }
        gl_FragColor = vec4(mix(near, plate(uv), seen), min(.95, mag / 8.0));
      }` });

  let cams = null; const marks = {};
  let box = null, stone = null, stoneHome = new THREE.Vector3(), gemMat = null; const hinges = [];
  const glowLight = new THREE.PointLight(0xffe2b8, 0, 4, 2), amb = new THREE.HemisphereLight(0x8090b0, 0x201814, .25), fill = new THREE.PointLight(0x9fb0d0, 1.2, 12, 2);
  fill.position.set(.3, 1.9, 3.4); scene.add(fill);   // the stairway's cold spill from behind the view, as in the render
  scene.add(glowLight, amb);
  const loader = new GLTFLoader(); loader.setMeshoptDecoder(MeshoptDecoder);
  const AV = '?' + (new URL(import.meta.url).searchParams.toString() || 'v=a1');
  const keyed = u => /^(data|blob):/.test(u) || u.includes('?') ? u : u + AV;
  const json = u => fetch(keyed(u)).then(r => r.json());
  const tex = u => new THREE.TextureLoader().loadAsync(keyed(u)).then(t => { t.minFilter = THREE.LinearFilter; t.generateMipmaps = false; return t; });   // raw: the renders pass straight through as painted
  let notesTex = null;
  const notesLoad = () => notesTex ? Promise.resolve(notesTex) : tex(BASE + 'notes.webp').then(t => (notesTex = t, lensU.notesTex.value = t, t)).catch(() => null);

  const ready = Promise.all([loader.loadAsync(keyed(BASE + 'vault.glb')), json(BASE + 'vault_camera.json'), tex(BASE + 'base_nobox.webp'), tex(BASE + 'red_nobox.webp'),
    loader.loadAsync(keyed('models/web/box_cd.glb')), loader.loadAsync(keyed('models/web/stone.glb'))]).then(([g, cj, pb, pr, gb, gs]) => {
    paintU.base.value = pb; paintU.red.value = pr;
    // the room as one mesh (its render is all it needs)
    const room = g.scene; room.updateMatrixWorld(true);
    const list = [];
    room.traverse(o => {
      if (!o.isMesh) return;
      const geo = o.geometry.index ? o.geometry.toNonIndexed() : o.geometry.clone(), out = new THREE.BufferGeometry();
      const at = geo.attributes.position, f = new Float32Array(at.count * 3);
      for (let i = 0; i < at.count; i++) for (let c = 0; c < 3; c++) f[i * 3 + c] = at.getComponent(i, c);
      out.setAttribute('position', new THREE.BufferAttribute(f, 3)); out.applyMatrix4(o.matrixWorld); list.push(out); geo.dispose();
    });
    const merged = mergeGeometries(list, false); list.forEach(x => x.dispose());
    room.traverse(o => { if (o.isMesh) o.geometry.dispose(); });
    const mesh = new THREE.Mesh(merged, roomMat); mesh.matrixAutoUpdate = false; scene.add(mesh);
    // the render's camera
    const P = new THREE.Matrix4().fromArray(cj.projectionMatrix);
    cams = { pos: new THREE.Vector3().fromArray(cj.position), q: new THREE.Quaternion().fromArray(cj.quaternion), P, j: cj };
    const wv = new THREE.Matrix4().compose(cams.pos, cams.q, new THREE.Vector3(1, 1, 1)).invert();
    paintU.wideVP.value.multiplyMatrices(P, wv); paintU.widePos.value.copy(cams.pos);
    const dc = new THREE.PerspectiveCamera(); dc.matrixAutoUpdate = false; dc.matrixWorld.compose(cams.pos, cams.q, new THREE.Vector3(1, 1, 1)); dc.matrixWorldInverse.copy(wv);
    dc.projectionMatrix.copy(P); dc.projectionMatrixInverse.copy(P).invert();
    { const _dm = new THREE.MeshBasicMaterial({ colorWrite: false }); scene.overrideMaterial = _dm; renderer.setRenderTarget(depthRT); renderer.render(scene, dc); renderer.setRenderTarget(null); scene.overrideMaterial = null; _dm.dispose(); }   // depth only: the room's own material reads this very depth (Safari drops the draw)
    for (const [k, v] of Object.entries(cj.marks || {})) marks[k] = new THREE.Vector3().fromArray(v);
    // the box on the pillar, open, the stone in its seat, as the render has them
    box = gb.scene; box.name = 'box_cd'; if (marks.box_spot) box.position.copy(marks.box_spot); scene.add(box); box.updateMatrixWorld(true);
    for (let i = 1; i <= 7; i++) { const h = box.getObjectByName('hinge_' + i); if (h) hinges.push({ o: h, base: h.quaternion.clone() }); }
    const seat = box.getObjectByName('gem_seat') || box; seat.add(gs.scene);
    gs.scene.scale.setScalar(box.getWorldScale(new THREE.Vector3()).y / seat.getWorldScale(new THREE.Vector3()).y);
    box.traverse(o => { if (!o.isMesh) return; const m = o.material;
      if (/stone/i.test(m.name) || o.parent === gs.scene || gs.scene.getObjectById(o.id)) return;
      m.roughness = Math.max(m.roughness ?? .5, .4); m.envMapIntensity = .2;
      if (m.name === 'box_lid_filigree') { m.side = THREE.DoubleSide; m.alphaTest = m.alphaTest || .5; m.transparent = false; } });
    gs.scene.traverse(o => { if (o.isMesh && !gemMat) { gemMat = o.material; if (gemMat.emissive && gemMat.emissive.getHex() === 0) gemMat.emissive.setHex(0xff3a14); } });
    // the stone moves on its own (it sinks on the seal): lifted into a group in the room at its seat
    stone = new THREE.Group(); scene.add(stone); gs.scene.getWorldPosition(stoneHome); stone.position.copy(stoneHome); stone.attach(gs.scene);
    const glowAt = box.getObjectByName('gem_glow'); const gp = new THREE.Vector3(); (glowAt || seat).getWorldPosition(gp); glowLight.position.copy(gp).add(new THREE.Vector3(0, .05, 0));
    marks.stone = marks.stone || stoneHome.clone();
    setLid(1);
    resize();
  });
  const setLid = open => { for (const h of hinges) h.o.quaternion.copy(h.base).multiply(new THREE.Quaternion().setFromAxisAngle(new THREE.Vector3(1, 0, 0), OPEN * open)); };

  // ---- the frame: the room with its depth, then the lens, the glints, the notes, the dread and the dark, in one pass
  const rt = new THREE.WebGLRenderTarget(1, 1); rt.texture.colorSpace = THREE.SRGBColorSpace; rt.depthTexture = new THREE.DepthTexture(1, 1); rt.depthTexture.type = THREE.UnsignedIntType;
  const lensU = { tColor: { value: rt.texture }, tDepth: { value: rt.depthTexture }, res: { value: new THREE.Vector2(1, 1) }, near: { value: .1 }, far: { value: 40 },
    blurPx: { value: 10 }, fzTex: { value: null }, dof: { value: .9 }, amount: { value: 1 }, ...lensUniforms(),
    shinePx: { value: new THREE.Vector3() }, shine: { value: 0 }, stonePx: { value: new THREE.Vector3() }, stoneThrob: { value: 0 }, stoneCol: { value: new THREE.Color(1, .9, .72) },
    notesTex: { value: null }, notesRect: { value: new THREE.Vector4(0, 0, 1, 1) }, notesA: { value: 0 }, time: { value: 0 },
    dread: { value: 0 }, beat: { value: 0 }, dark: { value: 0 } };
  const lens = new THREE.Mesh(new THREE.PlaneGeometry(2, 2), new THREE.ShaderMaterial({ uniforms: lensU, depthTest: false, depthWrite: false,
    vertexShader: `varying vec2 vUv; void main() { vUv = uv; gl_Position = vec4(position.xy, 0.0, 1.0); }`,
    fragmentShader: `#include <packing>
      uniform sampler2D tColor, tDepth, fzTex, notesTex; uniform vec2 res; uniform vec3 shinePx, stonePx, stoneCol; uniform vec4 notesRect;
      uniform float dof, near, far, blurPx, amount, shine, stoneThrob, notesA, time, dread, beat, dark; varying vec2 vUv;
      float h21(vec2 p) { return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453); }
      float vnz(vec2 p) { vec2 i = floor(p), f = fract(p); f = f * f * (3.0 - 2.0 * f); return mix(mix(h21(i), h21(i + vec2(1, 0)), f.x), mix(h21(i + vec2(0, 1)), h21(i + vec2(1, 1)), f.x), f.y); }
      // ridged noise: thin bright creases where the noise crosses its middle, the shape of veins
      float ridge(vec2 p) { float s = 0.0, a = .55; for (int i = 0; i < 5; i++) { s += a * (1.0 - abs(vnz(p) * 2.0 - 1.0)); p = p * 2.03 + 1.7; a *= .5; } return s; }
      ${LENS_GLSL}
      void main() {
        float z = lensDepth(tDepth, vUv), fz = texture2D(fzTex, vec2(.5)).x;
        float blur = lensCoc(z, fz, dof);
        float al = texture2D(tColor, vUv).a, mag = al > .97 ? 0.0 : al * 8.0;   // the live box writes 1: never a magnified render
        blur = max(blur, smoothstep(1.7, 3.2, mag) * .85) * amount;
        vec2 px = 1.0 / res * blur * blurPx;
        float turn = fract(sin(dot(gl_FragCoord.xy, vec2(12.9898, 78.233))) * 43758.5453) * 6.2831853;
        vec3 col = blur < .02 ? texture2D(tColor, vUv).rgb : lensGather(tColor, tDepth, vUv, min(1.0, blur), px, fz, dof, turn);
        vec2 pp = vec2(vUv.x * res.x, (1.0 - vUv.y) * res.y);
        // the shine on Lillibridge: a small brass glint, a four-pointed star swelling on each beat
        if (shine > 0.0) { vec2 d = (pp - shinePx.xy) / shinePx.z; float r = length(d);
          float star = exp(-r * r * 6.0) + .5 * exp(-abs(d.x) * 9.0) * exp(-d.y * d.y * 60.0) + .5 * exp(-abs(d.y) * 9.0) * exp(-d.x * d.x * 60.0);
          col += vec3(1.0, .82, .5) * star * shine; }
        // the stone's red ping: a red bloom swelling and fading round it on each beat
        if (stoneThrob > 0.0) { float d = length(pp - stonePx.xy) / stonePx.z;
          col += stoneCol * stoneThrob * (exp(-d * d * 2.5) * .9 + exp(-d * 1.2) * .25); }
        // the dread: veins creeping in from the edges, darker and redder the longer it is held, pulsing on the beat
        if (dread > 0.0) {
          vec2 q = vUv - .5; q.x *= res.x / res.y; float edge = length(q * vec2(.85, 1.15));
          float reach = mix(.95, .2, dread);
          // capillaries, as in a bloodshot eye: hair-thin isolines of a warped noise field at three scales, so finer
          // twigs branch off the larger vessels; thickest at the screen's edge and tapering to nothing at their tips,
          // a dark core in a redder halo; they crawl inward as the dread rises and swell a little on each beat
          float grow = smoothstep(reach, reach + .45, edge);                       // 0 at the tips, 1 at the edge
          float veins = 0.0, halo = 0.0;
          for (int i = 0; i < 3; i++) {
            float fi = float(i), f = 2.6 * pow(2.15, fi);
            vec2 w = q * f + vec2(vnz(q * f * .6 + 7.0 + fi), vnz(q * f * .6 + 3.0 - fi)) * 1.1;
            float nn = vnz(w) * .7 + vnz(w * 2.3 + 5.0 + fi) * .3;
            float wd = (.0035 - fi * .0009) * grow * (1.0 + .45 * beat) * (.5 + .5 * dread);
            float d = abs(nn - .5);
            float reachI = smoothstep(reach + .06 * fi, reach + .06 * fi + .3, edge);   // finer twigs start a little further out
            veins = max(veins, (1.0 - smoothstep(wd * .35, wd, d)) * reachI);
            halo = max(halo, (1.0 - smoothstep(wd, wd * 3.0, d)) * reachI * .6);
          }
          float vig = smoothstep(reach - .1, reach + .55, edge);
          col = mix(col, col * vec3(.5, .12, .1), vig * (.5 + .3 * beat) * dread);
          col = mix(col, col * vec3(.9, .25, .22) + vec3(.18, 0.0, .01), halo * (.4 + .6 * dread));
          col = mix(col, vec3(.16, .0, .01) * (1.0 + .6 * beat), clamp(veins * (.75 + .25 * dread), 0.0, .95));
          col += vec3(.25, 0.0, 0.0) * beat * dread * vig;
        }
        // his notes: up from his lap to fill the screen, the page lit warm, then fading away
        if (notesA > 0.0) { vec2 u = (vUv - notesRect.xy) / (notesRect.zw - notesRect.xy);
          col *= 1.0 - .6 * notesA;   // the room dims round the open notes
          if (u.x > 0.0 && u.x < 1.0 && u.y > 0.0 && u.y < 1.0) { vec3 n = texture2D(notesTex, u).rgb;
            vec2 e = min(u, 1.0 - u); float edge = smoothstep(0.0, .015, min(e.x, e.y));
            n *= .78 + .22 * smoothstep(.9, .2, length(u - .5));   // a little falloff at the page's corners
            col = mix(col, n, notesA * edge); } }
        gl_FragColor = vec4(col * (1.0 - dark), 1.0);
      }` }));
  const focusT = makeFocus(renderer);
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
    lensU.blurPx.value = 9 * Math.min(W, H) / 800 * pr;
  };
  addEventListener('resize', resize); resize();

  const aim = { x: 0, y: 0 }, view = { x: 0, y: 0 }, look = { x: 0, y: 0 }, focusAt = new THREE.Vector2(.5, .5), shake = { x: 0, y: 0 };
  let pointerActive = false, time = 0, held = 0, snapped = false;
  const toScreen = p => { const q = p.clone().project(camera); return { x: (q.x * .5 + .5) * W, y: (-q.y * .5 + .5) * H, z: q.z }; };
  const beatRate = () => 1 + 3.6 * Math.pow(st.dread, .7);   // the heartbeat's speed, times its rest rate (the owner: "have it get faster earlier and end faster")
  const ringRate = () => 1 / (1 + 1.8 * st.dread);                       // the hold ring's fill speed, times its usual

  const render = dt => {
    if (!cams) return;
    time += dt; lensU.time.value = time;
    const idleX = Math.sin(time * .17) * .55, idleY = Math.sin(time * .11 + 1.3) * .35, ez = 1 - Math.exp(-dt * 4);
    view.x += ((pointerActive ? look.x : idleX) - view.x) * ez; view.y += ((pointerActive ? look.y : idleY) - view.y) * ez;
    // the shake: grows the longer the pointer is held on the stone, violent toward the end; jolts on each beat
    held = st.dread > 0 ? held + dt : Math.max(0, held - dt * 3);
    const k = Math.pow(st.dread, 1.6) * (1 + .6 * st.pulse) * (1 - st.dark), f = 18 + 30 * st.dread;
    shake.x = k * (Math.sin(time * f) * .6 + Math.sin(time * f * 1.7 + 1.3) * .4) * .022;
    shake.y = k * (Math.sin(time * f * 1.3 + 2.1) * .6 + Math.sin(time * f * .7) * .4) * .016;
    const n = .12, fa = 30, P = cams.P.clone(), e = P.elements; e[10] = -(fa + n) / (fa - n); e[14] = -2 * fa * n / (fa - n);
    camera.matrixWorld.compose(cams.pos, cams.q, new THREE.Vector3(1, 1, 1)); camera.matrixWorldInverse.copy(camera.matrixWorld).invert();
    const win = windowFor(), wj = cams.j, foc = wj.focus || [wj.width / 2, wj.height / 2];
    const lx = 1 - win.hx * (1 + SHIFT_ROOM), ly = 1 - win.hy * (1 + SHIFT_ROOM);
    // (the owner, on the iPhone: "in the cellar i cant see the skeleton to tap") a tall screen shows only the middle of the
    // render: the window slides to what calls (his notes, then the stone), so it is always on screen; a wide one is unchanged
    let ax = foc[0] / wj.width * 2 - 1, ay = 1 - foc[1] / wj.height * 2;
    const callAt = st.cue === 1 ? marks.notes_spot : st.cue === 2 ? marks.stone : null;
    if (callAt) { const q = callAt.clone().applyMatrix4(paintU.wideVP.value); ax = q.x; ay = q.y; }
    aim.x += (ax - aim.x) * (1 - Math.exp(-dt * 1.5)); aim.y += (ay - aim.y) * (1 - Math.exp(-dt * 1.5));
    const rx = Math.max(-lx, Math.min(lx, aim.x + (panX || 0) * 2 * lx)), ry = Math.max(-ly, Math.min(ly, aim.y));
    const cx = rx + view.x * win.hx * SHIFT_ROOM + shake.x, cy = ry - view.y * win.hy * SHIFT_ROOM + shake.y;
    const T = new THREE.Matrix4().set(1 / win.hx, 0, 0, -cx / win.hx, 0, 1 / win.hy, 0, -cy / win.hy, 0, 0, 1, 0, 0, 0, 0, 1);
    camera.projectionMatrix.copy(T.multiply(P)); camera.projectionMatrixInverse.copy(camera.projectionMatrix).invert(); camera.near = n; camera.far = fa;
    const pr = renderer.getPixelRatio();
    paintU.magK.value = (H * pr / (paintU.base.value.image.height || 1440)) / win.hy;
    // the beat: what calls throbs; the stone's light pulses with it, red as st.red rises
    st.pulse *= Math.exp(-dt * (2.2 * beatRate()));
    st.cueK += ((st.cue ? 1 : 0) - st.cueK) * (1 - Math.exp(-dt * 2));
    const redNow = Math.min(1, st.red * (.75 + .25 * st.pulse) + st.dread * .2);
    paintU.redK.value = redNow; paintU.glow.value = 1 - st.dark;
    const warm = new THREE.Color(1, .93, .82), red = new THREE.Color(1, .12, .06);
    glowLight.color.copy(warm).lerp(red, Math.min(1, st.red)); glowLight.intensity = (2.6 + 4 * st.pulse * st.cueK * (st.cue === 2 ? 1 : 0) + 2 * st.dread) * (1 - st.dark) * (1 - ease(st.seal * 1.4));
    amb.intensity = .9 * (1 - st.dark);
    if (gemMat) { gemMat.emissive.copy(warm).lerp(red, Math.min(1, st.red)); gemMat.emissiveIntensity = (2.2 + 3 * st.pulse * (st.cue === 2 ? 1 : 0) + 1.5 * st.dread) * (1 - ease(st.seal * 1.6)); }
    // the seal: the stone drops fast into the box (.0-.35), the lid snaps shut (.35-.55), then all goes dark
    if (stone) { const s = ease(st.seal / .35); stone.position.copy(stoneHome).add(new THREE.Vector3(0, -.075 * s * s, 0)); }
    const shut = st.seal <= .35 ? 0 : Math.min(1, Math.pow((st.seal - .35) / .2, 2.2));
    setLid(1 - shut);
    if (shut >= 1 && !snapped) { snapped = true; if (onEvent) onEvent('snap'); }
    if (st.seal < .3) snapped = false;
    // the focus: where the pointer rests; on the notes and the stone while they call
    const sp = marks.stone ? toScreen(marks.stone) : { x: W / 2, y: H / 2 }, np = marks.notes_spot ? toScreen(marks.notes_spot) : { x: W * .8, y: H * .5 };
    const fx = pointerActive ? (look.x + 1) * .5 : .5, fy = pointerActive ? (1 - look.y) * .5 : .5;
    focusAt.x += (fx - focusAt.x) * (1 - Math.exp(-dt * 8)); focusAt.y += (fy - focusAt.y) * (1 - Math.exp(-dt * 8));
    // the glints
    const unit = Math.min(W, H) / 900;
    lensU.shinePx.value.set(np.x * pr, np.y * pr, (16 + 14 * st.pulse) * unit * pr);
    lensU.shine.value = (st.cue === 1 ? Math.max(st.cueK, .35) : 0) * (.35 + 1.6 * st.pulse) * (1 - ease(st.notes * 2));
    lensU.stonePx.value.set(sp.x * pr, sp.y * pr, (26 + 14 * st.pulse) * unit * pr);
    // the stone's light: a faint yellowish-white glow at rest; when it calls, a ping on each beat, red as st.red rises
    lensU.stoneCol.value.copy(warm).lerp(red, Math.min(1, st.red));
    lensU.stoneThrob.value = (.22 + (st.cue === 2 ? st.cueK : 0) * (.15 + 1.1 * st.pulse) + .6 * st.dread) * (1 - ease(st.seal * 1.5)) * (1 - st.dark);
    lensU.stonePx.value.z = (12 + 22 * st.pulse * (st.cue === 2 ? 1 : 0) + 20 * st.dread) * unit * pr;
    // the notes: from the notebook's place on the screen up to fill it (a little past, for the page's own margins)
    if (st.notes > 0 || st.notesOut > 0) notesLoad();
    const a = ease(st.notes), x0 = np.x / W, y0 = 1 - np.y / H, s0 = .02;
    // (the owner: "the book i pickup from the skeletop should open the same as the ones on the shelf not full screen") up to
    // 80% of the screen's height, the room dim round it, as the books on the shelf come
    const aspP = 16 / 9, aspS = W / H; let th = .4, tw = th * aspP / aspS; if (tw > .47) { tw = .47; th = tw * aspS / aspP; }
    const hw = (s0 + (tw - s0) * a), hh = (s0 * aspS / aspP + (th - s0 * aspS / aspP) * a), mx = x0 + (.5 - x0) * a, my = y0 + (.5 - y0) * a;
    lensU.notesRect.value.set(mx - hw, my - hh, mx + hw, my + hh);
    lensU.notesA.value = notesTex ? Math.min(1, st.notes * 3) * (1 - ease(st.notesOut)) : 0;
    lensU.dread.value = st.dread * (1 - st.dark); lensU.beat.value = st.pulse; lensU.dark.value = st.dark; lensU.amount.value = ease(st.settle);
    renderer.setRenderTarget(rt); renderer.clear(); renderer.render(scene, camera);
    focusT.update(rt.depthTexture, focusAt, camera, dt, 5); lensU.fzTex.value = focusT.texture.value; setLensCamera(lensU, camera); lensU.lensFar.value = fa * 2;
    renderer.setRenderTarget(null); renderer.render(post, flat);
  };

  // (the owner: blood from the dark onto the middle chair, flooding the vault, then draining off out of view, "a loop that
  // can play") a video with alpha: HEVC for Safari and the iPhone, VP9 WebM for the rest; started once, then it loops;
  // onEvent('pour') at the start of each round
  let bloodV = null, bloodT = null, bloodLast = 0;
  // (the owner: "it just keeps looping over and over and wont stop though thats not good") it plays once each time the chair
  // is rested on: the pour, the lake, the drain, then the clean floor; resting on it again starts it again
  const startBlood = () => {
    if (bloodV) { if (bloodV.ended) { bloodV.currentTime = 0; bloodV.play().then(() => onEvent && onEvent('pour')).catch(() => {}); } return; }
    const v = document.createElement('video'); v.muted = true; v.playsInline = true; v.loop = false; v.crossOrigin = 'anonymous'; v.preload = 'auto';
    v.setAttribute('playsinline', ''); v.setAttribute('muted', '');
    v.src = keyed(BASE + 'blood_stack.mp4');
    bloodV = v; bloodT = new THREE.VideoTexture(v); bloodT.minFilter = THREE.LinearFilter; bloodT.generateMipmaps = false;
    paintU.blood.value = bloodT; paintU.bloodK.value = 1;
    v.play().then(() => onEvent && onEvent('pour')).catch(() => {});
  };
  const bloodTime = () => bloodV ? bloodV.currentTime : -1;
  const setPointer = (x, y) => { pointerActive = true; look.x = x; look.y = y; };
  const screenOf = k => (marks[k] && cams) ? toScreen(marks[k]) : null;
  const dispose = () => {
    removeEventListener('resize', resize);
    scene.traverse(o => { if (o.geometry) o.geometry.dispose(); if (o.material) { const ms = Array.isArray(o.material) ? o.material : [o.material]; ms.forEach(m => { for (const v of Object.values(m)) if (v && v.isTexture) v.dispose(); m.dispose(); }); } });
    if (bloodV) { bloodV.pause(); bloodV.removeAttribute('src'); bloodV.load(); bloodV = null; } if (bloodT) { bloodT.dispose(); bloodT = null; }
    roomMat.dispose(); lens.geometry.dispose(); lens.material.dispose();
    for (const t of [paintU.base.value, paintU.red.value, notesTex]) if (t) t.dispose();
    depthRT.dispose(); rt.dispose(); focusT.dispose(); renderer.dispose(); renderer.forceContextLoss();
  };
  // the open notes' bottom-right corner, a little in (fractions of the screen, y down), for the page's close ping
  const notesCorner = () => { const r = lensU.notesRect.value; return { fx: r.z - (r.z - r.x) * .05, fy: 1 - (r.y + (r.w - r.y) * .07) }; };

  // (the owner, on the phone: "let the camera drag") a tall screen shows a slice of the render; a finger dragging pans
  // across the whole width (-1 left edge, 1 right edge); 0 keeps the framing as it was
  var panX = 0; const setPan = x => { panX = Math.max(-1, Math.min(1, x)); };
  return { setPan, startBlood, bloodTime, worldScreen: (x, y, z) => toScreen(new THREE.Vector3(x, y, z)), notesCorner, st, ready, render, setPointer, dispose, beatRate, ringRate, notes: () => screenOf('notes_spot'), stone: () => screenOf('stone'),
    loadNotes: notesLoad, camera, renderer, scene, marks, cams: () => cams };
}
