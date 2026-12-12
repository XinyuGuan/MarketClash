"""Recompute the report's principal results from archived simulation measurements."""
import csv
import json
import math
import random
import statistics as st
from collections import Counter, defaultdict
from pathlib import Path

DATA = Path(__file__).resolve().parent / "data"
mean = st.fmean


def read(name):
    with (DATA / (name + ".csv")).open() as file:
        return list(csv.DictReader(file))


def group(rows, key):
    groups = defaultdict(list)
    for row in rows:
        groups[key(row)].append(row)
    return groups


def sweep():
    rows = read("sweep")
    finals = [r for r in rows if int(r["final"])]
    runs = group(finals, lambda r: r["run"])
    print(f"\nBudget sweep | {len(rows)} versions, {len(finals)} finals, {len(runs)} runs")
    print("Group, model pairing, N, rounds, calls, runs, group tokens (M), solo profit")
    def settings(run):
        r = run[0]
        return r["family"], r["pairing"], int(r["N"]), int(r["R"]), int(r["T"])
    for config, batch in sorted(group(runs.values(), settings).items()):
        profit = mean(mean(float(r["profit"]) for r in run) for run in batch)
        tokens = mean(float(run[0]["tokens_m"]) for run in batch)
        print(*config, len(batch), f"{tokens:.2f}", f"{profit:.2f}", sep=", ")


def comparison(name, differences):
    pvalue = ""
    try:
        from scipy.stats import wilcoxon
    except ImportError:
        pass
    else:
        p = wilcoxon([round(x, 8) for x in differences]).pvalue
        pvalue = f", Wilcoxon p={p:.4f}"
    print(f"{name}: {sum(x>1e-8 for x in differences)}/{len(differences)} positive, "
          f"median {st.median(differences):+.2f}{pvalue}")


def budgets_and_edits():
    plan = json.loads((DATA / "design.json").read_text())
    scores = {r["game"]: [float(r[k]) if r[k] else None for k in ("alpha", "beta")]
              for r in read("games")}
    print("\nMatched call budgets | competitive minus independent")
    gaps = defaultdict(list)
    matches = []
    for b in plan["blocks"]:
        paired = [scores[j][seat]-scores[j][1-seat] for pair in b["cross"] for seat, j in enumerate(pair)]
        matches.extend(paired)
        gaps["cross"].append(mean(paired))
        for test, jobs in (("panel", b["panel"]), ("solo", [[j] for j in b["solo"]])):
            a, b2, single = [mean(scores[j][0] for j in cells) for cells in jobs]
            gaps[test].append((a+b2)/2 - single)
    for name, values in gaps.items():
        comparison(name, values)
    print(f"Direct wins: {sum(x>0 for x in matches)}/{len(matches)}")
    comparison("parallel control", [(float(r["comp1"])+float(r["comp2"])-float(r["solo1"])-float(r["solo2"]))/2
                                    for r in read("parallel")])

    print("\nTransfer | mean gain per edit, equal weight per run")
    effects = defaultdict(list)
    counts = Counter()
    clean = defaultdict(list)
    for rid, h in plan["history"].items():
        run = defaultdict(list)
        for seat in (0, 1):
            ids = h["versions"][seat]
            def pnl(r, t):
                j = h["grid"][t][r] if seat else h["grid"][r][t]
                return scores[j][seat]
            for r in range(1, len(ids)):
                if ids[r] == ids[r-1]:
                    continue
                run["current"].append(pnl(r,r-1)-pnl(r-1,r-1))
                if r > 1:
                    run["past"].append(mean(pnl(r,t)-pnl(r-1,t) for t in range(r-1)))
                for key in ("solo", "panel"):
                    old, new = h[key][seat][r-1:r+1]
                    if key == "solo":
                        old, new = [old], [new]
                    run[key].append(mean(scores[a][0]-scores[b][0] for a,b in zip(new, old)))
        for key, edits in run.items():
            effects[key].append(mean(edits))
            counts[key] += len(edits)
            if "-G03-" not in rid:  # sensitivity to a failed first-round submission
                clean[key].append(mean(edits))
    for key in ("current","past","solo","panel"):
        print(f"{key}: {counts[key]} edits, {mean(effects[key]):+.2f}")
    print("Past/current gain ratio: %.3f" % (mean(effects["past"])/mean(effects["current"])))
    print("Excluding G03 (current, past, solo, panel):",
          *(f"{mean(clean[k]):+.2f}" for k in ("current","past","solo","panel")))
    replays = [r for r in read("replays") if int(r["changed"])]
    by_run = group(replays, lambda r:r["run"])
    payoffs = [(float(r["own11"])-float(r["own01"]), float(r["opp11"])-float(r["opp01"])) for r in replays]
    print("Both gain:", sum(a>0 and b>0 for a,b in payoffs),
          "Only focal gains and rival loses:", sum(a>0 and b<0 for a,b in payoffs))
    print("Relative margin improves:",sum(a>b for a,b in payoffs),
          "Of those, own profit falls:",sum(b<a<0 for a,b in payoffs))
    for side in ("own","opp"):
        delta = mean(mean(float(r[side+"11"])-float(r[side+"01"]) for r in run) for run in by_run.values())
        print(f"Controlled replay {side}: {len(replays)} edits, {delta:+.2f}")

    return gaps, effects


def histories():
    runs = group(read("histories"), lambda r:(r["run"],r["agent"]))
    sizes = [2,4,8,12]
    deployments = ["solo","deepseek","minimax"]
    by_size = defaultdict(list)
    retained = defaultdict(list)
    outcomes = Counter()
    recovered = 0
    print(f"\nHistory selection | {len(runs)} histories, validation days 1-50, test days 51-100")
    for (run, agent), rows in runs.items():
        rows.sort(key=lambda r:int(r["round"]))
        final = rows[-1]
        n = int(final["N"])
        def gain(row, env, split="test"):
            col = split + "_" + env
            return float(row[col])-float(final[col])
        summary = {"run":run, "all":all(gain(rows[0],e)<0 for e in deployments)}
        full = all(r["implements"] != "" and r["executes"] != "" for r in rows)
        solo_choice = max(rows,key=lambda r:gain(r,"solo","val"))
        for env in deployments:
            summary["first_"+env] = -gain(rows[0],env)
            summary["solo_"+env] = gain(solo_choice,env)
            if env == "solo":
                continue
            def value(r):
                return min(gain(r,"solo","val"),gain(r,env,"val"))
            selected = max(rows,key=value)
            if value(selected) <= 1e-8:
                selected = final
            s,m = gain(selected,"solo"),gain(selected,env)
            summary[env+"_solo"],summary[env+"_mp"] = s,m
            summary[env+"_both"] = s>0 and m>0
            if full and n==12 and env=="minimax" and s>0 and m>0:
                recovered += int(selected["implements"]=="1" and final["implements"]=="0"
                                 and selected["executes"]=="1" and final["executes"]=="0")
        by_size[n].append(summary)
        if not full:
            continue
        flags = {"block":int(final["block"])}
        for k in ("implements","executes"):
            flags[k] = any(int(r[k]) for r in rows)
            flags[k+"_removed"] = flags[k] and not int(final[k])
        retained[n].append(flags)
        if flags["implements_removed"]:
            i = max(i for i,r in enumerate(rows) if int(r["implements"]))
            outcomes["".join("+" if gain(rows[i+1],e)>gain(rows[i],e) else "-" for e in deployments)]+=1
    all_items = [r for items in by_size.values() for r in items]
    print("Final beats round 1 in all three:", sum(r["all"] for r in all_items))
    print("By deployment (solo, DeepSeek, MiniMax):",
          *(sum(r["first_"+e]>0 for r in all_items) for e in deployments))
    for n in sizes:
        items = by_size[n]
        grouped = group(items,lambda r:r["run"])
        def average(key):
            return mean(mean(row[key] for row in run) for run in grouped.values())
        print(f"N={n}: final beats round 1 in all settings {sum(r['all'] for r in items)}/{len(items)}")
        print("  Solo-selected minus final (solo, DeepSeek, MiniMax):",
              *(f"{average('solo_'+k):+.2f}" for k in deployments))
        for env in deployments[1:]:
            print(f"  Joint solo + {env}: {average(env+'_solo'):+.2f}, {average(env+'_mp'):+.2f}, "
                  f"{sum(r[env+'_both'] for r in items)} improve in both")

    print("\nA/B conversion | complete histories only")
    print("Complete histories:",sum(map(len,retained.values())))
    for n in sizes:
        items = retained[n]
        print(f"N={n}, histories={len(items)}",end="")
        for k in ("implements","executes"):
            removed = sum(r[k+"_removed"] for r in items)
            adopted = sum(r[k] for r in items)
            print(f", {k} lost/ever {removed}/{adopted} ({removed/adopted:.1%})",end="")
        print()
    print("Last removals (solo, DeepSeek, MiniMax):",dict(outcomes))
    print("12-agent joint improvements restoring conversion:",recovered)
    for metric in ("adoption","removal"):
        slopes = []
        for block in range(1,9):
            rates = []
            for n in sizes:
                subset = [r for r in retained[n] if r["block"]==block]
                adopted = sum(r["implements"] for r in subset)
                removed = sum(r["implements_removed"] for r in subset)
                rates.append(100*(adopted/len(subset) if metric=="adoption" else removed/adopted))
            slopes.append(st.linear_regression([math.log2(n) for n in sizes],rates).slope)
        rng = random.Random(2026121147)
        draws = [mean(rng.choices(slopes,k=8)) for _ in range(20000)]
        q = st.quantiles(draws,n=40,method="inclusive")
        print(f"{metric}: {mean(slopes):+.1f} percentage points per doubling, 95% CI [{q[0]:.1f}, {q[-1]:.1f}]")

    return by_size, retained


if __name__ == "__main__":
    sweep()
    budgets_and_edits()
    histories()
