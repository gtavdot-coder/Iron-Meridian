import * as T from 'three';
import {RoundedBoxGeometry} from 'three/examples/jsm/geometries/RoundedBoxGeometry.js';
import {mergeVertices,toCreasedNormals} from 'three/examples/jsm/utils/BufferGeometryUtils.js';
export {T};
const NOISE=`float h3(vec3 p){p=fract(p*.3183099+.1);p*=17.;return fract(p.x*p.y*p.z*(p.x+p.y+p.z));}
float n3(vec3 x){vec3 i=floor(x),f=fract(x);f=f*f*(3.-2.*f);return mix(mix(mix(h3(i),h3(i+vec3(1,0,0)),f.x),mix(h3(i+vec3(0,1,0)),h3(i+vec3(1,1,0)),f.x),f.y),mix(mix(h3(i+vec3(0,0,1)),h3(i+vec3(1,0,1)),f.x),mix(h3(i+vec3(0,1,1)),h3(i+vec3(1,1,1)),f.x),f.y),f.z);}
float fb(vec3 p){return n3(p)*.55+n3(p*2.1)*.3+n3(p*4.3)*.15;}`;
// paint with soft camouflage, dirt and faint panel lines worked out in model space
export function mat(c,o={}){const m=new T.MeshStandardMaterial({color:c,roughness:o.r??.72,metalness:o.m??.12,side:T.DoubleSide,emissive:o.e||0,emissiveIntensity:o.e?1:0});
 m.onBeforeCompile=s=>{Object.assign(s.uniforms,{c2:{value:new T.Color(o.c2??c)},c3:{value:new T.Color(o.c3??c)},cs:{value:o.s??.5},pl:{value:o.p??0},dr:{value:o.d??.16}});
  s.vertexShader='varying vec3 vP;\n'+s.vertexShader.replace('#include <begin_vertex>','#include <begin_vertex>\nvP=(modelMatrix*vec4(position,1.)).xyz;');
  s.fragmentShader='varying vec3 vP;uniform vec3 c2,c3;uniform float cs,pl,dr;\n'+NOISE+'\n'+s.fragmentShader.replace('#include <color_fragment>',`#include <color_fragment>
  float a=fb(vP*cs+3.7),b=fb(vP*cs*1.2+19.3);diffuseColor.rgb=mix(diffuseColor.rgb,c2,smoothstep(.5,.53,a));diffuseColor.rgb=mix(diffuseColor.rgb,c3,smoothstep(.57,.6,b));
  diffuseColor.rgb*=1.-dr*fb(vP*cs*5.)-dr*.6*(1.-smoothstep(0.,1.2,vP.y*cs*2.));
  if(pl>0.){vec3 q=abs(fract(vP/pl+.5)-.5)*pl;float l=min(q.x,q.z);diffuseColor.rgb*=.72+.28*smoothstep(.006*pl,.03*pl,l);}`)};
 m.customProgramCacheKey=()=>'camo';return m}
export const P={
 olive:mat(0x565c43,{c2:0x373e2c,c3:0x73684e,s:.55}),tan:mat(0xa8946c,{c2:0x8d7a55,c3:0x74694c,s:.5}),wood:mat(0x50593f,{c2:0x2b3126,c3:0x695c46,s:.6}),
 rub:mat(0x1d1e1e,{r:.95,m:0}),trk:mat(0x2b2a28,{r:.85,m:.4}),gun:mat(0x34383a,{r:.45,m:.7}),blk:mat(0x17191b,{r:.6}),stl:mat(0x70777b,{r:.4,m:.8}),
 gls:mat(0x0d1a24,{r:.08,m:.9,d:0}),gold:mat(0x5a4310,{r:.1,m:.95,d:0}),lens:mat(0x7a1f12,{r:.2,m:.6}),
 navy:mat(0x8d979e,{r:.6,m:.2,p:0,d:.14}),navd:mat(0x6d777e,{r:.65}),deck:mat(0x4b5357,{r:.9}),foam:mat(0xe9f2f5,{r:1,m:0,d:.1}),red:mat(0x7b2a22,{r:.7}),wht:mat(0xdfe2e2,{r:.5}),
 air:mat(0x8b959d,{c2:0x747f88,s:.16,r:.5,m:.25,p:2.6,d:.1}),aird:mat(0x5d666e,{c2:0x4d565e,s:.16,r:.5,m:.25,p:2.6,d:.1}),stea:mat(0x4c5258,{c2:0x434a50,s:.12,r:.38,m:.45,p:2.4,d:.08}),b2:mat(0x363b41,{r:.42,m:.4,p:4,d:.06}),
 rap:mat(0x737e86,{c2:0x57626b,c3:0x65717a,s:.2,r:.34,m:.42,p:2.2,d:.07}),rape:mat(0x98a3a9,{r:.4,m:.35,d:.06}),lit:mat(0x5b6268,{c2:0x535a60,s:.14,r:.42,m:.4,p:1.9,d:.07}),lite:mat(0x8e979c,{r:.5,m:.25,d:.06}),
 msl:mat(0xc9cdcb,{r:.45,m:.2}),orn:mat(0xd2622a,{r:.5}),sub:mat(0x24282b,{r:.5,m:.3,d:.12}),skin:mat(0xb98a68,{r:.8,m:0}),
 uni:mat(0x7d7a58,{c2:0x55593c,c3:0x4a3f2e,s:9,r:.95,m:0}),vest:mat(0x57583f,{c2:0x45472f,s:7,r:.95,m:0}),helm:mat(0x6d6a4c,{c2:0x4d5035,s:8,r:.9,m:0}),
 ops:mat(0x3b4044,{c2:0x2a2e31,s:9,r:.95,m:0}),opv:mat(0x23272a,{r:.95,m:0}),boot:mat(0x5a4936,{r:.9,m:0}),sand:mat(0xb09a72,{r:1,m:0,c2:0x9c8761,s:3}),chute:mat(0x6b7050,{c2:0x5b6044,s:1,r:.9,m:0}),cord:mat(0xcfcab8,{r:1,m:0})};
export const G=(...k)=>{const g=new T.Group();k.flat(9).forEach(x=>x&&x.isObject3D&&g.add(x));return g};
export const at=(o,x=0,y=0,z=0,rx=0,ry=0,rz=0,sc)=>{if(sc)o.scale.setScalar(sc);o.position.set(x,y,z);o.rotation.set(rx,ry,rz);return o};
const mesh=(g,m)=>new T.Mesh(g,m);
// box: length (x), height (y), width (z)
export const B=(l,h,w,x,y,z,m,b)=>at(mesh(new RoundedBoxGeometry(l,h,w,2,Math.min(l,h,w)*(b??.12)),m),x,y,z);
export const C=(r,r2,len,x,y,z,ax,m,n=24)=>{const g=new T.CylinderGeometry(r2,r,len,n);if(ax==='x')g.rotateZ(-Math.PI/2);if(ax==='z')g.rotateX(Math.PI/2);return at(mesh(g,m),x,y,z)};
export const S=(r,x,y,z,m,sx=1,sy=1,sz=1)=>{const o=at(mesh(new T.SphereGeometry(r,24,16),m),x,y,z);o.scale.set(sx,sy,sz);return o};
// rod between two points
export const R=(a,b,r,m,r2)=>{const A=new T.Vector3(...a),Q=new T.Vector3(...b),d=Q.clone().sub(A),o=mesh(new T.CylinderGeometry(r2??r,r,d.length(),12),m);o.position.copy(A).addScaledVector(d,.5);o.quaternion.setFromUnitVectors(new T.Vector3(0,1,0),d.normalize());return o};
export const K=(a,b,r,m,r2)=>G(R(a,b,r,m,r2),S(r,...a,m),S(r2??r,...b,m));
const shp=p=>new T.Shape(p.map(q=>new T.Vector2(...q)));
// side profile [x,y] given width w, centred on z
export const X=(p,w,z,m,b=.04)=>{const g=new T.ExtrudeGeometry(shp(p),{depth:w-2*b,bevelEnabled:b>0,bevelThickness:b,bevelSize:b,bevelOffset:-b,bevelSegments:1,steps:1});g.translate(0,0,-(w-2*b)/2);return at(mesh(g,m),0,0,z)};
// top profile [x,z] given height h from y
export const Y=(p,h,y,m,b=.03)=>{const g=new T.ExtrudeGeometry(shp(p.map(([x,z])=>[x,-z])),{depth:h-2*b,bevelEnabled:b>0,bevelThickness:b,bevelSize:b,bevelOffset:-b,bevelSegments:1});g.rotateX(-Math.PI/2);g.translate(0,b,0);return at(mesh(g,m),0,y,0)};
export const mir=f=>[f(1),f(-1)];
function skin(rings,m,caps=true,crease=.7){const n=rings[0].length,v=[],id=[];rings.forEach(r=>r.forEach(p=>v.push(...p)));
 for(let i=0;i<rings.length-1;i++)for(let j=0;j<n;j++){const a=i*n+j,b=i*n+(j+1)%n;id.push(a,b,a+n,b,b+n,a+n)}
 if(caps)for(const[i,f]of[[0,1],[rings.length-1,0]]){const c=v.length/3,r=rings[i];v.push(...[0,1,2].map(k=>r.reduce((s,p)=>s+p[k],0)/n));for(let j=0;j<n;j++){const a=i*n+j,b=i*n+(j+1)%n;f?id.push(c,b,a):id.push(c,a,b)}}
 let g=new T.BufferGeometry();g.setAttribute('position',new T.Float32BufferAttribute(v,3));g.setIndex(id);g=toCreasedNormals(g,crease);return mesh(g,m)}
// body lofted along x from sections [x, y, halfHeight, halfWidth, squareness]
export const L=(s,m,n=28)=>{const out=[];const cat=(a,b,c,d,t)=>.5*((2*b)+(-a+c)*t+(2*a-5*b+4*c-d)*t*t+(-a+3*b-3*c+d)*t*t*t);
 for(let i=0;i<s.length-1;i++){const p=s[Math.max(0,i-1)],q=s[i],r=s[i+1],u=s[Math.min(s.length-1,i+2)];for(let k=0;k<6;k++){const t=k/6;out.push([0,1,2,3,4].map(j=>j===0?q[0]+(r[0]-q[0])*t:Math.max(j===2||j===3?.001:-99,cat(p[j]??2,q[j]??2,r[j]??2,u[j]??2,t))))}}out.push([...s[s.length-1].slice(0,4),s[s.length-1][4]??2]);
 return skin(out.map(([x,y,h,w,e])=>Array.from({length:n},(_,j)=>{const a=j/n*2*Math.PI,c=Math.cos(a),q=Math.sin(a),f=v=>Math.sign(v)*Math.abs(v)**(2/e);return[x,y+h*f(c),w*f(q)]})),m)};
// wing or fin. le/ch: leading edge x and chord at root and tip; spans from p0 to p1 ([y,z])
export const W=(le0,ch0,p0,le1,ch1,p1,t,m)=>{const f=(le,ch,[y,z],k)=>{const dy=p1[0]-p0[0],dz=p1[1]-p0[1],l=Math.hypot(dy,dz),ny=dz/l,nz=-dy/l;return[[0,0],[.12,.75],[.4,1],[.75,.55],[1,.04],[.75,-.45],[.4,-.7],[.12,-.55]].map(([u,h])=>[le-ch*u,y+ny*h*t*k*.5,z+nz*h*t*k*.5])};return skin([f(le0,ch0,p0,1),f(le1,ch1,p1,Math.max(.3,ch1/ch0))],m,true,.5)};
export const wheel=(x,z,r,w,hub)=>G(C(r,r,w*.7,x,r,z,'z',P.rub),mir(s=>C(s>0?r:r*.86,s>0?r*.86:r,w*.15,x,r,z+s*w*.425,'z',P.rub)),C(r*.56,r*.56,w*1.02,x,r,z,'z',hub||P.gun),C(r*.2,r*.2,w*1.12,x,r,z,'z',P.stl));
export function track(x0,x1,z,w,r,n,m,o={}){const h=o.h??r*2.3,k=[],s=(x1-x0)/(n-1);const p=[[x0-r*.4,0],[x1+r*.4,0],[x1+r*2.1,h*.45],[x1+r*2.1,h*.82],[x1+r*1.3,h],[x0-r*1.3,h],[x0-r*2.1,h*.85],[x0-r*2.1,h*.45]];
 const q=p.map(([x,y])=>[x*.985+(x0+x1)/2*.015,y*.9+h*.05]);k.push(X(p,w,z,P.trk,.03));
 for(const sd of[-1,1]){k.push(X(q.map(([x,y])=>[x,y]),.02,z+sd*w*.5,P.blk,0));for(let i=0;i<n;i++)k.push(C(r,r,.09,x0+s*i,r+.06,z+sd*(w*.5+.03),'z',m),C(r*.45,r*.45,.13,x0+s*i,r+.06,z+sd*(w*.5+.03),'z',P.gun));for(const[x,y]of[[x1+r*1.35,h*.62],[x0-r*1.35,h*.62]])k.push(C(r*.72,r*.72,.09,x,y,z+sd*(w*.5+.03),'z',m),C(r*.3,r*.3,.13,x,y,z+sd*(w*.5+.03),'z',P.gun))}
 const c=Math.floor((x1-x0+2*r)/.16);for(let i=0;i<c;i++)k.push(B(.06,.06,w,x0-r+i*.16,-.005,z,P.trk,.05),B(.06,.05,w,x0-r+i*.16,h+.01,z,P.trk,.05));
 if(o.skirt){k.push(B(x1-x0+r*3,h*.42,.06,(x0+x1)/2,h*.86,z+Math.sign(z)*(w*.5+.1),m,.1));for(let i=1;i<6;i++)k.push(B(.03,h*.42,.07,x0-r*1.5+i*(x1-x0+r*3)/6,h*.86,z+Math.sign(z)*(w*.5+.105),P.blk,0))}return G(k)}
