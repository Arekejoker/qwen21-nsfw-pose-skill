import { PoseViewerCore } from './pose_studio/core.js';

const $ = (selector) => document.querySelector(selector);

const canvas = $('#view');
const listEl = $('#poseList');
const searchEl = $('#search');
const titleEl = $('#poseTitle');
const statusEl = $('#status');
const loadingEl = $('#loading');
const hintEl = $('#hint');
const inspectorEl = $('#inspector');
const inspectorToggle = $('#inspectorToggle');
const inspectorClose = $('#inspectorClose');
const poseSummaryEl = $('#poseSummary');
const captureBtn = $('#capturePose');
const poseImageWrap = $('#poseImageWrap');
const poseImageEl = $('#poseImage');
const characterSlot = $('#characterSlot');
const outfitSlot = $('#outfitSlot');
const sceneSlot = $('#sceneSlot');
const seedInput = $('#seedInput');
const resultSlot = $('#resultSlot');
const copySelectionBtn = $('#copySelection');
const syncStatusEl = $('#syncStatus');

const STATE_API = '/api/state';
const POSE_IMAGE_API = '/api/pose-image';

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

if (window.matchMedia('(pointer: coarse)').matches) {
  hintEl.textContent = '单指旋转 · 双指缩放/平移';
}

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

// --- workbench state (studio/pose3d/state.json via qpose serve) ---
let activeItem = null;
let activeButton = null;
let workbenchState = null;
let poseLoading = false;

function assetUrl(path) {
  if (!path) return '';
  const value = String(path);
  return /^https?:\/\//i.test(value) ? value : '/' + value.replace(/^\/+/, '');
}

function setSyncStatus(text) {
  syncStatusEl.textContent = text;
}

function renderSlot(el, value) {
  el.replaceChildren();
  if (!value || !value.id) {
    el.className = 'slot-empty';
    el.textContent = '未选择';
    return;
  }
  el.className = 'slot-card';
  if (value.thumb) {
    const img = document.createElement('img');
    img.src = value.thumb;
    img.alt = '';
    img.loading = 'lazy';
    el.appendChild(img);
  }
  const meta = document.createElement('div');
  meta.className = 'meta';
  const title = document.createElement('strong');
  title.textContent = value.title || value.name || value.id;
  const sub = document.createElement('span');
  sub.textContent = [value.collection, value.id].filter(Boolean).join(' / ');
  meta.append(title, sub);
  el.appendChild(meta);
}

function renderState() {
  const state = workbenchState;
  if (state && state.pose) {
    poseSummaryEl.className = 'slot-card';
    poseSummaryEl.replaceChildren();
    const meta = document.createElement('div');
    meta.className = 'meta';
    const title = document.createElement('strong');
    title.textContent = state.pose.name || state.pose.id;
    const sub = document.createElement('span');
    sub.textContent = [state.pose.id, state.pose.source === 'gallery' ? '图库' : '3D'].filter(Boolean).join(' · ');
    meta.append(title, sub);
    poseSummaryEl.appendChild(meta);
  } else {
    poseSummaryEl.className = 'slot-empty';
    poseSummaryEl.textContent = state ? '未选择' : '未连接状态服务';
  }
  const poseImage = state?.poseImage;
  poseImageWrap.hidden = !poseImage;
  if (poseImage) {
    poseImageEl.src = assetUrl(poseImage) + '?t=' + encodeURIComponent(state.updatedAt || Date.now());
  } else {
    poseImageEl.removeAttribute('src');
  }
  renderSlot(characterSlot, state?.character);
  renderSlot(outfitSlot, state?.outfit);
  renderSlot(sceneSlot, state?.scene);
  if (state && document.activeElement !== seedInput && state.seed != null) {
    seedInput.value = state.seed;
  }
  resultSlot.replaceChildren();
  if (state?.result) {
    resultSlot.className = 'result-image';
    const img = document.createElement('img');
    img.src = assetUrl(state.result) + '?t=' + encodeURIComponent(state.updatedAt || Date.now());
    img.alt = '生成结果';
    resultSlot.appendChild(img);
  } else {
    resultSlot.className = 'slot-empty';
    resultSlot.textContent = '还没有生成';
  }
  captureBtn.disabled = !activeItem || !state || state.pose?.source === 'gallery';
}

async function refreshState({ adopt = true } = {}) {
  try {
    const response = await fetch(STATE_API, { cache: 'no-store' });
    if (!response.ok) throw new Error(`HTTP ${response.status}`);
    workbenchState = await response.json();
    setSyncStatus('');
    renderState();
    if (adopt) adoptStatePose();
  } catch (error) {
    workbenchState = null;
    setSyncStatus('状态服务未连接（用 qpose serve 打开）');
    renderState();
  }
}

async function postState(patch) {
  try {
    const response = await fetch(STATE_API, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(patch),
    });
    if (!response.ok) throw new Error(`HTTP ${response.status}`);
    const payload = await response.json();
    if (payload?.state) workbenchState = payload.state;
    setSyncStatus('已同步');
    renderState();
    return true;
  } catch (error) {
    setSyncStatus('同步失败（用 qpose serve 打开）');
    return false;
  }
}

function adoptStatePose() {
  const pose = workbenchState?.pose;
  if (!pose || pose.source !== 'bundled' || !pose.id) return false;
  if (activeItem && activeItem.id === pose.id) return true;
  const item = catalog.find((entry) => entry.id === pose.id || entry.name === pose.name);
  if (!item) return false;
  loadPose(item, null, { fromState: true });
  return true;
}

function selectionText() {
  const state = workbenchState || {};
  const pose = state.pose
    ? `${state.pose.name || state.pose.id} (${state.pose.id}${state.pose.source ? ', ' + state.pose.source : ''})`
    : '未选择';
  const ref = (value) => value && value.id
    ? `${value.title || value.name || value.id} (${value.collection || 'ref'}/${value.id})`
    : '未选择';
  return [
    '用工作台当前选择生成：',
    `姿势: ${pose}`,
    `姿势参考图: ${state.poseImage || '未生成'}`,
    `角色: ${ref(state.character)}`,
    `服装: ${ref(state.outfit)}`,
    `场景: ${ref(state.scene)}`,
    `seed: ${state.seed ?? 424242}`,
    `结果: ${state.result || '未生成'}`,
  ].join('\n');
}

// --- 姿势列表 ---
async function loadPose(item, button, { fromState = false, sync = true } = {}) {
  if (poseLoading) return;
  if (activeItem && activeItem.id === item.id) {
    if (button) {
      activeButton?.classList.remove('active');
      button.classList.add('active');
      activeButton = button;
    }
    return;
  }
  poseLoading = true;
  statusEl.textContent = '应用姿势…';
  try {
    const data = await fetch(item.json).then((r) => r.json());
    viewer.setPose(data, true);
    frameModel(activeItem !== null);
    titleEl.textContent = item.name;
    statusEl.textContent = '';
    activeItem = item;
    if (button) {
      activeButton?.classList.remove('active');
      button.classList.add('active');
      activeButton = button;
    } else {
      activeButton = null;
      renderList(searchEl.value);
    }
    if (!fromState && sync) {
      await postState({ pose: { id: item.id, name: item.name, source: 'bundled' } });
    } else {
      renderState();
    }
  } catch (error) {
    statusEl.textContent = `加载失败：${error.message}`;
  } finally {
    poseLoading = false;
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

function setInspectorOpen(open) {
  inspectorEl.classList.toggle('open', open);
  inspectorToggle.setAttribute('aria-expanded', String(open));
}
inspectorToggle.addEventListener('click', () => setInspectorOpen(!inspectorEl.classList.contains('open')));
inspectorClose.addEventListener('click', () => setInspectorOpen(false));
document.addEventListener('keydown', (event) => {
  if (event.key === 'Escape') setInspectorOpen(false);
});

seedInput.addEventListener('change', () => {
  const value = Number.parseInt(seedInput.value, 10);
  postState({ seed: Number.isFinite(value) && value >= 0 ? value : 424242 });
});

captureBtn.addEventListener('click', async () => {
  if (!activeItem) return;
  captureBtn.disabled = true;
  setSyncStatus('生成姿势参考图…');
  try {
    const dataUrl = viewer.capture(768, 1024, 1.0, [255, 255, 255], 0, 0, 0, 0, { transparent: false });
    if (!dataUrl) throw new Error('capture 返回空');
    const response = await fetch(POSE_IMAGE_API, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ poseId: activeItem.id, dataUrl }),
    });
    if (!response.ok) throw new Error(`HTTP ${response.status}`);
    const payload = await response.json();
    if (payload?.state) workbenchState = payload.state;
    renderState();
    setSyncStatus('参考图已生成');
  } catch (error) {
    setSyncStatus(`参考图失败：${error.message}`);
  } finally {
    captureBtn.disabled = !activeItem || !workbenchState || workbenchState.pose?.source === 'gallery';
  }
});

copySelectionBtn.addEventListener('click', async () => {
  const text = selectionText();
  try {
    await navigator.clipboard.writeText(text);
    setSyncStatus('已复制给 agent');
  } catch (error) {
    const area = document.createElement('textarea');
    area.value = text;
    area.style.position = 'fixed';
    area.style.opacity = '0';
    document.body.appendChild(area);
    area.select();
    let ok = false;
    try { ok = document.execCommand('copy'); } catch (e) { ok = false; }
    area.remove();
    setSyncStatus(ok ? '已复制给 agent' : '复制失败');
  }
});

renderList();
await refreshState({ adopt: false });
const wanted = new URLSearchParams(location.search).get('pose');
let loaded = false;
if (wanted) {
  const index = catalog.findIndex((item) => item.id === wanted || item.name === wanted);
  const target = index >= 0 ? listEl.children[index] : null;
  if (target) {
    target.click();
    loaded = true;
  }
}
if (!loaded) {
  const statePose = workbenchState?.pose;
  if (statePose?.source === 'bundled' && statePose.id) {
    const adopted = adoptStatePose();
    if (!adopted) {
      const firstItem = catalog[0];
      if (firstItem) loadPose(firstItem, null, { sync: false });
    }
    renderList();
  } else if (statePose) {
    // A gallery pose has no 3D preview; show the first bundled pose without overwriting state.
    const firstItem = catalog[0];
    if (firstItem) loadPose(firstItem, null, { sync: false });
    renderList();
  } else {
    const firstButton = listEl.querySelector('.pose-item');
    if (firstButton) firstButton.click();
  }
}

setInterval(() => {
  if (document.visibilityState === 'visible') refreshState();
}, 2000);
