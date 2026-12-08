# Copyright (c) 2026 Jangseon Park, University of California San Diego
# SPDX-License-Identifier: MIT
# Paths shared by the experiment engine. Every path can be overridden from the environment; none of the variable
# names start with CXL_ because the harnesses clear CXL_* before running the simulator.
COMMON=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
EXP_DIR=$(dirname "$COMMON")
ROOT=$(dirname "$EXP_DIR")
SIM=$ROOT/simulator
REPO=$COMMON                                                      # harnesses resolve harness/ and tracegen/ from here
BUILD_DIR=${AE_BUILD_DIR:-$SIM/build/stand-alone/out}             # simulator build tree
DT_BUILD_DIR=${AE_DT_BUILD_DIR:-$SIM/design-test/out}             # design-test (gtest) build tree
BIN=$BUILD_DIR/CXL_Universal/bin/CXL_Universal
DT_BIN=$DT_BUILD_DIR/CXL_Universal_DesignTest
OUT=${AE_OUT:-$EXP_DIR/results}                                   # everything a run writes
ARTIFACT=$EXP_DIR/reference                                       # authors' data, figures and tables
JOBS=${AE_JOBS:-6}

need_bin() { [ -x "$BIN" ] || { echo "simulator binary missing: $BIN (run: python3 experiments/build.py)"; exit 2; }; }
# unpack <prefix>...: gunzip the workload traces experiments/traces/<prefix>_host*.txt.gz into simulator/input/trace (once)
unpack() { local p f t; for p in "$@"; do for f in "$EXP_DIR"/traces/${p}_host*.txt.gz; do t=$SIM/input/trace/$(basename "${f%.gz}"); [ -f "$t" ] || gzip -dc "$f" > "$t"; done; done; }
