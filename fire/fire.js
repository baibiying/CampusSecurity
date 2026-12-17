// 火情识别页。真摄像头只显示位置和数字，不显示画面；演示视频才有画面。
const $ = (id) => document.getElementById(id);
const PEOPLE = ['门卫室', '当班保安', '值班教师', '学校安全负责人'];
const LEVEL = { 1: ['一级', '基本确定，所有人同时通知'], 2: ['二级', '很像，派人去看'], 3: ['三级', '有点像，先看一眼'] };
const STATE = { off: '断线了', frozen: '画面定住了', wait: '正在连接' };
const GATE = { still: '没变化，不往后送', moved: '有东西在动', light: '灯光变化，不是火', wild: '亮光形状乱变，送去看' };
const SPAN = 60000;
const cams = new Map();
let open = null, heard = Date.now();

for (const name of PEOPLE) { const li = document.createElement('li'); li.textContent = name; $('who').append(li); }

async function start() {
  for (const c of await (await fetch('api/cameras')).json()) {
    const button = document.createElement('button');
    button.innerHTML = '<b></b><span></span><meter min="0" max="100"></meter>';
    button.querySelector('b').textContent = c.name;
    button.querySelector('meter').setAttribute('aria-label', `${c.name}的把握`);
    button.onclick = () => { open = c.id; paint(); };
    $('list').append(button);
    cams.set(c.id, { ...c, button, trail: [], now: { state: 'wait', confidence: 0, level: null, who: [] } });
    open ??= c.id;
  }
  const feed = new EventSource('api/fire');
  feed.onmessage = ({ data }) => {
    const d = JSON.parse(data), cam = cams.get(d.id);
    if (!cam) return;
    heard = Date.now();
    cam.now = { ...d, box: d.box ?? null };
    cam.trail.push([d.at, d.confidence, d.level]);
    while (cam.trail[0][0] < d.at - SPAN) cam.trail.shift();
    paint();
  };
  setInterval(() => Date.now() - heard > 4000 && paint(), 1000);
}

function steps(d) {
  if (d.state !== 'live') return ['看不清', '没有问', '停住不动', '保持不变', '没有问'];
  const push = d.like > .5 ? '往上加' : d.confidence > 0 ? '往下减' : '没加';
  return [GATE[d.gate], d.score == null ? '不用问' : `${Math.round(d.score * 100)} 分像火`, `${push}，现在 ${d.confidence}`, d.level ? LEVEL[d.level][0] : '没到三级', !d.check.on ? '没接上' : d.check.fire == null ? '还没看到' : `${d.check.fire ? '有火' : '没有火'}，${d.check.ago} 秒前`];
}

// 实际看得多快，电脑忙的时候会变慢
function speed() {
  const t = cams.get(open)?.trail.slice(-20) ?? [];
  if (t.length < 3) return '刚开始看';
  const gap = (t.at(-1)[0] - t[0][0]) / (t.length - 1) / 1000;
  return gap < 1.3 ? '每路每秒看 1 张' : `每路约 ${gap.toFixed(1)} 秒看一张`;
}

function paint() {
  const cut = Date.now() - heard > 4000;
  $('status').textContent = cut ? '和后台断开了，正在重连' : `${cams.size} 路，${speed()}`;
  $('status').className = cut ? 'bad' : '';
  for (const c of cams.values()) {
    c.button.className = c.now.level ? `l${c.now.level}` : '';
    c.button.setAttribute('aria-pressed', c.id === open);
    c.button.querySelector('span').textContent = STATE[c.now.state] ?? (c.now.level ? `${LEVEL[c.now.level][0]}，把握 ${c.now.confidence}` : `正常，把握 ${c.now.confidence}`);
    c.button.querySelector('meter').value = c.now.confidence;
  }
  const c = cams.get(open); if (!c) return;
  const d = c.now;
  $('name').textContent = c.name; $('note').textContent = c.note;
  const img = $('picture');
  if (d.picture) { img.src = d.picture; img.alt = `演示视频：${c.name}`; } else if (!c.test) img.removeAttribute('src');
  $('hidden').textContent = c.test ? '' : '原画不显示，只标出位置';
  $('count').textContent = d.count ? `看了 ${d.count.seen} 张，网关一放行 ${d.count.passed} 张，问看图模型 ${d.count.asked} 次` : '';
  fit(d);
  steps(d).forEach((text, i) => { $(`s${i + 1}`).textContent = text; });
  document.querySelector('.sure').className = `sure ${d.level ? `l${d.level}` : ''}`;
  $('value').textContent = d.confidence;
  $('level').textContent = d.level ? LEVEL[d.level][0] : '正常';
  const real = d.event?.state === 'taken';
  $('say').textContent = real ? '人已确认，处理完再关' : d.level === 1 && d.confidence < 85 ? '现在看不太像了，等人看过才能关' : d.level ? LEVEL[d.level][1] : '没到 30，不通知';
  $('no').textContent = real ? '处理完，关掉' : '误报，清零';
  [...$('who').children].forEach((li, i) => li.classList.toggle('lit', d.who.includes(PEOPLE[i])));
  $('no').disabled = !d.level; $('yes').disabled = !d.level || real;
  curve(c);
}

// 图按比例放进黑框，黄框跟着图走
function fit(d) {
  const room = $('picture').parentElement, img = $('picture');
  const ratio = img.naturalWidth ? img.naturalWidth / img.naturalHeight : room.clientWidth / room.clientHeight;
  const w = Math.min(room.clientWidth, room.clientHeight * ratio), h = w / ratio, x = (room.clientWidth - w) / 2, y = (room.clientHeight - h) / 2;
  Object.assign(img.style, { width: `${w}px`, height: `${h}px`, left: `${x}px`, top: `${y}px` });
  const box = $('box');
  box.style.display = d.box && d.state === 'live' ? 'block' : 'none';
  if (d.box) Object.assign(box.style, { left: `${x + d.box[0] / 1000 * w}px`, top: `${y + d.box[1] / 1000 * h}px`, width: `${(d.box[2] - d.box[0]) / 1000 * w}px`, height: `${(d.box[3] - d.box[1]) / 1000 * h}px` });
}

function curve(c) {
  const el = $('curve'), k = devicePixelRatio || 1, w = el.clientWidth, h = el.clientHeight, g = el.getContext('2d');
  if (el.width !== w * k) { el.width = w * k; el.height = h * k; }
  g.setTransform(k, 0, 0, k, 0, 0); g.clearRect(0, 0, w, h);
  const css = getComputedStyle(document.documentElement), color = (n) => css.getPropertyValue(n).trim();
  const left = 44, end = c.trail.at(-1)?.[0] ?? Date.now();
  const X = (t) => w - 6 - (end - t) / SPAN * (w - left - 6), Y = (v) => h - 22 - v / 100 * (h - 34);
  g.font = '13px "PingFang SC", sans-serif'; g.textBaseline = 'middle';
  for (const [v, name, tone] of [[85, '一级', '--l1'], [60, '二级', '--l2'], [30, '三级', '--l3']]) {
    g.strokeStyle = color(tone); g.globalAlpha = .55; g.setLineDash([4, 4]); g.beginPath(); g.moveTo(left, Y(v)); g.lineTo(w, Y(v)); g.stroke();
    g.globalAlpha = 1; g.setLineDash([]); g.fillStyle = color(tone); g.fillText(name, 4, Y(v));
  }
  g.strokeStyle = color('--soft'); g.beginPath(); g.moveTo(left, Y(0)); g.lineTo(w, Y(0)); g.stroke();
  g.fillStyle = color('--soft'); g.textAlign = 'right'; g.fillText('现在', w - 2, h - 8); g.textAlign = 'left'; g.fillText('1 分钟前', left, h - 8);
  g.lineWidth = 3; g.lineJoin = 'round'; g.strokeStyle = color('--ink'); g.beginPath();
  c.trail.forEach(([t, v], i) => (i ? g.lineTo(X(t), Y(v)) : g.moveTo(X(t), Y(v)))); g.stroke(); g.lineWidth = 1;
}

const answer = (real) => fetch('api/answer', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ id: open, real }) });
$('yes').onclick = () => answer(true);
$('no').onclick = () => answer(false);
addEventListener('resize', paint);
window.cams = cams;
start();
