#!/usr/bin/env python3
# Copyright (c) 2026 Jangseon Park, University of California San Diego
# SPDX-License-Identifier: MIT
"""Attribute `perf record -e L1-dcache-load-misses` samples to categories (regexes for the GNU libstdc++/glibc symbol spellings seen on Linux:
std::__adjust_heap/__push_heap for the heap, _int_malloc/_int_free/malloc_consolidate/cfree for malloc,
std::_Sp_counted_base for shared_ptr control blocks, std::_Rb_tree for std::map).
usage: attribute_misses.py <report_self_flat.txt> [--csv <config> <out.csv>]
input = perf report --no-children --stdio -g none --percent-limit 0 -F overhead,sample,sym"""
import re, sys, collections, csv, os
CATS = [("Scheduler", r"Tasks::|TaskQueue|GlobalTaskManager|pop_heap|push_heap|__sift_|__adjust_heap|__push_heap|make_heap|release_task|TaskFunction|TaskFunctionPool"),
        ("Allocation", r"operator new|operator delete|\bmalloc\b|\bfree\b|_free\b|malloc_|_int_malloc|_int_free|cfree|unlink_chunk|xzm_|nanov2|szone|__shared_weak_count|__release_shared|__add_shared|shared_ptr|_Sp_counted|__libcpp_allocate|__libcpp_deallocate"),
        ("Statistics", r"Profile::|StayTime|Latency::|Bandwidth::|Statistics|__insert_with_size|get_percentile|get_average"),
        ("DRAM model", r"Memory::|MemDevice|MemLevel|Dimm|DIMM|MemCtrl|MemBuf|MemorySystem|mem_device|DramSpec|BankState|FrFcfs|MemBus|AddressConverter|LogicalPhysicalManager|CHMU::"),
        ("CXL ctrl / packer", r"CXLCtrl::|cxlctrls|FlitPacker|CreditManager|FlitQueue|Flit::|Network::Flit|SystemLatencyManager|DeviceCxl|RootComplexHub|RCHub|Packer|LinkLayer|TxLayer|RxLayer|Controller<"),
        ("Switch / network", r"Switch|cxl_switch|LaneBus|Fabric|Router|Network::|Port::|MultiPort"),
        ("Host / trace", r"HostTrace|CPU::|TraceReader|trace_reader|H2DAddressManager|AddressManager"),
        ("Basic module / clock", r"Basic::|BasicModule|_schedule_send|_process_|ClockDomain|Time::|ClockInfo"),
        ("libc++ / std (map, vector, string)", r"std::__1|std::__tree|std::_Rb_tree|std::map|std::vector|std::basic_string|std::function|std::__function|std::_Function|__cxx|libc\+\+|std::_Hashtable|std::__detail"),
        ("libsystem (kernel, dyld, misc)", r"libsystem|dyld|kernel|_platform_|memmove|memcpy|memset|bzero|__bzero|objc|__memmove|__memset|__memcpy|\[k\]")]
def fname(sym):
    out = []; depth = 0
    for ch in sym:
        if ch == "<": depth += 1
        elif ch == ">": depth = max(depth - 1, 0)
        elif depth == 0: out.append(ch)
    return "".join(out).split("(")[0].strip()
def cat_of(sym):
    n = fname(sym)
    for name, rx in CATS:
        if re.search(rx, n): return name
    return "Other"
def parse(path):
    per = collections.Counter(); total = 0
    for line in open(path, errors="ignore"):
        m = re.match(r"^\s*([\d.]+)%\s+(\d+)\s+(\[[.k]\])\s+(.*)$", line.rstrip())
        if not m: continue
        n = int(m.group(2)); sym = (m.group(3) + " " if m.group(3) == "[k]" else "") + m.group(4).strip(); per[sym] += n; total += n
    return total, per
if __name__ == "__main__":
    total, per = parse(sys.argv[1]); bycat = collections.Counter()
    for s, n in per.items(): bycat[cat_of(s)] += n
    print(f"L1d-load-miss samples: {total} (sample period 2000 misses each)")
    print("category | share of L1d misses %")
    for name, _ in CATS + [("Other", "")]: print(f"  {name:34s} {100*bycat[name]/total:6.2f}")
    print("\ntop 30 symbols by L1d misses:")
    for s, n in per.most_common(30): print(f"  {100*n/total:5.2f}%  [{cat_of(s)[:10]:10s}] {s[:110]}")
    if len(sys.argv) > 3 and sys.argv[2] == "--csv":
        cfg, out = sys.argv[3], sys.argv[4]; new = not os.path.exists(out)
        with open(out, "a", newline="") as f:
            w = csv.writer(f)
            if new: w.writerow(["config", "category", "l1d_miss_share_pct", "samples", "total_samples"])
            for name, _ in CATS + [("Other", "")]: w.writerow([cfg, name, f"{100*bycat[name]/total:.2f}", bycat[name], total])
