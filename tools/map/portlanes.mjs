// Second step after sealanes.py: ships may only sail on lanes, so every port needs one. This adds the missing ones, in seas
// without any lane too (Baltic, Caspian, Great Lakes), and makes a junction wherever lanes touch or cross.
// It uses the game's own ship pathfinder. Run from the repository root:  PW=<path to playwright> node tools/map/portlanes.mjs
import fs from 'fs';import http from 'http';import{createRequire}from'module';
const{chromium}=createRequire(import.meta.url)(process.env.PW||'playwright');
const src=fs.readFileSync('index.html','utf8'),cut=src.lastIndexOf('}\n</script>');
const page0=src.slice(0,cut)+'window.T={MP,findPath,onRoad,lenOf,dist,get SL(){return SL}};'+src.slice(cut);
const srv=http.createServer((q,r)=>{if(q.url==='/'){r.setHeader('content-type','text/html');r.end(page0)}else{r.statusCode=404;r.end()}}).listen(8177);
const b=await chromium.launch(),p=await b.newPage();p.on('pageerror',e=>console.log('page:',e.message));await p.goto('http://localhost:8177/');await p.waitForFunction(()=>window.T&&T.MP.length);
const out=await p.evaluate(()=>{
 const{MP,findPath,onRoad,lenOf,dist}=T,r1=v=>Math.round(v*10)/10;
 const mk=p=>{const at=[0];for(let k=1;k<p.length;k++)at.push(at[k-1]+dist(...p[k-1],...p[k]));return{p,at,L:at[at.length-1]}};
 const L=T.SL.map(e=>mk(e.p.map(q=>[...q]))),ports=MP.filter(p=>p.port),sea=(a,b)=>{const g=findPath(...a,...b,'sea',0,false,60000);return g&&[a,...g.slice(0,-1),b]};
 // same sea: a group number for every port, and whether the old lanes reach it
 const near=(x,y)=>L.map(e=>({e,q:onRoad(e,x,y)})).sort((a,b)=>a.q.d-b.q.d);
 // the shortest way by water from a port to a lane, cut where it first touches one
 const spur=(x,y)=>{let best=null,bl=1e9;for(const{e,q}of near(x,y).slice(0,10)){if(q.d>=bl)break;const g=sea([x,y],[q.x,q.y]);if(g){const l=lenOf(x,y,g.slice(1));if(l<bl){bl=l;best=g}}}return best};
 let todo=ports.filter(p=>near(...p.port)[0].q.d>.05).sort((a,b)=>near(...a.port)[0].q.d-near(...b.port)[0].q.d),added=0,alone=[];
 for(let again=true;again;){again=false;for(const p of[...todo]){const g=spur(...p.port);if(!g)continue;if(g.length>1&&mk(g).L>0)L.push(mk(g));added++;todo=todo.filter(q=>q!==p);again=true}
  // a sea without lanes: join two of its ports, the rest follows
  if(!again&&todo.length)out:for(const p of todo)for(const q of todo.filter(q=>q!==p).sort((a,b)=>dist(...p.port,...a.port)-dist(...p.port,...b.port)).slice(0,25)){const g=sea(p.port,q.port);if(g){if(mk(g).L>0)L.push(mk(g));again=true;break out}}
 }
 alone=todo.map(p=>p.n);
 // junctions: cut every lane where another one ends on it or crosses it
 const node=()=>{const S=[];L.forEach((e,i)=>{for(let k=1;k<e.p.length;k++)S.push([i,k,...e.p[k-1],...e.p[k]])});const cuts=L.map(()=>[]);
  const ends=[...ports.map(p=>p.port),...L.flatMap(e=>[e.p[0],e.p[e.p.length-1]])];L.forEach((e,i)=>{for(const[x,y]of ends){const q=onRoad(e,x,y);if(q.d<.06&&q.s>.05&&q.s<e.L-.05)cuts[i].push([q.s,x,y])}});
  for(let i=0;i<S.length;i++)for(let j=i+1;j<S.length;j++){const a=S[i],b=S[j];if(a[0]===b[0]||Math.max(a[2],a[4])<Math.min(b[2],b[4])||Math.max(b[2],b[4])<Math.min(a[2],a[4])||Math.max(a[3],a[5])<Math.min(b[3],b[5])||Math.max(b[3],b[5])<Math.min(a[3],a[5]))continue;
   const rx=a[4]-a[2],ry=a[5]-a[3],sx=b[4]-b[2],sy=b[5]-b[3],D=rx*sy-ry*sx;if(!D)continue;const u=((b[2]-a[2])*sy-(b[3]-a[3])*sx)/D,v=((b[2]-a[2])*ry-(b[3]-a[3])*rx)/D;if(u<0||u>1||v<0||v>1)continue;
   const x=r1(a[2]+rx*u),y=r1(a[3]+ry*u);for(const[g,t]of[[a,u],[b,v]]){const e=L[g[0]],s=e.at[g[1]-1]+(e.at[g[1]]-e.at[g[1]-1])*t;if(s>.15&&s<e.L-.15)cuts[g[0]].push([s,x,y])}}
  const R=[];L.forEach((e,i)=>{const c=cuts[i].sort((a,b)=>a[0]-b[0]).filter((q,k,A)=>!k||q[0]-A[k-1][0]>.12);let cur=[e.p[0]],k=1;for(const[s,x,y]of c){while(k<e.p.length&&e.at[k]<s-1e-6)cur.push(e.p[k++]);cur.push([x,y]);R.push(cur);cur=[[x,y]];while(k<e.p.length&&e.at[k]<=s+1e-6)k++}while(k<e.p.length)cur.push(e.p[k++]);if(cur.length>1)R.push(cur)});return R};
 const build=()=>{const id=new Map(),seen=new Set(),key=q=>{const x=r1(q[0]),y=r1(q[1]);for(const dx of[0,-.1,.1])for(const dy of[0,-.1,.1]){const k=r1(x+dx)+','+r1(y+dy);if(id.has(k))return id.get(k)}id.set(x+','+y,id.size);return id.size-1};
  const peek=q=>{const k=id.size,i=key(q);return i<k?i:-1};const E=[];for(const p of node()){const q=p.map(z=>z.map(r1)).filter((z,k,A)=>!k||z[0]!==A[k-1][0]||z[1]!==A[k-1][1]);const a=key(q[0]),b=key(q[q.length-1]);if(q.length<2||a===b&&mk(q).L<1)continue;const s=Math.min(a,b)+'-'+Math.max(a,b)+'-'+Math.round(mk(q).L);if(seen.has(s))continue;seen.add(s);E.push([a,b,...q.flat()])}return{E,n:id.size,key:peek}};
 // short cuts: neighbouring ports whose way along the lanes is much longer than by sea get a lane of their own
 const lost=[],linked=ports.filter(p=>!todo.includes(p));let cuts=0;for(let round=0;round<3;round++){const{E,n,key}=build(),G=Array.from({length:n},()=>[]);for(const[a,b,...q]of E){let l=0;for(let k=2;k<q.length;k+=2)l+=dist(q[k-2],q[k-1],q[k],q[k+1]);G[a].push([b,l]);G[b].push([a,l])}
  const from=s=>{const d=new Float64Array(n).fill(1e9),Q=[[0,s]];d[s]=0;while(Q.length){let m=0;for(let i=1;i<Q.length;i++)if(Q[i][0]<Q[m][0])m=i;const[c,v]=Q.splice(m,1)[0];if(c>d[v]||c>900)continue;for(const[w,l]of G[v])if(c+l<d[w]){d[w]=c+l;Q.push([c+l,w])}}return d};
  let add=0;for(const p of linked){const k0=key(p.port);if(k0<0||k0>=n){lost.push(p.n);continue}const d=from(k0);for(const q of linked.filter(q=>q.i>p.i).sort((a,b)=>dist(...p.port,...a.port)-dist(...p.port,...b.port)).slice(0,7)){const D=dist(...p.port,...q.port),w=d[key(q.port)]??0;if(D<4||D>220||w<D*1.7+12)continue;const g=sea(p.port,q.port);if(!g)continue;const l=lenOf(...p.port,g.slice(1));if(w>l*1.6+10){L.push(mk(g));add++}}}
  cuts+=add;if(!add)break}
 const{E,n}=build();return{E,info:{old:T.SL.length,added,cuts,lanes:E.length,junctions:n,alone,lost}}});
await b.close();srv.close();console.log(out.info);
const t=src.replace(/(id="mapd">)([\s\S]*?)(<\/script>)/,(_,a,m,c)=>{const d=JSON.parse(m);d.lanes=out.E;return a+JSON.stringify(d)+c});fs.writeFileSync('index.html',t);console.log('size',src.length,'to',t.length);
