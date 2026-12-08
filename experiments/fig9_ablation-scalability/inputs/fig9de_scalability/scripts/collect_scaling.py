#!/usr/bin/env python3
# Copyright (c) 2026 Jangseon Park, University of California San Diego
# SPDX-License-Identifier: MIT
"""collect_scaling.py <OUT> <results_dir> <label> <machine> <cpu_core>: collect the simulation-speed runs of Fig. 9 (d), (e).
-> x2f_scale.csv (one row per configuration and repetition), x2f_profile.csv (shares of the perf profiles),
   x2f_checks.csv (event counts against the authors' runs, message conservation, spread of the repetitions)."""
import csv, glob, os, re, sys, statistics, collections
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from attribute_misses import CATS, cat_of, parse as parse_flat
OUT, RES, COMMIT, MACHINE, CORE = sys.argv[1:6]
X2E = {"Aeq_N1_M1_S1_sat": 432087549, "Afair_N16_M1_S1_sat": 454343730, "Eq_N1_M16_S1_sat": 409125613, "C_N16_M16_S1_sat": 431043428, "F_N64_M64_S1_sat": 432565030}
PNAME = {"Aeq_N1_M1_S1_sat": "P1", "Afair_N16_M1_S1_sat": "P2", "Eq_N1_M16_S1_sat": "P3", "C_N16_M16_S1_sat": "P4", "F_N64_M64_S1_sat": "P5"}
def parse_run(rl):
    s = open(rl, errors="ignore").read(); s = re.sub(r"\x1b\[[0-9;]*m", "", s)
    g = lambda rx, cast=float, d=None: (cast(re.search(rx, s).group(1)) if re.search(rx, s) else d)
    d = dict(wall=g(r"wall_real_s=([\d.]+)"), rss_kb=g(r"max_rss_kb=(\d+)", int), tasks=g(r"tasks_executed=(\d+)", int), maxp=g(r"max_pending_tasks=(\d+)", int),
             init_s=g(r"wall_init_s=([\d.]+)"), loop_s=g(r"wall_loop_s=([\d.]+)"), exit_ok="exit=0" in s, reads=g(r"completed_reads=(\d+)", int), writes=g(r"completed_writes=(\d+)", int), bytes=g(r"bytes=(\d+)", int))
    ticks = [int(x) for x in re.findall(r"Total Ticks: (\d+)", s)]; d["sim_us"] = max(ticks) / 1e6 if ticks else None
    sent = re.findall(r"HostTraceDownwardModule: sent=(\d+) pending_read=(\d+) pending_write=(\d+)", s); instr = [int(x) for x in re.findall(r"Total Instructions: (\d+)", s)]
    d["nhosts_seen"] = len(sent); d["nreq"] = sum(instr)
    d["conserved"] = int(len(sent) > 0 and all(int(p1) == 0 and int(p2) == 0 for _, p1, p2 in sent) and len(instr) == len(sent) and all(int(a) == b for (a, _, _), b in zip(sent, instr)) and (d["reads"] or 0) + (d["writes"] or 0) == sum(instr))
    parts = re.split(r"Device: (CXL_MEM_TYPE3_\d+), Device ID", s); dev = {}
    for i in range(1, len(parts) - 1, 2):
        k = int(parts[i].split("_")[-1]); body = parts[i + 1].split("Device: ")[0]; dev[k] = sum(int(x) for x in re.findall(r"\[UpMemBus (?:READ|WRITE)\] pop=(\d+)", body))
    d["per_dev_req"] = dev; return d
rows = []; runs = collections.defaultdict(dict)
for rl in sorted(glob.glob(os.path.join(OUT, "*_sat", "rep*", "run.log"))):
    pdir = os.path.dirname(os.path.dirname(rl)); name = os.path.basename(pdir); rep = int(os.path.basename(os.path.dirname(rl))[3:])
    m = re.match(r"(\w+?)_N(\d+)_M(\d+)_S(\d+)_(\w+)$", name); sweep, N, M, S, load = m.group(1), int(m.group(2)), int(m.group(3)), int(m.group(4)), m.group(5)
    d = parse_run(rl); runs[name][rep] = d
    if not d["exit_ok"] or not d["loop_s"]: continue
    per_dev = {k: v * 64 / (d["sim_us"] * 1e-6) / 2**30 for k, v in d["per_dev_req"].items()} if d["sim_us"] else {}
    rows.append(dict(sweep=sweep, N=N, M=M, S=S, load=load, rep=rep, exit_ok=int(d["exit_ok"]), wall_s=d["wall"], startup_s=d["init_s"], loop_s=d["loop_s"], sim_time_us=d["sim_us"], events=d["tasks"],
        events_per_s=round(d["tasks"] / d["loop_s"], 1), slowdown=(d["loop_s"] / d["sim_us"]) if d["sim_us"] else None, req_per_s=round(d["nreq"] / d["loop_s"], 1), peak_rss_mb=round(d["rss_kb"] / 1024, 1) if d["rss_kb"] else None,
        max_pending_tasks=d["maxp"], total_bw_gib=round(d["nreq"] * 64 / (d["sim_us"] * 1e-6) / 2**30, 3) if d["sim_us"] else None, per_host_bw_gib="", per_dev_bw_gib=";".join(f"{per_dev[k]:.2f}" for k in sorted(per_dev)),
        read_lat_ns="", write_lat_ns="", msg_conserved=d["conserved"], requests=d["nreq"], git_commit=COMMIT, config_path=f"configs/{name}.yaml", machine=MACHINE, stats_collection="false", cpu_core=CORE))
cols = ["sweep","N","M","S","load","rep","exit_ok","wall_s","startup_s","loop_s","sim_time_us","events","events_per_s","slowdown","req_per_s","peak_rss_mb","max_pending_tasks","total_bw_gib","per_host_bw_gib","per_dev_bw_gib","read_lat_ns","write_lat_ns","msg_conserved","requests","git_commit","config_path","machine","stats_collection","cpu_core"]
with open(os.path.join(RES, "x2f_scale.csv"), "w", newline="") as f: w = csv.DictWriter(f, fieldnames=cols); w.writeheader(); w.writerows(rows)
# checks + medians
order = sorted(runs, key=lambda n: (int(re.search(r"_N(\d+)", n).group(1)) * int(re.search(r"_M(\d+)", n).group(1)), n))
med = {}; checks = []
print("| config | reps | events (all reps equal?) | vs X2e | conserved | loop_s median | (max-min)/median | ns/event | max pending | RSS MB |"); print("|---|---|---|---|---|---|---|---|---|---|")
for name in order:
    rs = [d for d in runs[name].values() if d["exit_ok"] and d["loop_s"]]
    if not rs: continue
    loops = [d["loop_s"] for d in rs]; mloop = statistics.median(loops); ev = {d["tasks"] for d in rs}; spread = (max(loops) - min(loops)) / mloop
    x2e = "n/a" if name not in X2E else ("same" if X2E[name] in ev and len(ev) == 1 else f"DIFF (X2e {X2E[name]})")
    med[name] = dict(loop=mloop, events=rs[0]["tasks"], maxp=max(d["maxp"] for d in rs), rss=max(d["rss_kb"] for d in rs) / 1024, spread=spread)
    checks.append(dict(config=name, P=PNAME.get(name, ""), reps=len(rs), events=rs[0]["tasks"], events_equal_across_reps=int(len(ev) == 1), x2e_events=X2E.get(name, ""), matches_x2e=x2e, msg_conserved=int(all(d["conserved"] for d in rs)),
        loop_s_median=round(mloop, 2), loop_s_all=";".join(f"{x:.2f}" for x in loops), spread=round(spread, 4), spread_over_5pct=int(spread > 0.05), ns_per_event=round(mloop * 1e9 / rs[0]["tasks"], 1), max_pending=med[name]["maxp"], rss_mb=round(med[name]["rss"], 1)))
    print(f"| {name} {PNAME.get(name, '')} | {len(rs)} | {rs[0]['tasks']:,} ({'yes' if len(ev) == 1 else 'NO'}) | {x2e} | {'yes' if all(d['conserved'] for d in rs) else 'NO'} | {mloop:.1f} | {spread*100:.1f}% | {mloop*1e9/rs[0]['tasks']:.0f} | {med[name]['maxp']:,} | {med[name]['rss']:.0f} |")
with open(os.path.join(RES, "x2f_checks.csv"), "w", newline="") as f: w = csv.DictWriter(f, fieldnames=list(checks[0].keys())); w.writeheader(); w.writerows(checks)
LABEL = {"libsystem (kernel, dyld, misc)": "OS / libc"}
prow = []; print("\n| profile | samples | unclassified % | Statistics % | sampled loop s | unsampled median s | overhead |"); print("|---|---|---|---|---|---|---|")
for name in order:
    pd = os.path.join(OUT, f"profile_{name}"); flat = os.path.join(pd, "report_flat.txt")
    if not os.path.exists(flat) or name not in med: continue
    total, per = parse_flat(flat); bycat = collections.Counter()
    for s_, n_ in per.items(): bycat[cat_of(s_)] += n_
    d = parse_run(os.path.join(pd, "run.log")); m_ = med[name]; nspe = m_["loop"] * 1e9 / m_["events"]
    for c, _ in CATS + [("Other", "")]:
        prow.append(dict(config=PNAME.get(name, name), stats_collection="false", rep=1, category=LABEL.get(c, c), self_pct=round(100 * bycat[c] / total, 2), self_ns_per_event=round(nspe * bycat[c] / total, 1), inclusive_pct="", samples=total,
            loop_wall_s=d["loop_s"], loop_wall_unsampled_s=round(m_["loop"], 2), sampling_overhead_pct=round(100 * (d["loop_s"] / m_["loop"] - 1), 1), ns_per_event_total=round(nspe, 1), events=m_["events"], events_per_s=round(m_["events"] / m_["loop"]), max_pending_tasks=m_["maxp"], git_commit=COMMIT, machine=MACHINE, cpu_core=CORE))
    print(f"| {PNAME.get(name, name)} {name} | {total:,} | {100*bycat['Other']/total:.2f}% | {100*bycat['Statistics']/total:.2f}% | {d['loop_s']:.1f} | {m_['loop']:.1f} | {100*(d['loop_s']/m_['loop']-1):.1f}% |")
    with open(os.path.join(RES, f"top30_cycles_{PNAME.get(name, name)}.txt"), "w") as f:
        f.write(f"cycles samples {total} (perf record -e cycles -F 999, self, no call graph)\n")
        for s_, n_ in per.most_common(30): f.write(f"  {100*n_/total:5.2f}%  [{cat_of(s_)[:10]:10s}] {s_[:120]}\n")
if prow:
    with open(os.path.join(RES, "x2f_profile.csv"), "w", newline="") as f: w = csv.DictWriter(f, fieldnames=list(prow[0].keys())); w.writeheader(); w.writerows(prow)
    cats = [LABEL.get(c, c) for c, _ in CATS] + ["Other"]; ps = sorted({r["config"] for r in prow})
    print("\n| category self ns/event | " + " | ".join(ps) + " |"); print("|---|" + "---|" * len(ps))
    for c in cats: print(f"| {c} | " + " | ".join(next(f"{r['self_ns_per_event']} ({r['self_pct']}%)" for r in prow if r["config"] == p and r["category"] == c) for p in ps) + " |")
    print("| total ns/event | " + " | ".join(next(str(r["ns_per_event_total"]) for r in prow if r["config"] == p) for p in ps) + " |")
