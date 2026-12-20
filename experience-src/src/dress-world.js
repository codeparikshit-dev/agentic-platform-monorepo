import * as T from 'three';
export function dressWorld(scene,points){
 const sky=new T.Mesh(new T.SphereGeometry(240,32,16),new T.ShaderMaterial({side:T.BackSide,depthWrite:false,uniforms:{},vertexShader:'varying vec3 v; void main(){v=position;gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);}',fragmentShader:`varying vec3 v;
 float hash(vec2 p){return fract(sin(dot(p,vec2(41.2,289.3)))*43758.54);}
 float noise(vec2 p){vec2 i=floor(p),u=fract(p);u=u*u*(3.-2.*u);return mix(mix(hash(i),hash(i+vec2(1,0)),u.x),mix(hash(i+vec2(0,1)),hash(i+1.),u.x),u.y);}
 void main(){
 vec3 d=normalize(v); float h=d.y;
 float r=distance(d,normalize(vec3(.82,.14,-.59)));
 vec3 c=mix(vec3(1.,.53,.41),vec3(.24,.21,.47),smoothstep(0.,.55,h));
 vec2 p=d.xz/max(.04,h+.08)*vec2(1.1,2.);
 float n=.55*noise(p)+.27*noise(p*2.3)+.13*noise(p*5.)+.05*noise(p*14.);
 c=mix(c,vec3(.47,.26,.47),smoothstep(.46,.73,n)*smoothstep(.015,.22,h));
 c+=vec3(1.,.62,.26)*exp(-5.*r)+vec3(1.,.95,.68)*(1.-smoothstep(.042,.045,r));
 gl_FragColor=vec4(c,1.);}`}));scene.add(sky);
 const material=c=>new T.MeshStandardMaterial({color:c,roughness:.7});
 const bronze=material('#a77c56'),ivory=material('#ecd8b5'),blue=material('#526e7d');
 function mesh(g,m,x,y,z,parent=scene){const o=new T.Mesh(g,m);o.position.set(x,y,z);o.castShadow=true;o.receiveShadow=true;parent.add(o);return o;}
 function beam(a,b,r,m,p){const av=new T.Vector3(...a),bv=new T.Vector3(...b),v=bv.clone().sub(av);const o=mesh(new T.CylinderGeometry(r,r,v.length(),8),m,...av.add(bv).multiplyScalar(.5).toArray(),p);o.quaternion.setFromUnitVectors(new T.Vector3(0,1,0),v.normalize());}
 // A skyline observatory gives a navigable point of orientation across the river.
 const tower=new T.Group();tower.position.set(-15,0,-54);scene.add(tower);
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
 const wheel=new T.Group();scene.add(wheel);wheel.position.set(14,13,-37);wheel.rotation.y=-.95
 for(const r of [11,11.4])mesh(new T.TorusGeometry(r,.1,6,64),bronze,0,0,0,wheel)
 for(let n=0;n<24;n++){const a=n*Math.PI/12,x=Math.cos(a)*11,y=Math.sin(a)*11;beam([0,0,0],[x,y,0],.045,bronze,wheel);mesh(new T.SphereGeometry(.52,8,6),ivory,x,y,0,wheel)}
 for(let i=-22;i<23;i++){const h=8+Math.sin(i*31)*6;mesh(new T.BoxGeometry(5,h,6),blue,i*5,h/2,-76)}
 const boats=[];for(const x of [-74,-28,28,74]){const boat=new T.Group();boat.position.set(x,.3,-24);scene.add(boat);boats.push(boat);const hull=mesh(new T.SphereGeometry(1,16,8),blue,0,0,0,boat);hull.scale.set(3,.6,1);mesh(new T.BoxGeometry(2,.8,1.2),ivory,0,.6,0,boat);beam([0,1,0],[0,4,0],.05,bronze,boat);const sail=mesh(new T.ConeGeometry(1.2,2.4,3),ivory,.4,2.6,0,boat);sail.scale.z=.06;}
 const birds=[];for(let i=0;i<9;i++){const b=new T.Group();scene.add(b);beam([- .6,0,0],[0,-.15,0],.035,blue,b);beam([0,-.15,0],[.6,0,0],.035,blue,b);birds.push(b);}
 return (time,reduced)=>{wheel.rotation.z=reduced?0:time*.00005;sculptures.forEach((g,i)=>{g.rotation.y=reduced?0:time*.00025;});boats.forEach((b,i)=>{b.position.y=.35+(reduced?0:Math.sin(time*.001+i)*.08);});birds.forEach((b,i)=>{const a=time*.00006+i*.65;b.position.set(Math.cos(a)*42,18+i*.5,Math.sin(a)*25-20);b.rotation.y=-a;});};
}
