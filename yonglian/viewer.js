import * as THREE from 'three'
import {GLTFLoader} from 'three/addons/loaders/GLTFLoader.js'
import {OrbitControls} from 'three/addons/controls/OrbitControls.js'

const xyz = ([x,y,z]) => new THREE.Vector3(x,z,-y)
const rad = THREE.MathUtils.degToRad

export async function create(mount) {
  const canvas = document.createElement('canvas')
  const context = canvas.getContext('webgl2',{antialias:true,alpha:false})
  if (!context) throw Error('WebGL2 unavailable')
  const [{scene:model},{views,section}] = await Promise.all([
    new GLTFLoader().loadAsync('/yonglian/yonglian.glb'),
    fetch('/yonglian/views.json').then(r => r.json())
  ])
  const renderer = new THREE.WebGLRenderer({canvas,context,antialias:true})
  renderer.setPixelRatio(Math.min(window.devicePixelRatio,1.7))
  renderer.shadowMap.enabled = true
  renderer.shadowMap.type = THREE.PCFSoftShadowMap
  renderer.shadowMap.autoUpdate = false
  mount.replaceChildren(canvas)

  const stage = new THREE.Scene()
  stage.background = new THREE.Color(0xc3cdd3)
  const sky = new THREE.HemisphereLight(0xf4faff,0xeee1ce,1.98)
  const sun = new THREE.DirectionalLight(0xfff4e2,2.08)
  sun.position.set(36,35,-35)
  sun.target.position.set(18,0,-9)
  sun.castShadow = true
  sun.shadow.mapSize.set(2048,2048)
  Object.assign(sun.shadow.camera,{left:-26,right:26,top:26,bottom:-26,near:1,far:95})
  sun.shadow.normalBias = 0.012
  sun.shadow.bias = -0.00015
  const fill = new THREE.DirectionalLight(0xe4f3ff,0.54)
  fill.position.set(-10,12,7)
  stage.add(model,sky,sun,sun.target,fill)
  const glass = new Set()
  model.traverse(o => {
    if (!o.isMesh) return
    if (o.material.name === 'glazing') {
      glass.add(o.material)
      return
    }
    o.receiveShadow = o.castShadow = true
    if (o.material.name === 'light') o.material.emissive.set(0xffedc4)
  })
  const perspective = new THREE.PerspectiveCamera(55,1,.035,450)
  const ortho = new THREE.OrthographicCamera(-1,1,1,-1,.1,500)
  let camera = perspective
  let span = 1, hfov = 78, testing = false, current
  const controls = new OrbitControls(camera,canvas)
  const draw = () => renderer.render(stage,camera)
  let frame
  const requestDraw = () => {
    if (!frame) frame = requestAnimationFrame(() => { frame = 0; draw() })
  }
  controls.addEventListener('change',requestDraw)
  function resize() {
    const {clientWidth:w,clientHeight:h} = mount
    if (!w || !h) return
    renderer.setSize(w,h,false)
    const aspect = w/h
    if (camera === ortho) {
      const r = span/2 * Math.max(1,aspect/1.6)
      Object.assign(ortho,{left:-r,right:r,top:r/aspect,bottom:-r/aspect})
    } else {
      camera.aspect = aspect
      camera.fov = THREE.MathUtils.radToDeg(2*Math.atan(Math.tan(rad(hfov/2))/aspect))
    }
    camera.updateProjectionMatrix()
    requestDraw()
  }
  new ResizeObserver(resize).observe(mount)
  function select(key) {
    if (current===key) return
    current=key
    testing=key==='trial'
    const cut = key === 'section'
    for (const node of model.children) {
      const name = (node.userData.name || node.name).split('-sign')[0].replaceAll('_',' ')
      node.visible = cut ? section.includes(name) : name !== 'Section base'
    }
    // Opaque simulated window masks only in the corridor test, never in the architectural views.
    for (const m of glass) {
      m.opacity = testing ? 1 : .19
      m.transparent = !testing
      m.depthWrite = testing
      m.needsUpdate = true
    }
    renderer.shadowMap.needsUpdate = true
    sun.castShadow = key !== 'aerial'
    controls.enabled = !testing
  }

  canvas.addEventListener('wheel',e=>{
    if (testing || camera === ortho) return
    e.preventDefault()
    hfov = THREE.MathUtils.clamp(hfov + Math.sign(e.deltaY)*3,32,108)
    resize()
  },{passive:false})

  function view(key) {
    select(key)
    const [eye,target,fov,width] = views[key]
    span = width
    hfov = fov
    camera = width ? ortho : perspective
    camera.zoom = 1
    camera.position.copy(xyz(eye))
    controls.object = camera
    controls.target.copy(xyz(target))
    controls.enableZoom = !!width
    controls.minZoom = .55
    controls.maxZoom = 9
    controls.minPolarAngle = .02
    controls.maxPolarAngle = width ? Math.PI*.49 : Math.PI*.95
    controls.rotateSpeed = width ? .72 : -.45
    if (!width) {
      // Pivot close to the eye, so looking around a room does not swing through its back wall.
      controls.target.sub(camera.position).setLength(.2).add(camera.position)
    }
    controls.update()
    resize()
  }
  function test({dir,place,height,pitch,fov}) {
    select('trial')
    camera = perspective
    camera.zoom = 1
    camera.position.copy(xyz([9+place,9.67,height]))
    camera.lookAt(xyz([9+place+dir,9.67,height-Math.tan(rad(pitch))]))
    hfov = fov
    resize()
  }
  return {view,test,snapshot() {
    draw()
    return canvas.toDataURL('image/jpeg',.95)
  }}
}
