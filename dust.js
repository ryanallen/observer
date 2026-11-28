// Dust in the lab's air: a layer of its own, drawn live over the rendered room, so it drifts while the room holds still.
// Each mote is a point in the room's 3D space: hidden behind what stands in front of it (tested against the room's
// depth), softened by the same lens as the room (lens.js: a mote off the plane in focus swells into a faint disc), and
// lit only where light is: in the moonbeams through the north windows, in the lamp's cone, and red near the stone when
// it wakes. Elsewhere it is all but invisible, as dust is.
import * as THREE from 'three';
import { LENS_GLSL, lensUniforms, setLensCamera } from './lens.js?v=b100';

// the room inside (three.js, Y up): x -4..4, z -3..3, the floor to 3.4 m; the north windows in the z = -3 wall
const BOX = { x: [-3.9, 3.9], y: [.05, 3.3], z: [-2.9, 2.9] };
// toward the moon, as the room's renders light it (build_lab.py room2: the sun travelling .22, -.78, -.58 in Blender)
const MOON = new THREE.Vector3(-.22, .58, -.78).normalize();
const WIN = { z: -3, xs: [-2.7, -.9, .9, 2.7], half: .6, sill: .8, head: 3.1 };

export function makeDust(renderer, { count = 1600 } = {}) {
  const pos = new Float32Array(count * 3), seed = new Float32Array(count * 4);
  for (let i = 0; i < count; i++) {
    pos[i * 3] = THREE.MathUtils.lerp(BOX.x[0], BOX.x[1], Math.random());
    pos[i * 3 + 1] = THREE.MathUtils.lerp(BOX.y[0], BOX.y[1], Math.random());
    pos[i * 3 + 2] = THREE.MathUtils.lerp(BOX.z[0], BOX.z[1], Math.random());
    seed[i * 4] = Math.random(); seed[i * 4 + 1] = Math.random(); seed[i * 4 + 2] = Math.random(); seed[i * 4 + 3] = .4 + Math.random() * .9;   // the last: its size
  }
  const geo = new THREE.BufferGeometry();
  geo.setAttribute('position', new THREE.BufferAttribute(pos, 3)); geo.setAttribute('seed', new THREE.BufferAttribute(seed, 4));
  geo.boundingSphere = new THREE.Sphere(new THREE.Vector3(), 8);
  const u = Object.assign(lensUniforms(), {
    time: { value: 0 }, fzTex: { value: null }, dof: { value: .15 }, roomDepth: { value: null }, res: { value: new THREE.Vector2(1, 1) },
    px: { value: 1 }, moonDir: { value: MOON.clone() }, bulb: { value: new THREE.Vector3() }, lampDir: { value: new THREE.Vector3(0, -1, 0) },
    lamp: { value: 1 }, stonePos: { value: new THREE.Vector3() }, red: { value: 0 }, amount: { value: 1 },
    boxMin: { value: new THREE.Vector3(BOX.x[0], BOX.y[0], BOX.z[0]) }, boxMax: { value: new THREE.Vector3(BOX.x[1], BOX.y[1], BOX.z[1]) } });
  const mat = new THREE.ShaderMaterial({ uniforms: u, transparent: true, depthTest: false, depthWrite: false, blending: THREE.AdditiveBlending, toneMapped: false,
    vertexShader: /* glsl */`#include <packing>
      attribute vec4 seed; uniform float time, dof, px, lamp, red, amount; uniform sampler2D fzTex;
      uniform vec3 moonDir, bulb, lampDir, stonePos, boxMin, boxMax;
      ${LENS_GLSL}
      varying vec3 vCol; varying float vSoft;
      // inside a window's opening, seen back along the moonlight from p
      float inBeam(vec3 p) {
        if (moonDir.z > -.05) return 0.0;
        float t = (${WIN.z.toFixed(2)} - p.z) / moonDir.z; if (t < 0.0) return 0.0;
        vec3 h = p + moonDir * t; float k = 0.0;
        for (int i = 0; i < 4; i++) { float wx = i == 0 ? ${WIN.xs[0].toFixed(2)} : i == 1 ? ${WIN.xs[1].toFixed(2)} : i == 2 ? ${WIN.xs[2].toFixed(2)} : ${WIN.xs[3].toFixed(2)};
          k = max(k, (1.0 - smoothstep(${(WIN.half - .08).toFixed(2)}, ${WIN.half.toFixed(2)}, abs(h.x - wx)))); }
        // the sash bars: thin shadows across the beam
        float bars = .55 + .45 * smoothstep(.02, .05, abs(fract(h.y / .55) - .5)) * smoothstep(.02, .05, abs(fract((h.x + 3.0) / .4) - .5));
        return k * smoothstep(${WIN.sill.toFixed(2)}, ${(WIN.sill + .1).toFixed(2)}, h.y) * (1.0 - smoothstep(${(WIN.head - .1).toFixed(2)}, ${WIN.head.toFixed(2)}, h.y)) * bars;
      }
      void main() {
        // drifting: a slow wander round its place, the whole cloud sinking a little and wrapped back into the room
        vec3 p = position + vec3(sin(time * (.11 + seed.x * .17) + seed.y * 6.28), cos(time * (.07 + seed.z * .13) + seed.x * 6.28) * .6, sin(time * (.09 + seed.y * .15) + seed.z * 6.28)) * .18;
        p.y -= time * (.006 + seed.z * .01);
        p = boxMin + mod(p - boxMin, boxMax - boxMin);
        // the light on it
        vec3 toB = p - bulb; float dB = length(toB);
        float cone = smoothstep(.55, .85, dot(toB / max(dB, 1e-3), lampDir)) / (1.0 + dB * dB * 3.0);
        float dS = length(p - stonePos);
        vCol = vec3(.55, .66, .95) * inBeam(p) * 1.1 + vec3(1.0, .74, .45) * cone * lamp * 2.6 + vec3(1.0, .14, .07) * red * 1.2 / (1.0 + dS * dS * 1.5);
        // the lens: off the plane in focus a mote swells into a soft disc, its light spread thinner
        float fd = texture2D(fzTex, vec2(.5)).x;
        float coc = lensCoc(dot(p - lensCamPos, lensFwd), fd, dof);
        vec4 mv = modelViewMatrix * vec4(p, 1.0); gl_Position = projectionMatrix * mv;
        float size = (1.5 + seed.w * 1.6) * px;
        float sz = size + coc * 14.0 * px;
        vSoft = coc;
        vCol *= amount * (size * size) / (sz * sz) * (.6 + .4 * sin(time * (1.3 + seed.x) + seed.y * 20.0));   // a faint glint as it turns
        gl_PointSize = sz;
      }`,
    fragmentShader: /* glsl */`
      uniform sampler2D roomDepth; uniform vec2 res; varying vec3 vCol; varying float vSoft;
      void main() {
        // behind the room's surfaces: hidden
        float room = texture2D(roomDepth, gl_FragCoord.xy / res).x;
        if (gl_FragCoord.z > room + 1e-5) discard;
        vec2 q = gl_PointCoord * 2.0 - 1.0; float r = dot(q, q); if (r > 1.0) discard;
        float a = mix(exp(-r * 4.0), 1.0 - smoothstep(.75, 1.0, r), vSoft);   // a speck, or a soft-edged disc
        gl_FragColor = vec4(vCol * a, 1.0);
      }` });
  const points = new THREE.Points(geo, mat); points.frustumCulled = false;
  const sc = new THREE.Scene(); sc.add(points);
  return {
    uniforms: u,
    // draw it over what is on the screen; camera: the room's; roomDepth: the room's depth this frame (raw, in red)
    render(camera, roomDepth, fzTex, dt) {
      if (u.amount.value <= .001 || !roomDepth || !fzTex) return;
      u.time.value += dt; u.roomDepth.value = roomDepth; u.fzTex.value = fzTex;
      const pr = renderer.getPixelRatio(), s = renderer.getSize(new THREE.Vector2());
      u.res.value.set(s.x * pr, s.y * pr); u.px.value = pr * Math.min(1.4, Math.max(.7, Math.min(s.x, s.y) / 800));
      setLensCamera(u, camera); u.lensFar.value = camera.far * 2;
      const ac = renderer.autoClear; renderer.autoClear = false; renderer.setRenderTarget(null); renderer.render(sc, camera); renderer.autoClear = ac;
    },
    dispose() { geo.dispose(); mat.dispose(); },
  };
}
