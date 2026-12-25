import numpy as np,cv2,json,math,os,sys
K=8;W,H=2048*K,1318*K;EQ=910.86;R=W/2/math.pi
acc=np.load('acc.npy',mmap_mode='r');el=np.load('el.npy',mmap_mode='r')
yy=lambda la:EQ*K-R*np.log(np.tan(np.pi/4+np.radians(np.clip(la,-89,89))/2))
def lines(f,ok,wd,scale=1):
    im=np.zeros((H,W),np.uint8)
    for q in json.load(open(f))['features']:
        p=q['properties'];g=q['geometry']
        if not g or not ok(p):continue
        for l in ([g['coordinates']] if g['type']=='LineString' else g['coordinates']):
            a=np.array(l,float)[:,:2];xy=np.stack([(a[:,0]+180)/360*W,yy(a[:,1])],1)
            cv2.polylines(im,[np.round(xy*16).astype(np.int32)],False,255,wd(p),cv2.LINE_AA,4)
    return im
def sr(p):
    v=p.get('scalerank');return 9 if v is None else v
riv=lines('ne_10m_rivers_lake_centerlines.geojson',lambda p:sr(p)<=9 and 'ake' not in (p.get('featurecla') or ''),lambda p:2 if sr(p)<=4 else 1)
def polys(f,ok):
    im=np.zeros((H,W),np.uint8)
    for q in json.load(open(f))['features']:
        g=q['geometry']
        if not g or not ok(q['properties']):continue
        for l in ([g['coordinates']] if g['type']=='Polygon' else g['coordinates']):
            cv2.fillPoly(im,[np.round(np.stack([(np.array(k,float)[:,0]+180)/360*W,yy(np.array(k,float)[:,1])],1)*16).astype(np.int32) for k in l],255,cv2.LINE_AA,4)
    return im
lak=polys('ne_10m_lakes.geojson',lambda p:sr(p)<=6 and p.get('name')!='Caspian Sea')
s2=np.load('s2m.npy',mmap_mode='r')
rng=np.random.default_rng(4)
n1=cv2.GaussianBlur(rng.normal(size=(1024,1024)).astype(np.float32),(0,0),1.1,borderType=cv2.BORDER_WRAP if 0 else cv2.BORDER_REFLECT);n1/=n1.std()
DC=np.array([[-11000,5,14,32],[-6000,8,23,46],[-4500,11,31,58],[-3000,15,41,72],[-1500,20,54,87],[-500,24,64,94],[-200,28,74,103],[-60,35,87,113],[-15,46,104,124],[0,62,122,132]],float)
def paint(y0,y1,x0=0,x1=W,pad=40):
    a0,a1=max(0,y0-pad),min(H,y1+pad);b0,b1=max(0,x0-pad),min(W,x1+pad);S=np.s_[a0:a1,b0:b1]
    A=np.asarray(acc[S]).astype(np.float32);E=np.asarray(el[S]).astype(np.float32);h,w=E.shape
    la=np.degrees(2*np.arctan(np.exp((EQ*K-np.arange(a0,a1))/R))-np.pi/2)[:,None].astype(np.float32)
    A[(A[...,3]<.5)&(E>8)&(la>82.6)]=[238,243,248,1,0,0]
    f=np.clip(A[...,3],0,1);rgb=A[...,:3]/np.maximum(A[...,3:4],1e-3);bu=np.clip(A[...,4:5]/np.maximum(A[...,3:4],1e-3),0,1);tr=np.clip(A[...,5:6]/np.maximum(A[...,3:4],1e-3),0,1)
    # water, by depth, a little lighter along the coast
    d=np.minimum(E,0);c1=lambda s:cv2.GaussianBlur(f,(0,0),s)
    wa=np.stack([np.interp(d,DC[:,0],DC[:,i]) for i in(1,2,3)],-1).astype(np.float32)
    nr=np.clip(c1(9)*1.5,0,1)[...,None];wa=wa*(1-.4*nr)+np.float32([58,124,144])*.4*nr
    lk=(E>8)[...,None]*np.clip(c1(12)*2,0,1)[...,None];wa=wa*(1-lk)+np.float32([36,82,108])*lk
    lm=cv2.dilate(lak[S],np.ones((5,5),np.uint8)).astype(np.float32)[...,None]/255;wa=wa*(1-lm)+(np.float32([24,62,88])*(1-.3*nr)+np.float32([46,98,118])*.3*nr)*lm
    # the land as satellites see it: Sentinel-2 true colour with the haze taken out and the glare of deserts and snow held back
    q=np.asarray(s2[S]).astype(np.float32);cv=np.clip(q[...,3:4]/600,0,1);v=np.clip(q[...,:3]/1e4-np.float32([.010,.017,.0165]),0,None)
    m=1-np.exp(-v*np.float32([6.6,6.5,7.1]));m=m**.70*218;g=m.mean(-1,keepdims=True);m=np.clip(g+(m-g)*1.22,0,255)
    snow=np.clip((rgb.min(-1)-190)/40,0,1)[...,None]
    # patches of winter snow and ice the yearly picture kept: use the land cover's own colour there
    lum=v.min(-1);wn=np.clip((lum-.13)/.12,0,1)*(1-snow[...,0])*np.clip((np.abs(la)-40)/8,0,1);wn=cv2.GaussianBlur(wn,(0,0),.8)[...,None]*.85
    cold=np.clip((np.abs(la)-48)/16,0,1)[...,None];base=rgb*(1-tr*cold*.18)+np.float32([38,66,58])*tr*cold*.18
    m=m*(1-wn)+base*wn;m=m*(1-snow)+np.float32([232,239,245])*snow
    # forests and fields keep a touch of their land cover colour, so they read as such
    k=.3*(1-snow);m=m*(1-k)+base*k
    rgb=base*(1-cv)+m*cv
    # height: paler and greyer uplands, then relief shading from two directions
    up=np.clip((E-2600)/3000,0,1)[...,None]*(1-snow);g=rgb.mean(-1,keepdims=True);rgb=rgb*(1-.2*up)+(g*.6+70)*.2*up
    mpp=40075016/W*np.cos(np.radians(la));Es=cv2.GaussianBlur(E,(0,0),.7);gx=cv2.Sobel(Es,cv2.CV_32F,1,0,scale=.125)/mpp;gy=cv2.Sobel(Es,cv2.CV_32F,0,1,scale=.125)/mpp
    big=cv2.GaussianBlur(E,(0,0),5);Gx=cv2.Sobel(big,cv2.CV_32F,1,0,scale=.125)/mpp;Gy=cv2.Sobel(big,cv2.CV_32F,0,1,scale=.125)/mpp
    s=np.tanh((gx*.75+gy*.66)*9)*.46+np.tanh((Gx*.7+Gy*.7)*14)*.24
    sh=(1+s)[...,None]
    nz=n1[np.ix_(np.arange(a0,a1)%1024,np.arange(b0,b1)%1024)][...,None]
    rgb=rgb*sh*(1+nz*(.03+.05*tr))
    rgb=np.where(sh>1.1,rgb+(sh-1.1)*34,rgb)
    wa=wa*(1+.55*np.tanh((Gx+Gy)*9)*.5)[...,None]*(1+nz*.012)
    ri=(riv[S].astype(np.float32)/255*.8)[...,None];rgb=rgb*(1-ri)+np.float32([40,84,112])*ri
    F=np.clip((f-.5)*2.2+.5,0,1)[...,None]
    edge=(np.clip(1-np.abs(f-.5)*2,0,1)*.28)[...,None]
    o=(wa*(1-F)+rgb*F)*(1-edge)
    g=o.mean(-1,keepdims=True);o=g+(o-g)*1.0
    return np.clip(o,0,255).astype(np.uint8)[y0-a0:y1-a0,x0-b0:x1-b0]
if __name__=='__main__':
    for n,x,y in [('eu',8000,4300),('us',3300,4700),('asia',11200,5200),('af',8800,6000)]:cv2.imwrite(f'/tmp/work/p_{n}.jpg',paint(y,y+1300,x,x+1700)[...,::-1])
    A=np.asarray(acc[::16,::16,3]);E=np.asarray(el[::16,::16]);cv2.imwrite('/tmp/work/gap.png',np.uint8((A<.1)&(E>5))*200+np.uint8(A>.5)*50)
