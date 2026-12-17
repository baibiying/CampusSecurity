const $ = id => document.getElementById(id)
const base = '/building-study/'
const stage = $('viewport')
const load = async name => {
  const response = await fetch(base + name + '.json')
  if (!response.ok) throw Error(name)
  return response.json()
}
const colors = ['#d2743a', '#008d78', '#008d78', '#246dad', '#b4c0bd']
const plans = [{id:1,name:'单机 A'}, {id:2,name:'单机 B'}, {id:3,name:'双机组合'}]
const titles = {cut:'教室剖视',reverse:'教室反向剖视',plan:'教室正俯视',community:'社区鸟瞰',orbit:'教室三维视图'}
let scene, mask, total, orbit, loading, drag
let view='cut', scheme=3, scale=1, dx=0, dy=0, width=0, height=0
const percent = n => (100*n/total).toFixed(1)+'%'
const heat = $('heat').getContext('2d')
const paint = $('paint').getContext('2d')
const indoor = () => view !== 'community'
const coverage = () => indoor() && $('coverage').checked

function setPlan(value) {
  scheme=value
  const counts=[0,0,0,0,0]
  mask.forEach((cell,i)=>{
    const val=cell===4 ? 4 : cell & scheme
    counts[val]++
    heat.fillStyle=colors[val]
    heat.fillRect(i%110,29-Math.floor(i/110),1,1)
  })
  for (const btn of document.querySelectorAll('[data-scheme]')) {
    btn.setAttribute('aria-pressed',String(btn.closest('#plans') ? +btn.dataset.scheme===scheme : !!(+btn.dataset.scheme & scheme)))
  }
  const current=total-counts[0]
  const best=Math.max(plans[0].seen,plans[1].seen)
  const gain=plans[2].seen-(scheme===3?best:current)
  const action=scheme===3 ? '双机比最佳单机多覆盖' : '增设另一台可多覆盖'
  $('metrics').innerHTML='<b>'+current.toLocaleString('en-US')+' / '+total.toLocaleString('en-US')+' 个点可见</b><br>'+action+' '+gain+' 个点，提升 '+(gain*100/total).toFixed(1)+' 个百分点。'
  $('counts').textContent='单机可见 '+(counts[1]+counts[2])+'　双机重叠 '+counts[3]+'　未覆盖 '+counts[0]
  $('eyes').replaceChildren()
  for(const [i,key] of ['A','B'].entries()){
    if(!(scheme & (i+1)))continue
    const label=key+' · '+(i?'东端向西':'西端向东')
    const btn=document.createElement('button')
    btn.innerHTML='<img src="'+base+key+'.jpg" alt="'+label+'模拟画面"><span>'+label+' ↗</span>'
    btn.onclick=()=>{
      $('caption').textContent=label
      $('large').src=$('saveEye').href=base+key+'.jpg'
      $('preview').showModal()
    }
    $('eyes').append(btn)
  }
  refresh()
}

function refresh(){
  $('legend').hidden=!coverage()
  $('legend').children[1].hidden=scheme!==3
  $('paint').hidden=!coverage()
  for(const btn of $('labels').querySelectorAll('[data-bit]')){
    btn.setAttribute('aria-pressed',String(!!(+btn.dataset.bit & scheme)))
  }
  if(view==='orbit'){
    orbit?.setHeat(coverage())
    return
  }
  if(!coverage())return
  // Map the 110 x 30 coverage raster to the same world axes as the Blender render.
  const [o,x,y]=scene[view]
  const w=paint.canvas.width, h=paint.canvas.height
  paint.resetTransform()
  paint.clearRect(0,0,w,h)
  paint.setTransform(w*(x[0]-o[0]), h*(x[1]-o[1]), w*(y[0]-o[0]), h*(y[1]-o[1]), w*o[0], h*o[1])
  paint.scale(1,-1)
  paint.imageSmoothingEnabled=false
  paint.globalAlpha=.69
  paint.drawImage(heat.canvas,0,-12,11,3)
}

function makeLabels(){
  $('labels').replaceChildren()
  function add(text,xyz,click,bit){
    const tag=document.createElement(click?'button':'span')
    tag.textContent=text
    tag.position=xyz
    if(click)tag.onclick=click
    if(bit){
      tag.dataset.bit=bit
      tag.title='查看机位 '+text
    }
    $('labels').append(tag)
  }
  if(!indoor()){
    add('住宅楼',[-8,108,12])
    add('样例小学',[10,39,4])
    add('进入 1F 教室 →',[-58.5,10.5,4],()=>switchView('cut'))
  }else{
    add('101 教室',[5.5,4.5,1.2])
    add('102 教室',[5.5,16.5,1.2])
    add('A',scene.cameras.A[0],()=>setPlan(1),1)
    add('B',scene.cameras.B[0],()=>setPlan(2),2)
  }
}

function positionLabels(){
  if(!scene)return
  for (const tag of $('labels').children){
    let point
    if(view==='orbit'){
      if(!orbit)return
      point=orbit.project(tag.position)
    }else{
      const [o,x,y,z]=scene[view]
      const [a,b,c]=tag.position
      const uv=o.map((v,i)=>v+(x[i]-v)*a+(y[i]-v)*b+(z[i]-v)*c)
      point=[stage.clientWidth/2+dx+(uv[0]-.5)*width,stage.clientHeight/2+dy+(uv[1]-.5)*height]
    }
    tag.style.left=point[0]+'px'
    tag.style.top=point[1]+'px'
  }
}
function fit(){
  if(view==='orbit'){orbit?.resize();return}
  width=Math.min(stage.clientWidth*1.04,(stage.clientHeight-66)/.76)*scale
  height=width*.76
  dx=Math.max(-width*.47,Math.min(width*.47,dx))
  dy=Math.max(-height*.47,Math.min(height*.47,dy))
  $('sheet').style.width=width+'px'
  $('sheet').style.transform='translate(calc(-50% + '+dx+'px),calc(-50% + '+dy+'px))'
  positionLabels()
}
function reset(){
  scale=1;dx=dy=0
  if(view==='orbit')orbit?.reset()
  fit()
}
function zoom(factor){
  if(view==='orbit'){orbit?.zoom(factor);return}
  const next=Math.min(6,Math.max(.75,scale*factor))
  dx*=next/scale;dy*=next/scale;scale=next;fit()
}
function message(t){
  $('status').textContent=t
  $('status').hidden=!t
}
async function switchView(next){
  view=next
  drag=null
  message('')
  for (const b of $('views').children)b.setAttribute('aria-pressed',String(b.dataset.view===(view==='reverse'?'cut':view)))
  $('turn').hidden=!['cut','reverse'].includes(view)
  $('turn').textContent=view==='reverse'?'↻ 转回来':'↻ 反向看'
  $('coverage').parentElement.hidden=!indoor()
  $('sceneTitle').textContent=indoor()?'教学区 A · 一层西段':'社区样例 · 小学与住宅楼'
  $('hint').textContent=!indoor()?'点击「进入 1F 教室」查看试算区域。社区布局为演示设定。':
    view==='orbit'?'拖动旋转，滚轮或双指缩放，右键拖动平移。点击 A 或 B 查看单机。':'点击 A 或 B 查看单机。拖动平移，滚轮缩放。门洞、家具与机位为模拟。'
  $('picture').disabled=view==='orbit'&&!orbit
  $('space').hidden=view!=='orbit'
  $('sheet').hidden=view==='orbit'
  if(view!=='orbit'){
    $('photo').src=base+view+'.jpg'
    $('photo').alt=titles[view]
  }
  makeLabels()
  if(view==='orbit'&&!orbit){
    message('正在载入三维模型…')
    try{
      loading ??= import('./orbit.js').then(mod=>mod.build($('space'),heat.canvas,positionLabels))
      orbit=await loading
    }catch{
      loading=null
      if(view==='orbit'){
        await switchView('cut')
        message('此浏览器未能加载 3D，已切回剖视图。可下载 GLB 查看。')
      }
      return
    }
    if(view!=='orbit')return
    $('picture').disabled=false
    message('')
  }
  reset();refresh()
}

async function init(){
  const [inside,outside]=await Promise.all([load('interior'),load('community')])
  scene={...inside,...outside}
  mask=Array.from(scene.mask,Number)
  total=mask.filter(n=>n!==4).length
  for(const plan of plans){
    plan.seen=mask.filter(n=>n!==4 && (n & plan.id)).length
    const btn=document.createElement('button')
    btn.dataset.scheme=plan.id
    btn.innerHTML=plan.name+'<strong>'+percent(plan.seen)+'</strong>'
    btn.onclick=()=>setPlan(plan.id)
    $('plans').append(btn)
  }
  for(const [i,key] of ['A','B'].entries()){
    const btn=document.createElement('button')
    btn.dataset.scheme=i+1
    const label=i?'102 教室门外 · 东端':'101 教室门外 · 西端'
    btn.innerHTML='<b>'+key+'</b><span>'+label+'<small>A 区 / 1F / 走廊 · '+(i?'朝西':'朝东')+'</small></span>'
    btn.onclick=()=>{if(!indoor())switchView('cut');setPlan(i+1)}
    $('address').append(btn)
  }
  for (const b of $('views').children)b.onclick=()=>switchView(b.dataset.view)
  $('turn').onclick=()=>switchView(view==='cut'?'reverse':'cut')
  $('coverage').onchange=refresh
  $('picture').onclick=exportView
  $('plus').onclick=()=>zoom(1.28)
  $('minus').onclick=()=>zoom(1/1.28)
  $('reset').onclick=reset
  stage.onpointerdown=e=>{
    if(view==='orbit'||e.target!==stage)return
    stage.setPointerCapture(e.pointerId)
    drag=[e.clientX-dx,e.clientY-dy]
  }
  stage.onpointermove=e=>{if(drag){dx=e.clientX-drag[0];dy=e.clientY-drag[1];fit()}}
  stage.onpointerup=stage.onpointercancel=()=>{drag=null}
  stage.onwheel=e=>{
    if(view==='orbit')return
    e.preventDefault()
    zoom(Math.exp(-e.deltaY*.001))
  }
  new ResizeObserver(fit).observe(stage)
  setPlan(3)
  await switchView('cut')
}
$('models').onclick=()=>$('downloads').showModal()
$('method').onclick=$('criteria').onclick=()=>$('info').showModal()
document.querySelectorAll('[data-close]').forEach(b=>b.onclick=()=>b.closest('dialog').close())
init().catch(()=>message('模型数据未加载，请刷新页面重试。'))

// Export the full orthographic image or the current orbit angle with its selected plan.
async function exportView(){
  const is3d=view==='orbit'
  if(!is3d)await $('photo').decode()
  const w=1580, h=is3d?Math.round(w*stage.clientHeight/stage.clientWidth):1201
  const image=document.createElement('canvas')
  image.width=w
  image.height=h+184
  const ctx=image.getContext('2d')
  const font=(px,bold=500)=>{ctx.font=bold+' '+px+'px "PingFang SC","Microsoft YaHei",sans-serif'}
  ctx.fillStyle='#fff'
  ctx.fillRect(0,0,w,image.height)
  ctx.fillStyle='#143d39'
  font(36,650)
  ctx.fillText('社区小学样例 · '+titles[view],38,61)
  ctx.textAlign='right'
  font(25)
  ctx.fillText(indoor()?'A 区 / 一层 / 西段走廊':'社区与小学 / 建筑组合示意',w-38,59)
  ctx.save()
  ctx.translate(0,96)
  ctx.beginPath();ctx.rect(0,0,w,h);ctx.clip()
  ctx.drawImage(is3d?orbit.frame():$('photo'),0,0,w,h)
  if(!is3d&&coverage())ctx.drawImage(paint.canvas,0,0,w,h)
  ctx.textAlign='center'
  ctx.textBaseline='middle'
  for(const el of $('labels').children){
    const btn=el.tagName==='BUTTON'
    const bit=Number(el.dataset.bit)
    const text=indoor()?el.textContent:'进入 1F 教室 →'===el.textContent?'一层试算区':el.textContent
    const sx=parseFloat(el.style.left),sy=parseFloat(el.style.top)
    const x=w*(is3d?sx/stage.clientWidth:(sx-dx-stage.clientWidth/2)/width+.5)
    const y=h*(is3d?sy/stage.clientHeight:(sy-dy-stage.clientHeight/2)/height+.5)
    font(26,650)
    const size=bit?56:ctx.measureText(text).width+40
    ctx.fillStyle=btn?(bit&&!(scheme&bit)?'#677875':'#00695d'):'#fffffff2'
    ctx.strokeStyle='#fff';ctx.lineWidth=3
    ctx.beginPath();ctx.roundRect(x-size/2,y-28,size,56,bit?28:11);ctx.fill();ctx.stroke()
    ctx.fillStyle=btn?'white':'#153c3d';ctx.fillText(text,x,y+1)
  }
  ctx.restore()
  ctx.textAlign='left'
  font(24,550)
  if(coverage()){
    const {name,seen}=plans[scheme-1]
    ctx.fillStyle='#00695d'
    ctx.fillText(name+' · 走廊可见 '+percent(seen)+'  ('+seen+' / '+total+')',38,h+150)
    const legend=[[1,'可见'],[3,'双机重叠'],[0,'未覆盖'],[4,'未计入']]
    let x=585
    for(const [n,label] of legend){
      if(n===3&&scheme!==3)continue
      ctx.fillStyle=colors[n];ctx.fillRect(x,h+130,21,21)
      ctx.fillStyle='#284b49';ctx.fillText(label,x+30,h+150)
      x+=label.length*25+58
    }
  }else{
    ctx.fillStyle='#335958'
    ctx.fillText('参考模型 · 建筑布局与场景细节仅作演示',38,h+150)
  }
  ctx.fillStyle='#795637';ctx.textAlign='right'
  ctx.fillText('几何模拟 · 非现场测绘',w-38,h+150)
  const link=document.createElement('a')
  link.download='社区小学样例-'+titles[view]+(coverage()?'-'+plans[scheme-1].name:'')+'.png'
  link.href=image.toDataURL('image/png')
  link.click()
}
