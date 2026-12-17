import * as THREE from 'three'
import {GLTFLoader} from 'three/addons/loaders/GLTFLoader.js'
import {OrbitControls} from 'three/addons/controls/OrbitControls.js'

export async function build(mount, raster, onChange) {
  const canvas=document.createElement('canvas')
  const context=canvas.getContext('webgl2',{antialias:true,alpha:false})
  if(!context)throw Error('WebGL2 unavailable')
  const {scene:model}=await new GLTFLoader().loadAsync('/building-study/interior.glb')
  const renderer=new THREE.WebGLRenderer({canvas,context,antialias:true})
  renderer.setPixelRatio(Math.min(window.devicePixelRatio,2))
  renderer.shadowMap.enabled=true
  renderer.shadowMap.type=THREE.PCFSoftShadowMap
  renderer.shadowMap.autoUpdate=false
  renderer.shadowMap.needsUpdate=true
  const stage=new THREE.Scene()
  stage.background=new THREE.Color(0xd6d8d5)
  stage.add(model)
  model.traverse(mesh=>{
    if(mesh.isMesh)mesh.castShadow=mesh.receiveShadow=true
  })
  const center=new THREE.Vector3(5.5,1.1,-10.5)
  const camera=new THREE.OrthographicCamera(-14,14,11,-11,.1,200)
  camera.position.copy(center).add(new THREE.Vector3(-49,61,22))
  const light=new THREE.DirectionalLight(0xfff4df,2.35)
  light.position.copy(center).add(new THREE.Vector3(-8,21,9))
  light.target.position.copy(center)
  light.castShadow=true
  Object.assign(light.shadow.camera,{left:-14,right:14,top:14,bottom:-14,near:1,far:60})
  light.shadow.mapSize.set(1024,1024)
  light.shadow.normalBias=.025
  stage.add(new THREE.HemisphereLight(0xfffdf6,0xb8c9da,1.9),light,light.target)
  const base=new THREE.Mesh(new THREE.PlaneGeometry(180,180),new THREE.ShadowMaterial({opacity:.16}))
  base.rotation.x=-Math.PI/2
  base.position.y=-.6
  base.receiveShadow=true
  stage.add(base)
  // Blender's (x,y,z) is (x,z,-y) after the glTF Y-up conversion.
  const texture=new THREE.CanvasTexture(raster)
  texture.magFilter=texture.minFilter=THREE.NearestFilter
  texture.generateMipmaps=false
  texture.colorSpace=THREE.SRGBColorSpace
  const heat=new THREE.Mesh(new THREE.PlaneGeometry(11,3),
    new THREE.MeshBasicMaterial({map:texture,transparent:true,opacity:.82,depthWrite:false}))
  heat.rotation.x=-Math.PI/2
  heat.position.set(5.5,.018,-10.5)
  stage.add(heat)
  mount.replaceChildren(canvas)
  const controls=new OrbitControls(camera,canvas)
  controls.target.copy(center)
  controls.maxPolarAngle=Math.PI*.478
  controls.minZoom=.65
  controls.maxZoom=6
  controls.update()
  controls.saveState()
  function draw(){
    if(mount.hidden)return
    renderer.render(stage,camera)
    onChange()
  }
  controls.addEventListener('change',draw)
  return {
    resize(){
      const w=mount.clientWidth,h=mount.clientHeight
      if(!w||!h)return
      const size=Math.max(13.5,10*w/Math.max(1,h-66))
      Object.assign(camera,{left:-size,right:size,top:size*h/w,bottom:-size*h/w})
      camera.updateProjectionMatrix()
      renderer.setSize(w,h,false)
      draw()
    },
    setHeat(show){
      heat.visible=show
      texture.needsUpdate=true
      draw()
    },
    frame(){ draw();return canvas },
    reset(){controls.reset();draw()},
    zoom(f){
      camera.zoom=THREE.MathUtils.clamp(camera.zoom*f,controls.minZoom,controls.maxZoom)
      camera.updateProjectionMatrix()
      draw()
    },
    project([x,y,z]){
      const p=new THREE.Vector3(x,z,-y).project(camera)
      return [(1+p.x)*mount.clientWidth/2,(1-p.y)*mount.clientHeight/2]
    }
  }
}
