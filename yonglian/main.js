const byId = id => document.getElementById(id)
const spaces = {
  hall: ['教室外廊', '教室门外的连廊', '二层 · 教学区', '从 202 门外沿走廊看向 201。左侧是门窗和长凳，右侧的栏杆面向内庭。', '连廊有项目资料可查', '连廊吊顶曾列入改造项目。木格栅、踢脚线和门牌是示意设计。'],
  class: ['教室内部', '普通教室', '二层 · 201 教室', '从教室后方看向讲台。靠外墙一侧设大窗，另一侧的高窗与走廊相通。', '室内布置为推测', '未找到能确认本校普通教室全貌的照片。桌椅、吊扇、灯具和讲台均可调整。'],
  section: ['楼层剖视', '两间相邻的教室', '二层 · 局部剖视', '移除上层和天花板，看清两间教室的前后门、课桌过道、外廊和柱网。', '仅建模一个楼层片段', '每间教室暂按 9 × 8 米绘制。门窗和立柱需根据现场图纸重新定位。'],
  yard: ['内庭', '从连廊看向内庭', '教学楼 · 第一处内庭', '从侧面连廊俯看内庭。对面的走廊、楼梯和树冠处在不同高度，可用自由 3D 查看相互关系。', '总平图可见多处内庭', '楼梯位置、绿化和相邻楼栋间距均为推测。'],
  pergola: ['藤架小径', '树荫下的廊架', '室外 · 休憩空间', '走进深色横梁下的小径，两侧的攀藤沿立柱向上生长，长凳布置在靠庭院的一侧。', '参考永联村官网照片', '2019 年的校园活动照拍到了藤架、铺地和长凳。这里暂把廊架放在内庭，位置未核实。'],
  aerial: ['建筑总览', '教学楼与内庭', '校园 · 建筑群', '圆顶旁依次排布四排教学楼，连廊围合出三处内庭。靠近圆顶的一排内有两间可进入的教室。', '参考项目总平示意图', '按相对位置建模，暂未纳入操场和其他校舍。方向沿建筑轴线，不表示正北。']
}

let active = 'hall'
let mode = 'still'
let viewer
let pending
let lastRequest = 0
let noticeTimer
const defaults = { dir: -1, place: 16.5, height: 2.65, pitch: 13, fov: 78 }
let trial = {...defaults}
const items = [
  ['place','距 201 端点',0.5,17.5,0.1,' m'],
  ['height','镜头高度',2,3,0.05,' m'],
  ['pitch','向下倾角',0,44,1,'°'],
  ['fov','水平视角',42,108,1,'°']
]

function roomPlan(selected, camera) {
  const x = camera ? 14 + camera.place * 14 : 0
  const half = camera ? 51 * Math.tan(camera.fov * Math.PI/360) : 0
  const focus = name => selected === name || selected === 'section' ? '#c6e2d5' : '#e6ebe3'
  return `<svg viewBox="0 0 280 180" role="img" aria-label="两间教室并排，外廊在上方，201 在左，202 在右">
    <rect x="14" y="10" width="252" height="44" fill="${focus('hall')}"/>
    <path d="M14 10H266 M14 55H266" stroke="#93a89f"/>
    ${[14,77,140,203,266].map(u=>`<rect x="${u-3}" y="7" width="6" height="6" fill="#496960"/>`).join('')}
    ${[14,140].map((u,i)=>`<g transform="translate(${u},55)">
      <rect width="126" height="112" fill="${focus(i?'':'class')}" stroke="#54736a" stroke-width="2"/>
      <path d="M6 0H23M103 0H120" stroke="#f3f6f1" stroke-width="4"/>
      <path d="M6 0v17q17 0 17-17M120 0v17q-17 0-17-17" fill="none" stroke="#86a099"/>
      <path d="M8 21v70" stroke="#54736a" stroke-width="4"/>
      <path d="M23 112h80" stroke="#9fbbb1" stroke-width="4"/>
      ${Array.from({length:30},(_,k)=>`<rect x="${32+15*(k%5)}" y="${14+Math.floor(k/5)*14.5}" width="7" height="10" rx="1" fill="#567368" opacity=".19"/>`).join('')}
      <text x="65" y="60" font-size="14" fill="#26564a" font-weight="bold" text-anchor="middle">20${i+1}</text>
    </g>`).join('')}
    ${camera ? `<defs><clipPath id="bounds"><rect x="14" y="10" width="252" height="44"/></clipPath></defs>
      <g clip-path="url(#bounds)"><path d="M${x} 32l${camera.dir*51} ${half}v${-2*half}z" fill="#309978" opacity=".45"/>
      <circle cx="${x}" cy="32" r="6" fill="#07584a" stroke="white" stroke-width="2"/></g>`
    : '<text x="140" y="36" text-anchor="middle" font-size="12" fill="#26564a">教室外廊</text>'}
  </svg>`
}

function sitePlan(selected) {
  const pergola = selected === 'pergola'
  return `<svg viewBox="0 0 280 162" role="img" aria-label="圆顶与四排教学楼的位置示意，内庭中的廊架为假设位置">
    <g stroke="#7b9289" fill="#e0e6e0" stroke-width="1.4">
      <rect x="12" y="34" width="256" height="94"/>
      <circle cx="36" cy="81" r="18" fill="#f8fbf8"/>
      ${[78,145,212].map((u,i)=>`<rect x="${u}" y="43" width="38" height="76" fill="${i || pergola ? '#f7f9f5' : '#a8d4be'}"/>`).join('')}
      <rect x="93" y="51" width="8" height="60" fill="${pergola ? '#086453' : '#91ae9a'}"/>
    </g>
    <g font-size="11" fill="#375e52" text-anchor="middle">
      <text x="35" y="149">圆顶</text><text x="97" y="22">${pergola?'廊架（暂定）':'内庭'}</text>
      <path d="M97 26V48" stroke="#486f61"/><circle cx="97" cy="48" r="3" fill="#086453"/>
      <text x="191" y="149">教学楼</text>
    </g></svg>`
}

function notice(message, clear = false) {
  clearTimeout(noticeTimer)
  byId('status').textContent = message
  byId('status').hidden = !message
  if (clear) noticeTimer = setTimeout(() => notice(''), 4500)
}

function display() {
  const [name,title,place,desc,source,detail] = spaces[active]
  const index = Object.keys(spaces).indexOf(active)
  const testing = mode === 'trial'
  const still = mode === 'still'
  for (const el of byId('strip').children) el.setAttribute('aria-pressed', el.dataset.key === active && !testing)
  byId('photo').src = '/yonglian/'+active+'.jpg'
  byId('photo').alt = name+'概念渲染图'
  byId('photo').hidden = !still
  byId('three').hidden = still
  byId('stage').classList.toggle('trial', testing)
  byId('stage').classList.toggle('axon', ['aerial','section'].includes(active))
  byId('modes').hidden = byId('tour').hidden = testing
  byId('resetView').hidden = mode !== 'orbit'
  byId('leave').hidden = byId('controls').hidden = !testing
  byId('still').setAttribute('aria-pressed', still)
  byId('orbit').setAttribute('aria-pressed', mode === 'orbit')
  byId('title').textContent = testing ? '走廊试拍' : title
  byId('number').textContent = testing ? '模拟镜头　 /　16 ∶ 9' : '0'+(index+1)+'　/　06'
  byId('gesture').textContent = mode === 'orbit' ? '拖动旋转 · 滚轮缩放 · 右键平移' : ''
  byId('placeName').textContent = place
  byId('description').textContent = desc
  byId('evidence').textContent = source
  byId('detail').textContent = detail
  byId('diagramTitle').textContent = index<3 ? '楼层示意' : '建筑位置'
  byId('diagram').innerHTML = index<3 ? roomPlan(active) : sitePlan(active)
  if (testing) updateTrial()
  else if (!still) viewer.view(active)
}

async function show(next) {
  const request = ++lastRequest
  if (next !== 'still' && !viewer) {
    notice('正在加载 3D 模型…')
    try {
      pending ??= import('./viewer.js').then(m=>m.create(byId('three')))
      const loading = pending
      const built = await loading
      if (request !== lastRequest) return
      viewer = built
    } catch {
      if (request !== lastRequest) return
      pending = null
      notice('3D 暂不可用，请检查 WebGL 或下载模型。', true)
      return
    }
  }
  notice('')
  mode = next
  display()
  if (mode === 'trial') byId('stage').scrollIntoView({block:'nearest'})
}

function updateTrial() {
  for (const [id,,,,,unit] of items) {
    byId(id).value = trial[id]
    byId(id+'Value').textContent = trial[id]+unit
  }
  for (const b of document.querySelectorAll('[data-dir]')) b.setAttribute('aria-pressed', Number(b.dataset.dir) === trial.dir)
  byId('mini').innerHTML = roomPlan('hall',trial)
  viewer.test(trial)
}

for(const [key,[label]] of Object.entries(spaces)) {
  const button = document.createElement('button')
  button.dataset.key = key
  button.innerHTML = `<img src="/yonglian/${key}.jpg" alt=""><span>${label}</span>`
  button.onclick = () => {
    active = key
    show(mode === 'trial' ? 'still' : mode)
  }
  byId('strip').append(button)
}
for (const [id,label,min,max,step] of items) {
  const container = document.createElement('label')
  container.innerHTML = `<span class="row">${label}<output id="${id}Value" for="${id}"></output></span>
    <input id="${id}" aria-label="${label}" type="range" min="${min}" max="${max}" step="${step}">`
  byId('params').append(container)
  byId(id).oninput = e => {
    trial[id] = e.target.valueAsNumber
    updateTrial()
  }
}
for(const b of document.querySelectorAll('[data-dir]')) b.onclick=()=>{
  if (trial.dir !== Number(b.dataset.dir)) trial.place=18-trial.place
  trial.dir=Number(b.dataset.dir)
  updateTrial()
}
byId('resetParams').onclick = () => {trial = {...defaults}; updateTrial()}
byId('resetView').onclick = () => viewer.view(active)
byId('sources').onclick = () => byId('references').showModal()
byId('files').onclick = () => byId('downloads').showModal()
byId('try').onclick = () => show('trial')
byId('leave').onclick = byId('still').onclick = () => show('still')
byId('orbit').onclick = () => show('orbit')
byId('save').onclick = () => {
  const save = document.createElement('a')
  save.download = '永联校区_概念模拟_'+byId('title').textContent+'.jpg'
  save.href = mode === 'still' ? byId('photo').src : viewer.snapshot()
  save.click()
}
byId('expand').onclick = () => {
  const large = byId('stage').classList.toggle('large')
  byId('expand').title = large ? '还原视图' : '放大查看'
  byId('expand').setAttribute('aria-label',byId('expand').title)
}
document.addEventListener('keydown', e=>{
  if (e.key === 'Escape' && byId('stage').classList.contains('large')) byId('expand').click()
})
display()
