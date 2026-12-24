// Loads her model, gives each mesh its material and puts the live face on the head.
import * as THREE from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { RoomEnvironment } from 'three/addons/environments/RoomEnvironment.js';
import { Face } from './face.js';

// Colour that shaded creases drift towards, so occlusion never looks like dirt.
const SHADE = { skin: [.74, .47, .47], hands: [.74, .47, .47], shirt: [.30, .33, .46], collar: [.30, .33, .46], choker: [.42, .44, .56] };
const LOOK = {
  skin: { roughness: .52 }, hands: { color: '#f7e4de', roughness: .55 },
  shirt: { color: '#f3f4f8', roughness: .82, side: THREE.DoubleSide }, collar: { color: '#f8f9fc', roughness: .8, side: THREE.DoubleSide },
  button: { color: '#dfe2ea', roughness: .3 },
  tie: { color: '#15151b', roughness: .55 }, pants: { color: '#1b1b22', roughness: .85 },
  belt: { color: '#0d0d10', roughness: .38 }, shoes: { color: '#0e0e12', roughness: .22 }, sole: { color: '#08080a', roughness: .7 },
  choker: { color: '#eef1f7', roughness: .38 }, stone: { color: '#07090b', roughness: .06, metalness: .2 },
  metal: { color: '#d9dce3', roughness: .2, metalness: 1 },
  hair: { roughness: .46, side: THREE.DoubleSide }, scalp: { roughness: .7, side: THREE.DoubleSide },
};

export function makeRenderer(canvas) {
  const renderer = new THREE.WebGLRenderer({ canvas, alpha: true, antialias: true, preserveDrawingBuffer: true });
  renderer.setClearColor(0, 0);
  renderer.toneMapping = THREE.NeutralToneMapping;
  renderer.shadowMap.enabled = true;
  renderer.shadowMap.type = THREE.PCFShadowMap;
  return renderer;
}

export function makeScene(renderer) {
  const scene = new THREE.Scene();
  scene.environment = new THREE.PMREMGenerator(renderer).fromScene(new RoomEnvironment(), .04).texture;
  scene.environmentIntensity = .38;
  scene.add(new THREE.HemisphereLight('#fff6f4', '#b9a6b8', 1.15));
  const key = new THREE.DirectionalLight('#fff4ec', 2.1);
  key.position.set(1.6, 6.2, 5); key.target.position.set(0, 2.4, 0);
  key.castShadow = true; key.shadow.mapSize.set(2048, 2048); key.shadow.radius = 5; key.shadow.normalBias = .02; key.shadow.bias = -.0004;
  Object.assign(key.shadow.camera, { left: -2.2, right: 2.2, top: 2.6, bottom: -2.6, near: 1, far: 14 });
  const rim = new THREE.DirectionalLight('#ffc4e2', 1.9); rim.position.set(-4, 4.5, -4);
  const rim2 = new THREE.DirectionalLight('#bcd2ff', 1.3); rim2.position.set(4.5, 3.5, -3.5);
  scene.add(key, key.target, rim, rim2);
  return scene;
}

// Fine lengthwise streaks, so each lock reads as many hairs.
function strandTexture() {
  const c = Object.assign(document.createElement('canvas'), { width: 512, height: 4 }), g = c.getContext('2d');
  let seed = 5; const rnd = () => (seed = seed * 16807 % 2147483647) / 2147483647;
  for (let x = 0; x < 512; x++) { const v = 255 * (.70 + .30 * Math.sqrt(rnd())) | 0; g.fillStyle = `rgb(${v},${v},${v})`; g.fillRect(x, 0, 1, 4); }
  const t = new THREE.CanvasTexture(c);
  t.wrapS = t.wrapT = THREE.RepeatWrapping; t.anisotropy = 8;
  return t;
}

export async function loadCharacter(url = './character.glb') {
  const { scene: model } = await new GLTFLoader().loadAsync(url);
  const face = new Face(), strands = strandTexture();
  const texture = new THREE.CanvasTexture(face.canvas);
  texture.flipY = false; texture.colorSpace = THREE.SRGBColorSpace; texture.anisotropy = 8;
  model.traverse(mesh => {
    if (!mesh.isMesh) return;
    const name = mesh.name, shade = SHADE[name], c = mesh.geometry.attributes.color;
    if (shade) for (let i = 0; i < c.count; i++) { const k = c.getX(i); c.setXYZ(i, ...shade.map(s => s + (1 - s) * k)); }
    mesh.material = new THREE.MeshStandardMaterial({ vertexColors: true, ...LOOK[name], ...(name === 'skin' && { map: texture }),
      ...(name === 'hair' && { map: strands, bumpMap: strands, bumpScale: 1.6 }) });
    mesh.castShadow = name !== 'scalp'; mesh.receiveShadow = true;
  });
  return { model, setFace: e => { face.set(e); texture.needsUpdate = true; } };
}
