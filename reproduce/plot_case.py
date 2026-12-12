"""Plot the twelve-agent case and check how each selection rule performed."""
from pathlib import Path
import csv
from collections import Counter,defaultdict
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import MaxNLocator
path=Path(__file__).parent/'data'/'histories.csv'
groups=defaultdict(list)
with path.open() as f:
    for r in csv.DictReader(f):
        groups[r['run'],r['agent']].append(r)
for records in groups.values():
    records.sort(key=lambda r:int(r['round']))
subject=('D41-S5-P12-R15-T30-G01-20261206','lambda')
outcomes=defaultdict(Counter)
for key,rows in groups.items():
    final=rows[-1]
    for env in ['deepseek','minimax']:
        def gain(r,split,e):
            return float(r[split+'_'+e])-float(final[split+'_'+e])
        def validation(r):
            return min(gain(r,'val',e) for e in ('solo',env))
        best=max(rows,key=validation)
        if validation(best)<=1e-8:
            best=final
            outcome='keep final'
        else:
            delta=[gain(best,'test',e) for e in ('solo',env)]
            outcome=''.join('+' if d>0 else '-' if d<0 else '=' for d in delta)
        outcomes[final['N'],env][outcome]+=1
        if key==subject:
            print('Case, selected with',env,'round',best['round'])
for setting, counts in outcomes.items():
    print('Solo / multiplayer test gain signs',setting,dict(counts))
case=groups[subject]
for i in [7,8,14,15]:
    print('Round',i,[round(float(case[i-1]['test_'+name]),2) for name in ('solo','deepseek','minimax')])
plt.rcParams.update({'font.family':'DejaVu Sans','pdf.fonttype':42,'font.size':12,
 'axes.spines.top':False,'axes.spines.right':False,'axes.spines.bottom':False,'axes.spines.left':False,
 'xtick.color':'#233641','ytick.color':'#233641','axes.titlecolor':'#111e28'})
fig,axes=plt.subplots(1,3,figsize=(10.5,3.25))
fig.subplots_adjust(left=.067,right=.988,bottom=.23,top=.78,wspace=.285)
for ax,(name,title,marks) in zip(axes,[('solo','Solo',[-60,0,60]),('deepseek','DeepSeek opponents',[0,75,150]),('minimax','MiniMax opponents',[0,300,600])]):
    rounds=list(range(5,16))
    profit=[float(case[i-1]['test_'+name]) for i in rounds]
    ax.set_xlim(4.7,15.35)
    ax.axvspan(4.7,7.5,color='#e1edf4',zorder=0)
    ax.set_yticks(marks)
    ax.grid(axis='y',lw=.75,color='#cdd6dc')
    ax.axhline(0,lw=.85,color='#92a4ad')
    ax.set_axisbelow(True)
    ax.plot(rounds,profit,'-o',c='#006495',lw=2.2,ms=5,zorder=2)
    ax.plot([7,8],profit[2:4],c='#b94705',lw=2.8,marker='o',ms=6.9,zorder=3)
    ax.plot(14,profit[9],marker='D',color='#143041',markersize=7.5,markeredgecolor='white',zorder=4)
    ax.set_xticks([5,7,8,10,12,14,15])
    ax.tick_params(length=0,pad=5,labelsize=11.4)
    ax.set_title(title,weight='bold',pad=12,fontsize=13.5,loc='left')
    ax.margins(y=.13)
fig.text(.5,.026,'Development round',ha='center',size=13,color='#233641')
for ext in ('png','pdf'):
    fig.savefig('strategy-change.'+ext,bbox_inches='tight',pad_inches=.045,dpi=220,facecolor='white')
