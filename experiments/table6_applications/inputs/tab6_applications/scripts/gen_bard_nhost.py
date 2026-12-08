#!/usr/bin/env python3
# Copyright (c) 2026 Jangseon Park, University of California San Diego
# SPDX-License-Identifier: MIT
"""gen_bard_nhost.py <template.yaml> <out.yaml> --hosts N: expand a one-host system description to N hosts.

Host instances and links are repeated N times, the device gets N ports, and its 1 MiB logical blocks are split
evenly among the hosts (pooled). Host order = order of the trace files on the simulator command line."""
import argparse, re

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("template"); ap.add_argument("out")
    ap.add_argument("--hosts", type=int, required=True)
    a = ap.parse_args()
    N = a.hosts
    s = open(a.template).read()

    blocks = 4096
    per = blocks // N

    for lvl, full in (("l1_size_kb", 32), ("l2_size_kb", 1024), ("llc_size_kb", 16384)):
        val = max(1, full // N)
        s, n = re.subn(rf"{lvl}: \d+", f"{lvl}: {val}", s, count=1)
        assert n == 1, f"{lvl} not found"
    sz = {m.group(1): int(m.group(2)) for m in re.finditer(r"(l1|l2|llc)_size_kb: (\d+)", s)}
    assert sz["l1"] < sz["l2"] < sz["llc"], f"cache hierarchy inverted: {sz}"

    # host_num / device ports_num / RC ports_num
    s, n = re.subn(r"host_num: 1[^\n]*", f"host_num: {N}", s, count=1); assert n == 1
    dev = re.search(r"(type3[a-z_]*_template:.*?ports_num: )(\d+)", s, re.S)
    assert dev, "device ports_num not found"
    s = s[:dev.start(2)] + str(max(N, int(dev.group(2)))) + s[dev.end(2):]
    rc = re.search(r"(rc_hub_template:.*?ports_num: )(\d+)", s, re.S)
    assert rc, "rc ports_num not found"
    s = s[:rc.start(2)] + str(N + 3) + s[rc.end(2):]

    # topology
    inst = "\n".join(f'    - name: "Host_{i}"\n      template: "host_trace_template"\n'
                     for i in range(N))
    s, n = re.subn(r'    - name: "Host_0"\n      template: "host_trace_template"\n',
                   inst, s, count=1); assert n == 1
    links = "\n".join(f'    - ["Host_{i}", "RC_0"]' for i in range(N))
    s, n = re.subn(r'    - \["Host_0", "RC_0"\]', links, s, count=1); assert n == 1
    assigns = "\n".join(
        f'    - ["Host_{i}", "CXL_MEM_TYPE3_0", "Pooled", "{i*per}-{(i+1)*per-1}"]'
        for i in range(N))
    # the 1-host template now carries a Single-mode assignment ("Single", "0"); older
    s, n = re.subn(r'    - \["Host_0", "CXL_MEM_TYPE3_0", "(?:Pooled", "0-4095|Single", "0)"\]',
                   assigns, s, count=1); assert n == 1, "Host_0 device assignment line not found"

    open(a.out, "w").write(s)
    print(f"wrote {a.out}: hosts={N} dev=4GiB (fixed) blocks/host={per} ({per}MiB)")

if __name__ == "__main__":
    main()
