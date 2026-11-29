"""Fetch a credential-free progress snapshot, including unfinished paid phases."""

import json
import subprocess

from deploy import REMOTE, ROOT, SSH

SCRIPT = r"""
import json, statistics, shutil
from pathlib import Path
from datetime import datetime, timezone
root=Path('/opt/marketclash-generalization')
out={'utc':datetime.now(timezone.utc).isoformat(),'disk_free_bytes':shutil.disk_usage(root).free}
launch=root/'launch-status.json'
out['launch']=json.loads(launch.read_text()) if launch.exists() else None
for stage in ('timing-pilot','data'):
 p=root/stage
 if not p.exists(): continue
 states=[json.loads(f.read_text()) | {'run_id':f.parent.name} for f in p.glob('runs/*/status.json')]
 rows=[]
 for f in p.glob('runs/*/rounds/*/players/*/requests.jsonl'):
  for line in f.read_text().splitlines():
   try: rows.append(json.loads(line))
   except json.JSONDecodeError: pass
 complete=[json.loads(f.read_text()) for f in p.glob('runs/*/rounds/*/players/*/completed.json')]
 rounds=[json.loads(f.read_text()) | {'run_id':f.parents[2].name} for f in p.glob('runs/*/rounds/*/completed.json')]
 out[stage]={'states':states,'edits_completed':len(complete),'http_attempts':len(rows),
             'http_errors':sum('error_type' in x for x in rows),
             'cost_usd':sum(x.get('usage',{}).get('cost',0) for x in rows),
             'input_tokens':sum(x.get('usage',{}).get('prompt_tokens',0) for x in rows),
             'output_tokens':sum(x.get('usage',{}).get('completion_tokens',0) for x in rows),
             'mean_http_seconds':statistics.fmean(x['seconds'] for x in rows) if rows else None,
             'completed_edits':complete,'completed_competitions':rounds}
cal=root/'calibration'
out['calibration']={'completed_probes':[f.parent.name for f in cal.glob('*/completed.json')],
                    'finished':(cal/'result.json').exists()}
if (cal/'result.json').exists(): out['calibration']['results']=json.loads((cal/'result.json').read_text())['results']
print(json.dumps(out))
"""

if __name__ == "__main__":
    result = subprocess.run(
        [*SSH, f"{REMOTE}/venv/bin/python -"], input=SCRIPT, capture_output=True, text=True, check=True
    )
    data = json.loads(result.stdout)
    path = ROOT / "experiments/2026-11-28-d41-budget-grid/analysis/progress.json"
    path.write_text(json.dumps(data, indent=2) + "\n")
    print(
        json.dumps(
            {
                k: {a: b for a, b in v.items() if a not in ("completed_edits", "completed_competitions")}
                if isinstance(v, dict)
                else v
                for k, v in data.items()
            },
            indent=2,
        )
    )
