import * as T from 'three';
export function dressWorld(scene,points){
 const sky=new T.Mesh(new T.SphereGeometry(240,32,16),new T.ShaderMaterial({side:T.BackSide,depthWrite:false,uniforms:{},vertexShader:'varying vec3 v; void main(){v=position;gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);}',fragmentShader:'varying vec3 v;void main(){float h=normalize(v).y;vec3 c=mix(vec3(.94,.69,.53),vec3(.25,.37,.55),smoothstep(-.1,.8,h));float s=pow(max(dot(normalize(v),normalize(vec3(.7,.18,-.6))),0.),700.);gl_FragColor=vec4(c+vec3(1.,.7,.35)*s,1.);}'}));scene.add(sky);
 const material=c=>new T.MeshStandardMaterial({color:c,roughness:.7});
 const bronze=material('#a77c56'),ivory=material('#ecd8b5'),blue=material('#526e7d');
 function mesh(g,m,x,y,z,parent=scene){const o=new T.Mesh(g,m);o.position.set(x,y,z);o.castShadow=true;o.receiveShadow=true;parent.add(o);return o;}
 function beam(a,b,r,m,p){const av=new T.Vector3(...a),bv=new T.Vector3(...b),v=bv.clone().sub(av);const o=mesh(new T.CylinderGeometry(r,r,v.length(),8),m,...av.add(bv).multiplyScalar(.5).toArray(),p);o.quaternion.setFromUnitVectors(new T.Vector3(0,1,0),v.normalize());}
 // A skyline observatory gives a navigable point of orientation across the river.
 const tower=new T.Group();tower.position.set(18,0,-65);scene.add(tower);
 for(const x of [-1,1])for(const z of [-1,1]){beam([x*5,0,z*5],[x,25,z],.25,bronze,tower);for(let y=0;y<20;y+=5){const w=5-y*.16,nw=5-(y+5)*.16;beam([x*w,y,z*w],[-x*nw,y+5,z*nw],.09,bronze,tower);}}
 for(const [y,r]of [[8,4],[18,2.5],[25,2]])mesh(new T.CylinderGeometry(r,r,.4,4),ivory,0,y,0,tower).rotation.y=Math.PI/4;
 beam([0,25,0],[0,32,0],.12,bronze,tower);
 const orb=mesh(new T.SphereGeometry(1,20,12),ivory,0,26,0,tower);
 // Sculptural destination symbols are distinct rather than identical generic rings.
 const sculptures=[];
 points.forEach(([x,z],i)=>{const group=new T.Group();group.position.set(x,1.4,z);scene.add(group);sculptures.push(group);const m=material(['#e5b46f','#81abb0','#b8aad0','#de9c84','#a9b98b','#d8bb8b'][i]);
 if(i===0){mesh(new T.TorusGeometry(1.3,.16,12,40),m,0,2,0,group);mesh(new T.OctahedronGeometry(.45),ivory,0,2,0,group);}
 if(i===1)for(let n=0;n<3;n++){const a=n*Math.PI*2/3;mesh(new T.SphereGeometry(.35,16,12),m,Math.cos(a)*1.2,2+Math.sin(a)*1.2,0,group);beam([0,2,0],[Math.cos(a)*1.2,2+Math.sin(a)*1.2,0],.07,ivory,group);}
 if(i===2){for(let n=0;n<3;n++)mesh(new T.TorusGeometry(1+n*.2,.07,8,40),m,0,2,0,group).rotation.x=n*Math.PI/3;}
 if(i===3)for(let n=-3;n<=3;n++)mesh(new T.BoxGeometry(.15,1.8-Math.abs(n)*.4,.15),m,n*.35,2,0,group);
 if(i===4){const cube=mesh(new T.BoxGeometry(1.6,1.6,1.6),m,0,2,0,group);cube.material=new T.MeshStandardMaterial({color:'#a9b98b',wireframe:true});mesh(new T.OctahedronGeometry(.5),ivory,0,2,0,group);}
 if(i===5)for(let n=0;n<5;n++){const a=n*2.4;mesh(new T.SphereGeometry(.2,12,8),m,Math.cos(a),1+n*.4,Math.sin(a),group);}
 });
 const boats=[];for(const x of [-74,-28,28,74]){const boat=new T.Group();boat.position.set(x,.3,-24);scene.add(boat);boats.push(boat);const hull=mesh(new T.SphereGeometry(1,16,8),blue,0,0,0,boat);hull.scale.set(3,.6,1);mesh(new T.BoxGeometry(2,.8,1.2),ivory,0,.6,0,boat);beam([0,1,0],[0,4,0],.05,bronze,boat);const sail=mesh(new T.ConeGeometry(1.2,2.4,3),ivory,.4,2.6,0,boat);sail.scale.z=.06;}
 const birds=[];for(let i=0;i<9;i++){const b=new T.Group();scene.add(b);beam([- .6,0,0],[0,-.15,0],.035,blue,b);beam([0,-.15,0],[.6,0,0],.035,blue,b);birds.push(b);}
 return (time,reduced)=>{sculptures.forEach((g,i)=>{g.rotation.y=reduced?0:time*.00025;});boats.forEach((b,i)=>{b.position.y=.35+(reduced?0:Math.sin(time*.001+i)*.08);});birds.forEach((b,i)=>{const a=time*.00006+i*.65;b.position.set(Math.cos(a)*42,18+i*.5,Math.sin(a)*25-20);b.rotation.y=-a;});};
}
