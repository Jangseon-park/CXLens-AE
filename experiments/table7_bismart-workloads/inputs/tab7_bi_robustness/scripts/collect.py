#!/usr/bin/env python3
# Copyright (c) 2026 Jangseon Park, University of California San Diego
# SPDX-License-Identifier: MIT
"""collect.py: parse the run logs of the back-invalidation robustness sweep into bi_robust.csv, with the execution-time
projection.

Execution-time projection = the blocking-core model of Sec. V:
  T_app = compute + sum_h reads_h * read_lat_h [+ sum_h writes_h * write_lat_h for model RW]
  compute = trace length (instructions x CPI, the same for every scheme) = last trace cycle of the workload
  Model R  : k-means (stores are absorbed by the store buffer)
  Model RW : YCSB (the lock's read-modify-write and its release stall the core)
Read and write counts per host come from the traces (fixed per workload)."""
import re, sys, glob, os, csv

ROOT = os.environ.get('BIR_ROOT') or os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', '..'))
RES = os.environ.get('BIR_OUT') or f'{ROOT}/harness/tab7_bi_robustness/results'
TRACE = f'{ROOT}/input/trace'

# per-host (reads, writes) and last cycle (ps) from the trace files (counted once, cached)
def trace_stats(wl):
    cache = f'{RES}/trace_stats_{wl}.txt'
    if os.path.exists(cache):
        return eval(open(cache).read())
    st = {'last_ps': 0, 'hosts': []}
    for h in range(3):
        r = w = 0; last = 0
        with open(f'{TRACE}/e9d_{wl}_host{h}.txt') as f:
            for line in f:
                if line.startswith('#'): continue
                p = line.split()
                if len(p) < 4: continue
                if p[0] == '1': w += 1
                else: r += 1
                last = int(p[3])
        st['hosts'].append((r, w)); st['last_ps'] = max(st['last_ps'], last)
    open(cache, 'w').write(repr(st))
    return st

MODEL = {'kmeans': 'R', 'ycsb_a': 'RW', 'ycsb_b': 'RW', 'ycsb_c': 'RW'}

def parse_log(path):
    s = open(path, errors='replace').read()
    d = {}
    m = re.search(r'\[E9d (\S+)\] wall=([\d.]+)s bi_req=(\d+) timeouts=(\d+)', s)
    if not m: return None
    d['cfg'], d['wall_s'], d['bi_req'], d['timeouts'] = m.group(1), float(m.group(2)), int(m.group(3)), int(m.group(4))
    hosts = re.findall(r'h(\d) sent=(\d+) recv=(\d+) read_lat=(\d+)ns write_lat=(\d+)ns read_bw_gt=[\d.]+GB/s bisnp_rx=(\d+) makespan=([\d.]+)ms', s)
    d['hosts'] = {int(h): dict(sent=int(a), recv=int(b), rlat=int(c), wlat=int(e), bisnp_rx=int(f), makespan_ms=float(g)) for h, a, b, c, e, f, g in hosts}
    m = re.search(r'\[BI FINAL\] bisnp_sent=(\d+) held=(\d+) resumed=(\d+).*?sf\(lines=(\d+) inval=(\d+)\).*?sel\(data=(\d+) inv=(\d+)\) hold\(avg=([\d.]+)ns max=([\d.]+)ns\)', s)
    d['bisnp_sent'], d['held'], d['resumed'], d['sf_lines'], d['sf_inval'], d['sel_data'], d['sel_inv'], d['hold_avg_ns'], d['hold_max_ns'] = \
        int(m.group(1)), int(m.group(2)), int(m.group(3)), int(m.group(4)), int(m.group(5)), int(m.group(6)), int(m.group(7)), float(m.group(8)), float(m.group(9))
    m = re.search(r'wh\(size=(\d+) multi=(\d+) single=(\d+) cap=(\d+) evict=(\d+) evict_multi=(\d+) resets=(\d+) reset_ps=(\d+) multi_transitions=(\d+) relearn_multi=(\d+) data_on_lost_multi=(\d+)\) stomp\(learn=(\d) stomps=(\d+) owner_rewrites=(\d+) marked=(\d+) inv_forced=(\d+) downgraded_open=(\d+)\)', s)
    if m:
        keys = ['wh_size','wh_multi','wh_single','wh_cap','wh_evict','wh_evict_multi','wh_resets','reset_ps','multi_transitions','relearn_multi','data_on_lost_multi','stomp_learn','stomps','owner_rewrites','stomp_marked','stomp_inv_forced','downgraded_open']
        for k, v in zip(keys, m.groups()): d[k] = int(v)
    m = re.search(r'relearn_per_epoch\(n=(\d+)\)=([^\n]*)', s)
    d['relearn_per_epoch'] = m.group(2).strip() if m else ''
    d['passed'] = '[  PASSED  ]' in s
    return d

def app_time_ms(wl, d, st):
    t = st['last_ps'] / 1e9  # ms
    for h, (r, w) in enumerate(st['hosts']):
        hh = d['hosts'][h]
        t += r * hh['rlat'] / 1e6
        if MODEL[wl] == 'RW': t += w * hh['wlat'] / 1e6
    return t

def main():
    rows = []
    for log in sorted(glob.glob(f'{RES}/*.log')):
        name = os.path.basename(log)[:-4]
        # name = <wl>__<scheme>__<param>
        parts = name.split('__')
        if len(parts) != 3: continue
        wl, scheme, param = parts
        d = parse_log(log)
        if d is None or 0 not in d['hosts']:
            print('INCOMPLETE', name, file=sys.stderr); continue
        st = trace_stats(wl)
        r = dict(workload=wl, scheme=scheme, param=param,
                 L_ms=max(h['makespan_ms'] for h in d['hosts'].values()),
                 snoops=d['bisnp_sent'], fetches=d['hosts'][0]['sent'], held=d['held'],
                 h0_read_lat_ns=d['hosts'][0]['rlat'], h0_write_lat_ns=d['hosts'][0]['wlat'],
                 sel_data=d['sel_data'], sel_inv=d['sel_inv'],
                 app_time_ms=round(app_time_ms(wl, d, st), 2), model=MODEL[wl],
                 wh_size=d.get('wh_size'), wh_multi=d.get('wh_multi'), wh_single=d.get('wh_single'),
                 wh_evict=d.get('wh_evict'), wh_evict_multi=d.get('wh_evict_multi'),
                 wh_resets=d.get('wh_resets'), relearn_multi=d.get('relearn_multi'),
                 data_on_lost_multi=d.get('data_on_lost_multi'),
                 stomps=d.get('stomps'), owner_rewrites=d.get('owner_rewrites'), stomp_inv_forced=d.get('stomp_inv_forced'),
                 timeouts=d['timeouts'], passed=d['passed'], wall_s=d['wall_s'],
                 relearn_per_epoch=d['relearn_per_epoch'])
        rows.append(r)
    # delta vs best static (inv/data) per workload, on app_time and snoops
    for wl in set(r['workload'] for r in rows):
        statics = [r for r in rows if r['workload'] == wl and r['scheme'] in ('inv', 'data')]
        if not statics: continue
        best = min(statics, key=lambda r: r['app_time_ms'])
        for r in rows:
            if r['workload'] != wl: continue
            r['best_static'] = best['scheme']
            r['d_app_vs_best_pct'] = round(100 * (r['app_time_ms'] / best['app_time_ms'] - 1), 2)
            r['d_snoops_vs_best_pct'] = round(100 * (r['snoops'] / best['snoops'] - 1), 2)
            r['d_fetch_vs_best_pct'] = round(100 * (r['fetches'] / best['fetches'] - 1), 2)
            sel = [x for x in rows if x['workload'] == wl and x['scheme'] == 'selective' and x['param'] == 'none']
            if sel:
                r['d_app_vs_bismart_pct'] = round(100 * (r['app_time_ms'] / sel[0]['app_time_ms'] - 1), 2)
                r['d_snoops_vs_bismart_pct'] = round(100 * (r['snoops'] / sel[0]['snoops'] - 1), 2)
    order = {'kmeans': 0, 'ycsb_a': 1, 'ycsb_b': 2, 'ycsb_c': 3}
    sorder = {'inv': 0, 'data': 1, 'selective': 2, 'sel_reset': 3, 'sel_cap': 4, 'stomp_reset': 5}
    rows.sort(key=lambda r: (order.get(r['workload'], 9), sorder.get(r['scheme'], 9), str(r['param']).zfill(16)))
    cols = ['workload','scheme','param','L_ms','snoops','fetches','held','h0_read_lat_ns','h0_write_lat_ns','sel_data','sel_inv',
            'app_time_ms','model','best_static','d_app_vs_best_pct','d_snoops_vs_best_pct','d_fetch_vs_best_pct',
            'd_app_vs_bismart_pct','d_snoops_vs_bismart_pct',
            'wh_size','wh_multi','wh_single','wh_evict','wh_evict_multi','wh_resets','relearn_multi','data_on_lost_multi',
            'stomps','owner_rewrites','stomp_inv_forced','timeouts','passed','wall_s','relearn_per_epoch']
    out = f'{RES}/bi_robust.csv'
    with open(out, 'w', newline='') as f:
        w = csv.DictWriter(f, fieldnames=cols, extrasaction='ignore'); w.writeheader()
        for r in rows: w.writerow(r)
    print(f'wrote {out} ({len(rows)} rows)')
    for r in rows:
        print(f"{r['workload']:7s} {r['scheme']:12s} {str(r['param']):>10s} L={r['L_ms']:.2f}ms snoops={r['snoops']:>8d} fetch={r['fetches']:>7d} held={r['held']:>9d} "
              f"rl={r['h0_read_lat_ns']:>5d} wl={r['h0_write_lat_ns']:>5d} sel={r['sel_data']}/{r['sel_inv']} app={r['app_time_ms']:.1f}ms "
              f"dBest={r.get('d_app_vs_best_pct')}% dSn={r.get('d_snoops_vs_best_pct')}% wh={r.get('wh_size')}/{r.get('wh_multi')} ev={r.get('wh_evict')}/{r.get('wh_evict_multi')} "
              f"rs={r.get('wh_resets')} rl={r.get('relearn_multi')} lost={r.get('data_on_lost_multi')} st={r.get('stomps')}/{r.get('owner_rewrites')}/{r.get('stomp_inv_forced')} to={r['timeouts']} {'OK' if r['passed'] else 'FAIL'}")

if __name__ == '__main__':
    main()
