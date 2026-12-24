import numpy as np,cv2,json,time
from scipy import ndimage as nd
t0=time.time()
K=4;W,H=2048*K,1318*K
z=np.load('lab0.npz');PG,NE,pc,xy=z['PG'],z['NE'],z['pc'],z['xy'];n=len(pc)
A=np.load('acc.npy',mmap_mode='r')[...,3];f=np.asarray(A).astype(np.float32).reshape(H,2,W,2).mean((1,3))
E=np.asarray(np.load('el.npy',mmap_mode='r'))[::2,::2]
land=f>.5;land[:200]|=(E[:200]>8)&(np.arange(200)<185)[:,None]&(f[:200]<.5)&(np.arange(200)<8*0+185)[:,None]&(np.cumsum(f[:200]>.5,0)==0)
lb,m=nd.label(~land);sz=np.bincount(lb.ravel());sz[0]=0;land|=(sz<900)[lb]&~land
lb,m=nd.label(land,np.ones((3,3)));sz=np.bincount(lb.ravel());land&=(sz>=4)[lb]
PGu=cv2.resize(PG.astype(np.int16),(W,H),interpolation=cv2.INTER_NEAREST)
# country borders inside the game's grid are straight cuts: bend them a little so provinces look natural
rg=np.random.default_rng(7)
def nz():
    o=np.zeros((H,W),np.float32)
    for c,a in((56,.55),(24,.35),(10,.2)):
        q=rg.normal(size=(H//c+3,W//c+3)).astype(np.float32);q=cv2.resize(q,None,fx=c,fy=c,interpolation=cv2.INTER_CUBIC)[:H,:W];o+=a*q
    return o
yg,xg=np.indices((H,W),dtype=np.float32)
PGw=cv2.remap(PGu,xg+nz()*2.3*K,yg+nz()*2.3*K,cv2.INTER_NEAREST,borderValue=-1);PGw=np.where((PGw>=0)&(PGu>=0),PGw,PGu)
for p in range(n): # a city always stays in its own province
    x,y=(xy[p]*K).astype(int);r=3*K;S=np.s_[max(0,y-r):y+r,max(0,x-r):x+r];PGw[S]=np.where(PGu[S]==p,p,PGw[S])
del xg,yg
# country of each fine pixel: true outline; where that has no country in the game, the game's own grid
co=np.where(NE>=0,NE,np.where(PGu>=0,pc[PGu],-1)).astype(np.int16)
i=nd.distance_transform_edt(co<0,return_distances=False,return_indices=True)
di=np.hypot(*(np.indices(co.shape,dtype=np.int32)-i)) ;co=np.where(di<12*K,co[i[0],i[1]],-1)
del i,di
best=np.zeros((H,W),np.float32);lab=np.full((H,W),-1,np.int16);pad=14;sg=.7*K
obj=nd.find_objects(PG+1,n)
for p in range(n):
    o=obj[p]
    if o is None:print('no cells',p);continue
    k=2*K;y0,y1,x0,x1=[max(0,o[0].start-pad),min(659,o[0].stop+pad),max(0,o[1].start-pad),min(1024,o[1].stop+pad)]
    S=np.s_[y0*k:y1*k,x0*k:x1*k];q=(PGw[S]==p).astype(np.float32)
    g=cv2.GaussianBlur(q,(0,0),sg);dt=cv2.distanceTransform((q==0).astype(np.uint8),cv2.DIST_L2,5)
    v=g+1e-3*np.exp(-dt/40);v[(co[S]!=pc[p])|(dt>pad*k)]=0
    m=v>best[S];best[S][m]=v[m];lab[S][m]=p
lab[~land]=-1
miss=land&(lab<0);print('land without province',miss.sum()/land.sum());
i=nd.distance_transform_edt((lab<0),return_distances=False,return_indices=True)
near=np.hypot(*(np.indices(lab.shape,dtype=np.int32)-i))<16*K;lab=np.where(miss&near,lab[i[0],i[1]],lab)
# tidy crumbs: pieces of a province under 12 px that touch another province join it
cnt=np.bincount(lab[lab>=0],minlength=n);small=[p for p in range(n) if cnt[p]<40];print('tiny',[(p,int(cnt[p])) for p in small])
yy,xx=np.indices((1,1))
far=[p for p in range(n) if p not in small and not (lab[int((xy[p][1]-1.6)*K):int((xy[p][1]+1.6)*K),int((xy[p][0]-1.6)*K):int((xy[p][0]+1.6)*K)]==p).any()];print('city far from its land',far,[json.loads(open('names.json').read())[p] for p in far])
for p in small:
    x,y=(xy[p]*K).astype(int);r=int(1.3*K);Y,X=np.ogrid[-r:r+1,-r:r+1];q=lab[y-r:y+r+1,x-r:x+r+1]
    q[(X*X+Y*Y<=r*r)&(q<0)]=p
out=[p for p in range(n) if lab[int(xy[p][1]*K),int(xy[p][0]*K)]!=p]
print('city not in own shape',len(out),[(p,int(lab[int(xy[p][1]*K),int(xy[p][0]*K)])) for p in out][:60])
b=(PGu>=0)&(lab>=0);print('agree with grid',(PGu[b]==lab[b]).mean(),time.time()-t0)
np.save('lab.npy',lab)
rng=np.random.default_rng(1);pal=rng.integers(60,255,(n+1,3)).astype(np.uint8);pal[-1]=30
cv2.imwrite('/tmp/work/lab.png',pal[lab][1900:3100,3900:5700])

# outlines shared by two provinces are stored once
from collections import defaultdict
L=np.pad(lab,1,constant_values=-1);t0=time.time()
adj=defaultdict(list)
yv,xv=np.nonzero(L[:,:-1]!=L[:,1:])
for y,x in zip(yv.tolist(),xv.tolist()):a=(x,y-1);b=(x,y);adj[a].append(b);adj[b].append(a)
yh,xh=np.nonzero(L[:-1]!=L[1:])
for y,x in zip(yh.tolist(),xh.tolist()):a=(x-1,y);b=(x,y);adj[a].append(b);adj[b].append(a)
print('corners',len(adj),time.time()-t0)
def side(a,b): # labels right and left of the step a->b; corner (x,y) is between padded pixels x,x+1 and y,y+1
    (x,y),(u,v)=a,b
    if u>x:return L[y+1,u],L[y,u]
    if u<x:return L[y,x],L[y+1,x]
    if v>y:return L[v,x],L[v,x+1]
    return L[y,x+1],L[y,x]
seen=set();arcs=[]
def walk(a,b):
    P=[a,b];seen.add((a,b));seen.add((b,a))
    while len(adj[b])==2 and b!=P[0]:
        q=adj[b];c=q[0] if q[0]!=a else q[1];a,b=b,c;P.append(b);seen.add((a,b));seen.add((b,a))
    return P
for a in list(adj):
    if len(adj[a])!=2:
        for b in adj[a]:
            if (a,b) not in seen:arcs.append(walk(a,b))
for a in list(adj):
    if len(adj[a])==2:
        b=adj[a][0]
        if (a,b) not in seen:arcs.append(walk(a,b))
out=[];tot=0
for P in arcs:
    r,l=side(P[0],P[1]);q=np.array(P,np.float32);cl=P[0]==P[-1];s=1.3 if min(r,l)<0 else 1.8
    if len(q)>5:
        if cl:q=nd.gaussian_filter1d(q[:-1],min(s,len(q)/14),axis=0,mode='wrap');q=np.vstack([q,q[:1]])
        else:
            g=nd.gaussian_filter1d(q,s,axis=0,mode='nearest');w=np.clip(np.minimum(np.arange(len(q)),np.arange(len(q))[::-1])/4,0,1)[:,None];q=q*(1-w)+g*w
    if cl:
        h=len(q)//2;z1=cv2.approxPolyDP(q[:h+1].astype(np.float32),.42,False)[:,0];z2=cv2.approxPolyDP(q[h:].astype(np.float32),.42,False)[:,0];q=np.vstack([z1,z2[1:]])
    else:q=cv2.approxPolyDP(q.astype(np.float32),.42,False)[:,0]
    q=np.round(q/K*16).astype(int);out.append((int(r),int(l),q));tot+=len(q)
print('arcs',len(out),'points',tot,time.time()-t0)
# varint stream: right+1, left+1, count, then zigzag steps in sixteenths of a map unit
B=bytearray()
def vi(v):
    while v>127:B.append(v&127|128);v>>=7
    B.append(v)
zz=lambda v:v*2 if v>=0 else -v*2-1
for r,l,q in out:
    vi(r+1);vi(l+1);vi(len(q));px=py=0
    for x,y in q.tolist():vi(zz(x-px));vi(zz(y-py));px,py=x,y
open('shapes.bin','wb').write(B);print('bytes',len(B))
