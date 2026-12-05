import { PoseViewerCore } from './pose_studio/core.js';

const canvas = document.querySelector('#view');
const listEl = document.querySelector('#poseList');
const searchEl = document.querySelector('#search');
const titleEl = document.querySelector('#poseTitle');
const statusEl = document.querySelector('#status');
const loadingEl = document.querySelector('#loading');

const catalog = await fetch(new URL('./catalog.json', import.meta.url)).then((r) => r.json());

const viewer = new PoseViewerCore(canvas, {
  skinMode: 'dummy_white',
  enableTextureSkinning: true,
  enableMultiPass: true,
  showSkeletonHelper: false,
  showCaptureFrame: false,
  transparentBackground: false,
  syncMode: 'end',
});

statusEl.textContent = '初始化 3D 引擎…';
await viewer.init();

viewer.orbit.mouseButtons = {
  LEFT: viewer.THREE.MOUSE.ROTATE,
  MIDDLE: viewer.THREE.MOUSE.DOLLY,
  RIGHT: viewer.THREE.MOUSE.PAN,
};
viewer.orbit.enablePan = true;

viewer.updateLights([
  { type: 'ambient', color: '#ffffff', intensity: 0.8 },
  { type: 'directional', color: '#ffffff', intensity: 1.5, x: 3, y: 5, z: 4 },
  { type: 'directional', color: '#ffffff', intensity: 0.55, x: -4, y: 1.5, z: -3 },
]);

function fitCanvas() {
  const rect = canvas.parentElement.getBoundingClientRect();
  if (rect.width > 0 && rect.height > 0) {
    viewer.resize(Math.round(rect.width), Math.round(rect.height));
  }
}
fitCanvas();
new ResizeObserver(fitCanvas).observe(canvas.parentElement);

// --- MakeHuman 网格（Web Worker 解压 + 形变） ---
const worker = new Worker(new URL('./pose_studio/morph_worker.js', import.meta.url), { type: 'module' });
let seq = 0;
const clientId = 1;
const pending = new Map();

worker.addEventListener('message', (event) => {
  const message = event.data || {};
  const request = pending.get(message.seq);
  if (!request) return;
  if (message.type === 'error') {
    pending.delete(message.seq);
    request.reject(new Error(message.message || 'MakeHuman worker failed'));
    return;
  }
  if (message.type === 'result') {
    pending.delete(message.seq);
    request.resolve(message);
  }
});

function solve(params = {}) {
  const id = ++seq;
  return new Promise((resolve, reject) => {
    pending.set(id, { resolve, reject });
    worker.postMessage({ type: 'solve', seq: id, clientId, params, includeStatic: true });
  });
}

function modelDataFromMorphMessage(message) {
  const staticData = message?.staticData;
  const bonePositions = message?.bonePositions;
  if (!staticData || !bonePositions || !message?.vertices) {
    throw new Error('MakeHuman worker 返回的模型数据不完整');
  }
  const bones = (staticData.bones || []).map((bone, index) => {
    const offset = index * 6;
    const headPos = Array.from(bonePositions.subarray(offset, offset + 3));
    const tailPos = Array.from(bonePositions.subarray(offset + 3, offset + 6));
    const dx = tailPos[0] - headPos[0];
    const dy = tailPos[1] - headPos[1];
    const dz = tailPos[2] - headPos[2];
    return {
      name: bone.name,
      parent: bone.parent || null,
      headPos,
      tailPos,
      length: Math.hypot(dx, dy, dz),
    };
  });
  return {
    status: 'success',
    vertices: message.vertices,
    uvs: staticData.uvs,
    indices: staticData.indices,
    bones,
    skinIndices: staticData.skinIndices,
    skinWeights: staticData.skinWeights,
    landmarks: message.landmarks || {},
    landmark_indices: message.landmarkIndices || {},
  };
}

statusEl.textContent = '加载人偶模型（首次约 37 MB）…';
const message = await solve({});
viewer.loadData(modelDataFromMorphMessage(message), true);
viewer.setDirectionalSkydomeVisible(false);
if (viewer.gridHelper) viewer.gridHelper.visible = false;
if (viewer.skeletonHelper) viewer.skeletonHelper.visible = false;
viewer.jointMarkers.forEach((marker) => { marker.visible = false; });
if (viewer.ikController) {
  Object.values(viewer.ikController.effectors || {}).forEach((item) => { item.visible = false; });
  Object.values(viewer.ikController.poleTargets || {}).forEach((item) => { item.visible = false; });
}
viewer.updateLights([
  { type: 'ambient', color: '#ffffff', intensity: 0.8 },
  { type: 'directional', color: '#ffffff', intensity: 1.5, x: 3, y: 5, z: 4 },
  { type: 'directional', color: '#ffffff', intensity: 0.55, x: -4, y: 1.5, z: -3 },
]);
loadingEl.classList.add('hidden');
statusEl.textContent = '';

function frameModel(keepDirection = false) {
  const THREE = viewer.THREE;
  const box = new THREE.Box3();
  const point = new THREE.Vector3();
  for (const bone of viewer.boneList) {
    bone.updateWorldMatrix(true, false);
    point.setFromMatrixPosition(bone.matrixWorld);
    box.expandByPoint(point);
  }
  if (box.isEmpty()) return;
  const center = box.getCenter(new THREE.Vector3());
  const size = box.getSize(new THREE.Vector3());
  const maxDim = Math.max(size.x, size.y, size.z, 0.1);
  const direction = keepDirection
    ? viewer.camera.position.clone().sub(viewer.orbit.target)
    : new THREE.Vector3(0, 0.12, 1);
  if (direction.lengthSq() < 1e-4) direction.set(0, 0.12, 1);
  direction.normalize();
  viewer.orbit.target.copy(center);
  viewer.camera.position.copy(center).add(direction.multiplyScalar(maxDim * 1.75));
  viewer.orbit.update();
  viewer.requestRender();
}

// --- 姿势列表 ---
let activeItem = null;
let activeButton = null;

async function loadPose(item, button) {
  if (activeButton === button) return;
  statusEl.textContent = '应用姿势…';
  try {
    const data = await fetch(item.json).then((r) => r.json());
    viewer.setPose(data, true);
    frameModel(activeItem !== null);
    titleEl.textContent = item.name;
    statusEl.textContent = '';
    activeItem = item;
    activeButton?.classList.remove('active');
    button.classList.add('active');
    activeButton = button;
  } catch (error) {
    statusEl.textContent = `加载失败：${error.message}`;
  }
}

function renderList(filter = '') {
  const keyword = filter.trim().toLowerCase();
  listEl.replaceChildren();
  activeButton = null;
  const visible = catalog.filter((item) => (
    !keyword || item.name.toLowerCase().includes(keyword) || item.category.toLowerCase().includes(keyword)
  ));
  for (const item of visible) {
    const button = document.createElement('button');
    button.type = 'button';
    button.className = 'pose-item';
    button.setAttribute('role', 'option');
    const img = document.createElement('img');
    img.loading = 'lazy';
    img.alt = '';
    if (item.preview) img.src = item.preview;
    const label = document.createElement('span');
    label.textContent = item.name;
    button.append(img, label);
    button.addEventListener('click', () => loadPose(item, button));
    listEl.appendChild(button);
    if (activeItem && item.id === activeItem.id) {
      button.classList.add('active');
      activeButton = button;
    }
  }
  if (!visible.length) {
    const empty = document.createElement('p');
    empty.style.color = 'var(--muted)';
    empty.style.padding = '12px';
    empty.textContent = '没有匹配的姿势。';
    listEl.appendChild(empty);
  }
}

searchEl.addEventListener('input', () => renderList(searchEl.value));
renderList();

// 深链接：?pose=<id 或名称> 直接打开指定姿势
const wanted = new URLSearchParams(location.search).get('pose');
if (wanted) {
  const index = catalog.findIndex((item) => item.id === wanted || item.name === wanted);
  const target = index >= 0 ? listEl.children[index] : null;
  if (target) target.click();
} else {
  const firstButton = listEl.querySelector('.pose-item');
  if (firstButton) firstButton.click();
}
