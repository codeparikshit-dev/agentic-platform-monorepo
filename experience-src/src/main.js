import * as THREE from 'three';

const projects = [
  {name:'Billing Action Gateway', kind:'TRANSACTIONAL SAFETY', district:'THE RECEIPT DISTRICT', description:'A credit can succeed even when its receipt disappears. The gateway recovers the original result.', metric:'32 sessions · one provider credit', case:'billing.html', source:'01-mcp-billing-gateway', color:0xf5b781},
  {name:'Multi-Agent Revenue Engine', kind:'HUMAN-GOVERNED AGENTS', district:'THE APPROVAL QUARTER', description:'Three bounded roles draft the path. A human approves the exact action before billing moves.', metric:'3 model calls · 0 on replay', case:'revenue.html', source:'02-revenue-ops-engine', color:0xe8c4a0},
  {name:'LLM Eval & Routing Proxy', kind:'INFERENCE CONTROL', district:'THE MODEL EXCHANGE', description:'Route local inference through measured policy, redaction and schema checks.', metric:'10/10 JSON schema prompts valid', case:'proxy.html', source:'03-llm-eval-proxy', color:0xaac6d7},
  {name:'Voice & Messaging Triage', kind:'HUMAN HANDOFF', district:'THE SIGNAL STATION', description:'Speech enters a private pipeline, resolves a CRM entity and hands off with a local voice reply.', metric:'Audio → CRM → audio ARM demo', case:'triage.html', source:'04-voice-triage-copilot', color:0xd2b6d5},
  {name:'Sandboxed QA Agent', kind:'ISOLATED EXECUTION', district:'THE TEST YARD', description:'A public repository is tested inside a disposable container with network and resource limits.', metric:'Disposable public-repo QA run', case:'qa.html', source:'05-sandbox-qa-agent', color:0xb9d2ba},
  {name:'Spatial Cloud Brain', kind:'DISTRIBUTED STATE', district:'THE MEMORY COMMONS', description:'Multiple clients sync device events and cursors without silently losing a revision.', metric:'40 events · two-client ARM sync', case:'spatial.html', source:'06-spatial-cloud-brain', color:0xd8c9a2},
];

const $ = (id) => document.getElementById(id);
let selected = 0;
let reduced = matchMedia('(prefers-reduced-motion: reduce)').matches;
const sourceBase = 'https://github.com/codeparikshit-dev/agentic-platform-monorepo/tree/main/packages/';
function show(index, focus = false) {
  selected = Math.max(0, Math.min(projects.length - 1, index));
  const p = projects[selected];
  $('station-index').textContent = `${String(selected + 1).padStart(2, '0')} / 06`;
  $('station-kind').textContent = p.kind;
  $('station-description').textContent = p.description;
  $('station-metric').textContent = p.metric;
  $('location-label').textContent = p.district;
  $('counter').textContent = `${String(selected + 1).padStart(2, '0')} / 06`;
  $('progress-bar').firstElementChild.style.width = `${(selected + 1) / 6 * 100}%`;
  $('project-title').textContent = p.name;
  $('case-link').href = `../${p.case}`;
  $('code-link').href = `${sourceBase}${p.source}`;
  $('previous').disabled = selected === 0;
  $('next').disabled = selected === projects.length - 1;
  if (focus) $('project-title').focus({preventScroll:true});
}
$('previous').addEventListener('click', () => show(selected - 1, true));
$('next').addEventListener('click', () => show(selected + 1, true));
document.addEventListener('keydown', (event) => {
  if (event.key === 'ArrowRight' || event.key === 'ArrowDown') { event.preventDefault(); show(selected + 1, true); }
  if (event.key === 'ArrowLeft' || event.key === 'ArrowUp') { event.preventDefault(); show(selected - 1, true); }
});
let lastWheel = 0;
window.addEventListener('wheel', (event) => {
  if (Math.abs(event.deltaY) < 8 || Date.now() - lastWheel < 500) return;
  lastWheel = Date.now(); show(selected + Math.sign(event.deltaY));
}, {passive:true});
let touchX = 0;
window.addEventListener('touchstart', event => { touchX = event.changedTouches[0].screenX; }, {passive:true});
window.addEventListener('touchend', event => {
  const distance = touchX - event.changedTouches[0].screenX;
  if (Math.abs(distance) > 55) show(selected + Math.sign(distance));
}, {passive:true});
show(0);

const container = $('scene');
try {
  const scene = new THREE.Scene();
  scene.background = new THREE.Color(0x91a5b8);
  scene.fog = new THREE.FogExp2(0xa3a9b2, 0.012);
  const camera = new THREE.PerspectiveCamera(45, 1, 0.1, 450);
  const renderer = new THREE.WebGLRenderer({antialias:true, powerPreference:'low-power'});
  renderer.setPixelRatio(Math.min(devicePixelRatio, 1.6));
  renderer.outputColorSpace = THREE.SRGBColorSpace;
  renderer.toneMapping = THREE.ACESFilmicToneMapping;
  renderer.toneMappingExposure = 1.7;
  container.appendChild(renderer.domElement);
  scene.add(new THREE.HemisphereLight(0xffd9b3, 0x536f87, 2.7));
  const sun = new THREE.DirectionalLight(0xffd9b4, 2.4);
  sun.position.set(-40, 65, 30); scene.add(sun);

  const mat = (color, roughness=1) => new THREE.MeshStandardMaterial({color, roughness});
  const groundMat = mat(0x8d9aa1), roadMat = mat(0x3c5668), lineMat = mat(0xd9cfb4);
  const ground = new THREE.Mesh(new THREE.PlaneGeometry(240, 130), groundMat);
  ground.rotation.x = -Math.PI / 2; ground.position.y = -0.05; scene.add(ground);
  function box(w,h,d,color,x,y,z,parent=scene) {
    const mesh = new THREE.Mesh(new THREE.BoxGeometry(w,h,d), typeof color === 'number' ? mat(color) : color);
    mesh.position.set(x,y,z); parent.add(mesh); return mesh;
  }
  box(170,.14,10,roadMat,0,.04,0);
  for(let x=-80;x<85;x+=5) box(2,.015,.07,lineMat,x,.13,0);
  for(let x=-80;x<85;x+=12) {
    box(.5,.14,10.8,0xc3b8aa,x,.15,0);
  }
  const palette = [0xb3b7b7,0xc8aaa5,0xe2b6a0,0x8aa8ad,0xb9b5af,0x8d9fae];
  const dark = mat(0x536a78), windowMat = mat(0xf1dbc3);
  function building(x,z,w,h,d,color) {
    box(w,h,d,color,x,h/2,z);
    box(w+.4,.25,d+.35,0x6e7781,x,h+.12,z);
    // Facade geometry is repeated in a small grid, with no texture downloads.
    const rows = Math.min(5, Math.floor(h/2.1));
    for(let row=0;row<rows;row++) for(let col=0;col<Math.max(1,Math.floor(w/2));col++) {
      const wx=x-w/2+1.1+col*2;
      box(.62,.9,.035,(row+col)%3===0 ? windowMat : dark,wx,1.65+row*2,z+d/2+.025);
    }
  }
  for(let i=0;i<42;i++) {
    const x=-84+i*4.1;
    const h=5+(i*17%9);
    building(x,-12-(i%3)*3,3.45,h,5.5,palette[i%palette.length]);
  }
  function tree(x,z) {
    box(.23,2,.23,0x705b55,x,1,z);
    const crown = new THREE.Mesh(new THREE.ConeGeometry(1,2.7,6),mat(0x517c70));
    crown.position.set(x,3,z); scene.add(crown);
  }
  for(let i=0;i<31;i++){tree(-78+i*5.1,-5.7);if(i%2===0)tree(-78+i*5.1,6.4);}
  function sign(x,number,color) {
    const group=new THREE.Group();group.position.set(x,0,-5.4);scene.add(group);
    box(.2,4,.2,0x536478,0,2,0,group);
    const panel=box(2.4,1.2,.18,0x1e3349,0,4.2,0,group);
    const ring=new THREE.Mesh(new THREE.TorusGeometry(.42,.11,8,24),mat(color));
    ring.position.set(0,4.2,.16);group.add(ring);
    const core=new THREE.Mesh(new THREE.SphereGeometry(.16,12,8),mat(0xffe8b9));core.position.set(0,4.2,.19);group.add(core);
    panel.userData.station=number;
  }
  projects.forEach((p,i)=>sign(-54+i*21.6,i,p.color));
  // A small original electric courier bike marks the active station.
  const bike=new THREE.Group();bike.position.x=-56;scene.add(bike);
  const wheelMat=mat(0x1c2c3b), hubMat=mat(0xd5b27d,.45);
  for(const xx of [-.8,.8]) {
    const wheel=new THREE.Mesh(new THREE.TorusGeometry(.4,.14,9,18),wheelMat);
    wheel.rotation.y=Math.PI/2;wheel.position.set(xx,.55,0);bike.add(wheel);
    const hub=new THREE.Mesh(new THREE.CylinderGeometry(.12,.12,.16,12),hubMat);
    hub.rotation.z=Math.PI/2;hub.position.set(xx,.55,0);bike.add(hub);
  }
  box(1.75,.28,.58,0xe7b983,0,1.12,0,bike);
  box(.8,.2,.65,0x33485b,-.45,1.38,0,bike);
  box(.1,1,.1,hubMat,.72,1.85,0,bike);
  box(.7,.08,.12,0x283f53,.72,2.3,0,bike);
  const helmet=new THREE.Mesh(new THREE.SphereGeometry(.38,12,8),mat(0xf2cf9f));helmet.position.set(-.34,2.75,0);bike.add(helmet);
  box(.6,.9,.45,0x315d71,-.36,1.95,0,bike);

  function resize(){const w=container.clientWidth,h=container.clientHeight;camera.aspect=w/h;camera.updateProjectionMatrix();renderer.setSize(w,h,false);}
  new ResizeObserver(resize).observe(container); resize();
  const camTarget=new THREE.Vector3();
  const clock=new THREE.Clock();
  let frame=0;
  function render(){
    frame=requestAnimationFrame(render);
    const x=-54+selected*21.6;
    const goal=new THREE.Vector3(x+13,12,22);
    const look=new THREE.Vector3(x,3,-4);
    const speed=reduced?1:.055;
    if(camera.position.lengthSq()===0){camera.position.copy(goal);camTarget.copy(look);}
    else {camera.position.lerp(goal,speed);camTarget.lerp(look,speed);}
    camera.lookAt(camTarget);
    bike.position.x += ((x-2)-bike.position.x)*(reduced?1:.06);
    bike.position.y = Math.sin(clock.elapsedTime*2.2)*.04;
    bike.rotation.y = -.08;
    renderer.render(scene,camera);
  }
  render();
  document.addEventListener('visibilitychange',()=>{if(document.hidden)cancelAnimationFrame(frame);else render();});
} catch(error) {
  container.classList.add('no-webgl');
  container.textContent='3D view unavailable. Use the project controls to explore every station.';
  console.warn('WebGL unavailable:',error);
}
