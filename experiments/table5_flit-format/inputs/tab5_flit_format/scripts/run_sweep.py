#!/usr/bin/env python3
# Copyright (c) 2026 Jangseon Park, University of California San Diego
# SPDX-License-Identifier: MIT
"""68B & 256B flit BW sweep (Table V) — host-measured read/write BW.

4 flit configs (68B MDH on/off, 256B spec_optimal rollover on/off) x
PCIe Gen4/5/6/7 x lane x4/x8/x16, saturated. The measured host Read/Write BW
IS the result (packing efficiency is reflected in it directly; no synthetic
wire*ratio multiply). Over-provision recipe makes the CXL link + flit packing
the sole bottleneck:
  - dq_num_per_ch = 32  (MATCH: 64B DRAM burst = no DGC OVER-mode discard)
  - channel = 8         (DRAM supply for the top cell Gen7 x16 ~211 GB/s)
  - queues = 200        (moderate: original 10-60 under-limits high cells;
                         >=5000 breaks the host BW meter — window compresses)
  - credit = 1000       (256B packs ~3.3 DRS/flit and needs enough outstanding
                         DRS credit to fill flits; <=500 leaves 256B flits
                         half-empty -> ~half BW. 68B is credit-insensitive.)
  - internal mem freq = 1THz
Physical sanity: measured host BW < link wire in every cell.

Run:  python3 scripts/run_sweep.py   (AE_BIN = simulator binary, AE_FLIT_OUT = output dir)
"""
import re, subprocess, os, csv, random, tempfile

SRC  = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ROOT = os.path.abspath(os.path.join(SRC, "..", "..", ".."))
HERE = os.environ.get("AE_FLIT_OUT") or SRC
BIN  = os.environ.get("AE_BIN") or f"{ROOT}/build/stand-alone/build_ae/CXL_Universal/bin/CXL_Universal"
BASE = open(f"{SRC}/config/config_cxl_a_4ch_probe.yaml").read()
WORK = tempfile.mkdtemp(prefix="flitbw_")
RAW  = f"{HERE}/data/raw/runs"; os.makedirs(RAW,exist_ok=True); os.makedirs(f"{HERE}/fig",exist_ok=True)

# (name, flit_mode, mdh, rollover, drs_packing_policy)
CONFIGS = [
  ("68B_MDH_on",   "68B",  "true",  "true",  None),
  ("68B_MDH_off",  "68B",  "false", "true",  None),
  ("256B_roll_on", "256B", "false", "true",  "spec_optimal"),
  ("256B_roll_off","256B", "false", "false", "spec_optimal"),
]
GENS  = [4,5,6,7]
LANES = [4,8,16]
N = 100000
LANE_SPEED = {4:2e9, 5:4e9, 6:8e9, 7:16e9}
def wire_GBps(gen,lane): return LANE_SPEED[gen]*lane*128.0/130.0/1e9
# Intrinsic packing efficiency (useful data / flit bytes on wire) per config.
# packing-effective ceiling = wire x this. (read_eff, write_eff)
PACK_EFF = {
  "68B_MDH_on":   (0.837, 0.753),
  "68B_MDH_off":  (0.753, 0.753),
  "256B_roll_on": (0.833, 0.750),
  "256B_roll_off":(0.747, 0.750),
}

def gen_trace(path, cmd):
    rng=random.Random(0xC0FFEE); buf=256*1024*1024; req=64
    mask=~(req-1)&0xFFFFFFFFFFFFFFFF
    with open(path,"w") as f:
        f.write(f"# cmd={cmd} random infinite-offered n={N}\n# cmd addr size tick\n")
        t=2
        for _ in range(N):
            f.write(f"{cmd} 0x{rng.randrange(0,buf)&mask:016x} {req} {t}\n"); t+=1
RT=f"{WORK}/read.trace"; WT=f"{WORK}/write.trace"; gen_trace(RT,0); gen_trace(WT,1)

def make_cfg(mode, mdh, roll, policy, gen, lane):
    s=BASE
    s=re.sub(r'flit_mode: "\w+"', f'flit_mode: "{mode}"', s)
    s=re.sub(r'mdh_enabled: \w+', f'mdh_enabled: {mdh}', s)
    s=re.sub(r'rollover_enabled: \w+', f'rollover_enabled: {roll}', s)
    if policy:
        s=re.sub(r'(rollover_enabled: \w+\n)', r'\1      drs_packing_policy: '+policy+'\n', s)
    s=re.sub(r'pcie_gen: 5', f'pcie_gen: {gen}', s)
    s=re.sub(r'channel: \d+','channel: 8',s)
    s=re.sub(r'dq_num_per_ch: \d+','dq_num_per_ch: 32',s)
    s=re.sub(r'lane_width: 8', f'lane_width: {lane}', s)
    for k in ["input_queue_size","output_queue_size","msg_queue_size","cmd_queue_size",
              "data_out_queue_size","write_buffer_queue_size","read_buffer_queue_size",
              "queue_size","pre_requisites_queue_size"]:
        s=re.sub(rf'{k}: \d+', f'{k}: 200', s)
    s=re.sub(r'write_buffer_size: \d+','write_buffer_size: 200',s)
    s=re.sub(r'write_buffer_high_watermark: \d+','write_buffer_high_watermark: 160',s)
    s=re.sub(r'write_buffer_low_watermark: \d+','write_buffer_low_watermark: 20',s)
    s=re.sub(r'freq: 30000000000','freq: 1000000000000',s)
    for k in ["m2s_req","m2s_rwd","s2m_ndr","s2m_drs"]:
        s=re.sub(rf'{k}: \d+', f'{k}: 1000', s)
    for k in ["write_queue_depth_latency_alpha_ns","write_ack_depth_alpha_ns","write_latency_ratio"]:
        s=re.sub(rf'{k}: \d+', f'{k}: 0', s)
    s=re.sub(r'write_queue_depth_latency_beta: [\d.]+','write_queue_depth_latency_beta: 0',s)
    s=re.sub(r'write_ack_depth_beta: [\d.]+','write_ack_depth_beta: 0',s)
    return s

def run(cfg_txt, trace, tag):
    cfgp=f"{WORK}/cfg_{tag}.yaml"; open(cfgp,"w").write(cfg_txt)
    rd=f"{WORK}/run_{tag}"; os.makedirs(rd,exist_ok=True)
    p=subprocess.run([BIN,"-c",cfgp,"-t",trace,"-r","result.txt"],
                     capture_output=True,text=True,cwd=rd,timeout=900)
    try:
        import shutil; shutil.copy(f"{rd}/result.txt", f"{RAW}/run_{tag}.txt")
    except Exception: pass
    log=p.stdout+p.stderr
    def g(pat):
        m=re.search(pat,log); return float(m.group(1)) if m else 0.0
    return g(r"Read  - Average bandwidth:\s*([\d.]+)GiB/s"), \
           g(r"Write - Average bandwidth:\s*([\d.]+)GiB/s")

rows=[]
print(f"{'config':15}{'gen':>4}{'lane':>5} | {'read':>8} {'write':>8}  GB/s (host)")
for name,mode,mdh,roll,policy in CONFIGS:
    for gen in GENS:
        for lane in LANES:
            cfg=make_cfg(mode,mdh,roll,policy,gen,lane)
            rbw,_=run(cfg,RT,f"{name}_g{gen}_x{lane}_R")
            _,wbw=run(cfg,WT,f"{name}_g{gen}_x{lane}_W")
            w=wire_GBps(gen,lane)
            reff,weff=PACK_EFF[name]
            rows.append([name,gen,lane,round(w,2),round(w*reff,1),rbw,round(w*weff,1),wbw])
            print(f"{name:15}{gen:>4}{lane:>5} | {rbw:>8.2f} {wbw:>8.2f}")

with open(f"{HERE}/data/results.csv","w",newline="") as f:
    w=csv.writer(f)
    w.writerow(["config","gen","lane","wire_GBps","read_pack_ceiling","read_achieved","write_pack_ceiling","write_achieved"])
    w.writerows(rows)

def cell(name, g, ln, idx):
    r=[x for x in rows if x[0]==name and x[1]==g and x[2]==ln]
    return r[0][idx] if r else 0.0

def tbl(col, path, title, cfgnames):
    # 3 tiers per method: wire (physical ceiling) | packing ceiling (wire x eff)
    # | achieved (host). rows = [name,gen,lane,wire,r_pack,r_ach,w_pack,w_ach].
    idx = 5 if col=="read" else 7   # achieved column
    eidx = 0 if col=="read" else 1
    with open(path,"w") as f:
        f.write(f"# {title} — wire ceiling / packing ceiling / achieved, GB/s\n\n")
        f.write("wire = lane_speed(gen) x lane x 128/130 (physical link upper bound).\n")
        f.write("pack = wire x packing_eff (theoretical max for that flit format).\n")
        f.write("ach  = host-measured. Each method cell = `pack / ach`.\n\n")
        f.write("packing_eff: " + ", ".join(f"{n} {PACK_EFF[n][eidx]*100:.1f}%" for n in cfgnames) + "\n\n")
        for ln in LANES:
            f.write(f"## x{ln}\n\n")
            hdr = "| gen | wire | " + " | ".join(f"{n} (pack/ach)" for n in cfgnames) + " |\n"
            f.write(hdr + "|---"*(2+len(cfgnames)) + "|\n")
            for g in GENS:
                w=wire_GBps(g,ln)
                cells=[]
                for n in cfgnames:
                    pk = w*PACK_EFF[n][eidx]
                    cells.append(f"{pk:.1f} / {cell(n,g,ln,idx):.1f}")
                f.write(f"| {g} | {w:.1f} | "+" | ".join(cells)+" |\n")
            f.write("\n")
tbl("read",  f"{HERE}/fig/table_read.md","READ BW",
    ["68B_MDH_on","68B_MDH_off","256B_roll_on","256B_roll_off"])
# write is identical for MDH on/off (68B) and rollover on/off (256B)
tbl("write", f"{HERE}/fig/table_write.md","WRITE BW",
    ["68B_MDH_on","256B_roll_on"])
print("\nwrote data/results.csv + fig/table_{read,write}.md")
