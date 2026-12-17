// 直播页：一条连接收所有摄像头的关节点，画成人偶。后台不发图片，这里也没有图片。
// 网址后面加 ?style=line 可以换回火柴人线条，用来对比。
// 一条连接很要紧：浏览器对同一个网址最多开 6 条，一路一条的话，6 个校门就把它占满，别的请求会卡住。
import { drawBody, drawLines } from './body.js';
const one = new URLSearchParams(location.search).get('style') === 'line' ? drawLines : drawBody;
const WORDS = { off: '断线了', frozen: '画面定住了', blind: '看不清', wait: '正在连接' };
const $ = (s, el = document) => el.querySelector(s);
const cams = new Map();
let picked = null, linked = false;

function draw(canvas, cam) {
  const k = devicePixelRatio || 1, w = canvas.clientWidth, h = canvas.clientHeight;
  if (canvas.width !== Math.round(w * k) || canvas.height !== Math.round(h * k)) { canvas.width = Math.round(w * k); canvas.height = Math.round(h * k); }
  const g = canvas.getContext('2d');
  g.setTransform(k, 0, 0, k, 0, 0);
  g.clearRect(0, 0, w, h);
  const state = stateOf(cam);
  if (state !== 'live') {
    g.fillStyle = '#f2c38f'; g.font = `600 ${Math.max(14, w / 28)}px "PingFang SC", sans-serif`; g.textAlign = 'center';
    g.fillText(`${WORDS[state]}，不代表没事`, w / 2, h / 2);
    return;
  }
  const ratio = cam.ratio, vw = Math.min(w, h * ratio), vh = vw / ratio, ox = (w - vw) / 2, oy = (h - vh) / 2;
  const at = (p) => [ox + (p[0] / 1000) * vw, oy + (p[1] / 1000) * vh];
  g.strokeStyle = 'rgba(233,242,236,.14)'; g.lineWidth = 1; g.strokeRect(ox + .5, oy + .5, vw - 1, vh - 1);
  // 参照线：岗位、墙顶这些，装的时候人工画一次，不是从画面里来的
  g.font = `${Math.max(11, vw / 46)}px "PingFang SC", sans-serif`; g.textAlign = 'left';
  for (const { name, points } of cam.lines) {
    g.strokeStyle = 'rgba(233,242,236,.38)'; g.fillStyle = 'rgba(233,242,236,.62)'; g.lineWidth = Math.max(1, vw / 400);
    g.beginPath(); for (const p of points) g.lineTo(...at(p)); g.stroke();
    if (name && vw > 260) { const [x, y] = at(points[0]); g.fillText(name, x + 6, y - 7); }
  }
  // 站得靠下的人离镜头近，后画。脚常被挡住，所以用脖子的位置加身高来估
  const list = [...cam.shown.values()].map((m) => ({ id: m.id, s: (m.size / 1000) * vh, p: m.joints.map((j) => j && at(j)) }));
  const foot = ({ s, p }) => (p[1] ? p[1][1] + s * 3 : Math.max(...p.filter(Boolean).map((j) => j[1])));
  for (const { id, s, p } of list.sort((x, y) => foot(x) - foot(y))) one(g, p, s, id);
}

// 识别一秒 10 次，屏幕一秒 60 次，中间的位置补出来，动作才顺
function glide(cam, dt) {
  const k = 1 - Math.exp(-dt / 70), now = new Set();
  for (const { id, size, joints } of cam.people) {
    now.add(id);
    const old = cam.shown.get(id);
    cam.shown.set(id, { id, size, joints: joints.map((j, i) => { const o = old?.joints[i]; return j && o ? [o[0] + (j[0] - o[0]) * k, o[1] + (j[1] - o[1]) * k] : j; }) });
  }
  for (const id of cam.shown.keys()) if (!now.has(id)) cam.shown.delete(id);
}

// 太久没收到消息，也不能继续显示"正常"
const stateOf = (cam) => (!linked || (cam.seen && performance.now() - cam.seen > 6000) ? (cam.seen ? 'off' : 'wait') : cam.state);

let before = performance.now();
function paint(time) {
  let bad = 0, wait = 0;
  const dt = Math.min(200, Math.max(0, time - before)); before = time;
  for (const cam of cams.values()) {
    const state = stateOf(cam), text = state === 'live' ? `${cam.people.length} 人` : WORDS[state];
    if (state === 'wait') wait++; else if (state !== 'live') bad++;
    glide(cam, dt);
    draw(cam.canvas, cam);
    set(cam.label, text, state !== 'live');
    if (cam.id === picked) { draw($('#main canvas'), cam); set($('#name'), cam.name); set($('#info'), text, state !== 'live'); }
  }
  const sum = $('#sum');
  if (!linked) set(sum, '和校内小电脑断开了，正在重连', true);
  else set(sum, bad ? `${cams.size} 路里有 ${bad} 路看不到，请派人去看` : wait ? '正在连接' : `${cams.size} 路都在看`, bad > 0);
  requestAnimationFrame(paint);
}
function set(el, text, bad = false) { if (el.textContent !== text) el.textContent = text; el.classList.toggle('bad', bad); }

function pick(id) { picked = id; for (const c of cams.values()) c.button.setAttribute('aria-pressed', c.id === id); }

async function start() {
  let list;
  try { list = await (await fetch('api/cameras')).json(); } catch { set($('#sum'), '连不上校内小电脑，3 秒后再试', true); return setTimeout(start, 3000); }
  for (const { id, name, lines } of list) {
    const button = document.createElement('button'), canvas = document.createElement('canvas'), bar = document.createElement('div'), b = document.createElement('b'), label = document.createElement('span');
    bar.className = 'bar'; b.textContent = name; bar.append(b, label); button.append(canvas, bar); button.onclick = () => pick(id);
    $('#wall').append(button);
    cams.set(id, { id, name, button, canvas, label, state: 'wait', people: [], shown: new Map(), lines, ratio: 1.22, seen: 0 });
  }
  if (list.length) pick(list[0].id);
  const live = new EventSource('api/live');
  live.onopen = () => (linked = true);
  live.onerror = () => (linked = false);       // 浏览器会自己重连
  live.onmessage = (e) => {
    const m = JSON.parse(e.data), cam = cams.get(m.id);
    if (!cam) return;
    cam.seen = performance.now(); cam.state = m.state; cam.lag = Date.now() - m.at;
    if (m.state === 'live') { cam.people = m.people; cam.ratio = m.ratio; }
  };
  window.cams = cams;                           // 给自测读数用
  requestAnimationFrame(paint);
}
start();
