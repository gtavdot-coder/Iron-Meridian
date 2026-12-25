import json,math,re,collections,struct,base64,numpy as np,cv2
R=2048/2/math.pi;EQ=910.86
P=lambda lo,la:((lo+180)/360*2048,EQ-R*math.log(math.tan(math.pi/4+math.radians(max(-85,min(85,la)))/2)))
s=open('/home/claude/iron-meridian/index.html',encoding='utf8',newline='').read()
d=json.loads(re.search(r'id="mapd">([\s\S]*?)</script>',s)[1]);pr=d['provs']
K=16;W,H=2048*K//2,1318*K//2  # 8 px a unit, 1.2 miles a pixel
k=8
def polys(f,flt=lambda p:True):
    for q in json.load(open(f))['features']:
        if q['geometry'] and flt({a.lower():b for a,b in q['properties'].items()}):
            G=q['geometry'];C=[G['coordinates']] if G['type']=='Polygon' else G['coordinates']
            for c in C:yield [np.array([[int(v*k*16) for v in P(*z[:2])] for z in r],np.int32) for r in c]
land=np.zeros((1318*k,2048*k),np.uint8)
for f in('ne_10m_land.geojson','ne_10m_minor_islands.geojson'):
    for r in polys(f):cv2.fillPoly(land,r,1,shift=4)
sr=lambda p:p.get('scalerank',9)
lake=np.zeros_like(land)
for r in polys('ne_10m_lakes.geojson',lambda p:sr(p)<=6):cv2.fillPoly(lake,r,1,shift=4)
np.savez_compressed('w.npz',land=land,lake=lake)
print(land.mean(),lake.sum())
names=[p[0] for p in pr]
bad=collections.Counter();det=[]
wet=(land==0)|(lake>0)
for i,(a,b,m,*q) in enumerate(d['roads']):
    p=[pr[a][2:4]]+[q[j:j+2] for j in range(0,len(q),2)]+[pr[b][2:4]]
    n=0;run=0;best=0;sea=0
    for u,v in zip(p,p[1:]):
        L=math.dist(u,v);N=max(1,int(L*k))
        for t in range(N):
            x=int((u[0]+(v[0]-u[0])*t/N)*k);y=int((u[1]+(v[1]-u[1])*t/N)*k)
            if wet[y,x]:n+=1;run+=1;best=max(best,run);sea+=land[y,x]==0
            else:run=0
    if best*1.17>=3:det.append((round(best*1.17),names[a],names[b],m,'sea' if sea>n/2 else 'lake'))
det.sort(reverse=True);print(len(d['roads']),'roads;',len(det),'with a 3+ mile stretch of water;',sum(x[3] for x in det),'main')
for x in det[:60]:print(x)
