import * as THREE from 'three';
import { OrbitControls } from 'three/examples/jsm/controls/OrbitControls.js';
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js';
import { RGBELoader } from 'three/examples/jsm/loaders/RGBELoader.js';
import { EffectComposer } from 'three/examples/jsm/postprocessing/EffectComposer.js';
import { RenderPass } from 'three/examples/jsm/postprocessing/RenderPass.js';
import { UnrealBloomPass } from 'three/examples/jsm/postprocessing/UnrealBloomPass.js';
import { OutputPass } from 'three/examples/jsm/postprocessing/OutputPass.js';

// Coordinate converter: Blender Z-up (bx, by, bz) -> Three.js Y-up (x=bx, y=bz, z=-by)
const b2t = (bx, by, bz) => new THREE.Vector3(bx, bz, -by);

const canvas = document.getElementById('viewport');
const labelsLayer = document.getElementById('labels-layer');
const statusBadge = document.getElementById('status-badge');

// Renderer (ACES Filmic + sRGB + high-precision soft shadows)
const renderer = new THREE.WebGLRenderer({ canvas, antialias: true, powerPreference: 'high-performance' });
renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
renderer.setSize(window.innerWidth, window.innerHeight);
renderer.shadowMap.enabled = true;
renderer.shadowMap.type = THREE.PCFSoftShadowMap;
renderer.toneMapping = THREE.ACESFilmicToneMapping;
renderer.toneMappingExposure = 1.05;
renderer.outputColorSpace = THREE.SRGBColorSpace;

// Scene
const scene = new THREE.Scene();
scene.background = new THREE.Color('#b8cde0');
scene.fog = new THREE.Fog('#b8cde0', 48, 140);

// Camera & OrbitControls
const camera = new THREE.PerspectiveCamera(44, window.innerWidth / window.innerHeight, 0.08, 260);
const controls = new OrbitControls(camera, renderer.domElement);
controls.enableDamping = true;
controls.dampingFactor = 0.065;
controls.maxPolarAngle = Math.PI * 0.495;

// Post-Processing Composer (Selective UnrealBloom on warm LEDs & reflections!)
const composer = new EffectComposer(renderer);
composer.addPass(new RenderPass(scene, camera));
const bloomPass = new UnrealBloomPass(
  new THREE.Vector2(window.innerWidth, window.innerHeight),
  0.22, // subtle cinematic glow strength
  0.42, // radius
  0.88  // threshold: only high-emissive LEDs & bright sun highlights glow
);
composer.addPass(bloomPass);
composer.addPass(new OutputPass());

// HDRI Environment IBL Loader + PMREM Cache
const pmremGenerator = new THREE.PMREMGenerator(renderer);
pmremGenerator.compileEquirectangularShader();
const rgbeLoader = new RGBELoader();
const hdriCache = {};

function loadHDRI(mood) {
  if (hdriCache[mood]) {
    applyHDRITexture(mood, hdriCache[mood]);
    return;
  }
  rgbeLoader.load(
    `/hdris/${mood}_1k.hdr`,
    (tex) => {
      const envRT = pmremGenerator.fromEquirectangular(tex);
      tex.dispose();
      hdriCache[mood] = envRT.texture;
      applyHDRITexture(mood, envRT.texture);
    },
    undefined,
    (err) => console.warn('HDRI fallback:', mood, err)
  );
}

function applyHDRITexture(mood, envTex) {
  scene.environment = envTex;
  scene.background = envTex;
  scene.backgroundBlurriness = mood === 'blue_hour' ? 0.04 : 0.02;
  scene.backgroundIntensity = mood === 'blue_hour' ? 0.42 : (mood === 'golden_hour' ? 0.92 : 1.0);
  scene.environmentIntensity = mood === 'blue_hour' ? 0.35 : (mood === 'golden_hour' ? 0.85 : 0.95);
}

// Primary Lights + Architectural Night/Twilight Fixture Group
const hemiLight = new THREE.HemisphereLight(0xdbeafe, 0x7c746a, 0.65);
scene.add(hemiLight);

const sunLight = new THREE.DirectionalLight(0xfff7ed, 2.2);
sunLight.castShadow = true;
sunLight.shadow.mapSize.set(2048, 2048);
sunLight.shadow.camera.near = 1;
sunLight.shadow.camera.far = 70;
const sd = 20;
sunLight.shadow.camera.left = -sd;
sunLight.shadow.camera.right = sd;
sunLight.shadow.camera.top = sd;
sunLight.shadow.camera.bottom = -sd;
sunLight.shadow.bias = -0.0004;
scene.add(sunLight);

// Architectural Warm LED Fixture Lights (3 Front Soffit Spots + Sconces + Pergola + Glowing Interiors)
const archLightGroup = new THREE.Group();
scene.add(archLightGroup);
const archLights = [];

function addArchPoint(bx, by, bz, color, baseIntensity, distance) {
  const pl = new THREE.PointLight(color, baseIntensity, distance, 2.0);
  pl.position.copy(b2t(bx, by, bz));
  pl.userData.baseIntensity = baseIntensity;
  archLightGroup.add(pl);
  archLights.push(pl);
}

// 3 Front Canopy Soffit Lights (calibrated physical inverse-square intensities)
for (const fx of [1.32, 3.0, 4.68]) addArchPoint(fx, -0.45, 4.92, 0xffc67a, 3.2, 6.5);
// Balcony & Ramp Sconces
addArchPoint(0.65, -0.18, 3.85, 0xffbe6b, 2.0, 5.0);
addArchPoint(5.35, -0.18, 3.85, 0xffbe6b, 2.0, 5.0);
addArchPoint(-0.22, 1.40, 3.85, 0xffbe6b, 2.0, 5.0);
addArchPoint(6.22, 2.30, 2.25, 0xffbe6b, 2.0, 5.0);
// Rear Pergola Warm Downlights
addArchPoint(1.5, 12.0, 4.5, 0xffc67a, 3.4, 7.0);
addArchPoint(4.5, 12.0, 4.5, 0xffc67a, 3.4, 7.0);
// Warm Glowing Interior Rooms
addArchPoint(3.0, 1.65, 4.75, 0xffe2b5, 4.5, 9.0);
addArchPoint(1.65, 8.20, 4.75, 0xfff0d6, 4.2, 8.5);
addArchPoint(4.55, 5.05, 4.75, 0xffe2b5, 3.2, 6.5);
addArchPoint(4.55, 8.65, 4.75, 0xffe2b5, 3.2, 6.5);
addArchPoint(1.85, 2.00, 2.05, 0xffdfad, 3.8, 6.5);

// Subtle horizon ground apron
const horizonPlane = new THREE.Mesh(
  new THREE.PlaneGeometry(240, 240),
  new THREE.MeshStandardMaterial({ color: '#6b7068', roughness: 0.96 })
);
horizonPlane.rotation.x = -Math.PI / 2;
horizonPlane.position.y = -0.42;
horizonPlane.receiveShadow = true;
scene.add(horizonPlane);

// Scene Groups & Layer Tracking
const houseRoot = new THREE.Group();
scene.add(houseRoot);
const userFurnitureGroup = new THREE.Group();
scene.add(userFurnitureGroup);
const measureGroup = new THREE.Group();
scene.add(measureGroup);

const layers = { roof: [], interior: [], furniture: [], site: [] };
const materialBuckets = { stucco: [], interior: [], floor: [], led: [] };
let houseSpec = null;
const roomLabelEls = [];
let showLabels = true;
let activeMood = 'daylight';

// Camera presets
const CAM_PRESETS = {
  frontLeft: { pos: b2t(-2.1, -6.2, 2.25), target: b2t(2.9, 2.4, 3.1), hideRoof: false },
  frontRight: { pos: b2t(7.35, -6.2, 2.15), target: b2t(2.9, 2.4, 3.1), hideRoof: false },
  rearPergola: { pos: b2t(-1.7, 19.0, 4.1), target: b2t(3.0, 10.8, 3.5), hideRoof: false },
  plan2d: { pos: b2t(3.0, 5.6, 19.2), target: b2t(3.0, 5.6, 2.35), hideRoof: true },
  living: { pos: b2t(0.85, 1.45, 3.82), target: b2t(5.2, 1.65, 3.65), hideRoof: false },
  kitchen: { pos: b2t(2.55, 6.2, 3.85), target: b2t(0.9, 9.6, 3.55), hideRoof: false },
};

let camAnim = null;
function goToPreset(key) {
  const preset = CAM_PRESETS[key];
  if (!preset) return;
  document.querySelectorAll('.pill[data-cam]').forEach((b) => b.classList.toggle('active', b.dataset.cam === key));
  camAnim = {
    startPos: camera.position.clone(),
    startTarget: controls.target.clone(),
    endPos: preset.pos.clone(),
    endTarget: preset.target.clone(),
    t: 0,
  };
  const chkRoof = document.getElementById('chk-roof');
  if (preset.hideRoof !== undefined) {
    chkRoof.checked = !preset.hideRoof;
    setLayerVisible('roof', !preset.hideRoof);
  }
}

function setLayerVisible(layerKey, visible) {
  for (const obj of layers[layerKey] || []) obj.visible = visible;
}

function updateSun(hour) {
  const frac = (hour - 6.0) / 12.0;
  const elev = Math.sin(Math.max(0.06, Math.min(0.94, frac)) * Math.PI) * (Math.PI * 0.42);
  const azim = (frac - 0.5) * Math.PI * 1.15 - 0.35;
  const radius = 30;
  sunLight.position.set(
    3 + Math.sin(azim) * Math.cos(elev) * radius,
    Math.sin(elev) * radius + 3,
    -5 + Math.cos(azim) * Math.cos(elev) * radius
  );
  if (activeMood === 'daylight') {
    const warm = 1.0 - Math.sin(Math.max(0.05, Math.min(0.95, frac)) * Math.PI);
    sunLight.color.setHSL(0.09, 0.35 * warm + 0.08, 0.96);
  }
  const hInt = Math.floor(hour);
  const mInt = Math.round((hour - hInt) * 60);
  document.getElementById('sun-label').textContent = `${String(hInt).padStart(2, '0')}:${String(mInt).padStart(2, '0')}`;
}

function setCommercialMood(mood) {
  activeMood = mood;
  document.querySelectorAll('.mood-btn').forEach((b) => b.classList.toggle('active', b.dataset.mood === mood));
  loadHDRI(mood);

  if (mood === 'blue_hour') {
    scene.fog.color.set('#142038');
    hemiLight.color.set('#3b62a8');
    hemiLight.groundColor.set('#1f1a17');
    hemiLight.intensity = 0.36;
    sunLight.color.set('#5a86d6');
    sunLight.intensity = 0.24;
    renderer.toneMappingExposure = 0.94;
    bloomPass.strength = 0.20;
    bloomPass.threshold = 1.15;
    for (const l of archLights) l.intensity = l.userData.baseIntensity * 1.15;
    for (const m of materialBuckets.led) m.emissiveIntensity = 3.0;
  } else if (mood === 'golden_hour') {
    scene.fog.color.set('#d9b796');
    hemiLight.color.set('#ffcf99');
    hemiLight.groundColor.set('#594c42');
    hemiLight.intensity = 0.48;
    sunLight.color.set('#ffb46b');
    sunLight.intensity = 2.35;
    document.getElementById('sun-slider').value = '16.75';
    updateSun(16.75);
    renderer.toneMappingExposure = 0.95;
    bloomPass.strength = 0.14;
    bloomPass.threshold = 1.25;
    for (const l of archLights) l.intensity = l.userData.baseIntensity * 0.55;
    for (const m of materialBuckets.led) m.emissiveIntensity = 2.0;
  } else {
    scene.fog.color.set('#c4d7e8');
    hemiLight.color.set('#dbeafe');
    hemiLight.groundColor.set('#7c746a');
    hemiLight.intensity = 0.58;
    sunLight.color.set('#fff7ed');
    sunLight.intensity = 2.05;
    document.getElementById('sun-slider').value = '10.5';
    updateSun(10.5);
    renderer.toneMappingExposure = 0.95;
    bloomPass.strength = 0.08;
    bloomPass.threshold = 1.35;
    for (const l of archLights) l.intensity = l.userData.baseIntensity * 0.15;
    for (const m of materialBuckets.led) m.emissiveIntensity = 1.2;
  }
}

// Load Spec & PBR GLB
async function initHouse() {
  try {
    const specRes = await fetch('/models/casa_01_spec.json');
    houseSpec = await specRes.json();
    buildRoomLabels(houseSpec);
  } catch (e) {
    console.warn('Spec JSON unavailable:', e);
  }

  const loader = new GLTFLoader();
  loader.load(
    '/models/casa_01.glb',
    (gltf) => {
      const root = gltf.scene;
      root.traverse((obj) => {
        if (!obj.isMesh) return;
        obj.castShadow = true;
        obj.receiveShadow = true;
        const n = obj.name || '';

        if (n.includes('Roof') || n.includes('Pergola') || n.includes('Slab_Ceiling')) {
          layers.roof.push(obj);
        } else if (n.includes('Wall_Int') || n.includes('Finish_Kitchen') || n.includes('Finish_Ceiling')) {
          layers.interior.push(obj);
        } else if (n.includes('Furn_') || n.includes('Plant_')) {
          layers.furniture.push(obj);
        } else if (n.includes('Site_') || n.includes('Context_')) {
          layers.site.push(obj);
        }

        const mats = Array.isArray(obj.material) ? obj.material : [obj.material];
        for (const m of mats) {
          if (!m) continue;
          m.envMapIntensity = 1.1;
          if (m.name === 'MAT_Exterior_Stucco_Grey') materialBuckets.stucco.push(m);
          if (m.name === 'MAT_Interior_Grey') materialBuckets.interior.push(m);
          if (m.name === 'MAT_Porcelain_Calacatta') {
            materialBuckets.floor.push(m);
            m.envMapIntensity = 1.35;
          }
          if (m.name === 'MAT_LED_Warm') {
            m.emissive = new THREE.Color('#ffbe6b');
            m.emissiveIntensity = 2.0;
            materialBuckets.led.push(m);
          }
          if (m.name === 'MAT_Glass_Smoked') {
            m.transparent = true;
            m.opacity = 0.52;
            m.color.set('#182433');
            m.roughness = 0.06;
            m.metalness = 0.35;
            m.envMapIntensity = 1.8;
          }
          if (m.name === 'MAT_Glass_Clear') {
            m.transparent = true;
            m.opacity = 0.30;
            m.color.set('#e0f2fe');
            m.roughness = 0.04;
            m.envMapIntensity = 1.6;
          }
        }
      });

      houseRoot.add(root);
      statusBadge.textContent = 'PBR 2K + HDRI • 1:1m';
      setCommercialMood('daylight');
      goToPreset('frontLeft');
    },
    undefined,
    (err) => {
      console.error(err);
      statusBadge.textContent = 'Erro ao carregar GLB';
    }
  );
}

function buildRoomLabels(spec) {
  labelsLayer.innerHTML = '';
  roomLabelEls.length = 0;
  const zFloor = spec.levels.main_floor_z + 0.35;
  for (const rm of spec.rooms || []) {
    const cx = (rm.x_min + rm.x_max) * 0.5;
    const cy = (rm.y_min + rm.y_max) * 0.5;
    const area = (rm.x_max - rm.x_min) * (rm.y_max - rm.y_min);
    const el = document.createElement('div');
    el.className = 'room-label';
    el.innerHTML = `${rm.name.replace(/_/g, ' ')}<small>${area.toFixed(1)} m²</small>`;
    labelsLayer.appendChild(el);
    roomLabelEls.push({ el, worldPos: b2t(cx, cy, zFloor) });
  }
}

// Interactive Furniture Placement
let selectedFurniture = null;
let draggingFurniture = false;
const raycaster = new THREE.Raycaster();
const mouseNDC = new THREE.Vector2();
const dragPlane = new THREE.Plane(new THREE.Vector3(0, 1, 0), -2.365);

function createProceduralFurniture(type) {
  const group = new THREE.Group();
  group.userData = { isUserFurniture: true, label: type };

  const addBox = (w, h, d, y, color, x = 0, z = 0, rough = 0.65) => {
    const mesh = new THREE.Mesh(
      new THREE.BoxGeometry(w, h, d),
      new THREE.MeshStandardMaterial({ color, roughness: rough })
    );
    mesh.position.set(x, y + h / 2, z);
    mesh.castShadow = true;
    mesh.receiveShadow = true;
    group.add(mesh);
  };

  if (type === 'sofa') {
    group.userData.label = 'Sofá L';
    addBox(2.2, 0.42, 0.9, 0, '#64748b', 0, 0, 0.9);
    addBox(2.2, 0.45, 0.22, 0.42, '#475569', 0, -0.34, 0.9);
    addBox(0.9, 0.42, 1.5, 0, '#64748b', -0.65, 0.3, 0.9);
  } else if (type === 'table') {
    group.userData.label = 'Mesa 6 Lugares';
    addBox(1.6, 0.06, 0.95, 0.72, '#a16207', 0, 0, 0.45);
    for (const sx of [-0.7, 0.7]) for (const sz of [-0.4, 0.4]) addBox(0.06, 0.72, 0.06, 0, '#1e293b', sx, sz);
  } else if (type === 'bed') {
    group.userData.label = 'Cama Queen';
    addBox(1.6, 0.45, 2.0, 0, '#e2e8f0', 0, 0, 0.85);
    addBox(1.65, 0.95, 0.1, 0, '#78350f', 0, -0.98, 0.6);
    addBox(0.62, 0.14, 0.4, 0.45, '#f8fafc', -0.38, -0.68, 0.9);
    addBox(0.62, 0.14, 0.4, 0.45, '#f8fafc', 0.38, -0.68, 0.9);
  } else if (type === 'wardrobe') {
    group.userData.label = 'Armário Planejado';
    addBox(1.8, 2.2, 0.58, 0, '#f1f5f9', 0, 0, 0.4);
  } else if (type === 'bbq') {
    group.userData.label = 'Churrasqueira Gourmet';
    addBox(1.1, 0.92, 0.65, 0, '#334155', 0, 0, 0.7);
    addBox(1.14, 0.05, 0.68, 0.92, '#0f172a', 0, 0, 0.2);
    addBox(0.8, 1.5, 0.52, 0.97, '#475569', 0, -0.05, 0.75);
  } else if (type === 'plant') {
    group.userData.label = 'Vaso Planta';
    addBox(0.36, 0.42, 0.36, 0, '#e2e8f0', 0, 0, 0.5);
    const bush = new THREE.Mesh(
      new THREE.DodecahedronGeometry(0.36, 1),
      new THREE.MeshStandardMaterial({ color: '#15803d', roughness: 0.75 })
    );
    bush.position.set(0, 0.72, 0);
    bush.castShadow = true;
    group.add(bush);
  } else if (type === 'car') {
    group.userData.label = 'Sedan na Garagem';
    addBox(1.82, 0.62, 4.5, 0.25, '#94a3b8', 0, 0, 0.25);
    addBox(1.56, 0.54, 2.1, 0.87, '#1e293b', 0, -0.15, 0.15);
    for (const sx of [-0.82, 0.82]) for (const sz of [-1.35, 1.35]) addBox(0.22, 0.55, 0.55, 0, '#111827', sx, sz, 0.8);
    group.position.copy(b2t(1.85, 1.8, 0.0));
    userFurnitureGroup.add(group);
    selectFurniture(group);
    return;
  }

  const spawn = type === 'bbq' ? b2t(4.6, 11.4, 2.365) : b2t(2.6, 1.8, 2.365);
  group.position.copy(spawn);
  userFurnitureGroup.add(group);
  selectFurniture(group);
}

function selectFurniture(obj) {
  selectedFurniture = obj;
  const bar = document.getElementById('selected-item-bar');
  if (obj) {
    bar.classList.remove('hidden');
    document.getElementById('selected-item-name').textContent = obj.userData.label || 'Móvel';
  } else {
    bar.classList.add('hidden');
  }
}

// Measure Tool & Walk Mode
let measureMode = false;
let measurePoints = [];
function toggleMeasureMode() {
  measureMode = !measureMode;
  document.getElementById('btn-measure').classList.toggle('active', measureMode);
  const out = document.getElementById('measure-output');
  out.classList.toggle('hidden', !measureMode);
  measurePoints = [];
  measureGroup.clear();
  if (measureMode) out.textContent = 'Clique em 2 pontos no modelo...';
}

let walkMode = false;
const keysPressed = {};
function toggleWalkMode() {
  walkMode = !walkMode;
  document.getElementById('btn-walk').classList.toggle('active', walkMode);
  if (walkMode) {
    goToPreset('living');
    statusBadge.textContent = 'Modo Passeio: Use WASD + Mouse';
  } else {
    statusBadge.textContent = 'PBR 2K + HDRI • 1:1m';
  }
}

function updateMouse(e) {
  const rect = renderer.domElement.getBoundingClientRect();
  mouseNDC.x = ((e.clientX - rect.left) / rect.width) * 2 - 1;
  mouseNDC.y = -((e.clientY - rect.top) / rect.height) * 2 + 1;
}

renderer.domElement.addEventListener('pointerdown', (e) => {
  if (e.button !== 0) return;
  updateMouse(e);
  raycaster.setFromCamera(mouseNDC, camera);

  if (measureMode) {
    const hits = raycaster.intersectObjects(houseRoot.children, true);
    if (hits.length > 0) {
      const pt = hits[0].point.clone();
      measurePoints.push(pt);
      const dot = new THREE.Mesh(
        new THREE.SphereGeometry(0.08, 12, 12),
        new THREE.MeshBasicMaterial({ color: '#f59e0b' })
      );
      dot.position.copy(pt);
      measureGroup.add(dot);
      if (measurePoints.length === 2) {
        const dist = measurePoints[0].distanceTo(measurePoints[1]);
        const line = new THREE.Line(
          new THREE.BufferGeometry().setFromPoints(measurePoints),
          new THREE.LineBasicMaterial({ color: '#fbbf24' })
        );
        measureGroup.add(line);
        document.getElementById('measure-output').textContent = `Distância medida: ${dist.toFixed(2)} m`;
        measurePoints = [];
      } else {
        document.getElementById('measure-output').textContent = 'Ponto 1 marcado — clique no Ponto 2...';
      }
    }
    return;
  }

  const furnHits = raycaster.intersectObjects(userFurnitureGroup.children, true);
  if (furnHits.length > 0) {
    let target = furnHits[0].object;
    while (target.parent && !target.userData.isUserFurniture) target = target.parent;
    if (target.userData.isUserFurniture) {
      selectFurniture(target);
      dragPlane.constant = -target.position.y;
      draggingFurniture = true;
      controls.enabled = false;
    }
  }
});

renderer.domElement.addEventListener('pointermove', (e) => {
  if (!draggingFurniture || !selectedFurniture) return;
  updateMouse(e);
  raycaster.setFromCamera(mouseNDC, camera);
  const hitPt = new THREE.Vector3();
  if (raycaster.ray.intersectPlane(dragPlane, hitPt)) {
    selectedFurniture.position.x = hitPt.x;
    selectedFurniture.position.z = hitPt.z;
  }
});

window.addEventListener('pointerup', () => {
  if (draggingFurniture) {
    draggingFurniture = false;
    controls.enabled = true;
  }
});

window.addEventListener('keydown', (e) => {
  keysPressed[e.key.toLowerCase()] = true;
  if (e.key.toLowerCase() === 'r' && selectedFurniture) selectedFurniture.rotation.y += Math.PI / 4;
  if ((e.key === 'Delete' || e.key === 'Backspace') && selectedFurniture) {
    userFurnitureGroup.remove(selectedFurniture);
    selectFurniture(null);
  }
});
window.addEventListener('keyup', (e) => {
  keysPressed[e.key.toLowerCase()] = false;
});

// UI Wiring
document.querySelectorAll('.pill[data-cam]').forEach((btn) => {
  btn.addEventListener('click', () => goToPreset(btn.dataset.cam));
});
document.querySelectorAll('.mood-btn').forEach((btn) => {
  btn.addEventListener('click', () => setCommercialMood(btn.dataset.mood));
});

document.getElementById('chk-roof').addEventListener('change', (e) => setLayerVisible('roof', e.target.checked));
document.getElementById('chk-interior').addEventListener('change', (e) => setLayerVisible('interior', e.target.checked));
document.getElementById('chk-furniture').addEventListener('change', (e) => setLayerVisible('furniture', e.target.checked));
document.getElementById('chk-site').addEventListener('change', (e) => setLayerVisible('site', e.target.checked));
document.getElementById('chk-labels').addEventListener('change', (e) => {
  showLabels = e.target.checked;
  labelsLayer.style.display = showLabels ? 'block' : 'none';
});

document.querySelectorAll('.swatches').forEach((group) => {
  const bucketKey = group.dataset.target;
  group.querySelectorAll('.swatch').forEach((sw) => {
    sw.addEventListener('click', () => {
      group.querySelectorAll('.swatch').forEach((s) => s.classList.remove('active'));
      sw.classList.add('active');
      const hex = sw.dataset.color;
      for (const m of materialBuckets[bucketKey] || []) m.color.set(hex);
    });
  });
});

document.querySelectorAll('.btn-furn[data-add]').forEach((btn) => {
  btn.addEventListener('click', () => createProceduralFurniture(btn.dataset.add));
});
document.getElementById('btn-clear-furn').addEventListener('click', () => {
  userFurnitureGroup.clear();
  selectFurniture(null);
});
document.getElementById('btn-rot-item').addEventListener('click', () => {
  if (selectedFurniture) selectedFurniture.rotation.y += Math.PI / 4;
});
document.getElementById('btn-del-item').addEventListener('click', () => {
  if (selectedFurniture) {
    userFurnitureGroup.remove(selectedFurniture);
    selectFurniture(null);
  }
});

document.getElementById('sun-slider').addEventListener('input', (e) => updateSun(parseFloat(e.target.value)));
document.getElementById('btn-measure').addEventListener('click', toggleMeasureMode);
document.getElementById('btn-walk').addEventListener('click', toggleWalkMode);

window.addEventListener('resize', () => {
  camera.aspect = window.innerWidth / window.innerHeight;
  camera.updateProjectionMatrix();
  renderer.setSize(window.innerWidth, window.innerHeight);
  composer.setSize(window.innerWidth, window.innerHeight);
});

// Animation Loop
const clock = new THREE.Clock();
function animate() {
  requestAnimationFrame(animate);
  const dt = Math.min(clock.getDelta(), 0.1);

  if (camAnim) {
    camAnim.t = Math.min(1, camAnim.t + dt * 2.2);
    const ease = 1 - Math.pow(1 - camAnim.t, 3);
    camera.position.lerpVectors(camAnim.startPos, camAnim.endPos, ease);
    controls.target.lerpVectors(camAnim.startTarget, camAnim.endTarget, ease);
    if (camAnim.t >= 1) camAnim = null;
  }

  if (walkMode) {
    const speed = 3.2 * dt;
    const forward = new THREE.Vector3();
    camera.getWorldDirection(forward);
    forward.y = 0;
    forward.normalize();
    const right = new THREE.Vector3().crossVectors(forward, new THREE.Vector3(0, 1, 0)).normalize();
    const delta = new THREE.Vector3();
    if (keysPressed['w'] || keysPressed['arrowup']) delta.addScaledVector(forward, speed);
    if (keysPressed['s'] || keysPressed['arrowdown']) delta.addScaledVector(forward, -speed);
    if (keysPressed['d'] || keysPressed['arrowright']) delta.addScaledVector(right, speed);
    if (keysPressed['a'] || keysPressed['arrowleft']) delta.addScaledVector(right, -speed);
    if (delta.lengthSq() > 0) {
      camera.position.add(delta);
      controls.target.add(delta);
    }
  }

  controls.update();
  composer.render();

  if (showLabels) {
    const w = window.innerWidth;
    const h = window.innerHeight;
    for (const item of roomLabelEls) {
      const p = item.worldPos.clone().project(camera);
      if (p.z < 1.0) {
        item.el.style.display = 'block';
        item.el.style.left = `${(p.x * 0.5 + 0.5) * w}px`;
        item.el.style.top = `${(-p.y * 0.5 + 0.5) * h}px`;
      } else {
        item.el.style.display = 'none';
      }
    }
  }
}

updateSun(10.5);
initHouse();
animate();
