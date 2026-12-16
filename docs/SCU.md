# SCU: adding a new accelerator architecture

Status: **no SCU code exists in this repository, and nothing about the SCU's design is assumed here.** This page is the
contract for adding any new architecture (the SCU first) so that the planner can describe it, run work on it, check it and
price it, without ever claiming a number nobody measured. The owner of the architecture fills in the blanks.

Name: **SCU = Sparse Computing Unit**, chosen by the owner on 16 December 2026. A quick web search found no chip sold under
that name; no trademark database was searched. This is not legal advice.

## What the owner must provide

| Item | Why the planner needs it |
|---|---|
| What the unit is and what it targets (training, decoding, vision...) | Which job families get an SCU variant |
| How work reaches it: driver, library or API; a way to run a kernel and read the result back | Replaces the `run()` branch below |
| Numeric formats (FP32, BF16, INT8...) and whether execution is bit-reproducible | Decides if results can be checked exactly or only within a tolerance |
| Memory size and bandwidth | Fit / no-fit decisions |
| Power and an hourly price (or a stated assumption) | Cost objective; an unmeasured number is labelled as such |
| Its state: concept, RTL, FPGA, simulator, silicon | Decides what `available()` may honestly say |

## The four places a new device touches

1. **Discovery**: `sparse_computing/fabric/devices.py`, `discover()` adds a `Device(id="scu", kind=..., backend="scu", available=...)`
   with a note when it is not available. `sparse devices` prints it.
2. **Execution**: `sparse_computing/kernel/dsl.py`, `Kernel.run()` and `Kernel.reduce()` get a `device == "scu"` branch. Until the
   unit can really run a kernel, the branch must raise `KernelError` saying the back end only generates source and has
   never run, exactly like `cuda`, `hip` and `triton` do today. Source generation (`to_scu()`) may exist before execution.
3. **Planner variants**: `sparse_computing/unified/providers.py`, a `"gpu_scu"`-style variant per job family in `FAMILIES`
   plus the availability check in `_variant_available()`. A family only offers the variant when it can execute.
4. **Tests** (below). Without them the variant must stay unavailable.

## Tests every new device must pass before the planner may choose it

1. **Known-answer, bit-exact** against the CPU on the integer kernel (`collatz`), same shape as
   `test_integer_kernel_is_bit_identical_cpu_vs_metal` in `tests/test_kernel.py`. Float kernels: a stated tolerance.
2. **`sparse screen` with the SCU as an executor** (three or more executors so a disagreement names the culprit),
   repeated runs (`--repeats`) to catch a unit that contradicts itself, and the **real workload** replayed on it, not
   only the known-answer kernel: ByteDance's OSDI 2026 study found synthetic micro-tests miss over 60 % of defective
   GPUs (see `docs/VERIFY.md`).
3. **Planner decision quality**: on unseen sizes, does the planner pick the truly fastest option (`benchmarks/bench_unified.py`,
   `HELDOUT=1`), and how far off are its estimates.
4. **A signed measurement** (`sparse attest run`) so the numbers published for the SCU are reproducible and chained.

## Rules that keep claims honest

- `available()` is true only when a kernel actually ran on the unit on this machine.
- A power or price that was not measured is shown as an assumption, never as a measurement.
- Results measured on an FPGA or simulator are labelled as such; they are not silicon results.
- Nothing is compared to a vendor's marketing figure unless it was reproduced on the same job and the same cost basis.

## Testing on the owner's own language models

See section L of `docs/TESTS_NOT_DONE.md`: what to run, what is measured, what counts as a pass.
