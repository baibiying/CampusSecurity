// 直播页：一条连接收所有摄像头的关节点，画成火柴人。后台不发图片，这里也没有图片。
// 一条连接很要紧：浏览器对同一个网址最多开 6 条，一路一条的话，6 个校门就把它占满，别的请求会卡住。
const BONES = [[0, 1], [1, 3], [1, 4], [3, 5], [5, 7], [4, 6], [6, 8], [1, 2], [2, 9], [2, 10], [9, 11], [11, 13], [10, 12], [12, 14]];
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
  g.lineCap = 'round'; g.strokeStyle = g.fillStyle = '#e9f2ec';
  for (const man of cam.people) {
    const seen = man.filter(Boolean);
    if (seen.length < 4) continue;
    const ys = seen.map((p) => p[1]), tall = ((Math.max(...ys) - Math.min(...ys)) / 1000) * vh;
    g.lineWidth = Math.max(1.5, tall / 42);
    for (const [a, b] of BONES) if (man[a] && man[b]) { g.beginPath(); g.moveTo(...at(man[a])); g.lineTo(...at(man[b])); g.stroke(); }
    if (man[0]) { g.beginPath(); g.arc(...at(man[0]), Math.max(3, tall / 15), 0, 7); g.fill(); }
  }
}

// 太久没收到消息，也不能继续显示"正常"
const stateOf = (cam) => (!linked || (cam.seen && performance.now() - cam.seen > 6000) ? (cam.seen ? 'off' : 'wait') : cam.state);

function paint() {
  let bad = 0, wait = 0;
  for (const cam of cams.values()) {
    const state = stateOf(cam), text = state === 'live' ? `${cam.people.length} 人` : WORDS[state];
    if (state === 'wait') wait++; else if (state !== 'live') bad++;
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
  for (const { id, name } of list) {
    const button = document.createElement('button'), canvas = document.createElement('canvas'), bar = document.createElement('div'), b = document.createElement('b'), label = document.createElement('span');
    bar.className = 'bar'; b.textContent = name; bar.append(b, label); button.append(canvas, bar); button.onclick = () => pick(id);
    $('#wall').append(button);
    cams.set(id, { id, name, button, canvas, label, state: 'wait', people: [], ratio: 1.22, seen: 0 });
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
  paint();
}
start();
