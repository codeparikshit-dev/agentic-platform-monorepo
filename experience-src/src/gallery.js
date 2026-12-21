import * as T from 'three'
import {exhibits} from './exhibits.js'

const tau=Math.PI*2
function plaque(spec,i){
  const canvas=document.createElement('canvas')
  canvas.width=768
  canvas.height=156
  const c=canvas.getContext('2d')
  c.fillStyle='#1d172dee'
  c.beginPath()
  c.roundRect(5,5,758,146,73)
  c.fill()
  c.strokeStyle=spec.color
  c.lineWidth=4
  c.stroke()
  c.fillStyle=spec.color
  c.beginPath()
  c.arc(82,78,52,0,tau)
  c.fill()
  c.fillStyle='#211b30'
  c.textAlign='center'
  c.font='bold 46px Arial'
  c.fillText('0'+(i+1),82,94)
  c.fillStyle='#fff9e9'
  c.font='bold 58px Arial'
  c.fillText(spec.title,418,98,505)
  c.fillStyle=spec.color
  c.fillText('↗',692,96)
  const map=new T.CanvasTexture(canvas)
  map.colorSpace=T.SRGBColorSpace
  return new T.Sprite(new T.SpriteMaterial({map,transparent:true,toneMapped:false,depthWrite:false}))
}

function build(i,scene,x,z){
  const spec=exhibits[i]
  const base=new T.Group(), art=new T.Group()
  base.position.set(x,0,z)
  base.add(art)
  scene.add(base)
  const ink=new T.MeshStandardMaterial({color:'#27223d',metalness:.38,roughness:.48})
  const tint=new T.MeshStandardMaterial({color:spec.color,emissive:spec.color,emissiveIntensity:.25,metalness:.25,roughness:.32})
  const light=new T.MeshBasicMaterial({color:spec.color,toneMapped:false})
  const white=new T.MeshBasicMaterial({color:'#fff2ca',toneMapped:false})
  function add(geometry,material,x=0,y=0,z=0,parent=art){
    const m=new T.Mesh(geometry,material)
    m.position.set(x,y,z)
    parent.add(m)
    return m
  }
  const line=(coords,width,material)=>add(new T.TubeGeometry(
    new T.CatmullRomCurve3(coords.map(v=>new T.Vector3(...v))),20,width,8),material)
  const dot=(x,y,z,r,m)=>add(new T.SphereGeometry(r,20,14),m,x,y,z)
  const ring=(r,w,m)=>add(new T.TorusGeometry(r,w,8,64),m)
  const box=(w,h,d,x,y,z,m)=>add(new T.BoxGeometry(w,h,d),m,x,y,z)
  const trim=add(new T.RingGeometry(1.73,1.81,72),light,0,.082,0,base)
  trim.rotation.x=-Math.PI/2
  const dashed=add(new T.RingGeometry(1.91,2,72),new T.MeshBasicMaterial({color:spec.color,transparent:true,opacity:.52}),0,.08,0,base)
  dashed.rotation.x=-Math.PI/2
  const name=plaque(spec,i)
  base.add(name)
  name.position.y=5.85
  name.userData.id=i
  art.userData.id=i
  let motion=()=>{}
  if(i===0){
    // A transaction chamber shows the missing receipt and the replayed receipt.
    const frame=box(2.65,2.7,.28,0,0,0,tint)
    frame.material.side=T.DoubleSide
    box(2.3,2.35,.34,0,0,.03,ink)
    const receipt=box(1.48,1.92,.06,0,-.1,.26,white)
    const lines=[]
    for(let j=0;j<4;j++)lines.push(box(j===3?.68:1.04,.065,.02,-.15,.46-j*.31,.31,tint))
    const seal=ring(.34,.045,light);seal.position.set(.41,-.66,.36)
    const check=line([[-.53,-.72,.34],[-.31,-.93,.34],[.09,-.45,.34]],.07,tint)
    const shutters=[]
    for(const side of [-1,1])shutters.push(box(.1,2.5,.22,side*1.09,0,.18,light))
    motion=t=>{receipt.position.y=-.1+Math.sin(t*2)*.06;seal.rotation.z=t*.7;check.visible=last==='success';shutters.forEach((s,j)=>s.position.x=(j?1:-1)*(1.09+Math.sin(t*1.2)*.07))}
  }else if(i===1){
    add(new T.IcosahedronGeometry(.48),white)
    for(let j=0;j<3;j++){
      const a=tau*j/3
      const x=1.23*Math.sin(a),y=1.23*Math.cos(a)
      line([[0,0,0],[x/2,y/2,.18],[x,y,0]],.043,light)
      dot(x,y,0,.38,tint)
      dot(x,y,.32,.14,white)
    }
    motion=t=>{art.rotation.z=Math.sin(t*.7)*.12;art.children.forEach((o,j)=>{if(o.geometry?.type==='SphereGeometry')o.scale.setScalar(1+Math.sin(t*2+j)*.09)})}
  }else if(i===2){
    const chip=add(new T.OctahedronGeometry(.71),white)
    for(let j=0;j<3;j++){
      const orbit=ring(1.45,.04,j===0?light:tint)
      orbit.rotation.order='ZXY'
      orbit.rotation.z=tau*j/3
      orbit.rotation.x=1.08
      add(new T.SphereGeometry(.16),white,1.45,0,0,orbit)
    }
    motion=t=>{art.rotation.z=Math.sin(t*.7)*.1;chip.rotation.y=t*1.3}
  }else if(i===3){
    const bars=[]
    for(let j=-6;j<=6;j++)bars.push(add(new T.CapsuleGeometry(.078,.85,5,10),j%3?light:white,.228*j))
    motion=t=>bars.forEach((b,j)=>b.scale.y=.28+(1.12+.85*Math.sin(t*4+j*1.3))*(1-Math.abs(j-6)/7))
  }else if(i===4){
    box(2.85,2.04,.42,0,0,0,tint)
    box(2.62,1.81,.1,0,0,.2,ink)
    for(let j=0;j<3;j++)dot(-1+j*.22,.64,.26,.055,light)
    line([[-.85,.18,.3],[-.47,-.13,.3],[-.85,-.44,.3]],.06,white)
    const cursor=box(.68,.1,.05,.16,-.43,.3,light)
    motion=t=>cursor.scale.x=.7+.3*Math.cos(5*t)
  }else{
    for(let j=0;j<5;j++)ring(1.32,.023,light).rotation.y=j*Math.PI/5
    for(let j=-1;j<2;j++){
      const lat=ring(Math.sqrt(1.32**2-(j*.68)**2),.022,tint)
      lat.rotation.x=Math.PI/2
      lat.position.y=j*.68
    }
    dot(0,0,0,.36,white)
    const orbit=ring(1.67,.03,white)
    orbit.rotation.x=1.33
    orbit.rotation.y=.49
    add(new T.SphereGeometry(.18),light,-1.67,0,0,orbit)
    motion=t=>{orbit.rotation.z=t*.35;art.rotation.z=Math.sin(t*.5)*.08}
  }
  const pulse=add(new T.RingGeometry(1.76,1.81,64),new T.MeshBasicMaterial({transparent:true,depthWrite:false,color:spec.color}),0,.095,0,base)
  pulse.rotation.x=-Math.PI/2
  let last='',changed=0
  function update(time,camera,pos,focus,stage,intro,reduced){
    const d=Math.hypot(pos.x-x,pos.z-z)
    const active=focus===i
    const t=reduced?0:time*.001
    const state=active?stage:'start'
    if(last!==state){
      last=state
      changed=t
      const color=state==='fault'?'#ff775c':state==='success'?'#64ffd1':spec.color
      light.color.set(color)
      tint.color.set(color)
      tint.emissive.set(color)
    }
    const kick=active&&!reduced?Math.max(0,1-(t-changed)*2):0
    const phase=(t*.53)%1
    pulse.scale.setScalar(1+phase*.62)
    pulse.material.opacity=.48*(1-phase)
    art.position.y=3.22+Math.sin(t*1.5+i)*.11
    art.rotation.set(0,Math.atan2(camera.position.x-x,camera.position.z-z),0)
    art.scale.setScalar((active?1.12:1)+kick*.13)
    motion(t)
    name.visible=!intro && focus<0 && d<36
    const width=Math.min(9,Math.max(4,d*.32))
    name.scale.set(width,width*.203,1)
    art.visible=(focus<0 || active) && (active || d<58)
  }
  return {art,name,update}
}

export function gallery(scene,points,canvas,camera,open){
  const pieces=points.map(([x,z],i)=>build(i,scene,x,z))
  const ray=new T.Raycaster()
  let down
  canvas.addEventListener('pointerdown',e=>down=[e.clientX,e.clientY])
  canvas.addEventListener('pointercancel',()=>down=null)
  canvas.addEventListener('pointerup',e=>{
    if(!down||Math.hypot(e.clientX-down[0],e.clientY-down[1])>6)return
    down=null
    ray.setFromCamera({x:2*e.clientX/innerWidth-1,y:1-2*e.clientY/innerHeight},camera)
    const targets=pieces.flatMap(p=>[p.name,p.art]).filter(o=>o.visible)
    const hit=ray.intersectObjects(targets,true)[0]
    if(!hit)return
    let node=hit.object
    while(node && node.userData.id===undefined)node=node.parent
    if(node)open(node.userData.id)
  })
  return (...args)=>pieces.forEach(p=>p.update(...args))
}
