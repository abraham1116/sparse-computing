# Redundant-execution verification

`sparse_computing.verify` turns the comparison this project already made ad hoc (CPU vs Metal kernel
output, `tests/test_kernel.py`) into a reusable primitive: run the same job twice,
independently, and trust the result only if both runs agree.

```python
from sparse_computing.verify import consensus, verify_kernel
from sparse_computing.kernel.library import collatz

verify_kernel(collatz, ("cpu", "metal"), 64, exact=True, limit=300)   # Consensus(agreed=True, ...)

consensus([result_a, result_b], tolerance=0.01)   # compare two results you already have
```
```bash
sparse verify --family collatz --n 64 --devices cpu,metal --exact --params '{"limit":300}'
```

## Why this, and why now

Three of this project's own markets/plans ride on trusting a result that came from somewhere
cheap and not fully controlled: `sparse_computing.market`'s GPU-arbitrage spread (buy time on the
cheapest live offer), the automotive placement module's "run on a declared, not measured,
chip", and the broader idea of ever running a job on rented, untrusted hardware. Reading a
price (`sparse_computing.market`) is free and risk-free; actually trusting a result computed somewhere
you don't control is a different problem. `docs/MARKET.md` says this plainly: "it does not
prove we can capture that spread" — this module is the first piece of the answer to that,
not the whole answer.

2026's actual production answer to "trust a cheap or untrusted GPU" is not full cryptographic
proof of GPU floating-point execution (research-stage, reported at 373x prover overhead for
generic zkML frameworks on large models) — it is TEEs (~5% overhead) or economic verification
by redundant execution / sampling (1-5% to Nx overhead, N = how many independent runs).
Redundant execution is the one of those three buildable in pure software, with zero new
dependency, and it is exactly what this project's own kernel tests were already doing by hand.

## What this proves, and what it does not

**Proves**: if two independent executions of the same deterministic job disagree, at least one
of them is wrong — a real, checkable signal, demonstrated here against this project's own CPU
and Metal back ends (bit-exact for integer kernels, within a stated tolerance for float
kernels, same numbers already measured in `docs/KERNELS.md`).

**Does not prove**:
- **Not cryptographic.** No zkML, no TEE attestation. A result that agrees was not proven
  correct by any mathematical guarantee — it was only shown to match an independent run.
- **Not collusion-proof.** Two providers that both return the same wrong answer (by bug or by
  design) pass this check. Redundant execution catches an honest mistake or a lazy/faulty
  provider, not a coordinated one.
- **No real untrusted provider tested here.** The only two independent "providers" actually
  exercised in this repository are this project's own CPU and Metal back ends on one Mac —
  honest, measured, but not a test against a real rented, untrusted machine. Renting two
  independent listings (e.g. two different Vast.ai offers) and running a job on each is a
  separate, later, money-spending step that needs explicit go-ahead each time, same boundary
  `sparse_computing.market` already draws between reading a price and renting hardware.
- **No availability or SLA guarantee.** A disagreement is detected after both runs finish; this
  does not make a flaky or slow provider fast or reliable.

## Fleet screening (`sparse screen`, since 0.30.0)

The same idea applied to a fleet: run one known-answer job on every executor, take the majority, flag
the odd one out and any executor much slower than its peers. This is the mechanism large GPU fleets use
against silent data corruption (periodic known-answer screening, outliers against the fleet baseline)
and against stragglers; an executor is any callable returning an array (a local device, a remote node,
a rented GPU).

```bash
sparse screen                                   # collatz on cpu, cpu, metal (or cpu x3 without Metal)
sparse screen --simulate-fault 2                # demo: flips one bit in executor 2, which is then named
```
```python
from sparse_computing.verify import screen, screen_kernel
report = screen({"gpu0": run0, "gpu1": run1, "gpu2": run2})   # callables returning arrays
report.healthy, report.outliers, report.stragglers, report.reason
```

- Needs 3+ executors to say *which* one is wrong; with two that disagree, nobody can tell
  (`outliers` stays empty and the reason says so). A majority must hold strictly more than half of the executors that ran.
- An executor that raises is reported (`errors`), never propagated.
- Stragglers: slower than 2x the median **and** at least 50 ms slower, judged only within a group of 3+ executors
  of the same kind (the `.kind` attribute of the callable, set to the device name for kernel runs; a CPU against a
  GPU is not a straggler: that rule shipped wrong in the first 0.30.0 commit and was caught by CI on macOS).
  A single probe is a crude measurement.
- Integer kernels (`collatz`) are the right known-answer test: CPU and Metal are bit-identical on them.

**What it proves**: the voting and flagging logic, checked with injected faults (`tests/test_screen.py`), and that
three real executors on this Mac (two CPU runs, one Metal run) agree bit for bit.

**What it does not prove**: no real GPU fault has ever been observed here. Real silent corruption depends on data,
voltage and temperature, so the space of inputs that would expose it is exponentially large (NVIDIA/OCP white
paper); a few known-answer kernels find gross or systematic miscomputation, not rare faults. Never run on NVIDIA
or AMD hardware. The comparison of results is only as independent as the executors: three runs on the same
faulty chip agree with each other.

## Replay of the real workload, and signed attestations (since 0.31.0)

- **Replay beats known-answer.** ByteDance's OSDI 2026 paper studied 23 silent-data-corruption-defective GPUs from a production
  cluster: corruption is data- and unit-specific, the ECC and thermal protections do not see it, and synthetic micro-benchmarks
  miss over 60 % of the defective devices; their tool replays the exact workload and input data that triggered the failure.
  `sparse screen` therefore treats the known-answer kernel as a first filter. `screen()` accepts any callable that returns an
  array: give it your real job on each executor.
- **`--repeats N`** runs each executor N times. One whose own runs disagree is reported `unstable` and left out of the vote
  (an intermittent fault is invisible to a single run).
- **`sparse attest`** signs a screening result (Ed25519) and chains reports in an append-only file, each report carrying
  the hash of the previous one: editing or removing an old report breaks the chain. A signature proves integrity, **not
  identity**: the public key travels with the report, so a verifier must pin the expected key (`--pubkey`) obtained another
  way. The report states the scope that was run and its own limits, and leaves out host name and user.

```bash
sparse attest init                                  # private key in ~/.sparse/attest.key (mode 600); prints the public key only
sparse attest run --out report.json --history h.jsonl --repeats 3
sparse attest verify report.json --pubkey <hex>
sparse attest chain h.jsonl --pubkey <hex>
```

## Machine passport (unreleased)

`sparse screen` needs three executors to say which one is wrong. The passport's probes have an **exact expected answer**, so one device can be judged alone: an integer matrix product (kernel on CPU and Metal) is compared with an independent int64 computation; on floating-point back ends (PyTorch) the inputs are small integers chosen so that every partial sum is exact (float32: |x| <= 8, inner size 512; float16: |x| <= 1, 512; bfloat16: |x| <= 1, 256). The idea of exact small-integer probes and of an OCP-format result is shared with other open testers (for example `ai-chip-integrity`); no code was taken from them.

The record holds the GPU inventory, every probe, the verdict and the limits, is signed and chained like an attestation, and fails closed (`incomplete`) when a detected GPU was not probed. A hub can run the same probes on its agents: `sparse fleet submit --workload exact_probe --params '{"backend":"metal"}' --needs '{"node":"NAME"}'`.

What it does not prove: that the machine's owner did not run modified software (this is not hardware attestation), or that a device with no wrong answer today has none on your data tomorrow.

## Acceptance test against agreed limits (`sparse accept`, since 0.34.0)

The passport says what a machine is. The acceptance test says whether it met limits two parties wrote down BEFORE the test: a JSON spec with `duration_s`, `gpu_count`, `serials`, `max_temp_c`, `max_power_w`, `max_uncorrected_ecc`. `sparse accept run` repeats the known-answer calculations for that long, samples each NVIDIA GPU's own readings (`nvidia-smi`), evaluates one criterion per limit, and signs the report with the spec embedded and its hash. `sparse accept check` verifies the signature, that the spec you hold is the one used, and that the verdict follows from the recorded evidence and the spec (a hand-edited verdict is refused). Exit codes: 0 pass, 1 fail or invalid, 2 incomplete, so a script or an escrow step can act on them.

It fails closed. A limit with no reading (no serial number reported, no memory-error counter, which consumer GPUs often lack, no temperature) is `not_measured` and the verdict is `incomplete`. A GPU that was detected and ran no calculation is `not_measured` too.

What it does not prove: that the driver's readings are true, that the owner ran unmodified software, or that a unit which passes does not corrupt data your calculations would hit. The NVIDIA query was written from NVIDIA's documentation and has never run on a real NVIDIA GPU; on the reference Mac (no sensor) it answers `incomplete`, as designed. The memory-error counter is the volatile one, which counts since the driver loaded.

## Waste, cost forecast and energy (`sparse waste`, `sparse budget`, `sparse energy`, since 0.34.0)

- `waste`: hours observed, hours idle (utilisation under a threshold, default 10 %) and the cost of the idle hours at a price per hour you give. Readings come from `nvidia-smi`, from the CPU when there is no readable GPU, or from any JSON-lines file (`ts`, `device`, `util_pct`), for example a monitoring export. A gap in the data longer than 3x the usual interval is skipped, not counted. Nothing is extrapolated.
- `budget forecast`: the planner already records, for each job it runs, the estimated and the actual cost. With at least 5 past jobs the forecast gives the typical (p50) and bad-case (p90) cost for a new estimate and compares them with a ceiling. With fewer it says `not_measured`.
- `budget reconcile`: invoice CSV (`date`, `amount`, `description`, `id`) against jobs in JSON lines (`date` or `ts`, `cost_usd`, `name`, `invoice_id`). Matching is by id, then by amount within a tolerance and a date window; it lists unexplained charges and jobs never billed. One invoice line matches one job: a line that bundles many jobs shows as unexplained.
- `energy run`: NVIDIA power draw integrated over the run, and Intel RAPL counters (microjoules, wrap-around handled). With neither, the answer is `not_measured`, never an estimate from rated power. It measures the whole device while the command ran.

None of these has been run on a real NVIDIA GPU or a RAPL machine; they are tested with simulated sources and hand-made files.

## Replay of an AI decision (`sparse replay`, since 0.34.0)

A log says what a system claims it did; a replay lets someone else check. A bundle holds, per decision, the SHA-256 of the input, the SHA-256 of the output and optionally the input itself, plus the model's fingerprint, all signed. `sparse replay verify` runs each input again through a function you supply (`module:function` or `file.py:function`, imported and run: name only your own code) and compares the output digest. Leaving the inputs out keeps personal data out of the record: the verifier then supplies them and each is checked against its stored hash. The stored output of a different model, or of the same model on another input, does not match.

This only works if the model's arithmetic is exactly reproducible. With floating-point arithmetic that depends on the machine, a replay can differ with no tampering, and then proves nothing. A match shows the model reproduces this output on this input; it does not show the model is right, fair or fit for its use. It is not a legal compliance product: the EU AI Act's high-risk record-keeping duties apply from December 2027 and the technical standards are still drafts.

## Measured: how far two devices agree (6 December 2026)

Two experiments, both re-runnable (`benchmarks/bench_gemm_exactness.py`, `benchmarks/bench_replay.py`, results in `benchmarks/results/`), on one 2017 MacBook Pro.

**A matrix product, integer against float, on the real CPU and the real Metal GPU** (64 x 64 outputs, K = 512, 3 seeds, 3 accumulation orders):

| | int8 x int8 into int32 | float32, plain operands | float32, operands with an offset |
|---|---|---|---|
| vs the numpy reference | CPU and GPU **bit-identical in every case** | not compared | not compared |
| CPU against GPU, share of equal outputs | 100 % | 6.8 to 8.2 % | 28.0 to 30.3 % |
| same device, only the accumulation order changed | 100 % | CPU 5.2 to 6.0 %, GPU **100 %** | CPU 11.0 to 12.2 %, GPU 10.9 to 13.2 % |

Integer addition is associative, so order, tiling and splitting over devices cannot change an integer sum (as long as it cannot wrap: for int8 products K must stay at or below 131,071). The GPU was order-invariant on the plain float twin only because, we infer, the compiler rewrote `(a*s1)*(b*s2)` as `(a*b)*s1*s2`, making the sum an exact integer one; the offset twin defeats that rewrite and the GPU becomes order-sensitive like the CPU. The rewrite is inferred from behaviour, not read in the generated code, and a first version of this experiment hid the effect behind too coarse an output resolution. `sparse screen` on (cpu, cpu, metal) calls the integer kernel healthy and flags the GPU on both float kernels: **a false alarm, nothing is faulty**, which is why exact mode is for integers and floats need a stated tolerance.

**A real language model replayed under greedy decoding** (Qwen2.5-0.5B Q4_K_M in llama.cpp, CPU only, 2 vCPUs in a VM, 16 prompts, 48 tokens, temperature 0, fixed seed; model file sha256 `74a4da8c...`; baseline: 1 thread):

| Server configuration | Identical completions | Share of text before the first difference |
|---|---|---|
| 1 thread again | 16 / 16 | 100 % |
| 2 threads | 16 / 16 | 100 % |
| batch 32 | 16 / 16 | 100 % |
| flash attention | 16 / 16 | 100 % |
| **8-bit quantised KV cache** (a different numeric path) | **2 / 16** | 43 % |

We expected floating-point inference to diverge as the thread count changed; on this stack it did not (llama.cpp on CPU splits work by output row, not inside one dot product). Replay stayed exact while the numeric path was the same and broke as soon as it changed. This says nothing about CPU against GPU for a language model (no GPU was tested), other models, or servers with dynamic batching. Throughput varied from 0.8 to 14 tokens per second between runs and is not comparable.

## Limits

- Exact mode requires identical shapes and, for integers, bit-for-bit equality; it is not
  meant for non-deterministic workloads (e.g. anything using an unseeded random number or
  depending on wall-clock timing in its output).
- Only pairwise/all-vs-first comparison, no majority vote among 3+ results, no weighting by a
  provider's past reliability (that is `sparse_computing.market`'s `reliability` field, a separate,
  unrelated number from Vast.ai's own host score).
- No cost model: running a job twice (or N times) costs roughly N times as much; this module
  does not decide whether that trade-off is worth it for a given job, it only answers "did they
  agree."
