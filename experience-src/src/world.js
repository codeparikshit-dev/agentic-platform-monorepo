import {gallery} from './gallery.js'
import {route} from './directions.js'
import {mergeGeometries} from 'three/addons/utils/BufferGeometryUtils.js'
import {steering} from './steering.js'
import {dressWorld} from './dress-world.js';
import * as T from 'three';
export function createWorld(host, onNearby, open, audio) {
 const scene=new T.Scene();scene.background=new T.Color('#d9a69a');scene.fog=new T.Fog('#d9a69a',28,128);
 const renderer=new T.WebGLRenderer({antialias:true});renderer.setPixelRatio(Math.min(devicePixelRatio,1.5));renderer.setSize(innerWidth,innerHeight);renderer.shadowMap.enabled=true;renderer.shadowMap.type=T.PCFSoftShadowMap;renderer.toneMapping=T.ACESFilmicToneMapping;renderer.toneMappingExposure=0.94;host.appendChild(renderer.domElement);
 const camera=new T.PerspectiveCamera(55,innerWidth/innerHeight,.1,350);
 scene.add(new T.HemisphereLight('#ffd5df','#7569ab',2));const sun=new T.DirectionalLight('#ffd0a0',3);sun.position.set(42,26,-35);sun.castShadow=true;sun.shadow.mapSize.set(2048,2048);Object.assign(sun.shadow.camera,{left:-90,right:90,top:90,bottom:-90,far:180});sun.shadow.normalBias=.06;sun.shadow.bias=-.0005;scene.add(sun);
 const mats=new Map();function mat(c){if(!mats.has(c))mats.set(c,new T.MeshStandardMaterial({color:c,roughness:.85}));return mats.get(c);}
 const solids=[];
 function mesh(g,c,x,y,z,parent=scene){const m=new T.Mesh(g,mat(c));m.position.set(x,y,z);m.castShadow=true;m.receiveShadow=true;parent.add(m);return m;}
 const box=(w,h,d,c,x,y,z,p)=>mesh(new T.BoxGeometry(w,h,d),c,x,y,z,p);
 const cyl=(r,h,c,x,y,z,p)=>mesh(new T.CylinderGeometry(r,r,h,12),c,x,y,z,p);
 const ball=(r,c,x,y,z,p)=>mesh(new T.SphereGeometry(r,12,10),c,x,y,z,p);
 box(190,.3,160,'#b78389',0,-.2,0);
 // Two banks, a river and three traversable bridges.
 const water=mesh(new T.PlaneGeometry(190,18),'#729eaa',0,.02,-24);water.rotation.x=-Math.PI/2;water.material= new T.MeshStandardMaterial({color:'#729eaa',metalness:.45,roughness:.25});
 for(let i=0;i<80;i++){const ripple=box(1+i%4,.015,.06,'#b2c6bf',-90+i*2.3,.06,-31+i%14);ripple.castShadow=false;}
 for(const z of [-35,-13])box(185,.35,1,'#dccbb6',0,.1,z);
 for(const x of [-55,0,55]){box(12,.5,26,'#bfa992',x,.1,-24);for(const side of [-1,1]){box(.35,1,26,'#ddc6ab',x+side*5.7,.65,-24);for(let z=-36;z<-11;z+=3)cyl(.25,1.4,'#bba58e',x+side*5.7,1,z);}}
 for(const z of [-44,0,36]){box(184,.04,10,'#625572',0,.01,z);for(let x=-86;x<90;x+=6)box(2,.015,.1,'#e4ccab',x,.05,z);}
 for(const x of [-55,0,55])box(10,.04,65,'#625572',x,.02,16);
 const colors=['#b88679','#d2a28a','#b9aaa0','#d5b89a','#a9a1a0'];
 function building(x,z,w,h,d,i){solids.push({x,z,w:w/2+.7,d:d/2+.7});box(w,h,d,colors[i%5],x,h/2,z);box(w+.4,.4,d+.4,'#ead4b7',x,h,z);const roof=mesh(new T.ConeGeometry(w*.78,2.8,4),'#726b78',x,h+1.5,z);roof.rotation.y=Math.PI/4;roof.scale.z=d/w;
 for(const side of [-1,1]){for(let y=2.4;y<h-1;y+=2.7){box(w+.15,.12,.18,'#e0c5ab',x,y-1.1,z+side*d/2);for(let k=-w/2+1;k<w/2;k+=1.8){box(.8,1.35,.08,'#515b68',x+k,y,z+side*(d/2+.06));box(.92,.12,.25,'#e9ceb1',x+k,y-.7,z+side*(d/2+.15));box(.04,1.3,.12,'#c3ad94',x+k,y,z+side*(d/2+.12));}}}
 box(1.2,2,.1,'#655f61',x,1,z+d/2+.1);const awning=box(w*.65,.14,1.3,i%2?'#886c6e':'#536f70',x,2.6,z+d/2+.5);awning.rotation.x=.12;}
 let bi=0;for(const z of [-58,14,51])for(let x=-80;x<=80;x+=13){if(Math.abs(x)<10||Math.abs(x-55)<10||Math.abs(x+55)<10)continue;building(x,z,9,8+(bi%4)*2.2,8,bi++);}
 function tree(x,z){cyl(.22,2.8,'#75665b',x,1.4,z);for(const [dx,dy,dz,r]of [[0,3.5,0,1.7],[-.8,3,.3,1],[.8,3.2,-.3,1.1]])ball(r,'#943f54',x+dx,dy,z+dz);}
 for(let x=-85;x<90;x+=9){if(x>-41 && Math.abs(x-55)>5 && Math.abs(x)>5)tree(x,-9);if(Math.abs(x+24)>7 && Math.abs(x-26)>7)tree(x,30);}
 for(let x=-85;x<90;x+=12){cyl(.08,4,'#615c60',x,2,6);box(.7,.12,.7,'#615c60',x,4.5,6);box(.45,.6,.45,'#ffe2ac',x,4.1,6).material=new T.MeshBasicMaterial({color:0xffdfa1});box(2,.18,.65,'#8e7567',x, .7,8);for(const dx of [-.8,.8])box(.15,.65,.4,'#625c5c',x+dx,.35,8);}
 // Landmark clock tower, fountain and slow-moving airship.
 cyl(3,2,'#bda890',24,1,23);cyl(2.5,.2,'#8cb5b4',24,2.05,23);cyl(.45,2.5,'#d8c6ab',24,2.7,23);ball(.6,'#c5d6cc',24,4.2,23);
 box(6,20,6,'#c9ad95',-24,10,-60);box(7,.7,7,'#e4c8a4',-24,20,-60);mesh(new T.ConeGeometry(5,7,4),'#6f7280',-24,24,-60).rotation.y=Math.PI/4;
 const clock=mesh(new T.CircleGeometry(1.8,32),'#f6dfb8',-24,17,-56.95);box(.12,1.2,.1,'#5b5960',-24,17.4,-56.8);box(1,.1,.1,'#5b5960',-23.6,17,-56.8);
 const airship=new T.Group();scene.add(airship);const hull=ball(3,'#ead9b8',0,0,0,airship);hull.scale.set(3,1,1);box(3,.7,1,'#8a6f61',0,-3,0,airship);
 const points=[[-55,0],[-24,29],[26,29],[55,-44],[0,-44],[68,36]];
 // Batch stationary geometry by material to keep the street affordable to draw.
 const batches=new Map()
 for(const m of [...scene.children]){
   if(!m.isMesh||m===water)continue
   m.updateMatrix()
   const g=m.geometry.index?m.geometry.toNonIndexed():m.geometry
   g.applyMatrix4(m.matrix)
   if(!batches.has(m.material))batches.set(m.material,[])
   batches.get(m.material).push(g)
   scene.remove(m)
 }
 for(const [material,list] of batches){
   const batch=new T.Mesh(mergeGeometries(list),material)
   batch.castShadow=batch.receiveShadow=true
   scene.add(batch)
 }
 airship.visible=false
 const animateWorld=dressWorld(scene)
 const updateGallery=gallery(scene,points,renderer.domElement,camera,open)
 let focus=-1,stage='start'
 const savedCamera=new T.Vector3()
 function exhibit(i){
   if(i>=0 && focus<0)savedCamera.copy(camera.position)
   if(i<0 && focus>=0){
     camera.clearViewOffset()
     camera.position.copy(savedCamera)
     camera.lookAt(look)
   }
   focus=i
   bike.visible=i<0
   stage='start'
 }
 const visited=new Set();
 const bike=new T.Group();bike.position.set(-65,0,0);scene.add(bike);const wheels=[];
 for(const x of [-.85,.85]){const w=mesh(new T.TorusGeometry(.4,.12,10,24),'#383c43',x,.5,0,bike);wheels.push(w);cyl(.18,.16,'#c9c3b6',x,.5,0,bike).rotation.x=Math.PI/2;}
 const body=box(1.6,.4,.55,'#e2bb6e',0,1,0,bike);ball(.42,'#e2bb6e',-.6,.85,0,bike);box(.75,.18,.58,'#6c5b55',-.4,1.3,0,bike);box(.15,1,.18,'#d3ba8b',.75,1.45,0,bike);box(.15,.1,.9,'#504f52',.8,1.95,0,bike);ball(.15,'#fff0c6',.88,1.7,0,bike);
 const rider=new T.Group();bike.add(rider);const torso=box(.55,.75,.45,'#425c66',-.25,1.92,0,rider);torso.rotation.z=-.13;ball(.28,'#d2a384',-.15,2.55,0,rider);const helmet=ball(.31,'#d6b17a',-.15,2.67,0,rider);helmet.scale.y=.8;
 function limb(ax,ay,az,bx,by,bz,c,r=.1){const a=new T.Vector3(ax,ay,az),b=new T.Vector3(bx,by,bz),v=b.clone().sub(a);const m=mesh(new T.CylinderGeometry(r,r,v.length(),10),c,...a.clone().add(b).multiplyScalar(.5).toArray(),rider);m.quaternion.setFromUnitVectors(new T.Vector3(0,1,0),v.normalize());}
 for(const side of [-1,1]){limb(-.1,2.15,side*.23,.75,1.95,side*.35,'#425c66');limb(-.4,1.5,side*.2,.15,1.05,side*.32,'#5b5964',.13);limb(.15,1.05,side*.32,-.15,.7,side*.32,'#5b5964',.11);box(.4,.15,.23,'#4c4848',-.05,.65,side*.32,rider);}
 const cherry='#ac303f', leather='#322440'
 const jacket=ball(.49,'#203150',-.27,1.96,0,rider)
 jacket.scale.set(.75,1.14,.98)
 torso.visible=false
 helmet.material=mat('#ed4923');helmet.scale.set(1.21,1.1,1.15)
 ball(.31,leather,.015,2.64,0,rider).scale.set(1,.65,1.04)
 ball(.37,'#ffbb56',-.13,2.68,0,rider).scale.set(1.02,.095,1)
 ball(.41,'#793838',-.55,1.95,0,rider).scale.set(.48,1.07,.84)
 box(.12,.29,.55,'#a85839',-.715,1.86,0,rider)
 box(.05,.09,.18,'#ffbd64',-.79,1.98,0,rider)
 ball(.48,cherry,-.66,.91,0,bike).scale.set(1.22,.92,1.14)
 box(.06,.15,.36,'#ff402c',-1.22,1,0,bike).material=new T.MeshBasicMaterial({color:0xff3a21})
 box(.05,.19,.34,'#ffe9cd',-1.22,.78,0,bike)
 for(const side of [-1,1]){
 ball(.195,'#203150',-.15,2.18,side*.39,rider)
 limb(-.12,2.18,side*.39,.29,1.88,side*.5,'#203150',.15)
 limb(.29,1.88,side*.5,.78,1.96,side*.37,'#203150',.13)
 ball(.105,leather,.79,1.96,side*.4,rider)
 cyl(.026,.37,leather,.79,2.11,side*.53,bike)
 ball(.12,'#aec4d5',.79,2.31,side*.53,bike).scale.x=.4
 }
 // Discovering exhibits unlocks new silhouettes. All rides share the same rider and controls.
 const scooterParts=bike.children.filter(child=>child!==rider)
 const rides=[null,new T.Group(),new T.Group()]
 const rideWheels=[[],[]]
 bike.add(rides[1],rides[2])
 for(const x of [-1.22,1.22])for(const side of [-1,1]){
   const wheel=mesh(new T.TorusGeometry(.39,.12,10,28),'#202335',x,.49,side*.59,rides[1]);rideWheels[0].push(wheel)
   cyl(.2,.12,'#d4bf9f',x,.49,side*.59,rides[1]).rotation.x=Math.PI/2
 }
 box(2.8,.36,1.25,'#173b51',0,.94,0,rides[1]);box(1.55,.4,1.1,'#36b7c9',-.22,1.18,0,rides[1])
 box(.9,.17,1.1,'#0c2439',-.12,1.45,0,rides[1]);box(.4,.24,1.05,'#b6f9eb',1.03,1.12,0,rides[1])
 for(const side of [-1,1]){box(.08,.16,.25,'#ff765f',-1.4,1.05,side*.37,rides[1]);ball(.13,'#eaffdd',1.43,.98,side*.4,rides[1])}
 const hover=rides[2]
 const deck=mesh(new T.CylinderGeometry(1.5,1.2,.26,6),'#314568',0,.82,0,hover);deck.rotation.y=Math.PI/6
 box(1.9,.18,.9,'#d88475',0,1.07,0,hover);box(.7,.18,.76,'#12203c',-.2,1.25,0,hover)
 const hoverGlow=[]
 for(const side of [-1,1]){const jet=ball(.35,'#87f8ed',-.7,.58,side*.72,hover);jet.material=new T.MeshBasicMaterial({color:'#87f8ed'});hoverGlow.push(jet);box(.6,.1,.2,'#dceeff',1.15,.87,side*.34,hover)}
 let ride=0
 const rideName=document.getElementById('ride-name'),rideSwitch=document.getElementById('ride-switch')
 function discover(i){
   if(i<0||visited.has(i))return
   visited.add(i)
   document.getElementById('discoveries').textContent=visited.size+' / 6 found'
   audio.cue('found',i)
   setRide(ride)
 }
 function setRide(next){
   ride=next
   scooterParts.forEach(part=>part.visible=ride===0)
   rides[1].visible=ride===1;rides[2].visible=ride===2
   rider.position.x=ride===0?0:ride===1?-.28:-.12
   rideName.textContent=['SCOOTER · STARTER RIDE','ROADSTER · 2 PROJECTS','SKIMMER · 4 PROJECTS'][ride]
   const unlocked=visited.size>=4?3:visited.size>=2?2:1
   rideSwitch.disabled=unlocked===1
   rideSwitch.textContent=unlocked===1?`${2-visited.size} more project${visited.size===1?'':'s'} to unlock Roadster`:`Switch ride  ↗  ${['Scooter','Roadster','Skimmer'][(ride+1)%unlocked]}`
   audio.cue('ride',ride)
 }
 rideSwitch.onclick=()=>setRide((ride+1)%(visited.size>=4?3:2))
 setRide(0)
 const keys=new Set();let heading=0,speed=0,near=-1,paused=false,orbit=0;
 const aliases={ArrowUp:'w',ArrowDown:'s',ArrowLeft:'a',ArrowRight:'d',' ':'brake'};
 const clear=()=>keys.clear();window.addEventListener('blur',clear);
 document.addEventListener('keydown',e=>{if(e.target.closest('dialog'))return;const k=aliases[e.key]||e.key.toLowerCase();if(['w','s','a','d','brake'].includes(k)){e.preventDefault();keys.add(k);}});document.addEventListener('keyup',e=>keys.delete(aliases[e.key]||e.key.toLowerCase()));
 for(const b of document.querySelectorAll('[data-k]')){b.onpointerdown=e=>{b.setPointerCapture(e.pointerId);keys.add(b.dataset.k);};for(const t of ['pointerup','pointercancel','lostpointercapture'])b.addEventListener(t,()=>keys.delete(b.dataset.k));}
 let drag=false,last=0;renderer.domElement.onpointerdown=e=>{drag=true;last=e.clientX;renderer.domElement.setPointerCapture(e.pointerId);};renderer.domElement.onpointermove=e=>{if(drag){orbit-=(e.clientX-last)*.006;last=e.clientX;}};renderer.domElement.onpointerup=()=>drag=false;
 const reduced=matchMedia('(prefers-reduced-motion:reduce)').matches
 const blocked=(x,z)=>Math.abs(x)>90||z< -70||z>65||
 (z> -36&&z< -12&&![-55,0,55].some(a=>Math.abs(a-x)<4.85))||
 solids.some(o=>Math.abs(x-o.x)<o.w&&Math.abs(z-o.z)<o.d)
 const tilt=steering()
 let intro=true,lastTime=performance.now(),angle=0
 const look=new T.Vector3(),help=document.getElementById('help')
 function drive(){
 intro=false
 document.body.classList.add('playing')
 help.textContent='WASD / ARROWS TO DRIVE · TAP A LANDMARK · SPACE TO BRAKE'
 }
 // Navigation only reads the rider position. Steering always comes from the player.
 const guide=document.getElementById('guide')
 const arrow=document.getElementById('bearing')
 const remaining=document.getElementById('remaining')
 let destination=-1, path=[], origin=null, steer=0
 function pin(i,name){
   destination=i
   origin=null
   path=[]
   guide.hidden=i<0
   if(i>=0){
     document.getElementById('goal').textContent=name
     drive()
   }
 }
 document.getElementById('cancel').onclick=()=>pin(-1)
 function directions(pos,ctx){
   if(destination<0)return
   if(near===destination){pin(-1);return}
   if(!origin || Math.hypot(origin.x-pos.x,origin.z-pos.z)>1){
     origin={x:pos.x,z:pos.z}
     path=route([pos.x,pos.z],points[destination],blocked)
   }
   if(!path.length){remaining.textContent='Move toward a street';arrow.hidden=true;return}
   arrow.hidden=false
   const [x,z]=path[0]
   arrow.style.transform='rotate('+(Math.atan2(z-pos.z,x-pos.x)-heading)+'rad)'
   let a=pos.x,b=pos.z,total=0
   ctx.beginPath()
   ctx.moveTo(a+90,b+70)
   for(const [u,v] of path){
     total+=Math.hypot(u-a,v-b)
     ctx.lineTo(u+90,v+70)
     a=u;b=v
   }
   ctx.strokeStyle='#fff2c7'
   ctx.lineWidth=2
   ctx.stroke()
   remaining.textContent=Math.round(total)+' m'
 }
 function frame(now){
 requestAnimationFrame(frame)
 const dt=Math.min((now-lastTime)/1000,.08)
 lastTime=now
 if(document.hidden)return
 if(keys.size&&!paused&&intro)drive()
 let turn=0
 const pos=bike.position
 if(!paused){
 const gas=Number(keys.has('w'))-Number(keys.has('s'))
 speed=T.MathUtils.damp(speed,keys.has('brake')?0:gas*[13,16,19][ride],keys.has('brake')?12:4,dt)
 turn=Number(keys.has('d'))-Number(keys.has('a')) || (Math.abs(speed)>.1 ? tilt.read() : 0)
 steer=T.MathUtils.damp(steer,turn,turn?12:20,dt)
 turn=steer
 if(Math.abs(speed)<.05&&!gas)speed=0
 heading+=turn*dt*1.8*(speed<-.1?-1:1)
 const nx=pos.x+Math.cos(heading)*speed*dt,nz=pos.z+Math.sin(heading)*speed*dt
 if(!blocked(nx,nz))pos.set(nx,0,nz)
 else speed=0
 }
 pos.y=Math.abs(pos.z+24)<13?.35:0
 bike.rotation.y=-heading
 rider.rotation.x=T.MathUtils.damp(rider.rotation.x,turn*speed*.016,7,dt)
 rider.position.y=reduced?0:Math.sin(now*.009)*Math.abs(speed)*.0016
 wheels.forEach(w=>w.rotation.z-=speed*dt/.4)
 rideWheels[0].forEach(w=>w.rotation.z-=speed*dt/.39)
 hover.position.y=reduced?0:Math.sin(now*.006)*.12
 hoverGlow.forEach((j,k)=>j.scale.setScalar(1+Math.sin(now*.014+k)*.12))
 if(!drag)orbit=T.MathUtils.damp(orbit,0,2,dt)
 const mobile=innerWidth<700
 if(focus>=0){
   const [x,z]=points[focus]
   const stacked=innerWidth<=760 && innerHeight>540
   const range=stacked?14:innerWidth<960?10:8
   const spin=reduced?0:Math.sin(now*.0004)*.09
   const view=[2.58,3.14,-.1,-.35,2.96,-.24][focus]+spin
   camera.position.set(x+range*Math.cos(view),4.6,z+range*Math.sin(view))
   camera.lookAt(x,3.22,z)
   camera.setViewOffset(innerWidth,innerHeight,stacked?0:Math.min(265,innerWidth*.245),stacked?innerHeight*.314:0,innerWidth,innerHeight)
 }else{
 const targetAngle=intro?-.74:heading+orbit
 angle+=Math.atan2(Math.sin(targetAngle-angle),Math.cos(targetAngle-angle))*(reduced?1:1-Math.exp(-6*dt))
 const distance=intro?10:7.4
 const target=new T.Vector3(pos.x-Math.cos(angle)*distance,intro?3.6:3.9,pos.z-Math.sin(angle)*distance)
 if(intro)target.set(mobile?-76:-74,4,mobile?5:4)
 else {
   for(let t=.12;t<1;t+=.05){
     const x=pos.x+(target.x-pos.x)*t,z=pos.z+(target.z-pos.z)*t
     if(solids.some(o=>Math.abs(x-o.x)<o.w-.35&&Math.abs(z-o.z)<o.d-.35)){
       target.set(x,4.6,z)
       break
     }
   }
 }
 const blend=reduced?1:1-Math.exp(-5*dt)
 camera.position.lerp(target,blend)
 look.lerp(intro?new T.Vector3(-62,mobile?4.7:3.2,mobile?-2:-7):new T.Vector3(pos.x+Math.cos(angle)*3,1.8,pos.z+Math.sin(angle)*3),blend)
 camera.lookAt(look)
 }
 let n=points.findIndex(([x,z])=>Math.hypot(pos.x-x,pos.z-z)<6)
 if(n!==near){
 near=n
 if(n>=0)discover(n)
 onNearby(n)
 document.getElementById('discoveries').textContent=visited.size+' / 6 found'
 }
 airship.position.set(Math.sin(now*.000025)*60,36,-57)
 host.dataset.position=JSON.stringify({x:pos.x,z:pos.z})
 document.getElementById('speed').textContent=Math.round(Math.abs(speed)*3.6)+' km/h'
 const ctx=document.getElementById('map').getContext('2d')
 ctx.fillStyle='#262137';ctx.fillRect(0,0,180,140)
 ctx.fillStyle='#48648a';ctx.fillRect(0,36,180,20)
 ctx.fillStyle='#62586c'
 for(const z of [-44,0,36])ctx.fillRect(0,z+67,180,6)
 for(const x of [-55,0,55])ctx.fillRect(x+87,23,6,90)
 directions(pos,ctx)
 points.forEach(([x,z],i)=>{
 ctx.fillStyle=visited.has(i)?'#94e6ce':'#ffc58a';ctx.beginPath();ctx.arc(x+90,z+70,7,0,7);ctx.fill()
 ctx.fillStyle='#271931';ctx.textAlign='center';ctx.font='bold 10px Arial';ctx.fillText(i+1,x+90,z+73)
 })
 ctx.save();ctx.translate(pos.x+90,pos.z+70);ctx.rotate(heading);ctx.fillStyle='white';ctx.beginPath();ctx.moveTo(7,0);ctx.lineTo(-4,4);ctx.lineTo(-4,-4);ctx.fill();ctx.restore()
 audio.update(Math.abs(speed),pos.z,keys.has('brake'),paused||intro)
 updateGallery(now,camera,pos,focus,stage,intro,reduced)
 animateWorld(now,reduced)
 renderer.render(scene,camera)
 }
 camera.position.set(innerWidth<700?-76:-74,4,innerWidth<700?5:4);look.set(-62,innerWidth<700?4.7:3.2,innerWidth<700?-2:-7)
 requestAnimationFrame(frame)
 addEventListener('resize',()=>{renderer.setSize(innerWidth,innerHeight);camera.aspect=innerWidth/innerHeight;camera.updateProjectionMatrix()})
 return {drive,pin,exhibit,discover,stage(kind){stage=kind},enableTilt:tilt.enable,pick(x,z,open){const i=points.findIndex(([a,b])=>Math.hypot(a+90-x,b+70-z)<10);if(i>=0)open(i)},
 pause(v){steer=0;paused=v;clear();speed=0},
 reset(){pin(-1);steer=0;tilt.stop();intro=true;document.body.classList.remove('playing');help.textContent='RIVERSIDE　 /　 INTERACTIVE PORTFOLIO';bike.position.set(-65,0,0);heading=orbit=speed=0;clear()}}
}
