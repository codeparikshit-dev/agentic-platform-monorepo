import {dressWorld} from './dress-world.js';
import * as T from 'three';
export function createWorld(host, onNearby) {
 const scene=new T.Scene();scene.background=new T.Color('#d9a69a');scene.fog=new T.Fog('#d9a69a',65,180);
 const renderer=new T.WebGLRenderer({antialias:true});renderer.setPixelRatio(Math.min(devicePixelRatio,1.5));renderer.setSize(innerWidth,innerHeight);renderer.shadowMap.enabled=true;renderer.shadowMap.type=T.PCFSoftShadowMap;renderer.toneMapping=T.ACESFilmicToneMapping;renderer.toneMappingExposure=1.25;host.appendChild(renderer.domElement);
 const camera=new T.PerspectiveCamera(55,innerWidth/innerHeight,.1,350);
 scene.add(new T.HemisphereLight('#ffe0bf','#726e88',2));const sun=new T.DirectionalLight('#ffd0a0',3);sun.position.set(-30,55,20);sun.castShadow=true;sun.shadow.mapSize.set(2048,2048);Object.assign(sun.shadow.camera,{left:-90,right:90,top:90,bottom:-90,far:180});sun.shadow.normalBias=.06;sun.shadow.bias=-.0005;scene.add(sun);
 const mats=new Map();function mat(c){if(!mats.has(c))mats.set(c,new T.MeshStandardMaterial({color:c,roughness:.85}));return mats.get(c);}
 const solids=[];
 function mesh(g,c,x,y,z,parent=scene){const m=new T.Mesh(g,mat(c));m.position.set(x,y,z);m.castShadow=true;m.receiveShadow=true;parent.add(m);return m;}
 const box=(w,h,d,c,x,y,z,p)=>mesh(new T.BoxGeometry(w,h,d),c,x,y,z,p);
 const cyl=(r,h,c,x,y,z,p)=>mesh(new T.CylinderGeometry(r,r,h,12),c,x,y,z,p);
 const ball=(r,c,x,y,z,p)=>mesh(new T.SphereGeometry(r,12,10),c,x,y,z,p);
 function label(text,x,y,z,size=5){const c=document.createElement('canvas');c.width=1024;c.height=128;const ctx=c.getContext('2d');ctx.fillStyle='#fff1dc';ctx.font='600 48px Arial';ctx.textAlign='center';ctx.fillText(text,512,80);const sp=new T.Sprite(new T.SpriteMaterial({map:new T.CanvasTexture(c),depthWrite:false}));sp.position.set(x,y,z);sp.scale.set(size,size/8,1);scene.add(sp);return sp;}
 box(190,.3,160,'#c7b19b',0,-.2,0);
 // Two banks, a river and three traversable bridges.
 const water=mesh(new T.PlaneGeometry(190,18),'#729eaa',0,.02,-24);water.rotation.x=-Math.PI/2;water.material= new T.MeshStandardMaterial({color:'#729eaa',metalness:.45,roughness:.25});
 for(let i=0;i<80;i++){const ripple=box(1+i%4,.015,.06,'#b2c6bf',-90+i*2.3,.06,-31+i%14);ripple.castShadow=false;}
 for(const z of [-35,-13])box(185,.35,1,'#dccbb6',0,.1,z);
 for(const x of [-55,0,55]){box(12,.5,26,'#bfa992',x,.1,-24);for(const side of [-1,1]){box(.35,1,26,'#ddc6ab',x+side*5.7,.65,-24);for(let z=-36;z<-11;z+=3)cyl(.25,1.4,'#bba58e',x+side*5.7,1,z);}}
 for(const z of [-44,0,36]){box(184,.04,10,'#aa9791',0,.01,z);for(let x=-86;x<90;x+=6)box(2,.015,.1,'#e4ccab',x,.05,z);}
 for(const x of [-55,0,55])box(10,.04,65,'#aa9791',x,.02,16);
 const colors=['#b88679','#d2a28a','#b9aaa0','#d5b89a','#a9a1a0'];
 function building(x,z,w,h,d,i){solids.push({x,z,w:w/2+.7,d:d/2+.7});box(w,h,d,colors[i%5],x,h/2,z);box(w+.4,.4,d+.4,'#ead4b7',x,h,z);const roof=mesh(new T.ConeGeometry(w*.78,2.8,4),'#726b78',x,h+1.5,z);roof.rotation.y=Math.PI/4;roof.scale.z=d/w;
 for(const side of [-1,1]){for(let y=2.4;y<h-1;y+=2.7){box(w+.15,.12,.18,'#e0c5ab',x,y-1.1,z+side*d/2);for(let k=-w/2+1;k<w/2;k+=1.8){box(.8,1.35,.08,'#515b68',x+k,y,z+side*(d/2+.06));box(.92,.12,.25,'#e9ceb1',x+k,y-.7,z+side*(d/2+.15));box(.04,1.3,.12,'#c3ad94',x+k,y,z+side*(d/2+.12));}}}
 box(1.2,2,.1,'#655f61',x,1,z+d/2+.1);const awning=box(w*.65,.14,1.3,i%2?'#886c6e':'#536f70',x,2.6,z+d/2+.5);awning.rotation.x=.12;}
 let bi=0;for(const z of [-58,14,51])for(let x=-80;x<=80;x+=13){if(Math.abs(x)<10||Math.abs(x-55)<10||Math.abs(x+55)<10)continue;building(x,z,9,8+(bi%4)*2.2,8,bi++);}
 function tree(x,z){cyl(.22,2.8,'#75665b',x,1.4,z);for(const [dx,dy,dz,r]of [[0,3.5,0,1.7],[-.8,3,.3,1],[.8,3.2,-.3,1.1]])ball(r,'#80917b',x+dx,dy,z+dz);}
 for(let x=-85;x<90;x+=9){tree(x,-9);tree(x,30);}
 for(let x=-85;x<90;x+=12){cyl(.08,4,'#615c60',x,2,6);box(.7,.12,.7,'#615c60',x,4.5,6);box(.45,.6,.45,'#ffe2ac',x,4.1,6);box(2,.18,.65,'#8e7567',x, .7,8);for(const dx of [-.8,.8])box(.15,.65,.4,'#625c5c',x+dx,.35,8);}
 // Landmark clock tower, fountain and slow-moving airship.
 cyl(3,2,'#bda890',24,1,23);cyl(2.5,.2,'#8cb5b4',24,2.05,23);cyl(.45,2.5,'#d8c6ab',24,2.7,23);ball(.6,'#c5d6cc',24,4.2,23);
 box(6,20,6,'#c9ad95',-24,10,-60);box(7,.7,7,'#e4c8a4',-24,20,-60);mesh(new T.ConeGeometry(5,7,4),'#6f7280',-24,24,-60).rotation.y=Math.PI/4;
 const clock=mesh(new T.CircleGeometry(1.8,32),'#f6dfb8',-24,17,-56.95);box(.12,1.2,.1,'#5b5960',-24,17.4,-56.8);box(1,.1,.1,'#5b5960',-23.6,17,-56.8);
 const airship=new T.Group();scene.add(airship);const hull=ball(3,'#ead9b8',0,0,0,airship);hull.scale.set(3,1,1);box(3,.7,1,'#8a6f61',0,-3,0,airship);
 const points=[[-55,0],[-24,29],[24,23],[55,-44],[0,-44],[68,36]];
 points.forEach(([x,z],i)=>{cyl(1.1,.12,'#e5cc97',x,.15,z);label(['01  BILLING','02  AGENTS','03  INFERENCE','04  VOICE','05  QA LAB','06  SPATIAL'][i],x,4,z,8);});
 const animateWorld=dressWorld(scene,points);
 const visited=new Set();
 const bike=new T.Group();bike.position.set(-65,0,0);scene.add(bike);const wheels=[];
 for(const x of [-.85,.85]){const w=mesh(new T.TorusGeometry(.4,.12,10,24),'#383c43',x,.5,0,bike);wheels.push(w);cyl(.18,.16,'#c9c3b6',x,.5,0,bike).rotation.x=Math.PI/2;}
 const body=box(1.6,.4,.55,'#e2bb6e',0,1,0,bike);ball(.42,'#e2bb6e',-.6,.85,0,bike);box(.75,.18,.58,'#6c5b55',-.4,1.3,0,bike);box(.15,1,.18,'#d3ba8b',.75,1.45,0,bike);box(.15,.1,.9,'#504f52',.8,1.95,0,bike);ball(.15,'#fff0c6',.88,1.7,0,bike);
 const rider=new T.Group();bike.add(rider);const torso=box(.55,.75,.45,'#425c66',-.25,1.92,0,rider);torso.rotation.z=-.13;ball(.28,'#d2a384',-.15,2.55,0,rider);const helmet=ball(.31,'#d6b17a',-.15,2.67,0,rider);helmet.scale.y=.8;
 function limb(ax,ay,az,bx,by,bz,c,r=.1){const a=new T.Vector3(ax,ay,az),b=new T.Vector3(bx,by,bz),v=b.clone().sub(a);const m=mesh(new T.CylinderGeometry(r,r,v.length(),10),c,...a.clone().add(b).multiplyScalar(.5).toArray(),rider);m.quaternion.setFromUnitVectors(new T.Vector3(0,1,0),v.normalize());}
 for(const side of [-1,1]){limb(-.1,2.15,side*.23,.75,1.95,side*.35,'#425c66');limb(-.4,1.5,side*.2,.15,1.05,side*.32,'#5b5964',.13);limb(.15,1.05,side*.32,-.15,.7,side*.32,'#5b5964',.11);box(.4,.15,.23,'#4c4848',-.05,.65,side*.32,rider);}
 const keys=new Set();let heading=0,speed=0,near=-1,paused=false,orbit=0;
 const aliases={ArrowUp:'w',ArrowDown:'s',ArrowLeft:'a',ArrowRight:'d',' ':'brake'};
 const clear=()=>keys.clear();window.addEventListener('blur',clear);
 document.addEventListener('keydown',e=>{if(e.target.closest('dialog'))return;const k=aliases[e.key]||e.key.toLowerCase();if(['w','s','a','d','brake'].includes(k)){e.preventDefault();keys.add(k);}});document.addEventListener('keyup',e=>keys.delete(aliases[e.key]||e.key.toLowerCase()));
 for(const b of document.querySelectorAll('[data-k]')){b.onpointerdown=e=>{b.setPointerCapture(e.pointerId);keys.add(b.dataset.k);};for(const t of ['pointerup','pointercancel','lostpointercapture'])b.addEventListener(t,()=>keys.delete(b.dataset.k));}
 let drag=false,last=0;renderer.domElement.onpointerdown=e=>{drag=true;last=e.clientX;renderer.domElement.setPointerCapture(e.pointerId);};renderer.domElement.onpointermove=e=>{if(drag){orbit-=(e.clientX-last)*.006;last=e.clientX;}};renderer.domElement.onpointerup=()=>drag=false;
 const look=new T.Vector3();let lastTime=performance.now();const reduced=matchMedia('(prefers-reduced-motion:reduce)').matches;
 function frame(now){requestAnimationFrame(frame);const dt=Math.min((now-lastTime)/1000,.04);lastTime=now;if(document.hidden)return;
 const throttle=paused?0:(keys.has('w')?1:0)-(keys.has('s')?1:0);speed=T.MathUtils.damp(speed,keys.has('brake')?0:throttle*11,keys.has('brake')?12:3,dt);const turn=paused?0:(keys.has('d')?1:0)-(keys.has('a')?1:0);heading+=turn*dt*1.5*Math.min(1,Math.abs(speed)/2)*Math.sign(speed||1);
 const nx=bike.position.x+Math.cos(heading)*speed*dt,nz=bike.position.z+Math.sin(heading)*speed*dt;
 const river=nz>-34&&nz<-14&&![-55,0,55].some(x=>Math.abs(nx-x)<5);
 if(Math.abs(nx)<90&&nz>-70&&nz<65&&!river&&!solids.some(o=>Math.abs(nx-o.x)<o.w&&Math.abs(nz-o.z)<o.d))bike.position.set(nx,0,nz);else speed=0;
 bike.rotation.y=-heading;body.rotation.x=T.MathUtils.damp(body.rotation.x,turn*speed*.012,6,dt);rider.rotation.x=body.rotation.x;wheels.forEach(w=>w.rotation.z-=speed*dt/.4);
 if(!drag)orbit=T.MathUtils.damp(orbit,0,1,dt);document.querySelector('.welcome').classList.toggle('away',Math.hypot(bike.position.x+65,bike.position.z)>4);const angle=heading+orbit;const target=new T.Vector3(bike.position.x-Math.cos(angle)*8,4.7,bike.position.z-Math.sin(angle)*8);camera.position.lerp(target,reduced?1:1-Math.exp(-6*dt));look.set(bike.position.x+Math.cos(heading)*3,1.5,bike.position.z+Math.sin(heading)*3);camera.lookAt(look);
 let n=-1;points.forEach(([x,z],i)=>{if(Math.hypot(nx-x,nz-z)<6)n=i;});if(n!==near){near=n;onNearby(n);if(n>=0)visited.add(n);document.getElementById('discoveries').textContent=visited.size+' / 6 places discovered';}
 airship.position.set(Math.sin(now*.000025)*60,36,-57);water.material.color.setHSL(.53,.2,.52+Math.sin(now*.0003)*.025);
 host.dataset.position=JSON.stringify({x:bike.position.x,z:bike.position.z});document.getElementById('speed').textContent=Math.round(Math.abs(speed)*3.6)+' km/h';
 const map=document.getElementById('map');const ctx=map.getContext('2d');ctx.fillStyle='#203039';ctx.fillRect(0,0,180,140);ctx.fillStyle='#6897a1';ctx.fillRect(0,36,180,18);ctx.strokeStyle='#b49d84';for(const z of [-44,0,36]){ctx.beginPath();ctx.moveTo(0,z+70);ctx.lineTo(180,z+70);ctx.stroke();}points.forEach(([x,z],i)=>{ctx.fillStyle=i===near?'#fff':'#e5bc76';ctx.beginPath();ctx.arc(x+90,z+70,3,0,7);ctx.fill();});ctx.fillStyle='#fff';ctx.beginPath();ctx.arc(bike.position.x+90,bike.position.z+70,3,0,7);ctx.fill();
 animateWorld(now,reduced);renderer.render(scene,camera);}
 camera.position.set(-73,5,0);requestAnimationFrame(frame);
 addEventListener('resize',()=>{renderer.setSize(innerWidth,innerHeight);camera.aspect=innerWidth/innerHeight;camera.updateProjectionMatrix();});
 return {pause(v){paused=v;clear();speed=0;},reset(){bike.position.set(-65,0,0);heading=0;speed=0;}};
}
