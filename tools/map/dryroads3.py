import json,math,re,heapq,sys,collections
exec(open('dryroads2.py').read().split("R=[]\n")[0].split("K=8;")[0].split("wet4=")[0]);K=8
src=open('dryroads2.py').read();exec(src[src.index("xy=lambda"):src.index("R=[]\n")])
Rr=2048/2/math.pi;P=lambda lo,la:((lo+180)/360*2048,910.86-Rr*math.log(math.tan(math.pi/4+math.radians(max(-85,min(85,la)))/2)))
E=json.load(open('roads1.json'));SR=float(sys.argv[1])
seg=collections.defaultdict(list)
for q in json.load(open('ne_10m_rivers_lake_centerlines.geojson'))['features']:
    p={k.lower():v for k,v in q['properties'].items()}
    if not q['geometry'] or p.get('scalerank',9)>SR or 'ake' in(p.get('featurecla') or''):continue
    G=q['geometry'];n=p.get('name_en') or p.get('name') or ''
    for c in([G['coordinates']] if G['type']=='LineString' else G['coordinates']):
        c=[P(*x[:2]) for x in c]
        for u,v in zip(c,c[1:]):
            for X in range(int(min(u[0],v[0])//4),int(max(u[0],v[0])//4)+1):
                for Y in range(int(min(u[1],v[1])//4),int(max(u[1],v[1])//4)+1):seg[X,Y].append((u,v,n))
def hit(a,b,c,e):
    x,y=b[0]-a[0],b[1]-a[1];X,Y=e[0]-c[0],e[1]-c[1];D=x*Y-y*X
    if abs(D)<1e-12:return None
    t=((c[0]-a[0])*Y-(c[1]-a[1])*X)/D;u=((c[0]-a[0])*y-(c[1]-a[1])*x)/D
    return t if 0<=t<=1 and 0<=u<=1 else None
ln=lambda p:sum(math.dist(u,v) for u,v in zip(p,p[1:]))
tot=0;F=[]
for a,b_,m,p in E:
    A=[0]
    for u,v in zip(p,p[1:]):A.append(A[-1]+math.dist(u,v))
    S=[]
    for k,(u,v) in enumerate(zip(p,p[1:])):
        seen=set()
        for X in range(int(min(u[0],v[0])//4),int(max(u[0],v[0])//4)+1):
            for Y in range(int(min(u[1],v[1])//4),int(max(u[1],v[1])//4)+1):
                for c,e,n in seg[X,Y]:
                    t=hit(u,v,c,e)
                    if t is not None:S.append(A[k]+t*math.dist(u,v))
    for L,x,y in runs(p):
        if L<.8:continue
        for k,(u,v) in enumerate(zip(p,p[1:])):
            l=math.dist(u,v)
            if l and abs(math.dist(u,(x,y))+math.dist((x,y),v)-l)<1e-3:S.append(A[k]+math.dist(u,(x,y)));break
    S.sort();T=[]
    for q in S:
        if .8<q<A[-1]-.8 and(not T or q-T[-1]>2.5):T.append(q)
    F.append(T);tot+=len(T)
print('crossings',tot,'on',sum(1 for t in F if t),'of',len(E),'roads; per 1000 miles',round(tot/sum(ln(e[3]) for e in E)/9.32*1000,2),collections.Counter(map(len,F)))
if len(sys.argv)<3:sys.exit()
# main roads again, as in tools/make_roads.py
o=sorted(range(len(E)),key=lambda i:(ln(E[i][3]),E[i][0],E[i][1]));G=[[] for _ in pr];out=[];fords=[]
for i in o:
    a,b_,_,p=E[i];L=ln(p);best={a:0};h=[(0,a)]
    while h:
        f,v=heapq.heappop(h)
        if v==b_:break
        if f>best[v]:continue
        for q,l in G[v]:
            if f+l<min(best.get(q,1e9),L*1.4+1e-6):best[q]=f+l;heapq.heappush(h,(f+l,q))
    main=b_ not in best
    if main:G[a].append((b_,L));G[b_].append((a,L))
    f=lambda v:int(v) if v==int(v) else v
    out.append([a,b_,int(main)]+[f(v) for q in p[1:-1] for v in q]);
    if F[i]:fords.append([len(out)-1]+[round(q,1) for q in F[i]])
print(len(out),'roads',sum(e[2] for e in out),'main; were',sum(e[2] for e in d['roads']),len(json.dumps(out)),len(json.dumps(fords)))
d['roads']=out;d['fords']=fords
m=re.search(r'(id="mapd">)([\s\S]*?)(</script>)',s)
open('/home/claude/iron-meridian/index.html','w',encoding='utf8',newline='').write(s[:m.start(2)]+json.dumps(d,separators=(',',':'),ensure_ascii=False)+s[m.end(2):])
