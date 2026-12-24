import * as T from 'three';import {RoomEnvironment} from 'three/examples/jsm/environments/RoomEnvironment.js';import {U} from './models.js';
const W=960,H=720;const r=new T.WebGLRenderer({antialias:true,alpha:true,preserveDrawingBuffer:true});r.setSize(W,H);r.setClearColor(0,0);r.shadowMap.enabled=true;r.shadowMap.type=T.PCFSoftShadowMap;r.toneMapping=T.ACESFilmicToneMapping;r.toneMappingExposure=1.25;document.body.append(r.domElement);
const env=new T.PMREMGenerator(r).fromScene(new RoomEnvironment(),.04).texture;
const VIEW={air:[.75,1.5,1],ground:[1,.62,1.25],sea:[1.3,.78,.98]};
const AIR=new Set('uav asf sf nsf awacs bmb stf stb'.split(' ')),SEA=new Set('corv frig dest cru carr asub bsub'.split(' '));
window.keys=Object.keys(U);
window.TOP='ahel ashel uav asf sf nsf awacs bmb stf stb'.split(' ');
window.shot=(k,top)=>{const s=new T.Scene();s.environment=env;s.environmentIntensity=.55;const u=U[k]();const g=new T.Group();g.add(u);if(AIR.has(k)&&!top)g.rotation.x=.12;if(k.startsWith('m_'))g.rotation.z=.5;s.add(g);g.updateMatrixWorld(true);
 u.traverse(o=>{if(o.isMesh){o.castShadow=o.receiveShadow=true}});
 const v=new T.Vector3(...(top?[0,1,0]:k==='stb'?[.75,1.9,.32]:k==='bmb'||k==='awacs'||k==='uav'?[.95,1.6,.75]:AIR.has(k)?VIEW.air:SEA.has(k)?VIEW.sea:k==='ahel'||k==='ashel'?[.9,.8,1.25]:VIEW.ground)).normalize();const cam=new T.OrthographicCamera(-1,1,1,-1,.1,4000);const bb=new T.Box3().setFromObject(g),c=bb.getCenter(new T.Vector3()),R=bb.getSize(new T.Vector3()).length();cam.position.copy(c).addScaledVector(v,R*2);if(top)cam.up.set(0,0,-1);cam.lookAt(c);cam.updateMatrixWorld();
 let x0=1e9,x1=-1e9,y0=1e9,y1=-1e9;const p=new T.Vector3(),inv=cam.matrixWorldInverse.copy(cam.matrixWorld).invert();u.traverse(o=>{if(!o.isMesh)return;const a=o.geometry.attributes.position;for(let i=0;i<a.count;i++){p.fromBufferAttribute(a,i).applyMatrix4(o.matrixWorld).applyMatrix4(inv);x0=Math.min(x0,p.x);x1=Math.max(x1,p.x);y0=Math.min(y0,p.y);y1=Math.max(y1,p.y)}});
 const sc=Math.max((x1-x0)/W,(y1-y0)/H)*1.05,mx=(x0+x1)/2,my=(y0+y1)/2;Object.assign(cam,{left:mx-W/2*sc,right:mx+W/2*sc,top:my+H/2*sc,bottom:my-H/2*sc});cam.updateProjectionMatrix();
 const sun=new T.DirectionalLight(0xfff1dc,3.4);sun.position.copy(c).add(new T.Vector3(.35,1.3,.75).normalize().multiplyScalar(R*2));sun.target.position.copy(c);sun.castShadow=true;sun.shadow.mapSize.set(2048,2048);sun.shadow.radius=3;const q=sun.shadow.camera;q.left=q.bottom=-R*.6;q.right=q.top=R*.6;q.near=R*.5;q.far=R*4;sun.shadow.normalBias=R*.0012;s.add(sun,sun.target);
 const rim=new T.DirectionalLight(0x9cc7ff,1.5);rim.position.copy(c).add(new T.Vector3(-1,.6,-1).multiplyScalar(R));s.add(rim,rim.target);rim.target.position.copy(c);s.add(new T.HemisphereLight(0xcfe3f5,0x4a4638,.7));
 if(!AIR.has(k)&&!SEA.has(k)&&!k.startsWith('m_')&&k!=='abn'&&!top){const f=new T.Mesh(new T.PlaneGeometry(R*4,R*4),new T.ShadowMaterial({opacity:.42}));f.rotation.x=-Math.PI/2;f.position.y=k==='ahel'||k==='ashel'?0:-.02;f.receiveShadow=true;s.add(f)}
 r.render(s,cam);return r.domElement.toDataURL('image/png')};
// packs every picture into one sheet, 8 across, 256x192 each: perspective views first, then the views from above
window.sheet=async()=>{const L=[...keys.map(k=>[k,0]),...TOP.map(k=>[k,1])],c=document.createElement('canvas');c.width=2048;c.height=Math.ceil(L.length/8)*192;const g=c.getContext('2d');g.imageSmoothingQuality='high';const h=document.createElement('canvas');h.width=512;h.height=384;const q=h.getContext('2d');q.imageSmoothingQuality='high';
 for(let i=0;i<L.length;i++){shot(...L[i]);q.clearRect(0,0,512,384);q.drawImage(r.domElement,0,0,512,384);g.drawImage(h,i%8*256+4,(i/8|0)*192+3,248,186)}return{d:c.toDataURL('image/webp',.86),order:L.map(([k,t])=>k+(t?'^':'')),rows:c.height/192}};window.ready=1;
