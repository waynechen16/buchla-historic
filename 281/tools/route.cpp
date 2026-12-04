// Negotiated-congestion grid router for gen_pcb.py. 0.1 mm grid, 8 directions, panel mm. usage: route in.txt out.txt [layers [F cost]]
// layers 2 (default): 0 F, 1 B. layers 3: also 2 = an inner layer (281: In2). SMD pads live on their side only, through-hole pads on
// every layer; a through via joins all layers and blocks all of them.
#include <cstdio>
#include <cstdlib>
#include <cstdint>
#include <cmath>
#include <vector>
#include <queue>
#include <algorithm>
#include <cstring>
#include <array>
using namespace std;
const int NK=3; const double G=0.1,CLR=0.21,WC[NK]={0.25,0.6,0.4},VR=0.3;   // width classes: signal, supply input, rails (V+ V- VL VREF)
double X0,Y0,X1,Y1; int NX,NY,NC,NL=2; const int ML=3;
struct Pad{int net;double x,y,w,h;int rnd,f;int cx,cy;}; struct Net{int cls,grp,mode,hard;   // hard: 1 keep out of quiet pads, 2 no vias (one layer)
vector<int> pads;vector<pair<int,int>> late;vector<int> avoid;vector<pair<int,double>> apart;};
struct Seg{int l,c;}; struct Route{vector<vector<int>> paths;vector<int> vias;bool ok=false;};   // path = node ids l*NC+c in order
vector<Pad> P; vector<Net> N; vector<Route> R;
vector<int> own[ML][NK]; vector<uint8_t> novia,nogo,pz; vector<uint16_t> occ[ML][NK],halo[3]; vector<float> hist[ML],base[ML]; vector<uint8_t> shal[3]; vector<uint8_t> fb[NK],qno[ML],qv,avm,pm[ML],lb[ML]; float PW=6.f;
inline bool onl(const Pad&p,int l){return p.f==1||(p.f==0&&l==1)||(p.f==2&&l==0);}   // f: 0 back SMD, 1 through hole, 2 front SMD float PW=6.f;  // fb: no F copper (metal bodies, ground bridges); qno/qv: no MS track/via; avm: late pads
inline int id(int x,int y){return y*NX+x;}
double dist(const Pad&p,double x,double y){ if(p.rnd) return max(0.0,hypot(x-p.x,y-p.y)-p.w/2); double dx=max(0.0,fabs(x-p.x)-p.w/2),dy=max(0.0,fabs(y-p.y)-p.h/2); return hypot(dx,dy);}
template<class F> void around(double x,double y,double rx,double ry,F f){int a=max(0,(int)floor((x-rx-X0)/G)),b=min(NX-1,(int)ceil((x+rx-X0)/G)),c=max(0,(int)floor((y-ry-Y0)/G)),d=min(NY-1,(int)ceil((y+ry-Y0)/G)); for(int j=c;j<=d;j++)for(int i=a;i<=b;i++)f(id(i,j),X0+i*G,Y0+j*G);}
void claim(vector<int>&o,int c,int net){ if(o[c]==-1) o[c]=net; else if(o[c]!=net) o[c]=-2; }
vector<uint8_t> vis; vector<int> touched;
void stamp(int n,int s){ // add (s=+1)/remove (-1) occupancy of a net
  auto&r=R[n]; double wn=WC[N[n].cls];
  auto disc=[&](vector<uint16_t>&o,const vector<pair<int,double>>&pts,bool){ touched.clear();
    for(auto&q:pts){int x=q.first%NX,y=q.first/NX;int k=ceil(q.second/G);double r2=q.second*q.second/(G*G);
      for(int j=max(0,y-k);j<=min(NY-1,y+k);j++)for(int i=max(0,x-k);i<=min(NX-1,x+k);i++){ if((i-x)*(i-x)+(j-y)*(j-y)>r2+1e-6)continue;int c=id(i,j); if(!vis[c]){vis[c]=1;touched.push_back(c);} } }
    for(int c:touched){o[c]+=s;vis[c]=0;} };
  for(int l=0;l<NL;l++)for(int k=0;k<NK;k++){ vector<pair<int,double>> pts; for(auto&p:r.paths)for(int v:p)if(v/NC==l)pts.push_back({v%NC,wn/2+CLR+WC[k]/2}); for(int v:r.vias)pts.push_back({v,VR+CLR+WC[k]/2}); disc(occ[l][k],pts,true);}
  if(N[n].grp){vector<pair<int,double>> pts; for(auto&p:r.paths)for(int v:p)pts.push_back({v%NC,1.0}); disc(halo[N[n].grp],pts,true);}
}
vector<float> gs; vector<uint32_t> ep; vector<int> par; uint32_t E=0; const int DX[8]={1,1,0,-1,-1,-1,0,1},DY[8]={0,1,1,1,0,-1,-1,-1};
struct Q{float f;int s;bool operator<(const Q&o)const{return f>o.f;}};
bool route(int n,double pres){
  auto&net=N[n];auto&r=R[n]; r=Route(); int k=net.cls; int og=net.grp==1?2:net.grp==2?1:0;
  bool avoidOn=false; vector<int> pmt;   // pm: cells near the current tracks of this net's keep-apart partners (same layer)
  for(auto&q:net.apart){ int m=q.first; if(!R[m].ok)continue; double rr=q.second; int kk=ceil(rr/G); double r2=rr*rr/(G*G);
    for(auto&p:R[m].paths)for(int v:p){int l=v/NC,c0=v%NC,x=c0%NX,y=c0/NX; for(int j=max(0,y-kk);j<=min(NY-1,y+kk);j++)for(int i=max(0,x-kk);i<=min(NX-1,x+kk);i++){ if((i-x)*(i-x)+(j-y)*(j-y)>r2)continue; int c=id(i,j); if(!pm[l][c]){pm[l][c]=1;pmt.push_back(l*NC+c);} }} }
  auto pmclear=[&]{for(int v:pmt)pm[v/NC][v%NC]=0;};
  // lb: while a late pad (supply pin) is routed from its anchor (its cap), the copper this net already has is off limits apart from
  // the anchor pad itself, so the cap -> pin track cannot touch the rail on its way and feed the pin past the cap
  vector<int> lbt; auto lbclear=[&]{for(int v:lbt)lb[v/NC][v%NC]=0; lbt.clear();};
  auto lbuild=[&](int anchor){ const Pad&A=P[anchor]; auto mark=[&](int l,int c0,double rr){ int kk=ceil(rr/G),x=c0%NX,y=c0/NX; double r2=rr*rr/(G*G);
      for(int j=max(0,y-kk);j<=min(NY-1,y+kk);j++)for(int i=max(0,x-kk);i<=min(NX-1,x+kk);i++){ if((i-x)*(i-x)+(j-y)*(j-y)>r2)continue; int c=id(i,j);
        if(dist(A,X0+i*G,Y0+j*G)<0.35)continue; if(!lb[l][c]){lb[l][c]=1;lbt.push_back(l*NC+c);} } };
    for(auto&p:r.paths)for(int v:p)mark(v/NC,v%NC,WC[k]+CLR); for(int v:r.vias)for(int l=0;l<NL;l++)mark(l,v,VR+WC[k]/2+CLR); };
  auto cost=[&](int l,int c,float&out){ int o=own[l][k][c]; if(o!=-1&&o!=n) return false; if(l==0&&fb[k][c]&&net.mode!=1) return false; if((net.hard&1)&&qno[l][c]) return false; if(avoidOn&&avm[c]) return false; if(lb[l][c]) return false; float m=base[l][c]; if(pz[c]&&k==0)m+=4; m+=pres*occ[l][k][c]+(occ[l][k][c]?hist[l][c]:0.3f*hist[l][c]); if(og&&(halo[og][c]||shal[og][c]))m+=1.2f; if(pm[l][c])m+=PW; out=m; return true;};
  auto viaok=[&](int c,float&out){ if((net.hard&2)||(net.mode==1&&pz[c])||novia[c]||(nogo[c]&&net.mode!=1)||((net.hard&1)&&qv[c])||(avoidOn&&avm[c]))return false; for(int l=0;l<NL;l++)if(lb[l][c])return false; for(int v:r.vias)if(v!=c&&abs(v%NX-c%NX)<6&&abs(v/NX-c/NX)<6&&hypot(v%NX-c%NX,v/NX-c/NX)<5.5)return false;   // same-net vias >= 0.55 mm apart (hole to hole)
    out=30; for(int l=0;l<NL;l++){int o=own[l][1][c]; if(o!=-1&&o!=n)return false; out+=pres*8*occ[l][1][c]+hist[l][c]+(pm[l][c]?15*PW:0);} return true;};   // a via inside a keep-apart gap costs like 15 cells
  vector<int> left=net.pads; vector<int> tree; auto addpad=[&](int p){int c=id(P[p].cx,P[p].cy);for(int l=0;l<NL;l++)if(onl(P[p],l))tree.push_back(l*NC+c);};
  vector<vector<int>> groups; if(net.mode==1){ for(int p:left) if(!P[p].f) groups.push_back({p}); } else { for(auto&q:net.late) left.erase(find(left.begin(),left.end(),q.first)); groups.push_back(left); for(auto&q:net.late) groups.push_back({q.first,q.second}); }
  // late pads (an IC supply pin) join the net only through their anchor (its decoupling cap), so the supply reaches the cap first
  for(int c:net.avoid)avm[c]=1; avoidOn=!net.late.empty(); int gi=0;
  for(auto&grp:groups){ if(gi++==1){avoidOn=false; for(int c:net.avoid)avm[c]=0;} lbclear(); if(gi>=2&&net.mode!=1)lbuild(grp.back()); tree.clear(); auto todo=grp; addpad(todo.back()); todo.pop_back(); bool tovia=net.mode==1;
   while(tovia||!todo.empty()){
    E++; priority_queue<Q> q; vector<uint8_t> dummy;
    auto h=[&](int c){ if(tovia)return 0.f; float b=1e9;int x=c%NX,y=c/NX; for(int p:todo){float dx=abs(x-P[p].cx),dy=abs(y-P[p].cy);b=min(b,max(dx,dy)+0.4142f*min(dx,dy));}return b;};
    auto push=[&](int s,float g,int p){ if(ep[s]==E&&gs[s]<=g)return; ep[s]=E;gs[s]=g;par[s]=p;q.push({g+h((s/9)%NC),s});};
    for(int t:tree) push(t*9+8,0,-1);
    int goal=-1,gp=-1;
    while(!q.empty()){ Q a=q.top();q.pop();int s=a.s; int d=s%9,nd=s/9,l=nd/NC,c=nd%NC; float g=gs[s]; if(a.f>g+h(c)+1e-3)continue;
      if(tovia){ float v; if(viaok(c,v)&&v<60){goal=s;break;} }
      else { for(int p:todo) if(c==id(P[p].cx,P[p].cy)&&onl(P[p],l)){goal=s;gp=p;} if(goal>=0)break; }
      int x=c%NX,y=c/NX;
      for(int e=0;e<8;e++){ float t=0; if(d<8){int z=abs(e-d);z=min(z,8-z); if(z>2)continue; t=z==0?0:z==1?0.3f:2.f;} int X=x+DX[e],Y=y+DY[e]; if(X<0||Y<0||X>=NX||Y>=NY)continue; int cc=id(X,Y);float m; if(!cost(l,cc,m))continue; push((l*NC+cc)*9+e,g+m*((e&1)?1.4142f:1.f)+t,s);}
      if(!tovia){float v; if(viaok(c,v)) for(int l2=0;l2<NL;l2++) if(l2!=l) push((l2*NC+c)*9+8,g+v,s);}
    }
    if(goal<0){ fprintf(stderr,"net %d unreachable\n",n); for(int c:net.avoid)avm[c]=0; pmclear(); lbclear(); return false; }
    vector<int> path; if(tovia){r.vias.push_back((goal/9)%NC);}
    for(int s=goal;s>=0;s=par[s]){int nd=s/9; if(!path.empty()&&path.back()/NC!=nd/NC){ r.vias.push_back(nd%NC); r.paths.push_back(path); path.clear(); } path.push_back(nd);}
    r.paths.push_back(path); for(int s=goal;s>=0;s=par[s])tree.push_back(s/9);
    if(tovia){tovia=false;break;} todo.erase(find(todo.begin(),todo.end(),gp)); addpad(gp);
   } }
  for(int c:net.avoid)avm[c]=0; pmclear(); lbclear(); r.ok=true; return true; }
float FC=1.3f;   // cost per mm of front copper (rear 1.0); 5th argument
int main(int ac,char**a){ if(ac>3)NL=atoi(a[3]); if(ac>4)FC=atof(a[4]); FILE*f=fopen(a[1],"r"); fscanf(f,"%lf %lf %lf %lf",&X0,&Y0,&X1,&Y1); NX=lround((X1-X0)/G)+1;NY=lround((Y1-Y0)/G)+1;NC=NX*NY;
 int nh; fscanf(f,"%d",&nh); vector<array<double,3>> H(nh); for(auto&h:H)fscanf(f,"%lf %lf %lf",&h[0],&h[1],&h[2]);
 int nn; fscanf(f,"%d",&nn); N.resize(nn);R.resize(nn); for(auto&n:N)fscanf(f,"%d %d %d %d",&n.cls,&n.grp,&n.mode,&n.hard);
 int np; fscanf(f,"%d",&np); P.resize(np); for(int i=0;i<np;i++){auto&p=P[i];fscanf(f,"%d %lf %lf %lf %lf %d %d",&p.net,&p.x,&p.y,&p.w,&p.h,&p.rnd,&p.f);p.cx=lround((p.x-X0)/G);p.cy=lround((p.y-Y0)/G); if(p.net>=0)N[p.net].pads.push_back(i);}
 int nf; fscanf(f,"%d",&nf); vector<array<double,4>> F(nf); for(auto&h:F)fscanf(f,"%lf %lf %lf %lf",&h[0],&h[1],&h[2],&h[3]);  double PZ[4]; fscanf(f,"%lf %lf %lf %lf",PZ,PZ+1,PZ+2,PZ+3);
 double KM,QK; int nst,nq,nl; fscanf(f,"%lf",&KM); fscanf(f,"%d",&nst); vector<array<double,4>> ST(nst); for(auto&h:ST)fscanf(f,"%lf %lf %lf %lf",&h[0],&h[1],&h[2],&h[3]);
 fscanf(f,"%d",&nq); vector<array<double,4>> QR(nq); for(auto&h:QR)fscanf(f,"%lf %lf %lf %lf",&h[0],&h[1],&h[2],&h[3]); fscanf(f,"%lf",&QK);
 fscanf(f,"%d",&nl); vector<array<int,3>> LT(nl); for(auto&t:LT)fscanf(f,"%d %d %d",&t[0],&t[1],&t[2]);
 int na=0; if(fscanf(f,"%d",&na)==1)for(int i=0;i<na;i++){int a2,b2;double gp;fscanf(f,"%d %d %lf",&a2,&b2,&gp); double D=fabs(gp)+WC[N[a2].cls]/2+WC[N[b2].cls]/2; N[a2].apart.push_back({b2,D}); if(gp>=0)N[b2].apart.push_back({a2,D});}   // gap < 0: one way, a keeps off b
 fscanf(f,"%f",&PW); fclose(f); pz.assign(NC,0); for(int c=0;c<NC;c++){double x=X0+(c%NX)*G,y=Y0+(c/NX)*G; if(x>PZ[0]-.5&&x<PZ[2]+.5&&y>PZ[1]-.5&&y<PZ[3]+.5)pz[c]=1;}
 for(int l=0;l<NL;l++){hist[l].assign(NC,0);base[l].assign(NC,l==0?FC:l==1?1.f:1.15f);pm[l].assign(NC,0);lb[l].assign(NC,0);for(int k=0;k<NK;k++){own[l][k].assign(NC,-1);occ[l][k].assign(NC,0);}} novia.assign(NC,0);nogo.assign(NC,0);vis.assign(NC,0);for(int i=0;i<3;i++){halo[i].assign(NC,0);shal[i].assign(NC,0);}
 gs.resize(NC*9*NL);ep.assign(NC*9*NL,0);par.resize(NC*9*NL);
 for(auto&h:F) for(int c=0;c<NC;c++){double x=X0+(c%NX)*G,y=Y0+(c/NX)*G; if(x>h[0]&&x<h[2]&&y>h[1]&&y<h[3])base[0][c]=4.f;}
 auto inr=[](const array<double,4>&h,double x,double y,double m){return x>h[0]-m&&x<h[2]+m&&y>h[1]-m&&y<h[3]+m;};
 for(int c=0;c<NC;c++){double x=X0+(c%NX)*G,y=Y0+(c/NX)*G; for(auto&h:F)if(inr(h,x,y,KM+VR))nogo[c]=1; for(auto&h:ST)if(inr(h,x,y,VR))nogo[c]=1;}
 for(int k=0;k<NK;k++){fb[k].assign(NC,0); for(int c=0;c<NC;c++){double x=X0+(c%NX)*G,y=Y0+(c/NX)*G; for(auto&h:F)if(inr(h,x,y,KM+WC[k]/2))fb[k][c]=1; for(auto&h:ST)if(inr(h,x,y,WC[k]/2))fb[k][c]=1;}}
 for(int l=0;l<NL;l++)qno[l].assign(NC,0); qv.assign(NC,0); avm.assign(NC,0);
 for(auto&p:P){ if(p.net<0||!(N[p.net].grp==2||N[p.net].cls==1))continue; double m=QK+VR; around(p.x,p.y,p.w/2+m,p.h/2+m,[&](int c,double x,double y){double d=dist(p,x,y); if(d<QK+VR)qv[c]=1; if(d<QK+WC[0]/2)for(int l=0;l<NL;l++)if(onl(p,l))qno[l][c]=1;}); }
 for(int c=0;c<NC;c++){double x=X0+(c%NX)*G,y=Y0+(c/NX)*G; for(auto&h:QR){ if(inr(h,x,y,WC[0]/2))qno[1][c]=1; if(inr(h,x,y,VR))qv[c]=1;}}
 for(auto&t:LT){ N[t[0]].late.push_back({t[1],t[2]}); auto&p=P[t[1]]; double m=CLR+WC[N[t[0]].cls]/2+.05; around(p.x,p.y,p.w/2+m+VR,p.h/2+m+VR,[&](int c,double x,double y){if(dist(p,x,y)<m+VR)N[t[0]].avoid.push_back(c);}); }
 for(int l=0;l<NL;l++)for(int k=0;k<NK;k++){ double m=0.51+WC[k]/2; for(int c=0;c<NC;c++){double x=X0+(c%NX)*G,y=Y0+(c/NX)*G; if(x<X0+m||x>X1-m||y<Y0+m||y>Y1-m)own[l][k][c]=-2; for(auto&h:H)if(hypot(x-h[0],y-h[1])<h[2]+WC[k]/2+.02)own[l][k][c]=-2;}
  for(int i=0;i<np;i++){auto&p=P[i]; if(!onl(p,l))continue; double m2=CLR+WC[k]/2; int o=p.net<0?10000+i:p.net; around(p.x,p.y,p.w/2+m2,p.h/2+m2,[&](int c,double x,double y){ if(dist(p,x,y)<m2) claim(own[l][k],c,o);});} }
 for(auto&p:P){ double m=p.f?.45:.37; around(p.x,p.y,p.w/2+m,p.h/2+m,[&](int c,double x,double y){if(dist(p,x,y)<m)novia[c]=1;}); int g=p.net>=0?N[p.net].grp:0; if(g)around(p.x,p.y,p.w/2+.8,p.h/2+.8,[&](int c,double x,double y){if(dist(p,x,y)<.8)shal[g][c]=1;}); }
 vector<int> ord; for(int i=0;i<nn;i++)if(N[i].mode!=2&&(N[i].pads.size()>1))ord.push_back(i);
 auto span=[&](int n){double a=1e9,b=-1e9,c=1e9,d=-1e9;for(int p:N[n].pads){a=min(a,P[p].x);b=max(b,P[p].x);c=min(c,P[p].y);d=max(d,P[p].y);}return b-a+d-c;};
 sort(ord.begin(),ord.end(),[&](int x,int y){int gx=N[x].mode==1,gy=N[y].mode==1; if(gx!=gy)return gx<gy; return span(x)<span(y);});
 vector<uint8_t> on(nn,0); int best=1<<30,bi=0; vector<Route> keep;
 for(int it=0;it<120;it++){ double pres=0.6*pow(1.18,it); if(pres>60)pres=60; int done=0;
  for(int n:ord){ bool bad=!on[n]; if(on[n]&&it>0){ for(auto&p:R[n].paths)for(int v:p)if(occ[v/NC][N[n].cls][v%NC]>1){bad=true;break;} for(int v:R[n].vias)for(int l=0;l<NL;l++)if(occ[l][1][v]>1)bad=true; }
   if(!bad&&it%6)continue; if(on[n])stamp(n,-1); on[n]=0; if(route(n,pres)){stamp(n,1);on[n]=1;done++;} }
  long conf=0; for(int n:ord)if(on[n]){ for(auto&p:R[n].paths)for(int v:p)if(occ[v/NC][N[n].cls][v%NC]>1){conf++;hist[v/NC][v%NC]+=1.f;} for(int v:R[n].vias)for(int l=0;l<NL;l++)if(occ[l][1][v]>1){conf++;hist[l][v]+=2.f;} } else conf+=100000;
  fprintf(stderr,"it %d rerouted %d conflicts %ld\n",it,done,conf); if(conf<best){best=conf;keep=R;bi=it;} if(!conf&&it>=3)break; if(it-bi>=15){fprintf(stderr,"no new best for 15 passes, stop\n");break;} }
 for(int n:ord)if(on[n])stamp(n,-1); R=keep; for(int n:ord)if(R[n].ok)stamp(n,1); FILE*o=fopen(a[2],"w"); double len=0;int nv=0;
 for(int n:ord){ for(auto&p:R[n].paths){ size_t i=0; while(i+1<p.size()){ size_t j=i+1; int dx=p[j]%NC%NX-p[i]%NC%NX,dy=p[j]%NC/NX-p[i]%NC/NX; while(j+1<p.size()&&p[j+1]%NC%NX-p[j]%NC%NX==dx&&p[j+1]%NC/NX-p[j]%NC/NX==dy)j++;
   int A=p[i]%NC,B=p[j]%NC; double x1=X0+(A%NX)*G,y1=Y0+(A/NX)*G,x2=X0+(B%NX)*G,y2=Y0+(B/NX)*G; len+=hypot(x2-x1,y2-y1); fprintf(o,"T %d %d %.3f %.3f %.3f %.3f %.2f\n",n,p[i]/NC,x1,y1,x2,y2,WC[N[n].cls]); i=j; } }
  sort(R[n].vias.begin(),R[n].vias.end()); R[n].vias.erase(unique(R[n].vias.begin(),R[n].vias.end()),R[n].vias.end());
  for(int v:R[n].vias){nv++;fprintf(o,"V %d %.3f %.3f\n",n,X0+(v%NX)*G,Y0+(v/NX)*G);} }
 // AGND stitching on a 5 mm grid (nearest free spot within 2 mm), outside the PGND pour
 int ag=-1; for(int i=0;i<nn;i++)if(N[i].mode==1)ag=i; vector<int> used=R[ag].vias; int ns=0;
 for(int n=0;n<nn;n++)if(n!=ag&&N[n].mode!=2)for(int v:R[n].vias)used.push_back(v);
 for(double y=Y0+2.5;y<Y1-2;y+=5)for(double x=X0+2.5;x<X1-2;x+=5){ int bc=-1;double bd=1e9; around(x,y,2,2,[&](int c,double a,double d){ double e=hypot(a-x,d-y); if(e>=bd||e>2)return; if(a>PZ[0]-.6&&a<PZ[2]+.6&&d>PZ[1]-.6&&d<PZ[3]+.6)return; if(novia[c])return; for(int l=0;l<NL;l++){int o=own[l][1][c]; if(o!=-1&&o!=ag)return; if(occ[l][1][c])return;} for(int v:used)if(hypot(v%NX-c%NX,v/NX-c/NX)<30)return; bd=e;bc=c;});
  if(bc>=0){used.push_back(bc);ns++;fprintf(o,"V %d %.3f %.3f\n",ag,X0+(bc%NX)*G,Y0+(bc/NX)*G);} }
 fprintf(stderr,"%d stitching vias\n",ns);
 fprintf(stderr,"best conflicts %d, %.0f mm, %d vias\n",best,len,nv); }
