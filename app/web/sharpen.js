// Draws her three times larger than the window, then shrinks the picture with a Lanczos filter, so single hairs stay sharp.
import * as THREE from 'three';

export function sharpen(renderer, width, height, times = 3) {
  const dpr = window.devicePixelRatio || 1, w = Math.round(width * dpr), h = Math.round(height * dpr);
  renderer.setPixelRatio(1); renderer.setSize(w, h, false);
  const big = new THREE.WebGLRenderTarget(w * times, h * times, { samples: 4, type: THREE.UnsignedByteType, colorSpace: THREE.SRGBColorSpace, generateMipmaps: false, minFilter: THREE.NearestFilter, magFilter: THREE.NearestFilter });
  const pass = new THREE.ShaderMaterial({ depthTest: false, depthWrite: false, blending: THREE.NoBlending, uniforms: { big: { value: big.texture } },
    vertexShader: 'void main() { gl_Position = vec4(position.xy, 0., 1.); }',
    fragmentShader: `uniform sampler2D big; const int T = ${times}; const float PI = 3.14159265;
      float k(float x) { x = abs(x); return x < 1e-4 ? 1. : x >= 2. ? 0. : 2. * sin(PI * x) * sin(PI * x * .5) / (PI * PI * x * x); }
      void main() {
        ivec2 at = ivec2(gl_FragCoord.xy) * T, end = textureSize(big, 0) - 1; vec4 sum = vec4(0.); float all = 0.;
        for (int j = -T - T / 2; j < T * 2 + T / 2; j++) for (int i = -T - T / 2; i < T * 2 + T / 2; i++) {
          float f = k((float(i) + .5) / float(T) - .5) * k((float(j) + .5) / float(T) - .5);
          vec4 c = texelFetch(big, clamp(at + ivec2(i, j), ivec2(0), end), 0);
          if (c.a > 0.) c.rgb = sRGBTransferOETF(vec4(clamp(c.rgb / c.a, 0., 1.), 1.)).rgb * c.a;
          sum += c * f; all += f;
        }
        sum /= all; float a = clamp(sum.a, 0., 1.); gl_FragColor = vec4(clamp(sum.rgb, 0., a), a);
      }` });
  const flat = new THREE.Mesh(new THREE.PlaneGeometry(2, 2), pass), stage = new THREE.Scene(), eye = new THREE.Camera(); flat.frustumCulled = false; stage.add(flat);
  return (scene, camera) => { renderer.setRenderTarget(big); renderer.clear(); renderer.render(scene, camera); renderer.setRenderTarget(null); renderer.render(stage, eye); };
}
