import numpy as np,cv2,os,time,shutil
from concurrent.futures import ThreadPoolExecutor
from PIL import Image
import paint as P
t0=time.time();O='/home/user/iron-meridian/map';shutil.rmtree(O,ignore_errors=True);os.makedirs(O)
full=np.zeros((P.H,P.W,3),np.uint8);cv2.setNumThreads(1)
def st(y):full[y:min(P.H,y+512)]=P.paint(y,min(P.H,y+512))
with ThreadPoolExecutor(3) as ex:list(ex.map(st,range(0,P.H,512)))
print('painted',time.time()-t0)
T=1024;mid=cv2.resize(full,(P.W//2,P.H//2),interpolation=cv2.INTER_AREA);base=cv2.resize(mid,(P.W//4,P.H//4),interpolation=cv2.INTER_AREA)
Image.fromarray(base).save(O+'/world.webp',quality=80,method=5)
jobs=[];have=''
for l,im in((1,mid),(2,full)):
    for y in range(0,im.shape[0],T):
        for x in range(0,im.shape[1],T):
            k=1
            if l==2:
                land=(np.asarray(P.acc[y:y+T,x:x+T,3])>.5).sum()>150;have+=str(int(land));k=land
            if k:jobs.append((im[y:y+T,x:x+T],f'{O}/{l}_{x//T}_{y//T}.webp',74 if l==2 else 78))
with ThreadPoolExecutor(4) as ex:list(ex.map(lambda j:Image.fromarray(j[0]).save(j[1],quality=j[2],method=4),jobs))
print(have,len(jobs),time.time()-t0)
open('have.txt','w').write(have)
cv2.imwrite('/tmp/work/world.jpg',cv2.resize(base,(2048,1318),interpolation=cv2.INTER_AREA)[...,::-1])
