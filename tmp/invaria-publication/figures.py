from pathlib import Path
import json
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyArrowPatch, Rectangle
from matplotlib.ticker import ScalarFormatter, FixedLocator, NullLocator

HERE = Path(__file__).parent
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 9, "savefig.dpi": 360,
                     "text.color": "#162c40", "axes.labelcolor": "#162c40"})

def diagram(name, ratio, nodes, links, *, paper=False):
    w = 3.38 if paper else 5.30
    fig = plt.figure(figsize=(w, w/ratio), facecolor="white")
    ax = fig.add_axes([0, 0, 1, 1], xlim=(0, 100), ylim=(0, 100))
    ax.axis("off")
    edge = "#274860" if paper else "black"
    for a,b,dashed in links:
        ax.add_patch(FancyArrowPatch(a,b, arrowstyle="-|>", mutation_scale=9,
                     color=edge, lw=.85, linestyle="--" if dashed else "-",
                     shrinkA=0, shrinkB=0))
    for x,y,bw,bh,label,subtitle in nodes:
        ax.add_patch(Rectangle((x-bw/2,y-bh/2),bw,bh,linewidth=.85,
                              edgecolor=edge,facecolor="#edf4f8" if paper else "white"))
        ax.text(x,y+bh*.20 if subtitle else y,label,ha="center",va="center",
                fontsize=7.7 if paper else 9.2,fontweight="bold",color=edge)
        if subtitle:
            ax.text(x,y-bh*.16,subtitle,ha="center",va="center",color=edge,
                    fontsize=6.3 if paper else 8.0,linespacing=1.14)
    fig.savefig(HERE/(name+".png"))
    plt.close(fig)

diagram("patent1", 4846320/3096260, [
    (18,85,30,15,"1.1","Repository selection"),(50,85,30,15,"1.2","Source snapshot"),
    (82,85,30,15,"1.3","Isolated parser"),(82,56,30,15,"1.4","Typed graph"),
    (50,56,30,15,"1.5","Rule evaluation"),(18,56,30,15,"1.6","Source verification"),
    (18,25,30,15,"1.7","Scan record"),(50,25,30,15,"1.8","Reviewer interface"),
    (82,25,30,15,"1.9","Report export")],
    [((33,85),(35,85),False),((65,85),(67,85),False),((82,77.5),(82,63.5),False),
     ((67,56),(65,56),False),((35,56),(33,56),False),((18,48.5),(18,32.5),False),
     ((33,25),(35,25),False),((65,25),(67,25),False)])

diagram("patent2", 4846320/3553968, [
    (18,89,30,12,"2.1","Typed operation graph"),(82,89,30,12,"2.2","Declared policy metadata"),
    (18,70,30,12,"2.3","Candidate generation"),(50,70,30,12,"2.4","Rule evidence gate"),
    (18,49,30,12,"2.5","Snapshot line index"),(50,49,30,12,"2.6","Source verification"),
    (82,49,30,12,"2.7","Rejection reason"),(50,28,30,12,"2.8","Verified candidate"),
    (18,17,30,12,"2.9","Optional advisory review"),(50,8,30,12,"2.10","Decision ledger")],
    [((18,83),(18,76),False),((74,83),(59,76),True),((33,70),(35,70),False),
     ((50,64),(50,55),False),((33,49),(35,49),False),((59,64),(74,55),False),
     ((65,49),(67,49),False),((50,43),(50,34),False),((50,22),(50,14),False),
     ((35,26),(25,23),True),((25,11),(35,8),True),((82,43),(65,10),False)])


diagram("patent3", 4846320/2557780, [
    (24,77,38,18,"3.1","Saved scan record"),(76,77,38,18,"3.2","Optional baseline scan"),
    (50,50,44,18,"3.3","Investigation service"),
    (24,20,38,18,"3.4","Source-linked evidence path"),(76,20,38,18,"3.5","Comparison report")],
    [((24,68),(35,59),False),((76,68),(65,59),False),
     ((35,41),(24,29),False),((65,41),(76,29),False)])

diagram("paper1", 3090672/2131877, [
    (25,87,44,20,"Commit snapshot","Bounded source intake"),
    (75,87,44,20,"Parser worker","Express + typed graph"),
    (75,62,44,20,"Decision gate","Evidence kinds + controls"),
    (25,62,44,20,"Source verifier","Path, range, excerpt"),
    (25,37,44,20,"Scan record","Ledger, graph, coverage"),
    (75,37,44,20,"Advisory review","Guidance + optional model"),
    (25,12,44,20,"Investigation Studio","Trace and comparison"),
    (75,12,44,20,"Reviewer export","JSON or Markdown")],
    [((47,87),(53,87),False),((75,77),(75,72),False),
     ((53,62),(47,62),False),((25,52),(25,47),False),
     ((47,59),(60,47),True),((53,37),(47,37),True),
     ((25,27),(25,22),False),((47,12),(53,12),False)],paper=True)

fig, ax = plt.subplots(figsize=(3.32,1.75))
fig.subplots_adjust(left=.275,right=.965,top=.81,bottom=.28)
colors = ["#366381","#bbd4e3","#be8648"]
labels = ["Expected finding","No expected finding","Unsupported"]
for i,(v,label,c) in enumerate(zip([[3,3],[3,2],[0,1]],labels,colors)):
    start = [0,0] if i==0 else ([3,3] if i==1 else [6,5])
    ax.barh([1,0],v,left=start,color=c,height=.5,label=label,linewidth=.5,edgecolor="white")
    for y,x,width in zip([1,0],start,v):
        if width: ax.text(x+width/2,y,str(width),ha="center",va="center",color="white" if i==0 else "#162c40",fontsize=8)
ax.set(yticks=[0,1],yticklabels=["Frozen","Regression"],xlim=(0,6),xticks=range(7),xlabel="Cases")
ax.tick_params(axis="both",length=0,labelsize=7.2,pad=3)
ax.xaxis.label.set_size(7.4)
for s in ax.spines.values(): s.set_visible(False)
fig.legend(loc="upper center", bbox_to_anchor=(.5, .99), ncol=3,frameon=False,fontsize=5.9,
          columnspacing=.75,handletextpad=.3,handlelength=1.25)
fig.savefig(HERE/"paper2.png")
plt.close(fig)

data = json.loads((HERE/"benchmark.json").read_text())
sizes = list(map(int,data["scaling"]))
fig, axes = plt.subplots(2,1,figsize=(3.03,2.85),sharex=True)
fig.subplots_adjust(left=.235,right=.955,top=.86,bottom=.18,hspace=.72)
fig.supylabel("Elapsed time (ms)", x=.025,fontsize=7.4)
for ax,mode,title in zip(axes,["direct","worker"],["In-process analyzer","Isolated analyzer worker"]):
    values = [data["scaling"][str(n)][mode] for n in sizes]
    ax.plot(sizes,[v["median"] for v in values],marker="o",color="#2f678d",lw=1.25,ms=3.25,label="Median")
    ax.plot(sizes,[v["p95"] for v in values],marker="s",color="#a7652f",lw=1.1,ls="--",ms=2.8,label="95th percentile")
    ax.set_title(title,loc="left",fontsize=7.4,pad=3,fontweight="bold")
    ax.set_xscale("log")
    ax.xaxis.set_major_locator(FixedLocator(sizes))
    ax.xaxis.set_minor_locator(NullLocator())
    ax.xaxis.set_major_formatter(ScalarFormatter())
    ax.tick_params(axis="both",labelsize=6.75,length=2,pad=2)
    ax.grid(axis="y",alpha=.27)
    ax.set_axisbelow(True)
    for side in ["right","top"]: ax.spines[side].set_visible(False)
axes[1].set_xlabel("Files and routes (one route per file)",fontsize=7.2,labelpad=2)
handles,labels = axes[0].get_legend_handles_labels()
fig.legend(handles,labels,loc="upper center",bbox_to_anchor=(.57,.997),ncol=2,frameon=False,fontsize=6.7)
fig.savefig(HERE/"paper3.png")


