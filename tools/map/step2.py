# lays the Sentinel-2 squares onto the game's map: s2m.npy holds red, green, blue (reflectance x 10000) and how much of each point is covered
import numpy as np,re,math,os,time
from concurrent.futures import ThreadPoolExecutor
t0=time.time();EQ=910.9;K=8;W,H=2048*K,1318*K;R=W/2/math.pi
acc=np.zeros((H,W,4),np.float32)
def wt(e,n):
    a=max(0,int(math.floor(e[0])));b=min(n,int(math.ceil(e[-1])))
    if b<=a:return None,a,b
    t=np.arange(a,b)[:,None];return np.clip(np.minimum(e[1:],t+1)-np.maximum(e[:-1],t),0,None).astype(np.float32),a,b
def job(f):
    m=re.match(r'([NS])(\d+)([EW])(\d+)',f);la=int(m[2])*(1 if m[1]=='N' else -1);lo=int(m[4])*(1 if m[3]=='E' else -1)
    a=np.load('s2/'+f).astype(np.float32);_,h,w=a.shape;v=a[3]/3600;ys=la+1-np.arange(h+1)/h;xs=(lo+180+np.arange(w+1)/w)/360*W
    ys=EQ*K-R*np.log(np.tan(np.pi/4+np.radians(np.clip(ys,-89,89))/2));wy,y0,y1=wt(ys,H);wx,x0,x1=wt(xs,W)
    if wy is None or wx is None:return
    return y0,y1,x0,x1,np.stack([wy@(a[i]*v if i<3 else v)@wx.T for i in range(4)],-1)
with ThreadPoolExecutor(3) as ex:
    for r in ex.map(job,sorted(os.listdir('s2'))):
        if r:acc[r[0]:r[1],r[2]:r[3]]+=r[4]
c=acc[...,3];o=np.zeros((H,W,4),np.uint16);ok=np.maximum(c,1e-4)
for i in range(3):o[...,i]=np.clip(acc[...,i]/ok,0,65000)
o[...,3]=np.clip(c,0,1)*1000;np.save('s2m.npy',o);print('s2',time.time()-t0)
