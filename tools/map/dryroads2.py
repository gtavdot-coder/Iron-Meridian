import json,math,re,base64,struct,heapq,subprocess,collections,numpy as np,cv2
s=open('/home/claude/iron-meridian/index.html',encoding='utf8',newline='').read()
d=json.loads(re.search(r'id="mapd">([\s\S]*?)</script>',s)[1]);pr=d['provs']
z=np.load('w.npz');wet8=((z['land']==0)|(z['lake']>0)).astype(np.uint8)
wet4=(cv2.resize(wet8*255,None,fx=.5,fy=.5,interpolation=cv2.INTER_AREA)>=128).astype(np.uint8);wet4.tofile('wet4.bin')
b=base64.b64decode(d['runs']);r=struct.unpack('<%dH'%(len(b)//2),b);Pg=[]
for i in range(0,len(r),2):Pg+=[r[i]-1]*r[i+1]
np.array(Pg,np.int16).tofile('pg.bin')
K=8;xy=lambda i:pr[i][2:4]
def runs(p):  # stretches of water on a road: (length in miles, x, y of the middle), not in the first unit round a city
    A,B=p[0],p[-1];out=[];cur=[];pos=0
    for u,v in zip(p,p[1:]):
        L=math.dist(u,v);N=max(1,int(L*K*1.5))
        for t in range(N):
            x=u[0]+(v[0]-u[0])*t/N;y=u[1]+(v[1]-u[1])*t/N
            if wet8[int(y*K),int(x*K)] and math.dist((x,y),A)>1 and math.dist((x,y),B)>1:cur.append((x,y,L/N))
            else:
                if cur:out.append((sum(c[2] for c in cur)*9.32,*cur[len(cur)//2][:2]));cur=[]
    if cur:out.append((sum(c[2] for c in cur)*9.32,*cur[len(cur)//2][:2]))
    return out
R=[]
for a,b_,m,*q in d['roads']:R.append([a,b_,m,[xy(a)]+[q[j:j+2] for j in range(0,len(q),2)]+[xy(b_)]])
todo=[i for i,e in enumerate(R) if any(x[0]>=1.2 for x in runs(e[3]))]
inp=f'{len(todo)}\n'+''.join(f'{R[i][0]} {R[i][1]} {xy(R[i][0])[0]} {xy(R[i][0])[1]} {xy(R[i][1])[0]} {xy(R[i][1])[1]}\n' for i in todo)
res=subprocess.run(['./re'],input=inp,capture_output=True,text=True).stdout.split('\n')
drop=set()
for i,l in zip(todo,res):
    v=list(map(float,l.split()))
    if v[0]==0:drop.add(i);print('none',pr[R[i][0]][0],pr[R[i][1]][0]);continue
    p=[[round(v[j],2),round(v[j+1],2)] for j in range(1,len(v),2)];p[0]=xy(R[i][0]);p[-1]=xy(R[i][1])
    w=max([x[0] for x in runs(p)] or [0])
    if w>5.5:drop.add(i);print('dropped',round(w),pr[R[i][0]][0],'-',pr[R[i][1]][0])
    R[i][3]=p
print(len(todo),'looked at,',len(drop),'dropped')
def comp(E):
    f=list(range(len(pr)))
    def F(i):
        while f[i]!=i:f[i]=f[f[i]];i=f[i]
        return i
    for e in E:f[F(e[0])]=F(e[1])
    return [F(i) for i in range(len(pr))]
A=comp(R);E=[e for i,e in enumerate(R) if i not in drop];B=comp(E)
g=collections.defaultdict(lambda:collections.defaultdict(list))
for i in range(len(pr)):g[A[i]][B[i]].append(pr[i][0])
for k,v in g.items():
    if len(v)>1:print('SPLIT',[x[:6]+['...%d'%len(x)] for x in v.values()])
json.dump(E,open('roads1.json','w'))
