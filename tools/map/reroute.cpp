// stdin: pairs. reroutes roads round water
#include <bits/stdc++.h>
using namespace std;const int K=4,W=2048*K,H=1318*K;static uint8_t wet[W*(long)H];static int16_t PG[1024*659];
int main(){FILE*f=fopen("wet4.bin","rb");fread(wet,1,(long)W*H,f);fclose(f);f=fopen("pg.bin","rb");fread(PG,2,1024*659,f);fclose(f);
int n;scanf("%d",&n);vector<float>g;vector<int>pv;while(n--){int a,b;double ax,ay,bx,by;scanf("%d%d%lf%lf%lf%lf",&a,&b,&ax,&ay,&bx,&by);
 int x0=1e9,y0=1e9,x1=-1,y1=-1;for(int y=0;y<659;y++)for(int x=0;x<1024;x++){int p=PG[y*1024+x];if(p==a||p==b){x0=min(x0,x);x1=max(x1,x);y0=min(y0,y);y1=max(y1,y);}}
 x0*=2*K;y0*=2*K;x1=(x1+1)*2*K;y1=(y1+1)*2*K;int w=x1-x0,h=y1-y0;g.assign((size_t)w*h,1e9);pv.assign((size_t)w*h,-1);
 auto ok=[&](int x,int y){int p=PG[((y+y0)/(2*K))*1024+(x+x0)/(2*K)];return p==a||p==b;};
 auto near=[&](int x,int y){double X=(x+x0+.5)/K,Y=(y+y0+.5)/K;return hypot(X-ax,Y-ay)<1||hypot(X-bx,Y-by)<1;};
 auto isw=[&](int x,int y){return wet[(long)(y+y0)*W+x+x0]&&!near(x,y);};
 int s=(int)(ay*K-y0)*w+(int)(ax*K-x0),t=(int)(by*K-y0)*w+(int)(bx*K-x0);
 priority_queue<pair<float,int>,vector<pair<float,int>>,greater<>>q;g[s]=0;q.push({0,s});bool fd=false;
 while(!q.empty()){auto[d,i]=q.top();q.pop();if(d>g[i])continue;if(i==t){fd=true;break;}int x=i%w,y=i/w;for(int dy=-1;dy<2;dy++)for(int dx=-1;dx<2;dx++){if(!dx&&!dy)continue;int X=x+dx,Y=y+dy;if(X<0||Y<0||X>=w||Y>=h||!ok(X,Y))continue;if(dx&&dy&&(!ok(x,Y)||!ok(X,y)))continue;int j=Y*w+X;
   float c=isw(X,Y)?60:1;if(c==1){for(int e=-1;e<2&&c==1;e++)for(int f=-1;f<2;f++){int A=X+e,B=Y+f;if(A<0||B<0||A>=w||B>=h||!ok(A,B)||isw(A,B)){c=1.6;break;}}}
   float D=d+c*(dx&&dy?1.4142f:1);if(D<g[j]){g[j]=D;pv[j]=i;q.push({D,j});}}}
 if(!fd){puts("0");continue;}
 vector<int>c;for(int i=t;i!=-1;i=pv[i])c.push_back(i);reverse(c.begin(),c.end());
 auto P=[&](int k)->pair<double,double>{if(k==0)return{ax,ay};if(k==(int)c.size()-1)return{bx,by};return{(c[k]%w+x0+.5)/K,(c[k]/w+y0+.5)/K};};
 vector<int>acc(c.size()+1,0);for(size_t i=0;i<c.size();i++)acc[i+1]=acc[i]+isw(c[i]%w,c[i]/w);
 auto clear=[&](int i,int j){auto[px,py]=P(i);auto[qx,qy]=P(j);int N=max(1,(int)(hypot(qx-px,qy-py)*K*2.5));int wc=0;for(int k=0;k<=N;k++){int X=(int)((px+(qx-px)*k/N)*K)-x0,Y=(int)((py+(qy-py)*k/N)*K)-y0;if(X<0||Y<0||X>=w||Y>=h||!ok(X,Y))return false;if(isw(X,Y))wc++;}return wc<=(acc[j+1]-acc[i])*2.5+ (acc[j+1]-acc[i]?2:0);};
 vector<int>o{0};int i=0,m=c.size();while(i<m-1){int k=i+1;for(int st=min(m-1,i+400);st>i+1;st-=(st-i>60?4:1))if(clear(i,st)){k=st;break;}o.push_back(k);i=k;}
 printf("%zu",o.size());for(int k:o){auto[x,y]=P(k);printf(" %.2f %.2f",x,y);}puts("");}}
