# VeriTool Artifact

This artifact contains the source code, proofs, and benchmarks for **VeriTool: Real-Time Trace Verification for Multi-Agent LLM Systems**.

## Overview

The artifact corresponds to the following paper claims:
1. **Formal Foundation (Section 4)**: The four invariant encodings are formally verified in Lean 4.
2. **Detection Rate (Section 5.2)**: VeriTool achieves 100% detection and 0% false positives on TAU-bench, whereas OPA fails to express all cross-action invariants.
3. **Latency and Scalability (Section 5.3 & 5.4)**: VeriTool checks actions in sub-millisecond time.
4. **Solver Agnosticism (Section 5.5)**: VeriTool works with Z3 and CVC5 with identical correctness.

## Environment Setup

We provide a Dockerfile to guarantee a reproducible environment with all dependencies (Python 3.13, Lean 4 via elan, Z3, CVC5, OPA).

```bash
docker build -t veritool-artifact .
docker run -it veritool-artifact
```

Inside the container, you can run the full suite:

```bash
make all
```

## Step-by-Step Instructions

Please refer to `REPRODUCING.md` for exact commands to reproduce each table and figure from the paper.
