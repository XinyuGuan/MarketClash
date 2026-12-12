"""Draw the main trajectory plot from the paper cohort and recorded match outcomes."""
import csv
from collections import defaultdict
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from matplotlib.ticker import StrMethodFormatter
from matplotlib.collections import LineCollection

base = Path(__file__).resolve().parent
with (base / "data/sweep.csv").open() as stream:
    rows = list(csv.DictReader(stream))
for r in rows:
    r["round"] = int(r["round"])
    r["group_tokens_millions"] = float(r["tokens_m"])
    r["mean_pnl"] = float(r["profit"])
    r["is_final"] = bool(int(r["final"]))
palette = {
    "Independent inheritance": "#777777", "2-agent competition": "#2769a7",
    "4-agent competition": "#c37918", "8-agent competition": "#20876c",
    "12-agent competition": "#9b4c96", "Mixed-model pairs": "#ae4842",
}
markers = {"winner": "o", "nonwinner": "s", "not_applicable": "^"}
groups = defaultdict(list)
points = defaultdict(list)
for r in rows:
    run, agent, t = r["run"], r["agent"], r["round"]
    xy = (r["group_tokens_millions"], r["mean_pnl"])
    color = palette[r["family"]]
    groups[run, agent].append((t, xy, color))
    result = r["outcome"]
    points[r["is_final"], markers[result]].append((*xy, color))
paths, line_colors = [], []
for group in groups.values():
    group.sort()
    for a,b in zip(group,group[1:]):
        if b[0] == a[0] + 1:
            paths.append((a[1],b[1]))
            line_colors.append(b[2])
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 10,
                     "axes.spines.top":False,"axes.spines.right":False,
                     "axes.edgecolor":"#444444","axes.linewidth":.7,"pdf.fonttype":42})
fig,axes = plt.subplots(1,2,figsize=(12,6.15))
fig.subplots_adjust(left=.079,right=.988,top=.747,bottom=.11,wspace=.205)
fig.suptitle("Token use and program performance across training groups",
             fontsize=16,weight="bold",y=.991)
colors = [Line2D([],[],color=c,lw=3,label=f) for f,c in palette.items()]
fig.legend(handles=colors,loc="upper center",bbox_to_anchor=(.5,.931),
           frameon=False,ncol=3,handlelength=1.85,columnspacing=2.55,
           handletextpad=.55,labelspacing=.52,fontsize=10.7)
symbols = [Line2D([],[],color="#1c1c1c",marker=m,linestyle="none",label=n,
                  markerfacecolor="white",markersize=6,markeredgewidth=1.05)
           for m,n in [("o","Round winner"),("s","Nonwinner"),("^","Independent program")]]
symbols.extend([Line2D([],[],color="#555555",marker="o",linestyle="--",lw=1.05,
                    markerfacecolor="white",label="Intermediate version",markersize=5.6),
                Line2D([],[],color="#222222",marker="o",linestyle="none",
                    label="Final version",markersize=5.6)])
fig.legend(handles=symbols,loc="upper center",bbox_to_anchor=(.5,.835),
           frameon=False,ncol=5,handlelength=1.55,handletextpad=.4,
           columnspacing=1.45,fontsize=10.2)
lo,hi = min(r["mean_pnl"] for r in rows),max(r["mean_pnl"] for r in rows)
for ax in axes:
    ax.set_axisbelow(True)
    ax.grid(color="#e5e5e5",lw=.55,alpha=.69)
    ax.axhline(0,color="#414141",lw=.85,zorder=.9)
    ax.add_collection(LineCollection(paths,colors=line_colors,alpha=.29,
                                    linewidths=.54,linestyles="--",zorder=1))
    for (final,marker), p in sorted(points.items()):
        x,y,c = zip(*p)
        ax.scatter(x,y,marker=marker,s=22 if final else 6.2,
                   facecolors=c if final else "none",edgecolors="#151515" if final else c,
                   linewidths=.49 if final else .43,alpha=.92 if final else .50,
                   zorder=4 if final else 2)
    ax.yaxis.set_major_formatter(StrMethodFormatter("{x:,.0f}"))
    ax.tick_params(length=3.3,pad=3,labelsize=9.6)
    ax.set_xlim(0,max(r["group_tokens_millions"] for r in rows)*1.04)
    ax.set_xticks(range(0,201,25))
    ax.set_xlabel("Cumulative group tokens (millions)",fontsize=11,labelpad=5)
    ax.set_ylabel("Mean daily solo profit ($)",fontsize=11,labelpad=4)
axes[0].set_ylim(-500,2500)
axes[1].set_ylim(lo-.045*(hi-lo),hi+.045*(hi-lo))
for ext in ("pdf","png"):
    fig.savefig(Path.cwd()/("figure1."+ext),dpi=300,facecolor="white",
                bbox_inches="tight",pad_inches=.06)
plt.close(fig)
