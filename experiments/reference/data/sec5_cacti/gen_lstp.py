import subprocess, re, sys, math
tmpl = open("cacti/cache.cfg").read()
def cfg(size_bytes, block, assoc, tagbits, bus, name):
    t = tmpl.replace("\"itrs-hp\"", "\"itrs-lstp\"")
    t = re.sub(r"^-size \(bytes\).*$", f"-size (bytes) {size_bytes}", t, flags=re.M)
    t = re.sub(r"^-block size \(bytes\).*$", f"-block size (bytes) {block}", t, flags=re.M)
    t = re.sub(r"^-associativity.*$", f"-associativity {assoc}", t, flags=re.M)
    t = re.sub(r"^-technology \(u\).*$", "-technology (u) 0.022", t, flags=re.M)
    t = re.sub(r"^-tag size \(b\).*$", f"-tag size (b) {tagbits}", t, flags=re.M)
    t = re.sub(r"^-output/input bus width.*$", f"-output/input bus width {bus}", t, flags=re.M)
    open(f"cfg/lstp_{name}.cfg","w").write(t)
    out = subprocess.run(["./cacti","-infile",f"../cfg/lstp_{name}.cfg"],cwd="cacti",capture_output=True,text=True).stdout
    open(f"out/lstp_{name}.txt","w").write(out)
    g = lambda rx: (re.search(rx,out).group(1) if re.search(rx,out) else "NA")
    return dict(name=name, access_ns=g(r"Access time \(ns\):\s*([\d.e+-]+)"), cycle_ns=g(r"Cycle time \(ns\):\s*([\d.e+-]+)"),
        rd_nJ=g(r"Total dynamic read energy per access \(nJ\):\s*([\d.e+-]+)"), wr_nJ=g(r"Total dynamic write energy per access \(nJ\):\s*([\d.e+-]+)"),
        leak_mW=g(r"Total leakage power of a bank \(mW\):\s*([\d.e+-]+)"), area_mm2=g(r"Cache height x width \(mm\):\s*([\d.e+-]+ x [\d.e+-]+)"))
import os; os.makedirs("cfg",exist_ok=True); os.makedirs("out",exist_ok=True)
ADDR_LINE_BITS = 32          # 256 GiB device / 64 B lines
WAYS = 16; EXTRA = 1 + 4     # valid + 4-bit LRU per entry (counted into tag width)
rows = []
for kind in ("sticky", "sf"):
  for entries in ((4096, 65536, 1<<20) if kind=="sticky" else (65536, 1<<20)):
    for N in (3, 64):
        sets = entries // WAYS
        tag = ADDR_LINE_BITS - int(math.log2(sets)) + EXTRA
        payload = (math.ceil(math.log2(N)) + 1) if kind=="sticky" else (N + 2)   # sticky: last-writer + multi bit; SF: sharer vector + 2-bit state
        block = max(1, math.ceil(payload/8))
        r = cfg(entries*block, block, WAYS, tag, max(8, block*8), f"{kind}_{entries}_N{N}")
        r.update(kind=kind, entries=entries, N=N, tag_bits=tag, payload_bits=payload, block_bytes=block)
        rows.append(r); print(r, flush=True)
import csv
w = csv.DictWriter(open("cacti_sticky_map_lstp.csv","w"), fieldnames=list(rows[0].keys())); w.writeheader(); w.writerows(rows)
