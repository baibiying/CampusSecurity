// 按 15 个关节点画一个人偶：有头、身体、手脚的粗细，没有脸、头发和衣服。编号见 pose.swift。
const LIMBS = [[9, 11, .17, .13], [11, 13, .13, .085], [10, 12, .17, .13], [12, 14, .13, .085], [3, 5, .12, .09], [5, 7, .09, .06], [4, 6, .12, .09], [6, 8, .09, .06]];
const BONES = [[0, 1], [1, 3], [1, 4], [3, 5], [5, 7], [4, 6], [6, 8], [1, 2], [2, 9], [2, 10], [9, 11], [11, 13], [10, 12], [12, 14]];
// 颜色只为了把挨着的人分开，没有别的意思
const TINTS = ['#dbe8e0', '#b9d3e6', '#e6d6b4', '#cfc6e6', '#b7dccb', '#e3c4c0'];
const EDGE = '#15211b';

// s 是躯干的长度，由后台算好。手脚的粗细、头的大小都按它来

// 一头粗一头细的圆头杆
function taper(g, a, b, ra, rb) {
  const t = Math.atan2(b[1] - a[1], b[0] - a[0]);
  g.beginPath();
  g.arc(a[0], a[1], ra, t + Math.PI / 2, t - Math.PI / 2);
  g.arc(b[0], b[1], rb, t - Math.PI / 2, t + Math.PI / 2);
  g.closePath(); g.stroke(); g.fill();
}

export function drawBody(g, p, s, id) {
  g.fillStyle = TINTS[id % TINTS.length]; g.strokeStyle = EDGE; g.lineWidth = Math.max(1.5, s * .045); g.lineJoin = 'round';
  for (const i of [13, 14]) if (p[i]) { g.beginPath(); g.ellipse(p[i][0], p[i][1] + s * .07, s * .13, s * .07, 0, 0, 7); g.stroke(); g.fill(); }
  for (const [a, b, ra, rb] of LIMBS.slice(0, 4)) if (p[a] && p[b]) taper(g, p[a], p[b], s * ra, s * rb);
  // 身体：肩到胯。缺一个胯就按另一边对称补上
  const [ls, rs] = [p[3], p[4]]; let [lh, rh] = [p[9], p[10]];
  if (p[2]) { if (!lh && rh) lh = [2 * p[2][0] - rh[0], 2 * p[2][1] - rh[1]]; if (!rh && lh) rh = [2 * p[2][0] - lh[0], 2 * p[2][1] - lh[1]]; }
  if (ls && rs && lh && rh) {
    const r = s * .13;
    g.beginPath(); for (const [x, y] of [ls, rs, rh, lh]) g.lineTo(x, y); g.closePath();
    g.lineWidth = r * 2 + s * .09; g.strokeStyle = EDGE; g.stroke();
    g.lineWidth = r * 2; g.strokeStyle = g.fillStyle; g.stroke(); g.fill();
    g.lineWidth = Math.max(1.5, s * .045); g.strokeStyle = EDGE;
  } else if (p[1] && p[2]) taper(g, p[1], p[2], s * .22, s * .18);
  for (const [a, b, ra, rb] of LIMBS.slice(4)) if (p[a] && p[b]) taper(g, p[a], p[b], s * ra, s * rb);
  for (const i of [7, 8]) if (p[i]) { g.beginPath(); g.arc(p[i][0], p[i][1], s * .075, 0, 7); g.fill(); }
  if (p[1]) {
    // 头被挡住时，顺着身体的方向补一个
    const up = p[2] ? Math.atan2(p[1][1] - p[2][1], p[1][0] - p[2][0]) : -Math.PI / 2;
    const nose = p[0] || [p[1][0] + Math.cos(up) * s * .42, p[1][1] + Math.sin(up) * s * .42];
    const t = Math.atan2(nose[1] - p[1][1], nose[0] - p[1][0]);
    taper(g, p[1], nose, s * .09, s * .08);
    g.beginPath(); g.ellipse(nose[0] + Math.cos(t) * s * .05, nose[1] + Math.sin(t) * s * .05, s * .27, s * .21, t, 0, 7); g.stroke(); g.fill();
  }
}

export function drawLines(g, p, s) {
  g.lineCap = 'round'; g.strokeStyle = g.fillStyle = '#e9f2ec'; g.lineWidth = Math.max(1.5, s / 14);
  for (const [a, b] of BONES) if (p[a] && p[b]) { g.beginPath(); g.moveTo(...p[a]); g.lineTo(...p[b]); g.stroke(); }
  if (p[0]) { g.beginPath(); g.arc(p[0][0], p[0][1], Math.max(3, s / 5), 0, 7); g.fill(); }
}
