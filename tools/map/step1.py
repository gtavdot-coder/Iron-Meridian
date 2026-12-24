import numpy as np,json,re,math,cv2,os,time
from concurrent.futures import ThreadPoolExecutor
t0=time.time()
EQ=float(os.environ.get('EQ','910.9'));K=8;W,H=2048*K,1318*K;R=W/2/math.pi
C={10:(50,80,42),20:(126,120,80),30:(126,136,78),40:(156,150,94),50:(158,150,146),60:(192,170,130),70:(238,243,248),90:(84,108,78),95:(46,88,58),100:(132,130,104)}
# channels: rgb*land, land, built, tree
L=np.zeros((256,6),np.float32)
for k,v in C.items():L[k]=[*v,1,k==50,k==10]
acc=np.zeros((H,W,6),np.float32)
def wt(e,n):
    # e: source edges in target px (len m+1, increasing) -> matrix target x source, plus first index
    a=max(0,int(math.floor(e[0])));b=min(n,int(math.ceil(e[-1])))
    if b<=a:return None,a,b
    t=np.arange(a,b)[:,None];return np.clip(np.minimum(e[1:],t+1)-np.maximum(e[:-1],t),0,None).astype(np.float32),a,b
def job(f):
    m=re.match(r'([NS])(\d+)([EW])(\d+)',f);la=int(m[2])*(1 if m[1]=='N' else -1);lo=int(m[4])*(1 if m[3]=='E' else -1)
    a=np.load('cov/'+f);h,w=a.shape;ys=la+3-np.arange(h+1)*3/h;xs=(lo+180+np.arange(w+1)*3/w)/360*W
    ys=EQ*K-R*np.log(np.tan(np.pi/4+np.radians(np.clip(ys,-89,89))/2))
    wy,y0,y1=wt(ys,H);wx,x0,x1=wt(xs,W)
    if wy is None or wx is None:return
    p=L[a];return y0,y1,x0,x1,np.stack([wy@p[...,i]@wx.T for i in range(6)],-1)
fs=sorted(os.listdir('cov'))
with ThreadPoolExecutor(4) as ex:
    for r in ex.map(job,fs):
        if r:acc[r[0]:r[1],r[2]:r[3]]+=r[4]
np.save('acc.npy',acc.astype(np.float16));print('cover',time.time()-t0)
el=np.zeros((42*256,W),np.float32)
def tj(a):
    x,y=a;i=cv2.imread(f'ter/{x}_{y}.png').astype(np.float32);el[(y-3)*256:(y-2)*256,x*256:x*256+256]=i[...,2]*256+i[...,1]+i[...,0]/256-32768
with ThreadPoolExecutor(4) as ex:list(ex.map(tj,[(x,y) for y in range(3,45) for x in range(64)]))
o=W/2-EQ*K-768;print('offset',o);M=np.float32([[1,0,0],[0,1,-o]])
el=np.concatenate([cv2.warpAffine(el[:,i:i+4096],M,(4096,el.shape[0]))[:H] for i in range(0,W,4096)],1)
np.save('el.npy',np.clip(el,-32000,32000).astype(np.int16));print('elev',el.min(),el.max(),time.time()-t0)
