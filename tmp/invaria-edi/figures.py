from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch, Rectangle
from PIL import Image, ImageOps

ROOT = Path.cwd()
HERE = Path(__file__).resolve().parent
plt.rcParams.update({"font.family":"DejaVu Sans","font.size":9,"text.color":"#202020",
                     "axes.labelcolor":"#202020","savefig.dpi":310})

def flow(name, bands, paths, *, height=2.55):
    fig=plt.figure(figsize=(6,height))
    ax=fig.add_axes([.015,.025,.97,.95],xlim=(0,100),ylim=(0,100))
    ax.axis("off")
    n=len(bands)
    centers={}
    box_sizes={}
    for row,items in enumerate(bands):
        for col,item in enumerate(items):
            key,label,*detail=item
            x=(col+.5)*100/len(items)
            y=(n-row-.5)*100/n
            width=100/len(items)-6
            if len(items)==1: width=65
            bh=43 if n==1 else min(23,62/n)
            label_delta=8.3 if n==1 else 3.1
            detail_delta=8.3 if n==1 else 3.9
            centers[key]=(x,y)
            box_sizes[key]=(width,bh)
            ax.add_patch(FancyBboxPatch((x-width/2,y-bh/2),width,bh,
                         boxstyle="round,pad=.36,rounding_size=1.6",facecolor="#f3f3f3",edgecolor="#202020",
                         linewidth=.9,zorder=2))
            ax.text(x,y+(label_delta if detail else 0),label,ha="center",va="center",weight="bold",fontsize=8.4,zorder=3)
            if detail: ax.text(x,y-detail_delta,detail[0],ha="center",va="center",fontsize=7.1,zorder=3)
    for a,b,*opts in paths:
        x,y=centers[a]; tx,ty=centers[b]
        w,h=box_sizes[a]; tw,th=box_sizes[b]
        dx,dy=tx-x,ty-y
        if abs(dy)<1:
            ap=(x+(w/2 if dx>0 else -w/2),y)
            bp=(tx-(tw/2 if dx>0 else -tw/2),ty)
        else:
            # Attach to opposite row boundaries and place labels above the links.
            ap=(x,y+(h/2 if dy>0 else -h/2))
            bp=(tx,ty-(th/2 if dy>0 else -th/2))
        ax.add_patch(FancyArrowPatch(ap,bp,arrowstyle="-|>",mutation_scale=11,linewidth=1.0,
                     linestyle="--" if opts and opts[0] else "-",color="#292929",zorder=1))
    fig.savefig(HERE/(name+".png"),facecolor="white")
    plt.close(fig)

flow("overview",[[("intake","Choose source","Repository or fixture"),("scan","Analyze","Graph and findings"),("review","Review and compare","Source-backed record")]],
     [("intake","scan"),("scan","review")],height=1.14)
flow("incremental",[[("a","Core scan","Source to report"),("b","Evidence and review","Rules and persistence"),("c","Investigation Studio","Questions and comparison")]],
     [("a","b"),("b","c")],height=1.25)
flow("architecture",[
    [("ui","Browser workspace","Next.js and React"),("api","API and job submission","FastAPI"),("queue","Bounded job queue","One local worker")],
    [("db","Persistent report store","PostgreSQL or SQLite"),("policy","Candidate admission","Evidence and coverage"),("parser","Static analyzer","Tree-sitter and rules")],
    [("docs","Business context","Separate input records"),("advisor","Optional advisory layer","Guidance and Gemma")]],
    [("ui","api"),("api","queue"),("queue","parser"),("parser","policy"),("policy","db"),
     ("docs","db",True),("advisor","policy",True)],height=2.6)
flow("context",[[("u","Reviewer","Inputs and review requests"),("s","Invaria","Local analysis boundary"),("o","Review outputs","Scan, Studio and export")]],
    [("u","s"),("s","o")],height=1.15)
flow("dfd1",[
    [("code","Repository source","Public repository or fixture"),("doc","Business upload","Context input")],
    [("intake","1. Intake and inventory"),("static","2. Static scan"),("store","3. Save report")],
    [("ctx","Context metadata","Separate from source evidence"),("review","4. Review and export")]],
    [("code","intake"),("intake","static"),("static","store"),("doc","ctx",True),("store","review")],height=2.45)
flow("dfd2",[
    [("source","2.1 Source inventory"),("parse","2.2 Parse and map"),("test","2.3 Propose candidates")],
    [("text","Source interval lookup"),("verify","2.5 Verify excerpts"),("gate","2.4 Check rule evidence")],
    [("fail","Warning or rejection"),("result","Verified candidate")]],
    [("source","parse"),("parse","test"),("test","gate"),("gate","verify"),("source","text"),
     ("text","verify"),("verify","fail"),("verify","result")],height=2.55)
flow("erd",[
    [("scan","Scan","PK id · JSON result payload")],
    [("docs","Scan document","PK id · FK scan_id"),("review","Review event","PK id · FK scan_id"),("job","Studio job","PK id · scan and baseline FKs")]],
    [("scan","docs"),("scan","review"),("scan","job")],height=2.05)
def use_cases():
    fig,ax=plt.subplots(figsize=(6,2.65))
    ax.set(xlim=(0,100),ylim=(0,100));ax.axis("off")
    from matplotlib.patches import Ellipse, Circle
    ax.add_patch(Rectangle((28,8),69,88,fill=False,linewidth=1.0))
    ax.text(62,90,"Invaria workspace",weight="bold",ha="center",fontsize=9)
    ax.add_patch(Circle((12,61),3.3,fill=False))
    ax.plot([12,12],[57,43],color="black");ax.plot([6,18],[52,52],color="black")
    ax.plot([12,7],[43,34],color="black");ax.plot([12,17],[43,34],color="black")
    ax.text(12,24,"Local reviewer",ha="center",fontsize=8)
    for x,y,label in [(48,73,"Submit scan"),(78,73,"Inspect evidence"),(48,49,"Record review"),(78,49,"Investigate path"),(48,25,"Compare revisions"),(78,25,"Export report")]:
        ax.add_patch(Ellipse((x,y),26,17,facecolor="#f1f1f1",edgecolor="#222",zorder=2))
        ax.text(x,y,label,ha="center",va="center",fontsize=7.8,zorder=3)
        ax.plot([18,x-12],[50,y],color="#363636",lw=.65,zorder=1)
    fig.savefig(HERE/"usecase.png",bbox_inches="tight",pad_inches=.08)
    plt.close(fig)
use_cases()
def sequence():
    fig,ax=plt.subplots(figsize=(6,2.8))
    ax.set(xlim=(0,100),ylim=(0,104));ax.axis("off")
    xs=[12,37,62,87]
    for x,label in zip(xs,["Workspace","API","Worker","Report store"]):
        ax.add_patch(Rectangle((x-10,88),20,10,fill=False))
        ax.text(x,93,label,ha="center",va="center",fontsize=8)
        ax.plot([x,x],[10,88],linestyle="--",color="#444",linewidth=.8)
    for i,(a,b,label) in enumerate([(0,1,"Submit"),(1,0,"Return scan ID"),(1,2,"Queue and claim"),(2,3,"Persist result"),(0,1,"Poll / open"),(1,0,"Return saved report")]):
        y=80-i*12
        ax.annotate("",xy=(xs[b],y),xytext=(xs[a],y),arrowprops={"arrowstyle":"->","color":"#222"})
        ax.text((xs[a]+xs[b])/2,y+2,label,ha="center",va="bottom",fontsize=7.2)
    fig.savefig(HERE/"sequence.png",bbox_inches="tight",pad_inches=.08)
    plt.close(fig)
sequence()
flow("deploy",[
    [("client","Reviewer workstation","Browser over loopback")],
    [("web","Web container","Port 3001"),("api","API and worker","Port 8001"),("db","Database container","PostgreSQL with pgvector")],
    [("ollama","Host-local model service","Optional Ollama access")]],
    [("client","web"),("web","api"),("api","db"),("api","ollama",True)],height=2.45)
flow("classes",[[("graph","Scan report","Manifest, coverage and graph"),("finding","Finding","Rule and decision metadata"),("ev","Evidence","Source location and excerpt")]],
    [("graph","finding"),("finding","ev")],height=1.05)
flow("state",[
    [("q","Queued","Validated request"),("r","Running","Work claimed"),("c","Completed","Result persisted")],
    [("fail","Failed","Error, timeout or interrupted job")]],
    [("q","r"),("r","c"),("r","fail")],height=1.95)
flow("tasks",[
    [("a","Scope and fixtures"),("b","Source inventory"),("c","Graph extraction")],
    [("f","Review and comparison"),("e","Persistent report"),("d","Evidence admission")],
    [("g","Regression and report"),("o","Optional guidance")]],
    [("a","b"),("b","c"),("c","d"),("d","e"),("e","f"),("f","g"),("o","f",True)],height=2.43)
def timeline():
    fig,ax=plt.subplots(figsize=(6,1.72))
    ax.axis("off");ax.set(xlim=(0,100),ylim=(0,100))
    ax.plot([12,88],[53,53],color="#222",lw=1)
    for x,d,l in [(13,"23 Sep 2026","Initial MVP"),(37,"05 Oct 2026","Evidence and\nworkspace"),(68,"06 Dec 2026","Investigation\nStudio"),(88,"EDI draft","Evaluation\nand report")]:
        ax.scatter([x],[53],color="#333",s=22,zorder=3)
        ax.text(x,65,d,ha="center",fontsize=8,weight="bold")
        ax.text(x,39,l,ha="center",fontsize=7.5)
    ax.text(50,13,"Milestones in sequence. Spacing is illustrative.",ha="center",fontsize=7.2)
    fig.savefig(HERE/"timeline.png",bbox_inches="tight",pad_inches=.08)
    plt.close(fig)
timeline()
flow("intake",[[("a","Select and resolve","Public source or fixture"),("b","Inventory eligible text","Files, sizes and hashes"),("c","Extract typed structure","Routes, handlers and operations")]],
     [("a","b"),("b","c")],height=1.30)
flow("gate",[
    [("a","Rule candidate"),("b","Required kinds present?"),("c","Snapshot excerpt consistent?")],
    [("x","Warning / discard"),("v","Persist as verified evidence")]],
    [("a","b"),("b","c"),("b","x",True),("c","x",True),("c","v")],height=2.2)
flow("path",[[("route","Route","Saved graph start"),("handler","Handler","Extracted relationship"),("op","Operation","Referenced source"),("resource","Resource","Saved graph destination")]],
     [("route","handler"),("handler","op"),("op","resource")],height=1.37)

def comparisons():
    fig,ax=plt.subplots(figsize=(6,1.45))
    groups=[[20,4,20,0],[24,4,16,0],[20,20,0,4]]
    left=[0,0,0]
    for group,clr,label in zip(zip(*groups),["#333","#8e8e8e","#c2c2c2","#eeeeee"],
          ["Correct decision","Expected unknown","Incorrect decision","Avoidable unknown"]):
        ax.barh([2,1,0],group,left=left,color=clr,edgecolor="#202020",linewidth=.5,label=label)
        for y,n,offset in zip([2,1,0],group,left):
            if n: ax.text(offset+n/2,y,str(n),ha="center",va="center",fontsize=8,color="white" if clr=="#333" else "black")
        left=[v+n for v,n in zip(left,group)]
    ax.set(xlim=(0,44),xticks=[0,11,22,33,44],yticks=[0,1,2],yticklabels=["Full","Semantic only","Rule–file–line"])
    ax.tick_params(length=0,labelsize=7)
    ax.legend(loc="upper center",bbox_to_anchor=(.45,1.50),ncol=2,frameon=False,fontsize=7)
    for s in ax.spines.values(): s.set_visible(False)
    fig.subplots_adjust(left=.20,right=.98,bottom=.20,top=.67)
    fig.savefig(HERE/"comparisonplot.png")
    plt.close(fig)
comparisons()

import json
raw=json.loads((ROOT/"tmp/invaria-publication/benchmark.json").read_text())["scaling"]
fig,axes=plt.subplots(1,2,figsize=(6,2.05))
for ax,m,title in zip(axes,["direct","worker"],["Direct analysis","Isolated worker"]):
    x=[int(k) for k in raw]
    ax.plot(x,[raw[str(v)][m]["median"] for v in x],color="#202020",marker="o",lw=1,label="Median")
    ax.plot(x,[raw[str(v)][m]["p95"] for v in x],color="#6b6b6b",marker="s",lw=1,linestyle="--",label="p95")
    ax.set_title(title,fontsize=8,weight="bold")
    ax.set_xlabel("Files / routes",fontsize=7)
    ax.set_xticks([10,50,100,200])
    ax.tick_params(labelsize=7)
    ax.grid(axis="y",alpha=.25)
    ax.legend(frameon=False,fontsize=6.8)
axes[0].set_ylabel("Milliseconds",fontsize=8)
fig.tight_layout()
fig.savefig(HERE/"timings.png")
plt.close(fig)

for name in ("findings","evidence","compare"):
    src=ROOT/"output/playwright"/f"edi-{name}.png"
    if src.exists():
        with Image.open(src) as im:
            image=ImageOps.grayscale(im.convert("RGB"))
            image.save(HERE/f"live{name}.png")


