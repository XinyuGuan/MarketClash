"""Render a validated cluster snapshot as local Markdown and JSON records."""
import argparse
import collections
import json
import os
import tempfile
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

ZONE=ZoneInfo('America/Los_Angeles')
NODES={'primary':'16 核','fourcore':'4 核','twocore':'2 核'}
ACTIVE={'running','editing','competing'}


def timestamp(value):
    return datetime.fromisoformat(value).astimezone(ZONE).strftime('%Y-%m-%d %H:%M:%S %Z') if value else '—'


def label(run):
    return f"R{run['round_limit']:02d}-T{run['turn_cap']:02d}-rep{run['repeat_number']:02d}"


def stage(run):
    state=run['state']
    if state=='running':return f"初始评测 {run['current_simulations_written']}/{run['simulations_per_round']}"
    if state=='competing':return f"对局评分 {run['current_simulations_written']}/{run['simulations_per_round']}"
    return {'pending':'等待运行','editing':'修改代码','completed':'已完成','error':'异常停止',
            'invalid':'基础设施故障，本次尝试无效'}.get(state,state)


def cell(value):
    return str(value).replace('|','\\|').replace('\n',' ')


def table(headers,rows):
    return '\n'.join(['| '+' | '.join(headers)+' |','|'+'|'.join('---' for _ in headers)+'|']+
                     ['| '+' | '.join(cell(v) for v in row)+' |' for row in rows])


def validate(snapshot,design):
    runs=[run for node in snapshot['nodes'] for run in node['runs']]
    expected={j['run_id']:j for j in design['jobs']}
    ids=[r['run_id'] for r in runs]
    if len(ids)!=len(set(ids)) or set(ids)!=set(expected):
        raise ValueError('Snapshot must contain every planned run exactly once')
    for node in snapshot['nodes']:
        if node['jobs']!=len(node['runs']):raise ValueError('Node run count mismatch')
        for run in node['runs']:
            job=expected[run['run_id']]
            if run['run_id'] not in design['assignment'][node['node']]:raise ValueError('Wrong node assignment')
            if any(run[key]!=job[source] for key,source in [('round_limit','rounds'),('turn_cap','step_limit'),('repeat','repeat')]):
                raise ValueError('Condition differs from frozen job')
            if run['completed_rounds']>run['round_limit'] or run['completed_edits']>4*run['round_limit']:
                raise ValueError('Completion count exceeds plan')
            if run['state']=='completed' and (run['completed_rounds']!=run['round_limit'] or run['completed_edits']!=4*run['round_limit']):
                raise ValueError('Completed run has incomplete artifacts')
    if snapshot['total_jobs']!=len(runs) or snapshot['completed_edits']!=sum(r['completed_edits'] for r in runs):
        raise ValueError('Aggregate count mismatch')
    if snapshot['completed_runs']!=sum(r['state']=='completed' for r in runs):
        raise ValueError('Completed run aggregate mismatch')
    return runs


def atomic_text(path,text):
    path.parent.mkdir(parents=True,exist_ok=True)
    fd,name=tempfile.mkstemp(dir=path.parent,prefix='.'+path.name)
    try:
        with os.fdopen(fd,'w') as stream:stream.write(text)
        os.replace(name,path)
    finally:
        if os.path.exists(name):os.unlink(name)


def write_progress(snapshot,experiment):
    design=json.loads((experiment/'configs/cluster.json').read_text())
    runs=validate(snapshot,design)
    snapshot['version']=2
    snapshot['updated_utc']=max(n['utc'] for n in snapshot['nodes'])
    snapshot['planned_edits']=sum(4*j['rounds'] for j in design['jobs'])
    counts=collections.Counter(r['state'] for r in runs)
    active=[r for r in runs if r['state'] in ACTIVE]
    errors=[r for r in runs if r['state']=='error']
    invalid=[r for r in runs if r['state']=='invalid']
    review=[r for r in runs if r.get('audit',{}).get('snapshot_review')]
    progress=experiment/'progress'
    json_text=json.dumps(snapshot,indent=2,ensure_ascii=False)+'\n'
    when=timestamp(snapshot['updated_utc'])
    serial=datetime.fromisoformat(snapshot['updated_utc']).strftime('%Y%m%dT%H%M%S%fZ')
    atomic_text(progress/'history'/f'{serial}.json',json_text)
    atomic_text(progress/'latest.json',json_text)
    # Historical links and tools continue to resolve to the same generated data.
    atomic_text(experiment/'analysis/progress.json',json_text)
    node_rows=[]
    for node in snapshot['nodes']:
        name=node['node'];states=node['states'];services=node['services']
        training_services=[services.get('marketclash-r2-'+name),services.get('marketclash-r2-'+name+'-recovery')]
        training='运行中' if 'active' in training_services else '未运行'
        node_rows.append([NODES[name],node['jobs'],states.get('completed',0),
            sum(states.get(s,0) for s in ACTIVE),states.get('pending',0),states.get('error',0),states.get('invalid',0),
            f"系统 {node['disk_free_bytes']/1e9:.1f} GB" + (f"；数据 {node['data_disk']['free_bytes']/1e9:.1f} GB" if node.get('data_disk') else ''),training])
    summary=f'''# 训练进度

更新时间：**{when}**。这是采集时的快照；下方命令会读取三台服务器日志并更新本页和全部任务表。

[实验说明](../README.md) · [全部 {len(runs)} 条任务](runs.md) · [机器可读记录](latest.json) · [实验总索引](../../README.md)

## 整体进度

'''+table(['指标','数值'],[
        ['完成且未被判无效的轨迹',f"{counts['completed']} / {len(runs)}"],
        ['正在运行',len(active)],['等待运行',counts['pending']],['异常停止',len(errors)],
        ['基础设施故障无效尝试（原始材料保留）',len(invalid)],
        ['存在保存期间文件变化，需复核的轨迹（与无效项可能重叠）',len(review)],
        ['已保存 agent 开发阶段，含无效尝试',f"{snapshot['completed_edits']} / {snapshot['planned_edits']}"],
        ['当前保留尝试已记录 API 费用（含无效）',f"${snapshot['cost_usd']:.4f}"],
        ['已废弃尝试已记录 API 费用',f"${snapshot['discarded_attempt_cost_usd']:.4f}"],
        ['已记录 API 费用合计',f"${snapshot['total_recorded_cost_usd']:.4f}"],
        ['已有完成代码快照缺失数',sum(len(r['missing_snapshots']) for r in runs)],
    ])+'''

每条轨迹有 4 个 agent。一个“开发阶段”是一名 agent 完成一轮代码开发；完整轨迹必须完成全部轮次及对应评分。
费用来自已收到的 API 响应用量，包含缓存输入；服务器租金和未收到用量回执的请求不在该金额内。

## 服务器

'''+table(['服务器','分配轨迹','完成且未判无效','运行中','等待','异常','无效','磁盘剩余','训练服务'],node_rows)+'''

服务器服务显示“运行中”仅表示进程存在；有任务失败时，协调器可能只在等待剩余任务完成，并未继续领取新任务。

## 磁盘预测

'''+table(['服务器','监控时间','预留空间','近期写入速率情景','按该速率到预留线','状态'],[
        [NODES[n['node']],timestamp(n['storage']['utc']),
         f"{n['storage']['reserve_bytes']/1e9:.2f} GB",
         f"{n['storage']['recent_peak_sustained_bytes_per_second']*3600/1e9:.2f} GB/h",
         f"{n['storage']['seconds_to_reserve_at_recent_peak']/60:.0f} 分钟" if n['storage']['seconds_to_reserve_at_recent_peak'] is not None else '尚无速率',
         n['storage']['status']]
        for n in snapshot['nodes'] if n.get('storage')
    ])+'''

服务器每 30 秒采样一次；本页仍是手动采集时的快照。预测使用最近 6 小时内至少持续 5 分钟的写入速率情景，
并列记录 5、15、60 分钟净增长率。失败后临时文件释放不会抹掉此前的高写入速率。
预留线用于运维预警，不能保证并发解压峰值都能容纳；突发写入可能更早耗尽空间。
磁盘监控只记录和预警。16 核机恢复调度器另有新任务准入保护：系统盘至少剩 6 GiB、
数据盘至少剩 20 GiB，且 `/data` 必须是独立磁盘，否则暂停领取新轨迹；在途模型调用不被中断。
新任务的工作区、模拟解压和输出临时目录均使用 `/data`，每轮完整代码快照保存在该盘，原路径保留为链接。

'''+table(['数据盘','监控时间','剩余空间','预留空间','状态'],[
        [NODES[n['node']]+' /data',timestamp(n['data_storage']['utc']),
         f"{n['data_storage']['free_bytes']/1e9:.1f} GB",f"{n['data_storage']['reserve_bytes']/1e9:.1f} GB",n['data_storage']['status']]
        for n in snapshot['nodes'] if n.get('data_storage')
    ])+'''

## 正在运行的任务

编号中的 R 是总轮数，T 是每名 agent 每轮的交互上限，rep 后的数字是第几次重复，从 1 开始。
“当前轮”包括正在进行的开发或评分；只有评分完成后才计入“完成轮数”。第 0 轮是初始程序评测。
评分进度的 64 次模拟来自 32 个随机日 × 2 套身份安排。

'''+table(['任务','服务器','当前轮 / 总轮数','完成轮数','当前阶段','备注'],[
        [label(r),NODES[r['node']],f"{r['round']} / {r['round_limit']}",r['completed_rounds'],stage(r),
         '删除旧尝试后从头重跑' if r['restarted_from_scratch'] else '—'] for r in active
    ])+'\n'
    if errors:
        summary+='\n## 异常任务\n\n'+table(['任务','服务器','错误'],[
            [label(r),NODES[r['node']],r.get('error','未记录错误内容')] for r in errors])+'\n'
    if invalid:
        summary+='\n## 有效性审计纠正\n\n'
        summary+='此前完成标记不等于评测有效。主机权限错误使 bot 无法启动，相关尝试已单列为无效，原始数据未删除。'
        summary+='主机队列已停止；4 核、2 核继续。保存一致性问题另作复核，不能由代码语法正常直接推断训练未受影响。'
        summary+='见[完整审计](../analysis/snapshot-consistency-audit-20261129.md)。\n\n'
        summary+=table(['任务','服务器','原执行状态','判定'],[
            [label(r),NODES[r['node']],r.get('execution_state'),r['error']] for r in invalid])+'\n'
    summary+='''
## 更新方法

在仓库根目录运行：

```bash
python experiments/2026-11-28-d41-budget-grid-r2/scripts/progress_cluster.py
```

此命令只读取远程记录，不启动训练、模拟或模型调用。三台节点均读取成功、任务清单通过核对后才发布新快照；失败时保留原表及其时间戳。每次更新另存一份 `history/` 快照。

## 统计口径

- 正式清单固定为 200 条，含尚未开始的任务；一次重跑仍属于原来的那次重复，不增加正式样本数。
- 三条曾经中断并续跑的旧运行目录已按用户要求删除；当前表只统计从头重跑后的代码、会话和评分。旧费用单独列示。
- `latest.json` 保存每条任务的配置、节点、启动与活动时间、状态、轮数、用量、重跑标记和服务器材料路径。
- HTTP 错误累计数包含随后重试成功的请求，不能直接当作失败轨迹数。失败轨迹以 `state=error` 为准。
- 原始代码与逐日材料保留在服务器。已完成主机轨迹按归档回执上传和校验；`archived` 表示存在该回执。
- `analysis/progress.json` 是兼容旧链接的自动副本，不单独维护。
'''
    atomic_text(progress/'README.md',summary)
    ordered=sorted(runs,key=lambda r:(r['round_limit'],r['turn_cap'],r['repeat']))
    detailed=f'''# 全部训练任务

更新时间：**{when}**。[当前运行概览](README.md) · [完整 JSON 记录](latest.json)

正式清单共 {len(runs)} 条：5 种总轮数 × 5 种交互上限 × 8 次独立重复，每条任务包含 4 个 agent。
编号 `R05-T20-rep01` 表示总共 5 轮、每人每轮最多 20 次模型交互、第 1 次重复。
其原始运行标识为 `budget-D41-k4-r5-t20-rep00`，完整标识和远程路径保存在 JSON 中。

“阶段完成”按 agent 计数，总数为 4 × 总轮数。费用只属于当前正式尝试；废弃尝试费用在概览中单独统计。

'''+table(['任务','服务器','当前轮 / 总轮数','状态','完成轮数','开发阶段完成','HTTP 尝试','API 费用','备注'],[
        [label(r),NODES[r['node']],f"{r['round'] if r['round'] is not None else '—'} / {r['round_limit']}",stage(r),
         r['completed_rounds'],f"{r['completed_edits']} / {r['planned_edits']}",r['http_attempts'],f"${r['cost_usd']:.4f}",
         '从头重跑' if r['restarted_from_scratch'] else ('已校验归档' if r['archived'] else '—')]
        for r in ordered])+'\n'
    atomic_text(progress/'runs.md',detailed)


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--snapshot',type=Path,required=True)
    parser.add_argument('--experiment',type=Path,default=Path(__file__).resolve().parents[1])
    args=parser.parse_args()
    write_progress(json.loads(args.snapshot.read_text()),args.experiment)
