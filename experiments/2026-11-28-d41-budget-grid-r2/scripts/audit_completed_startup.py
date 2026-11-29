"""Read-only startup/decision audit of the frozen completed-run manifest."""
import argparse
import gzip
import json
import tarfile
from pathlib import Path

BASE = Path('/opt/marketclash-generalization')


def inspect(records):
    bots = [b for row in records for b in row['bots'].values()]
    failures = [b for b in bots if any('startup error:' in e for e in b.get('error_samples', []))]
    permission = [b for b in failures if any('PermissionError' in e and '/bots/' in e for e in b.get('error_samples', []))]
    return {'simulations': len(records), 'bot_days': len(bots),
            'decisions': sum(b.get('decisions',0) for b in bots),
            'disabled_bot_days': sum(bool(b.get('disabled')) for b in bots),
            'startup_failure_bot_days': len(failures), 'permission_failure_bot_days': len(permission),
            'error_examples': list(dict.fromkeys(e for b in failures for e in b.get('error_samples', [])))[:4]}


def main(args):
    if args.output.resolve() == args.manifest.resolve():raise ValueError('Output must differ from manifest')
    manifest=json.loads(args.manifest.read_text()); results=[]
    if args.archives:
        for request in manifest:
            path=Path(request['path'])
            if path.parent != BASE/'archives-r2-primary':raise ValueError('Wrong archive path')
            row={'run_id':request['run_id'],'rounds':[]}
            with tarfile.open(path,'r|gz') as archive:
                for member in archive:
                    if member.isfile() and member.name.endswith('/private_metrics.json.gz'):
                        with gzip.GzipFile(fileobj=archive.extractfile(member)) as f:records=json.load(f)
                        row['rounds'].append({'round':int(Path(member.name).parent.name),**inspect(records)})
            results.append(row);args.output.write_text(json.dumps(results)+'\n')
            print(json.dumps({'run_id':row['run_id'],'rounds':len(row['rounds']),
                              'permission_failures':sum(r['permission_failure_bot_days'] for r in row['rounds'])}),flush=True)
    else:
        for job in manifest[args.node]:
            run=BASE/('grid-r2-'+args.node)/'runs'/job['run_id'];row={'run_id':job['run_id'],'rounds':[]}
            for r in range(job['rounds']+1):
                with gzip.open(run/'rounds'/f'{r:02d}'/'private_metrics.json.gz','rt') as f:records=json.load(f)
                row['rounds'].append({'round':r,**inspect(records)})
            results.append(row);args.output.write_text(json.dumps(results)+'\n')
            print(json.dumps({'run_id':row['run_id'],'rounds':len(row['rounds']),
                              'permission_failures':sum(r['permission_failure_bot_days'] for r in row['rounds'])}),flush=True)


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--manifest',type=Path,required=True)
    p.add_argument('--archives',action='store_true');p.add_argument('--node',choices=['fourcore','twocore'])
    p.add_argument('--output',type=Path,required=True);main(p.parse_args())
