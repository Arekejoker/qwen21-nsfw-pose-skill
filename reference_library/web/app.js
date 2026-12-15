'use strict';

const POSE_BASE = 'https://ai-pose-gallery.anhao.app/';
const PW_BASE = 'https://pwimg.0vo.pro/';
const PAGE_SIZE = 120;
const MAX_RECIPE = 8;

const COLLECTIONS = [
  { id: 'pose', label: '姿势', kind: 'pose', file: '../../pose_library/gallery_poses/catalog.json', source: 'https://ai-pose-gallery.anhao.app/' },
  { id: 'depth', label: '深度姿势', kind: 'depth', file: '../../pose_library/gallery_poses/catalog.json', source: 'https://ai-pose-depth-gallery.pages.dev/' },
  { id: 'costume', label: '服装', kind: 'items', file: '../catalog/costume.json', source: 'https://ai-costume-gallery.pages.dev/' },
  { id: 'anime', label: '动画服装', kind: 'items', file: '../catalog/anime.json', source: 'https://ai-costume-anime-gallery.pages.dev/' },
  { id: 'portrait', label: '人像', kind: 'items', file: '../catalog/portrait.json', source: 'https://ai-portrait-gallery.pages.dev/' },
  { id: 'dynasty', label: '历代服饰', kind: 'items', file: '../catalog/dynasties.json', source: 'https://posewear.pages.dev/' },
  { id: 'expression', label: '表情', kind: 'items', file: '../catalog/expression.json', source: 'https://posewear.pages.dev/' },
  { id: 'hair', label: '发型', kind: 'items', file: '../catalog/hair.json', source: 'https://charadb-2fi.pages.dev/' },
  { id: 'scene', label: '场景', kind: 'items', file: '../catalog/scene.json', source: 'https://posewear.pages.dev/' },
  { id: 'light', label: '光影', kind: 'items', file: '../catalog/light.json', source: 'https://posewear.pages.dev/' },
  { id: 'prop', label: '道具', kind: 'items', file: '../catalog/prop.json', source: 'https://posewear.pages.dev/' },
  { id: 'furniture', label: '家具', kind: 'items', file: '../catalog/furniture.json', source: 'https://posewear.pages.dev/' },
];
const LABEL = Object.fromEntries(COLLECTIONS.map((c) => [c.id, c.label]));
const SOURCE = Object.fromEntries(COLLECTIONS.map((c) => [c.id, c.source]));

const state = {
  collection: 'pose',
  cache: new Map(),
  items: [],
  filtered: [],
  visible: 0,
  loadToken: 0,
  reveal: localStorage.getItem('qwen-hide-images') !== '1',
  recipe: [],
  current: null,
  currentAngle: 0,
  recipePrompt: '',
  recipeCommands: '',
};

const $ = (selector) => document.querySelector(selector);
const esc = (value) => String(value ?? '').replace(/[&<>"']/g, (ch) => ({
  '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;',
}[ch]));

function absolute(base, path) {
  const value = String(path || '');
  if (!value) return '';
  return /^https?:\/\//i.test(value) ? value : base + value.replace(/^\/+/, '');
}

function basename(path) {
  return String(path || '').split('/').pop() || '';
}

function normalizePose(rows, depth) {
  const groups = new Map();
  for (const row of rows) {
    const itemId = String(row.id || '');
    const groupId = itemId.includes('_') ? itemId.slice(0, itemId.lastIndexOf('_')) : itemId;
    const imageName = basename(row.原图);
    const depthUrl = POSE_BASE + 'img/depth/' + imageName.replace(/\.png$/i, '.webp');
    const full = depth ? depthUrl : absolute(POSE_BASE, row.原图);
    const thumb = depth ? depthUrl : absolute(POSE_BASE, row.缩略图 || row.原图);
    let group = groups.get(groupId);
    if (!group) {
      group = {
        id: groupId,
        collection: depth ? 'depth' : 'pose',
        title: row.姿势名称 || groupId,
        zh: row.姿势名称 || '',
        en: '',
        ja: '',
        line: row.体系 || '',
        cat: row.分类 || '',
        tags: '',
        angles: [],
      };
      groups.set(groupId, group);
    }
    group.angles.push({
      id: itemId,
      label: row.角度 || '正面',
      thumb,
      full,
      depth: depthUrl,
    });
  }
  return [...groups.values()].map((item) => ({
    ...item,
    sub: [item.line, item.cat].filter(Boolean).join(' / '),
    search: [item.id, item.title, item.zh, item.line, item.cat, ...item.angles.map((a) => a.label)]
      .join(' ').toLowerCase(),
  }));
}

function normalizeItem(raw, collection) {
  const rawAngles = Array.isArray(raw.angles) ? raw.angles : [];
  let angles;
  if (rawAngles.length) {
    angles = rawAngles.map((angle, index) => ({
      id: `${raw.id}_${index}`,
      label: angle.zh || angle.en || `视角 ${index + 1}`,
      thumb: absolute(PW_BASE, angle.t || angle.i || angle.o),
      full: absolute(PW_BASE, angle.o || angle.i || angle.t),
    }));
  } else {
    const thumb = absolute(PW_BASE, raw.t || raw.i || raw.o);
    const full = absolute(PW_BASE, raw.o || raw.i || raw.t);
    angles = [{ id: String(raw.id), label: '原图', thumb, full }];
  }
  angles = angles.filter((angle) => angle.thumb || angle.full);
  for (const angle of angles) {
    if (!angle.thumb) angle.thumb = angle.full;
    if (!angle.full) angle.full = angle.thumb;
  }
  const title = raw.ti || raw.zh || raw.id;
  return {
    id: String(raw.id),
    collection,
    title,
    zh: raw.zh || '',
    en: raw.en || '',
    ja: raw.ja || '',
    line: raw.line || raw.cat || '',
    cat: raw.cat || raw.catEn || '',
    tags: raw.kw || '',
    sub: [raw.line, raw.cat].filter(Boolean).join(' / '),
    angles,
    search: [
      raw.id, title, raw.zh, raw.en, raw.ja, raw.line, raw.lineEn, raw.cat, raw.catEn,
      raw.kw, raw.sec, raw.len, raw.emo, raw.emoEn, raw.int, raw.intEn, raw.era,
    ].filter(Boolean).join(' ').toLowerCase(),
  };
}

async function loadCollection(id) {
  if (state.cache.has(id)) return state.cache.get(id);
  const meta = COLLECTIONS.find((c) => c.id === id);
  if (!meta) throw new Error(`unknown collection: ${id}`);
  const response = await fetch(meta.file, { cache: 'no-store' });
  if (!response.ok) throw new Error(`${meta.file} -> HTTP ${response.status}`);
  const raw = await response.json();
  let items;
  if (meta.kind === 'pose') items = normalizePose(raw, false);
  else if (meta.kind === 'depth') items = normalizePose(raw, true);
  else items = raw.map((item) => normalizeItem(item, id));
  state.cache.set(id, items);
  return items;
}

function renderTabs() {
  const tabs = $('#tabs');
  tabs.innerHTML = COLLECTIONS.map((collection) => {
    const cached = state.cache.get(collection.id);
    const count = cached ? cached.length : '';
    return `<button type="button" class="tab ${collection.id === state.collection ? 'active' : ''}" data-collection="${collection.id}">
      ${esc(collection.label)}<span class="n">${count ? count.toLocaleString() : ''}</span>
    </button>`;
  }).join('');
}

function resetFilters() {
  $('#search').value = '';
  for (const id of ['#category', '#line', '#angle']) {
    const select = $(id);
    select.innerHTML = select.options[0].outerHTML;
    select.value = '';
  }
}

function fillFilters(items) {
  const categories = [...new Set(items.map((item) => item.cat).filter(Boolean))].sort((a, b) => a.localeCompare(b, 'zh'));
  const lines = [...new Set(items.map((item) => item.line).filter(Boolean))].sort((a, b) => a.localeCompare(b, 'zh'));
  const angles = [...new Set(items.flatMap((item) => item.angles.map((angle) => angle.label)))].sort((a, b) => a.localeCompare(b, 'zh'));

  $('#category').innerHTML = '<option value="">全部分类</option>' + categories.map((value) => `<option value="${esc(value)}">${esc(value)}</option>`).join('');
  $('#line').innerHTML = '<option value="">全部系列</option>' + lines.map((value) => `<option value="${esc(value)}">${esc(value)}</option>`).join('');
  const angleSelect = $('#angle');
  angleSelect.innerHTML = '<option value="">全部视角</option>' + angles.map((value) => `<option value="${esc(value)}">${esc(value)}</option>`).join('');
  angleSelect.disabled = angles.length <= 1;
}

function applyFilters() {
  const query = $('#search').value.trim().toLowerCase();
  const category = $('#category').value;
  const line = $('#line').value;
  const angle = $('#angle').value;

  state.filtered = state.items.filter((item) => {
    if (query && !item.search.includes(query)) return false;
    if (category && item.cat !== category) return false;
    if (line && item.line !== line) return false;
    if (angle && !item.angles.some((entry) => entry.label === angle)) return false;
    return true;
  });
  state.visible = Math.min(PAGE_SIZE, state.filtered.length);
  renderGrid();
}

function cardHtml(item, index) {
  const angle = item.angles[0] || {};
  const count = item.angles.length > 1
    ? `${item.angles.length} ${item.collection === 'hair' ? '变体' : '视角'}`
    : '1 图';
  const sub = item.sub || item.cat || '';
  return `<article class="card" data-index="${index}" tabindex="0" role="button">
    <div class="thumb">
      <img src="${esc(angle.thumb)}" alt="" loading="lazy" decoding="async">
      <div class="blur-badge">18+</div>
    </div>
    <div class="card-body">
      <div class="card-meta"><span class="id">${esc(item.id)}</span><span class="angle-count">${count}</span></div>
      <h3>${esc(item.title)}</h3>
      <p class="sub">${esc(sub)}</p>
    </div>
  </article>`;
}

function renderGrid() {
  const grid = $('#grid');
  const slice = state.filtered.slice(0, state.visible);
  grid.innerHTML = slice.map(cardHtml).join('');
  $('#empty').classList.toggle('hidden', state.filtered.length !== 0);
  const more = state.visible < state.filtered.length;
  $('#moreWrap').classList.toggle('hidden', !more);
  $('#count').textContent = state.items.length
    ? `${state.filtered.length.toLocaleString()} / ${state.items.length.toLocaleString()} 条`
    : '';
}

function selectCollection(id) {
  if (!COLLECTIONS.some((collection) => collection.id === id)) return;
  state.collection = id;
  state.current = null;
  state.currentAngle = 0;
  renderTabs();
  resetFilters();
  $('#grid').innerHTML = '';
  $('#count').textContent = '加载中…';
  const token = ++state.loadToken;
  loadCollection(id)
    .then((items) => {
      if (token !== state.loadToken) return;
      $('#notice').classList.add('hidden');
      state.items = items;
      fillFilters(items);
      applyFilters();
      renderTabs();
      history.replaceState(null, '', `#${id}`);
    })
    .catch((error) => {
      if (token !== state.loadToken) return;
      state.items = [];
      state.filtered = [];
      renderGrid();
      showNotice(`加载失败：${error.message}。请通过 HTTP 打开本页，例如在仓库根目录运行 <code>python3 -m http.server 8787</code>，然后访问 <code>http://localhost:8787/reference_library/web/</code>。`);
    });
}

function showNotice(message) {
  const notice = $('#notice');
  notice.innerHTML = message;
  notice.classList.remove('hidden');
}

function promptFor(item, angle) {
  if (item.collection === 'pose' || item.collection === 'depth') {
    return `${item.title}（视角：${angle.label}）`;
  }
  const base = (item.en || item.zh || item.title || '').trim();
  const tags = (item.tags || '').trim();
  return tags && !base.toLowerCase().includes(tags.toLowerCase()) ? `${base}, ${tags}` : base;
}

function fetchCommand(item, angle) {
  if (item.collection === 'pose') return `python3 scripts/gallery_poses.py fetch --id ${angle.id}`;
  if (item.collection === 'depth') return `python3 scripts/gallery_poses.py fetch --id ${angle.id} --depth`;
  return `python3 scripts/reference_library.py fetch --collection ${item.collection} --id ${item.id}`;
}

function routeCommand(item, angle) {
  const safe = angle.id.replace(/[^A-Za-z0-9_.-]+/g, '_');
  return `python3 scripts/run_pose_transfer.py --char references/src_standing.png \\\n  --gallery-pose ${angle.id} --out outputs/pose_${safe}.png`;
}

function slotForItem(item) {
  if (item.collection === 'pose') return { key: 'pose', label: '用作姿势' };
  if (item.collection === 'portrait') return { key: 'character', label: '用作角色' };
  if (['costume', 'anime', 'dynasty'].includes(item.collection)) return { key: 'outfit', label: '用作服装' };
  if (item.collection === 'scene') return { key: 'scene', label: '用作场景' };
  return null;
}

async function useForWorkbench(item, angle, slotKey) {
  const value = slotKey === 'pose'
    ? { id: angle.id, name: item.title, source: 'gallery' }
    : {
        collection: item.collection,
        id: item.id,
        title: item.title,
        thumb: angle.thumb || angle.full,
        full: angle.full || angle.thumb,
        prompt: promptFor(item, angle),
      };
  try {
    const response = await fetch('/api/state', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ [slotKey]: value }),
    });
    if (!response.ok) throw new Error(`HTTP ${response.status}`);
    return true;
  } catch (error) {
    return false;
  }
}

function copyText(text, button) {
  const done = () => {
    if (!button) return;
    const old = button.textContent;
    button.textContent = '已复制';
    setTimeout(() => { button.textContent = old; }, 1200);
  };
  if (navigator.clipboard && window.isSecureContext) {
    navigator.clipboard.writeText(text).then(done).catch(() => fallbackCopy(text, done));
  } else {
    fallbackCopy(text, done);
  }
}

function fallbackCopy(text, done) {
  const area = document.createElement('textarea');
  area.value = text;
  area.style.position = 'fixed';
  area.style.opacity = '0';
  document.body.appendChild(area);
  area.select();
  try { document.execCommand('copy'); done(); } catch (error) { console.warn(error); }
  area.remove();
}

function openItem(item) {
  state.current = item;
  state.currentAngle = 0;
  state.currentDepth = item.collection === 'depth';
  renderModal();
  $('#modal').classList.remove('hidden');
}

function renderModal() {
  const item = state.current;
  if (!item) return;
  const angle = item.angles[state.currentAngle] || item.angles[0];
  const image = $('#modalImg');
  image.onerror = () => { image.src = angle.thumb; };
  image.src = angle.full || angle.thumb;
  image.alt = item.title;

  $('#modalPill').textContent = LABEL[item.collection] || item.collection;
  $('#modalTitle').textContent = item.title;
  $('#modalSub').textContent = [item.sub, item.id].filter(Boolean).join(' · ');

  const descriptions = [];
  if (item.zh) descriptions.push(`<div>${esc(item.zh)}</div>`);
  if (item.en && item.en !== item.zh) descriptions.push(`<div class="en">${esc(item.en)}</div>`);
  if (item.ja && item.ja !== item.zh) descriptions.push(`<div class="en">${esc(item.ja)}</div>`);
  if (item.tags) descriptions.push(`<div class="en">tags: ${esc(item.tags)}</div>`);
  $('#modalDesc').innerHTML = descriptions.join('') || '<div class="en">（无文字描述）</div>';

  const chips = $('#modalAngles');
  chips.innerHTML = item.angles.length > 1
    ? item.angles.map((entry, index) => `<button type="button" class="angle-chip ${index === state.currentAngle ? 'active' : ''}" data-angle="${index}">${esc(entry.label)}</button>`).join('')
    : '';

  const actions = $('#modalActions');
  const buttons = [];
  const slot = slotForItem(item);
  if (slot) buttons.push(`<button type="button" class="small primary" data-action="use-workbench">${slot.label}</button>`);
  buttons.push(
    '<button type="button" class="small" data-action="copy-id">复制 ID</button>',
    '<button type="button" class="small" data-action="copy-fetch">复制下载命令</button>',
    '<button type="button" class="small" data-action="copy-prompt">复制提示词</button>',
    '<button type="button" class="small" data-action="add-recipe">加入配方</button>',
  );
  if (item.collection === 'pose') {
    buttons.push('<button type="button" class="small" data-action="copy-route">复制路线③命令</button>');
  }
  buttons.push(`<a class="small" href="${esc(angle.full || angle.thumb)}" target="_blank" rel="noreferrer">打开原图</a>`);
  actions.innerHTML = buttons.join('');

  const lines = [fetchCommand(item, angle)];
  if (item.collection === 'pose') lines.push('', routeCommand(item, angle));
  $('#modalCommand').textContent = lines.join('\n');
  const source = SOURCE[item.collection] || 'https://posewear.pages.dev/';
  $('#modalSource').innerHTML = `来源：<a href="${esc(source)}" target="_blank" rel="noreferrer">${esc(source)}</a> · 图片版权归原作者，仅个人参考`;
}

function closeModal() {
  $('#modal').classList.add('hidden');
  state.current = null;
}

function addToRecipe(item, angle) {
  const key = `${item.collection}:${item.id}`;
  const entry = {
    key,
    collection: item.collection,
    id: item.id,
    title: item.title,
    thumb: angle.thumb,
    angle: angle.label,
    angleId: angle.id,
    zh: item.zh,
    en: item.en,
    tags: item.tags,
  };
  const index = state.recipe.findIndex((current) => current.key === key);
  if (index >= 0) state.recipe[index] = entry;
  else state.recipe.push(entry);
  while (state.recipe.length > MAX_RECIPE) state.recipe.shift();
  persistRecipe();
  renderTray();
}

function persistRecipe() {
  try { localStorage.setItem('qwen-recipe', JSON.stringify(state.recipe)); } catch (error) { /* ignore */ }
}

function restoreRecipe() {
  try {
    const raw = JSON.parse(localStorage.getItem('qwen-recipe') || '[]');
    if (Array.isArray(raw)) state.recipe = raw.filter((entry) => entry && entry.key);
  } catch (error) { state.recipe = []; }
}

function renderTray() {
  const tray = $('#tray');
  const slots = $('#traySlots');
  const has = state.recipe.length > 0;
  tray.classList.toggle('hidden', !has);
  document.body.classList.toggle('has-tray', has);
  $('#trayCount').textContent = has ? `${state.recipe.length} 项` : '';
  $('#trayBuild').disabled = !has;
  slots.innerHTML = state.recipe.map((entry) => `<div class="slot">
    <img src="${esc(entry.thumb)}" alt="" loading="lazy">
    <div class="txt"><b>${esc(entry.title)}</b><span>${esc(LABEL[entry.collection] || entry.collection)} · ${esc(entry.angle || '')}</span></div>
    <button type="button" data-remove="${esc(entry.key)}" aria-label="移除">×</button>
  </div>`).join('');
}

function buildRecipe() {
  if (!state.recipe.length) return;
  const order = ['portrait', 'expression', 'hair', 'costume', 'anime', 'dynasty', 'pose', 'scene', 'light', 'prop', 'furniture'];
  const labels = {
    portrait: 'character', expression: 'expression', hair: 'hair', costume: 'outfit',
    anime: 'anime outfit', dynasty: 'historical outfit', pose: 'pose', scene: 'scene',
    light: 'lighting', prop: 'props', furniture: 'furniture',
  };
  const grouped = [...state.recipe].sort((a, b) => {
    const ai = order.indexOf(a.collection); const bi = order.indexOf(b.collection);
    return (ai < 0 ? 99 : ai) - (bi < 0 ? 99 : bi);
  });

  const promptLines = ['# reference recipe'];
  for (const entry of grouped) {
    const value = (entry.en || entry.zh || entry.title || '').trim();
    const angle = entry.collection === 'pose' || entry.collection === 'depth' ? ` (${entry.angle})` : '';
    promptLines.push(`${labels[entry.collection] || entry.collection}: ${value}${angle}`);
  }
  promptLines.push('', '# 把以上当提示词骨架；路线②用人物图 + 这段 prompt，路线③用完整人物图 + 姿势 ID。');

  const commands = ['# 下载参考图'];
  for (const entry of grouped) {
    if (entry.collection === 'pose' || entry.collection === 'depth') {
      commands.push(`python3 scripts/gallery_poses.py fetch --id ${entry.angleId}${entry.collection === 'depth' ? ' --depth' : ''}`);
    } else {
      commands.push(`python3 scripts/reference_library.py fetch --collection ${entry.collection} --id ${entry.id}`);
    }
  }
  state.recipePrompt = promptLines.join('\n');
  state.recipeCommands = commands.join('\n');
  $('#recipeText').value = `${state.recipePrompt}\n\n${state.recipeCommands}`;
  $('#recipeFeedback').textContent = '';
  $('#recipeModal').classList.remove('hidden');
}

function closeRecipe() {
  $('#recipeModal').classList.add('hidden');
}

function toggleReveal() {
  state.reveal = !state.reveal;
  localStorage.setItem('qwen-hide-images', state.reveal ? '0' : '1');
  applyReveal();
}

function applyReveal() {
  document.body.classList.toggle('reveal', state.reveal);
  $('#revealBtn').textContent = state.reveal ? '隐藏图片' : '显示图片';
}

function randomItem() {
  const pool = state.filtered.length ? state.filtered : state.items;
  if (!pool.length) return;
  openItem(pool[Math.floor(Math.random() * pool.length)]);
}

function init() {
  applyReveal();
  restoreRecipe();
  renderTray();
  renderTabs();

  $('#tabs').addEventListener('click', (event) => {
    const button = event.target.closest('[data-collection]');
    if (button) selectCollection(button.dataset.collection);
  });

  let searchTimer = 0;
  $('#search').addEventListener('input', () => {
    clearTimeout(searchTimer);
    searchTimer = setTimeout(applyFilters, 120);
  });
  for (const id of ['#category', '#line', '#angle']) {
    $(id).addEventListener('change', applyFilters);
  }
  $('#randomBtn').addEventListener('click', randomItem);

  $('#grid').addEventListener('click', (event) => {
    const card = event.target.closest('.card');
    if (card) openItem(state.filtered[Number(card.dataset.index)]);
  });
  $('#grid').addEventListener('keydown', (event) => {
    if (event.key !== 'Enter' && event.key !== ' ') return;
    const card = event.target.closest('.card');
    if (card) { event.preventDefault(); openItem(state.filtered[Number(card.dataset.index)]); }
  });

  $('#moreBtn').addEventListener('click', () => {
    state.visible = Math.min(state.filtered.length, state.visible + PAGE_SIZE);
    renderGrid();
  });

  const moreWrap = $('#moreWrap');
  new IntersectionObserver((entries) => {
    if (!entries[0].isIntersecting) return;
    if (state.visible >= state.filtered.length) return;
    state.visible = Math.min(state.filtered.length, state.visible + PAGE_SIZE);
    renderGrid();
  }, { rootMargin: '500px' }).observe(moreWrap);

  $('#revealBtn').addEventListener('click', toggleReveal);

  $('#modal').addEventListener('click', async (event) => {
    if (event.target.closest('[data-close]')) { closeModal(); return; }
    const chip = event.target.closest('[data-angle]');
    if (chip) {
      state.currentAngle = Number(chip.dataset.angle);
      renderModal();
      return;
    }
    const action = event.target.closest('[data-action]');
    if (!action || !state.current) return;
    const item = state.current;
    const angle = item.angles[state.currentAngle] || item.angles[0];
    if (action.dataset.action === 'use-workbench') {
      const slot = slotForItem(item);
      if (!slot) return;
      const old = action.textContent;
      action.disabled = true;
      const ok = await useForWorkbench(item, angle, slot.key);
      action.disabled = false;
      action.textContent = ok ? '已写入工作台' : '需要 qpose serve';
      setTimeout(() => { action.textContent = old; }, 1400);
      return;
    }
    if (action.dataset.action === 'copy-id') {
      copyText(item.collection === 'pose' || item.collection === 'depth' ? angle.id : item.id, action);
    }
    if (action.dataset.action === 'copy-fetch') copyText(fetchCommand(item, angle), action);
    if (action.dataset.action === 'copy-prompt') copyText(promptFor(item, angle), action);
    if (action.dataset.action === 'add-recipe') { addToRecipe(item, angle); action.textContent = '已加入'; setTimeout(() => { action.textContent = '加入配方'; }, 1200); }
    if (action.dataset.action === 'copy-route') copyText(routeCommand(item, angle), action);
  });

  $('#recipeModal').addEventListener('click', (event) => {
    if (event.target.closest('[data-recipe-close]')) closeRecipe();
  });
  $('#traySlots').addEventListener('click', (event) => {
    const remove = event.target.closest('[data-remove]');
    if (!remove) return;
    state.recipe = state.recipe.filter((entry) => entry.key !== remove.dataset.remove);
    persistRecipe();
    renderTray();
  });
  $('#trayClear').addEventListener('click', () => {
    state.recipe = [];
    persistRecipe();
    renderTray();
  });
  $('#trayBuild').addEventListener('click', buildRecipe);
  $('#copyRecipe').addEventListener('click', (event) => copyText(state.recipePrompt, event.currentTarget));
  $('#copyCommands').addEventListener('click', (event) => copyText(state.recipeCommands, event.currentTarget));

  document.addEventListener('keydown', (event) => {
    if (event.key === 'Escape') { closeModal(); closeRecipe(); }
  });

  const initial = location.hash.replace('#', '');
  selectCollection(COLLECTIONS.some((collection) => collection.id === initial) ? initial : 'pose');
}

document.addEventListener('DOMContentLoaded', init);
