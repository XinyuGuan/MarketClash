"""Collect all three node manifests; no source-code, prompts, or secrets printed."""
import json
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from zoneinfo import ZoneInfo
from pathlib import Path
from deploy_release import remote,data_root,ROOT,REL

def main():
    def fetch(host):return host,json.loads(remote(host,'cat '+data_root(host)+'/progress.json'))
    with ThreadPoolExecutor(3) as pool:nodes=dict(pool.map(fetch,['primary','fourcore','twocore']))
    out=ROOT/REL/'progress';out.mkdir(exist_ok=True)
    merged={'collected_pacific':datetime.now(ZoneInfo('America/Los_Angeles')).isoformat(),'nodes':nodes}
    (out/'latest.json').write_text(json.dumps(merged,indent=2)+'\n')
    counts={};rows=[]
    for host,node in nodes.items():
        for state,n in node['counts'].items():counts[state]=counts.get(state,0)+n
        for r in node['runs']:
            rows.append('| '+ ' | '.join(map(str,[r['run_id'],host,r['rounds'],r['step_limit'],r['state']['state'],r['completed_round'],r['completed_actor_phases'],f"${r['cost_usd']:.4f}"]))+' |')
    (out/'runs.md').write_text('# 全部 200 条轨迹\n\n采集时间：'+merged['collected_pacific']+'\n\n| 轨迹 | 节点 | 总轮数 | 交互上限 | 状态 | 完成轮次 | 完成 agent 阶段 | 已完成阶段费用 |\n|---|---|---:|---:|---|---:|---:|---:|\n'+'\n'.join(rows)+'\n')
    lines=['# R3 当前进度','', '采集时间：'+merged['collected_pacific'],'',str(counts),'',
        '费用只汇总已保存完成的 agent 阶段；正在生成及失败请求的费用尚未全部结算。','',
        '| 节点 | 完成开发轮数 | 完成 agent 阶段 | 剩余磁盘 GiB | 第一轮放行 |','|---|---:|---:|---:|---|']
    for h,n in nodes.items():lines.append(f"| {h} | {n['completed_development_rounds']} | {n['completed_actor_phases']} | {n['disk']['data']['free']/1024**3:.1f} | {bool(n['real_round_gate'])} |")
    lines+=['','[200 条任务表](runs.md) · [实验设置与验证记录](../README.md)']
    (out/'README.md').write_text('\n'.join(lines)+'\n');print(json.dumps(counts))
if __name__=='__main__':main()
