from pathlib import Path
import matplotlib
matplotlib.use("Agg")
from matplotlib import pyplot as plt
from matplotlib.ticker import PercentFormatter

folder = Path.cwd()
plt.rcParams.update({"font.family":"DejaVu Sans", "font.size":12,
                     "axes.spines.right":False,"axes.spines.top":False,
                     "axes.spines.left":False,"axes.linewidth":.7,
                     "pdf.fonttype":42,"axes.edgecolor":"#8f9da7",
                     "xtick.color":"#233641","ytick.color":"#233641"})
sizes=[2,4,8,12]
from results import histories
runs, complete = histories()
hist = [len(runs[n]) for n in sizes]
coded = [len(complete[n]) for n in sizes]
adopt = [sum(r["implements"] for r in complete[n]) for n in sizes]
removed = [sum(r["implements_removed"] for r in complete[n]) for n in sizes]
all_up = [sum(r["all"] for r in runs[n]) for n in sizes]
def mixed_signs(row):
    changes = [row["first_"+d] for d in ("solo", "deepseek", "minimax")]
    return min(changes) < 0 < max(changes)
mixed = [sum(mixed_signs(r) for r in runs[n]) for n in sizes]
def joint(env):
    return [sum(r[env+"_both"] for r in runs[n]) for n in sizes]
def pct(count,denom=hist):
    return [100*a/b for a,b in zip(count,denom)]
series=[
    ("A  Final vs. first version", "All three improved", "Mixed outcomes",
     pct(all_up),pct(mixed)),
    ("B  Joint selection", "Solo + DeepSeek", "Solo + MiniMax",
     pct(joint("deepseek")),pct(joint("minimax"))),
    ("C  A/B conversion", "Ever implemented", "Removal among adopters",
     pct(adopt,coded),pct(removed,adopt))]
fig, axes=plt.subplots(1,3,figsize=(10.2,3.92),sharey=True)
fig.subplots_adjust(left=.066,right=.986,top=.683,bottom=.196,wspace=.145)
blue,orange="#006495","#ba4805"
for i,(ax,(title,label1,label2,a,b)) in enumerate(zip(axes,series)):
    ax.set_title(title,fontsize=13.2,loc="left",pad=0,y=1.410,fontweight="bold",color="#111e28")
    ax.set_xlim(-.23,3.23)
    ax.set_ylim(-4,101)
    ax.set_xticks(range(4),sizes)
    ax.set_yticks([0,25,50,75,100])
    ax.yaxis.set_major_formatter(PercentFormatter(xmax=100,decimals=0))
    ax.spines["bottom"].set_visible(False)
    ax.tick_params(axis="both",length=0,pad=3,labelsize=12.3)
    ax.grid(axis="y",color="#d4dce2",lw=.85)
    ax.set_axisbelow(True)
    ax.plot(range(4),a,marker="o",color=blue,ms=8.4,linewidth=2.4,label=label1)
    ax.plot(range(4),b,marker="s",mfc="white",mec=orange,mew=1.9,
            color=orange,ms=6.5,ls=(0,(3.4,2.0)),linewidth=2.15,label=label2)
    ax.legend(loc="lower left",bbox_to_anchor=(-.017,1.064),frameon=False,
              borderaxespad=0,borderpad=0,handlelength=1.65,fontsize=12.3,
              labelspacing=.38,handletextpad=.5)
    for j,values,color,delta in [(0,a,blue,10),(1,b,orange,10)]:
        if i==0 and j==1:continue
        if i==1 and j==0:delta=-20
        if i==0:color="#26333e";delta=17
        ax.annotate(f"{values[-1]:.1f}%",(3,values[-1]),(-1,delta),textcoords='offset points',
                    color=color,ha='right',fontsize=11.9,fontweight='bold')
fig.text(.523,.027,"Number of agents during development",fontsize=13.2,ha="center",va="bottom",color="#111e28")
for fmt in ["pdf","png"]:
    fig.savefig(folder/f'group-size.{fmt}',dpi=240,facecolor="white",bbox_inches="tight",pad_inches=.04)
