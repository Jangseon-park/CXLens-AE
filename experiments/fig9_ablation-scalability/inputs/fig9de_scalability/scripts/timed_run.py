#!/usr/bin/env python3
# Copyright (c) 2026 Jangseon Park, University of California San Diego
# SPDX-License-Identifier: MIT
"""Run the simulator, capture stdout+stderr to run.log, append wall/RSS/exit (portable replacement for /usr/bin/time -l).
usage: timed_run.py <run.log> -- <cmd...>"""
import resource, subprocess, sys, time
log = sys.argv[1]; cmd = sys.argv[sys.argv.index("--") + 1:]
t0 = time.time()
with open(log, "w") as f: rc = subprocess.call(cmd, stdout=f, stderr=subprocess.STDOUT)
ru = resource.getrusage(resource.RUSAGE_CHILDREN)
with open(log, "a") as f: f.write(f"\nwall_real_s={time.time() - t0:.3f} max_rss_kb={ru.ru_maxrss} user_s={ru.ru_utime:.2f} sys_s={ru.ru_stime:.2f}\nexit={rc}\n")
sys.exit(rc)
