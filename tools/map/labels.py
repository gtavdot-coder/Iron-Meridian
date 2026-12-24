import numpy as np,cv2,json,re,base64,time
from scipy import ndimage as nd
K=4;W,H=2048*K,1318*K;EQ=910.86;R=W/2/np.pi
yy=lambda la:EQ*K-R*np.log(np.tan(np.pi/4+np.radians(np.clip(la,-89,89))/2))
s=open('/home/user/iron-meridian/index.html').read();d=json.loads(re.search(r'id="mapd">([\s\S]*?)</script>',s)[1])
r=np.frombuffer(base64.b64decode(d['runs']),'<u2');PG=np.repeat(r[::2].astype(int)-1,r[1::2]).reshape(659,1024)
pc=np.array([p[1] for p in d['provs']]);xy=np.array([p[2:4] for p in d['provs']])
print('countries',len(d['countries']),'used',len(set(pc)))
# is it nearest city within the country?
gy,gx=np.nonzero(PG>=0);p=PG[gy,gx];ct=pc[p];from scipy.spatial import cKDTree
best=np.zeros(len(p),int)
for c in set(pc):
    ids=np.nonzero(pc==c)[0];m=ct==c
    if m.any():best[m]=ids[cKDTree(xy[ids]).query(np.stack([gx[m]*2+1,gy[m]*2+1],1))[1]]
print('nearest agree',(best==p).mean())
a2={c['a2']:i for i,c in enumerate(d['countries'])};used=set(pc)
NE=np.full((H,W),-1,np.int16);miss=[];cid={}
for q in json.load(open('ne_10m_admin_0_countries.geojson'))['features']:
    P=q['properties'];i=next((j for j,c in enumerate(d['countries']) if c['n']==P['NAME']),None);k=[P.get('ISO_A2'),P.get('ISO_A2_EH'),P.get('WB_A2')];
    if i is None or i not in used:i=next((a2[z] for z in k if z in a2),None)
    if i is None or i not in used:miss.append(P['NAME']);continue
    g=q['geometry'];im=np.zeros((H,W),np.uint8)
    for poly in ([g['coordinates']] if g['type']=='Polygon' else g['coordinates']):
        cv2.fillPoly(im,[np.round(np.stack([(np.array(l)[:,0]+180)/360*W-.5,yy(np.array(l)[:,1])-.5],1)*16).astype(np.int32) for l in poly],1,cv2.LINE_8,4)
    NE[im>0]=i;cid[i]=1
print('no provinces/unmatched:',miss);print('provinced but not in NE',[d['countries'][i]['n'] for i in used if i not in cid])
np.savez('lab0.npz',PG=PG,NE=NE,pc=pc,xy=xy)
up=np.where(PG>=0,pc[PG],-1);u=cv2.resize(up.astype(np.int16),(W,H),interpolation=cv2.INTER_NEAREST)
b=(u>=0)&(NE>=0);print('country agreement',(u[b]==NE[b]).mean(),'PG land w/o NE',((u>=0)&(NE<0)).sum()/ (u>=0).sum(),'NE w/o PG',((u<0)&(NE>=0)).sum()/(NE>=0).sum())
dif=b&(u!=NE);import collections
print(collections.Counter(zip(u[dif].tolist(),NE[dif].tolist())).most_common(12));print({i:d['countries'][i]['n'] for t in collections.Counter(zip(u[dif].tolist(),NE[dif].tolist())).most_common(12) for i in t[0]})
