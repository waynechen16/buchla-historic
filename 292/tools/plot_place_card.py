"""Draw the card-version placement from kicad/292-place-card.json (written by gen_place_card.py):
plot_place_card.py <json> <png> <title>. System python3 with matplotlib. Both boards are seen from the front (the parts on
the back are not mirrored), so the card drawing lies on the control board drawing as it is."""
import json,sys,math,re,matplotlib
matplotlib.use("Agg"); import matplotlib.pyplot as plt; from matplotlib.patches import Rectangle,Circle
matplotlib.rcParams['font.sans-serif']=['Arial Unicode MS']
P=json.load(open(sys.argv[1])); x0,y0,x1,y1=P["outline"]
SENS=re.compile(r"(NA|NB|SS|SC|SUM|INB|INC|FB7|FB8|X|T|NI9|CVC|SG|LK|C4S)_|SUMP|SUMN")
RAIL={"AGND","PGND","V+","V-","VL","LGND","+12V","-12V"}
def col(r):
    for k,c in (("U","#e3b341"),("VC","#9467bd"),("C","#5b9bd5"),("R","#d9736f"),("TP","#7fbf7f"),("J","#ffe08a")):
        if r.startswith(k): return c
    return "#a0a0a0"
def mst(pts):
    inn=[pts[0]]; out=pts[1:]; e=[]
    while out:
        a,b=min(((a,b) for a in inn for b in out),key=lambda t:math.dist(t[0],t[1])); e.append((a,b)); inn.append(b); out.remove(b)
    return e
def rats(ax,fps,skip=lambda f:False):
    nets={}
    for f in fps:
        if skip(f): continue
        for p in f["pads"]:
            if p[5] and p[5] not in RAIL and not p[5].startswith("unconnected") and not p[5].startswith("SPARE"): nets.setdefault(p[5],[]).append((p[0],p[1]))
    tot=ts=0
    for n,pts in nets.items():
        pts=list(dict.fromkeys(pts))
        if len(pts)<2: continue
        s=bool(SENS.match(n))
        for a,b in mst(pts):
            ax.plot([a[0],b[0]],[a[1],b[1]],color="#c00000" if s else "#3a6fb0",lw=.8 if s else .4,alpha=.9 if s else .45,zorder=5)
            tot+=math.dist(a,b); ts+=math.dist(a,b)*s
    return tot,ts
fig,axs=plt.subplots(1,2,figsize=(26,16.5),gridspec_kw=dict(width_ratios=[1,1.05]))
# ---- control board ----
ax=axs[0]; ax.add_patch(Rectangle((x0,y0),x1-x0,y1-y0,fill=False,lw=1.5,ec="k"))
for ox,oy,w,h,c in P["cards"]:
    ax.add_patch(Rectangle((ox,oy),w,h,fc="#eef4fb",ec="#2f5d8a",lw=1.4,ls="--",zorder=0)); ax.text(ox+w/2,oy+h/2,"通道卡 "+c,ha="center",va="center",fontsize=26,color="#2f5d8a",alpha=.28,zorder=1)
for f in P["control"]:
    a,b,c,e=f["bb"]
    if not f["back"]:
        ax.add_patch(Rectangle((a,b),c-a,e-b,fc="none",ec="#9a9a9a",lw=.7,zorder=2)); ax.text((a+c)/2,b+1.2,f["ref"],ha="center",va="top",fontsize=5,color="#8a8a8a",zorder=2)
        for p in f["pads"]:
            if p[4]: ax.add_patch(Circle(p[:2],max(p[2],p[3])/2,fc="#555",ec="none",alpha=.6,zorder=3))
    else:
        sock=f["val"].endswith("socket")
        if f["ref"].startswith("H"):
            ax.add_patch(Circle(((a+c)/2,(b+e)/2),(c-a)/2,fc="#c8c8c8",ec="k",lw=1,zorder=4)); ax.text((a+c)/2,(b+e)/2,"螺柱",ha="center",va="center",fontsize=6,zorder=6); continue
        ax.add_patch(Rectangle((a,b),c-a,e-b,fc=col(f["ref"]),ec="k",lw=.6,alpha=.85,zorder=4))
        if sock:
            for p in f["pads"]:
                ax.add_patch(Rectangle((p[0]-p[2]/2,p[1]-p[3]/2),p[2],p[3],fc="#8a5a00",ec="none",zorder=5))
                ax.text(p[0],(a+c)/2*0+(b+e)/2,re.sub("_[ABCD]$","",p[5]),rotation=90,ha="center",va="center",fontsize=4.3,color="k",zorder=6)
        else:
            ax.text((a+c)/2,(b+e)/2,f["ref"],ha="center",va="center",fontsize=6.5 if (c-a)*(e-b)>20 else 4.6,rotation=90 if (e-b)>(c-a)*1.4 else 0,zorder=6)
            for p in f["pads"]:
                if p[4]: ax.add_patch(Circle(p[:2],max(p[2],p[3])/2,fc="#333",ec="none",zorder=5))
tot,ts=rats(ax,P["control"])
ax.text(x0,y1+2.2,f"藍線 = 控制板上要走的連線（不含電源與地），直線總長 {tot/1000:.2f} m",fontsize=9)
ax.set_xlim(x0-2,x1+2); ax.set_ylim(y1+4,y0-2); ax.set_aspect("equal")
ax.set_title("控制板（從正面看）：灰框 = 正面的面板零件與它們的焊腳；彩色 = 背面手焊的零件；黃色 = 背面的貼片母座；虛線 = 通道卡",fontsize=11)
# ---- card ----
ax=axs[1]; _,_,w,h,_=P["cards"][0]; ax.add_patch(Rectangle((0,0),w,h,fill=False,lw=1.5,ec="k"))
for f in P["card"]:
    a,b,c,e=f["bb"]; hdr=f["val"].endswith("header")
    ax.add_patch(Rectangle((a,b),c-a,e-b,fc="#ffe08a" if hdr else col(f["ref"]),ec="k",lw=.6,alpha=.9 if hdr else .55,zorder=2))
    if f["ref"].startswith("H"): continue
    if not hdr: ax.text((a+c)/2,(b+e)/2,f["ref"],ha="center",va="center",fontsize=11 if (c-a)*(e-b)>30 else 7,rotation=90 if (e-b)>(c-a)*1.4 else 0,zorder=4)
    for p in f["pads"]:
        if p[4]: ax.add_patch(Circle(p[:2],max(p[2],p[3])/2,fc="#444",ec="none",alpha=.8,zorder=3))
sx,sy=P["standoff"]; ax.add_patch(Circle((sx,sy),3.0,fc="w",ec="k",lw=1.2,zorder=6)); ax.add_patch(Circle((sx,sy),1.6,fc="#ddd",ec="k",lw=.8,zorder=7)); ax.text(sx,sy+4.3,"M3 螺柱孔",ha="center",fontsize=9,zorder=7)
for x,y,n in P["cpin"]: ax.text(x,y+(-2.0 if y<h/2 else 2.0),n,rotation=90,ha="center",va="bottom" if y<h/2 else "top",fontsize=9,color="#7a4b00")
tot,ts=rats(ax,P["card"])
ax.text(0,h+4.6,f"連線（不含電源與地）直線總長 {tot:.0f} mm；紅色 = 高阻抗／敏感節點 {ts:.0f} mm",fontsize=10)
ax.set_xlim(-2,w+2); ax.set_ylim(h+5.5,-5.5); ax.set_aspect("equal")
ax.set_title(f"通道卡 {w:.0f} × {h:.0f} mm（四張相同，放大圖；從正面看過去，零件全在背面；黃色 = 正面的 1×8 排針）",fontsize=11)
fig.suptitle(sys.argv[3],fontsize=15); plt.tight_layout(); plt.savefig(sys.argv[2],dpi=110)
