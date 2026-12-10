"""Draw the three-board placement from kicad/292-place3.json (written by gen_place3.py): plot_place3.py <json> <png> <title>.
System python3 with matplotlib; both boards seen from the front (the main board's back parts are not mirrored)."""
import json,sys,math,re,matplotlib
matplotlib.use("Agg"); import matplotlib.pyplot as plt; from matplotlib.patches import Rectangle,Circle
matplotlib.rcParams['font.sans-serif']=['Arial Unicode MS']
P=json.load(open(sys.argv[1])); C={"fps":P["control"]}; M={"fps":P["main"]}
x0,y0,x1,y1=P["outline"]
SENS=re.compile(r"(NA|NB|SS|SC|SUM|INB|INC|FB7|FB8|X|T|NI9|CVC|SG|LK|C4S)_|SUMP|SUMN")
RAIL={"AGND","PGND","V+","V-","VL","LGND","+12V","-12V"}
def col(f):
    r=f["ref"]
    if r.startswith("U"): return "#e3b341"
    if r.startswith("VC"): return "#9467bd"
    if r.startswith("C"): return "#5b9bd5"
    if r.startswith("R"): return "#d9736f"
    if r.startswith("J") or r.startswith("H"): return "#8c8c8c"
    return "#a0a0a0"
def mst(pts):
    if len(pts)<2: return []
    inn=[pts[0]]; out=pts[1:]; e=[]
    while out:
        a,b=min(((a,b) for a in inn for b in out),key=lambda t:math.dist(t[0],t[1])); e.append((a,b)); inn.append(b); out.remove(b)
    return e
def draw(ax,B,title,main):
    ax.add_patch(Rectangle((x0,y0),x1-x0,y1-y0,fill=False,lw=1.5,ec="k"))
    if main:
        for k,(bx,by,bw,bh) in enumerate(P["blocks"]): ax.add_patch(Rectangle((bx,by),bw,bh,fill=True,fc="#f4f7fb",ec="#5b7fa6",lw=1,ls="--",zorder=0)); ax.text(bx+1,by+2.2,"通道 "+"ABCD"[k],ha="left",fontsize=12,color="#2f5d8a",zorder=7)
    for f in B["fps"]:
        a,b_,c,e=f["bb"]; conn=(f["val"].startswith("2x") and f["ref"]!="J14") or f["ref"].startswith("H")
        ax.add_patch(Rectangle((a,b_),c-a,e-b_,fc="#ffe9a8" if conn else col(f),ec="k",lw=.5,alpha=.5 if not conn else .9,zorder=2))
        big=(c-a)*(e-b_)>30
        if not conn: ax.text((a+c)/2,(b_+e)/2,f["ref"],ha="center",va="center",fontsize=7 if big else 4.2,rotation=90 if (e-b_)>(c-a)*1.4 else 0,zorder=4)
        for p in f["pads"]:
            if p[4]: ax.add_patch(Circle(p[:2],max(p[2],p[3])/2,fc="#444",ec="none",alpha=.75,zorder=3))
    for x,y,k,n in P["hpin"]:
        horiz=k in("TL","TR","BL"); up=(y<P["hdr"][k][1])
        if horiz: ax.text(x,y+(-1.5 if up else 1.5),n,rotation=90,ha="center",va="bottom" if up else "top",fontsize=4.6,color="#7a4b00",zorder=6)
        else: ax.text(x+(-1.5 if x<P["hdr"][k][0] else 1.5),y,n,ha="right" if x<P["hdr"][k][0] else "left",va="center",fontsize=4.6,color="#7a4b00",zorder=6)
    sx,sy=P["spacer"]; ax.add_patch(Circle((sx,sy),1.6,fc="w",ec="k",lw=1,zorder=5)); ax.text(sx,sy+3.2,"M3 螺柱",ha="center",fontsize=5.5)
    if True:
        nets={}
        for f in B["fps"]:
            for p in f["pads"]:
                if p[5] and p[5] not in RAIL and not p[5].startswith("unconnected") and not p[5].startswith("SPARE"): nets.setdefault(p[5],[]).append((p[0],p[1]))
        tot=0; ts=0
        for n,pts in nets.items():
            s=bool(SENS.match(n))
            for a,b_ in mst(list(dict.fromkeys(pts))):
                ax.plot([a[0],b_[0]],[a[1],b_[1]],color="#c00000" if s else "#3a6fb0",lw=.7 if s else .35,alpha=.9 if s else .45,zorder=5)
                tot+=math.dist(a,b_); ts+=math.dist(a,b_)*s
        ax.text(x0,y1+2.2,f"連線（不含電源與地）直線總長 {tot/1000:.2f} m；紅色 = 高阻抗／敏感節點 {ts/1000:.2f} m",fontsize=8)
    ax.set_xlim(x0-2,x1+2); ax.set_ylim(y1+4,y0-2); ax.set_aspect("equal"); ax.set_title(title,fontsize=12)
fig,axs=plt.subplots(1,2,figsize=(24,16.5))
draw(axs[0],C,"控制板（從正面看）：正面 = 面板零件；黃色 = 背面的母座",False)
draw(axs[1],M,"主板（從正面看過去，不鏡像）：零件全在背面；黃色 = 正面的公排針；虛線框 = 四個相同的通道區",True)
fig.suptitle(sys.argv[3],fontsize=15); plt.tight_layout(); plt.savefig(sys.argv[2],dpi=120)
