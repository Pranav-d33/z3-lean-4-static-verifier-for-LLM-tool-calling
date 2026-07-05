# Reproducing VeriTool Results

This guide walks you through reproducing the claims made in the TACAS 2027 tool paper submission.

## Prerequisite: Environment

All commands should be run inside the provided Docker container or on a system with Python 3.13, Lean 4, Z3, CVC5, and OPA installed.

If running locally:
```bash
make install
make install-cvc5
```

## Claim 1: Formal Soundness (Section 4)

To compile the Lean 4 proofs (which guarantees that the formal proofs hold):

```bash
make verify
```

Expected output: `Build completed successfully` from Lake.

## Claim 2: Detection Rate (Section 5.2)

To reproduce the TAU-bench 1,841 trace benchmark (Table 2 & Figure 2):

```bash
make taubench
```

This will run VeriTool and both OPA configurations over the full TAU-bench dataset. It outputs the detection statistics, confirming 100% detection for VeriTool.

## Claim 3: Latency & Throughput (Section 5.3 & 5.4)

To run the latency benchmarks (Figure 3 & Figure 4):

```bash
make benchmark
```

This generates performance metrics, confirming the sub-millisecond per-action latency.

## Claim 4: Ablation Studies (Section 5.5)

To run the ablation tests (Z3 vs CVC5, incremental vs batch):

```bash
make ablation-cvc5
```

Note: This requires the CVC5 python bindings (installed in the `cvc5_venv` by `make install-cvc5`).

## Generating Graphs

To regenerate the paper's figures from the benchmark outputs:

```bash
make graphs
```
This will populate the `benchmark/graphs/` directory with the `.png` files used in the paper.
