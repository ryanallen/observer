// The miniature's lens, shared by the lab, the study and the church: blur from where things are in 3D, never from
// where they sit on the screen.
//
// The plane in focus stands upright, square to the way the camera faces across the ground (a tilt-shift lens's tilted
// plane, stood up): everything as far along the ground as the point in focus is sharp, top to bottom (the whole church
// tower, roof to foot, and the houses beside it at the same distance), and the nearer or farther along the ground a
// thing is, the softer. Measured in metres in the scene, so the blur is the same wherever a thing lands on the screen.
//
// The distance in focus is kept on the GPU in a 1x1 target and eased toward the surface under the pointer each frame,
// so the focus racks smoothly across an edge instead of jumping, with no readback.
import * as THREE from 'three';

// GLSL. Needs `#include <packing>` before it. lensDepth: how far along the ground, in the camera's heading, the surface
// at uv lies (metres from the camera); lensCoc: how soft a thing at depth d is with fd in focus, 0 sharp to 1 fully
// soft; dof is the depth of field as a share of the distance in focus (smaller: shallower, more miniature).
export const LENS_GLSL = /* glsl */`
  uniform mat4 lensInvProj, lensCamWorld; uniform vec3 lensFwd, lensCamPos; uniform float lensFar;
  float lensDepth(sampler2D dtex, vec2 uv) {
    float d = texture2D(dtex, uv).x;
    if (d >= 1.0) return lensFar;
    vec4 v = lensInvProj * vec4(uv * 2.0 - 1.0, d * 2.0 - 1.0, 1.0); v /= v.w;
    vec3 w = (lensCamWorld * v).xyz;
    return dot(w - lensCamPos, lensFwd);
  }
  // the depth in focus straight from the depth, for a frame with no tracker: the nearest surface in a small ring
  float lensFocusAt(sampler2D dtex, vec2 uv) {
    float z = lensDepth(dtex, uv);
    for (int i = 0; i < 8; i++) { float an = float(i) * .785398; z = min(z, lensDepth(dtex, uv + vec2(cos(an), sin(an)) * .006)); }
    return z;
  }
  float lensCoc(float d, float fd, float dof) {
    float r = abs(d - fd) / max(fd, 1e-3);
    return smoothstep(dof * .22, dof, r);
  }
  // a gather that respects depth: a tap only spreads over this pixel as far as its own blur reaches, so a sharp thing
  // never smears out into the soft ground round it and a soft one never eats into a sharp edge
  vec3 lensGather(sampler2D col, sampler2D dtex, vec2 uv, float blur, vec2 px, float fd, float dof, float turn) {
    vec3 acc = texture2D(col, uv).rgb; float wsum = 1.0;
    for (int i = 0; i < 32; i++) {
      float a = float(i) * 2.39996323 + turn, r = sqrt((float(i) + .5) / 32.0);
      vec2 q = uv + px * r * vec2(cos(a), sin(a));
      float tb = lensCoc(lensDepth(dtex, q), fd, dof);
      float w = smoothstep(r * blur - .15, r * blur + .05, max(tb, blur * .35));
      acc += texture2D(col, q).rgb * w; wsum += w;
    }
    return acc / wsum;
  }`;

export const lensUniforms = () => ({ lensInvProj: { value: new THREE.Matrix4() }, lensCamWorld: { value: new THREE.Matrix4() },
  lensFwd: { value: new THREE.Vector3(0, 0, -1) }, lensCamPos: { value: new THREE.Vector3() }, lensFar: { value: 1e4 } });

const _f = new THREE.Vector3();
// the camera as the lens reads it this frame
export function setLensCamera(u, camera) {
  u.lensInvProj.value.copy(camera.projectionMatrix).invert();
  u.lensCamWorld.value.copy(camera.matrixWorld);
  u.lensCamPos.value.setFromMatrixPosition(camera.matrixWorld);
  _f.set(0, 0, -1).transformDirection(camera.matrixWorld); _f.y = 0;
  if (_f.lengthSq() < 1e-6) _f.set(0, 0, -1).transformDirection(camera.matrixWorld);   // looking straight down: square to the view
  u.lensFwd.value.copy(_f.normalize());
}

export function makeFocus(renderer) {
  const opts = { type: THREE.HalfFloatType, format: THREE.RGBAFormat, depthBuffer: false, minFilter: THREE.NearestFilter, magFilter: THREE.NearestFilter };
  let a = new THREE.WebGLRenderTarget(1, 1, opts), b = new THREE.WebGLRenderTarget(1, 1, opts);
  const u = Object.assign(lensUniforms(), { tDepth: { value: null }, prev: { value: a.texture }, uv: { value: new THREE.Vector2(.5, .5) },
    k: { value: 1 }, fresh: { value: 1 }, fixedD: { value: -1 } });
  const mat = new THREE.ShaderMaterial({ uniforms: u, depthTest: false, depthWrite: false,
    vertexShader: 'void main() { gl_Position = vec4(position.xy, 0.0, 1.0); }',
    fragmentShader: /* glsl */`#include <packing>
      uniform sampler2D tDepth, prev; uniform vec2 uv; uniform float k, fresh, fixedD;
      ${LENS_GLSL}
      void main() {
        // the nearest surface in a small ring round the pointer: what the eye takes as the thing pointed at
        float z = lensDepth(tDepth, uv);
        for (int i = 0; i < 8; i++) { float an = float(i) * .785398; z = min(z, lensDepth(tDepth, uv + vec2(cos(an), sin(an)) * .006)); }
        if (fixedD > 0.0) z = fixedD;
        float p = texture2D(prev, vec2(.5)).x;
        gl_FragColor = vec4(fresh > .5 ? z : mix(p, z, k), 0.0, 0.0, 1.0);
      }` });
  const quad = new THREE.Mesh(new THREE.PlaneGeometry(2, 2), mat), sc = new THREE.Scene(), cam = new THREE.OrthographicCamera(-1, 1, 1, -1, 0, 1);
  quad.frustumCulled = false; sc.add(quad);
  const out = { value: b.texture };
  return {
    texture: out,          // { value: the 1x1 texture whose red is the depth in focus, metres along the ground }
    snap() { u.fresh.value = 1; },
    // depthTex: the frame's depth; uv: the point to focus on (0-1); camera: the frame's camera; dt: seconds; rate: how
    // fast the focus racks; fixedD: a depth to hold instead (> 0)
    update(depthTex, uv, camera, dt, rate = 6, fixedD = -1) {
      setLensCamera(u, camera);
      u.tDepth.value = depthTex; u.uv.value.copy(uv); u.fixedD.value = fixedD;
      u.k.value = 1 - Math.exp(-dt * rate); u.prev.value = a.texture;
      const was = renderer.getRenderTarget(); renderer.setRenderTarget(b); renderer.render(sc, cam); renderer.setRenderTarget(was);
      u.fresh.value = 0; out.value = b.texture; [a, b] = [b, a];
    },
    dispose() { a.dispose(); b.dispose(); mat.dispose(); quad.geometry.dispose(); },
  };
}
