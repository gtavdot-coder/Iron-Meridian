# names of seas, mountains, deserts, rivers, lakes and peaks for the map: writes the "geo" list into index.html
# each entry: kind, name, x, y, zoom it appears at, angle in degrees, length on the map
import json,math,re,sys,numpy as np
EQ=910.86;R=2048/2/math.pi
P=lambda lo,la:((lo+180)/360*2048,EQ-R*math.log(math.tan(math.pi/4+math.radians(max(-85,min(85,la)))/2)))
def g(f):
    for q in json.load(open(f'ne_10m_{f}.geojson'))['features']:
        p={k.lower():v for k,v in q['properties'].items()}
        if q['geometry']:yield p,q['geometry']
out=[]
def rings(G):return [G['coordinates'][0]] if G['type']=='Polygon' else [c[0] for c in G['coordinates']]
def area(a):x,y=a[:,0],a[:,1];return abs(np.dot(x,np.roll(y,1))-np.dot(y,np.roll(x,1)))/2
def inside(a,x,y):
    X,Y=a[:,0],a[:,1];X2,Y2=np.roll(X,1),np.roll(Y,1);k=(Y>y)!=(Y2>y);return (np.sum(k&(x<(X2-X)*(y-Y)/np.where(Y2==Y,1,Y2-Y)+X))%2)==1
def place(G):
    a=max((np.array([P(*c[:2]) for c in r]) for r in rings(G)),key=area);lo,hi=a.min(0),a.max(0)
    # the point inside that is furthest from the edge
    best=None
    for x in np.linspace(lo[0],hi[0],26)[1:-1]:
        for y in np.linspace(lo[1],hi[1],26)[1:-1]:
            if inside(a,x,y):
                d=np.min(np.hypot(a[:,0]-x,a[:,1]-y))
                if best is None or d>best[0]:best=(d,x,y)
    c=a-a.mean(0);w,v=np.linalg.eigh(c.T@c);an=math.degrees(math.atan2(v[1,1],v[0,1]));an=(an+90)%180-90;el=math.sqrt(w[1]/max(w[0],1e-6))
    return best,an,el,float((hi-lo).max())
nm=lambda p:(p.get('name_en') or p.get('label') or p.get('name') or '').strip()
for p,G in g('geography_marine_polys'):
    r=p['scalerank'];
    if p['featurecla'] not in('ocean','sea','gulf','bay','strait','sound','channel') or r>6:continue
    b,an,el,L=place(G);n=nm(p)
    if not b or not n:continue
    if p['featurecla']=='ocean':out.append(['o',n,b[1],b[2],.35,0,L])
    else:out.append(['s',n,b[1],b[2],[1,1.1,1.6,2.2,2.8,3.6,4.8][r],round(an) if el>2.2 and abs(an)<65 else 0,L])
for p,G in g('geography_regions_polys'):
    r=p['scalerank'];f=p['featurecla']
    if f not in('Range/mtn','Desert','Plateau','Plain','Basin','Tundra','Wetlands','Delta','Foothills','Lowland','Valley') or r>4:continue
    b,an,el,L=place(G);n=nm(p)
    if not b or not n:continue
    out.append(['m' if f in('Range/mtn','Foothills') else 'd',n,b[1],b[2],[1.8,2,2.6,3.3,4.4][r],round(an) if el>1.7 and abs(an)<70 else 0,L])
seen=set()
for p,G in g('geography_regions_elevation_points'):
    if p['featurecla']!='mountain' or not p.get('elevation') or p['scalerank']>7 or not nm(p):continue
    x,y=P(*G['coordinates'][:2]);out.append(['p',nm(p)+' '+format(int(p['elevation']),',')+' m',x,y,{1:3,2:3.4,3:3.8,4:4.2,5:4.6,6:5.4,7:6.4}[p['scalerank']],0,0])
riv={}
for p,G in g('rivers_lake_centerlines'):
    n=nm(p)
    if not n or p['scalerank']>6 or 'ake' in p['featurecla']:continue
    for l in ([G['coordinates']] if G['type']=='LineString' else G['coordinates']):
        a=np.array([P(*c[:2]) for c in l]);L=np.hypot(*np.diff(a,axis=0).T).sum()
        if n not in riv or L>riv[n][0]:riv[n]=(L,a,p['scalerank'])
for n,(L,a,r) in riv.items():
    if L<12:continue
    s=np.r_[0,np.cumsum(np.hypot(*np.diff(a,axis=0).T))];q=lambda t:np.array([np.interp(t,s,a[:,0]),np.interp(t,s,a[:,1])]);w=min(7,L/3);best=None
    for t in np.linspace(L*.2,L*.8,15):
        u=q(t-w);v=q(t+w);k=np.hypot(*(v-u))/(2*w)
        if best is None or k>best[0]:best=(k,(u+v)/2,v-u)
    d=best[2];an=math.degrees(math.atan2(d[1],d[0]));an=(an+90)%180-90
    out.append(['r',re.sub(r' River$','',n),best[1][0],best[1][1],3.2+max(0,r-1)*.55,round(an),L])
for p,G in g('lakes'):
    if p['scalerank']>4 or not nm(p):continue
    b,an,el,L=place(G)
    if b:out.append(['l',nm(p),b[1],b[2],[2.4,3,3.6,4.4,5.4][p['scalerank']],0,L])
out=[[k,n,round(x,1),round(y,1),round(z,1),an,round(L)] for k,n,x,y,z,an,L in out if 0<y<1318 and '"' not in n]
# the same name twice close together is kept once
o2=[]
for e in sorted(out,key=lambda e:e[4]):
    if any(q[1]==e[1] and math.hypot(q[2]-e[2],q[3]-e[3])<120 for q in o2):continue
    o2.append(e)
js=json.dumps(o2,ensure_ascii=False,separators=(',',':')).replace('</','<\\/')
import collections;print(len(o2),len(js.encode()),collections.Counter(e[0] for e in o2))
f=sys.argv[1];s=open(f).read()
s=re.sub(r'<script type="application/json" id="geod">.*?</script>\n','',s,flags=re.S);i=s.index('<script type="application/json" id="mapd">');s=s[:i]+'<script type="application/json" id="geod">'+js+'</script>\n'+s[i:];open(f,'w').write(s)
