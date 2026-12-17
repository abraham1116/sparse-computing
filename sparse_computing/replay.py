"""A record of an AI decision that anyone can re-run and check, not only read.

A log says what a system claims it did. A replay bundle lets a second person run the same model on the same input and
compare the output: if the model's arithmetic is exactly reproducible (integers, no floating-point rounding that depends
on the machine), the answer must be identical, digit for digit. Where it is not reproducible, replay can only fail, and
that is reported, not hidden.

A bundle holds, per decision: a hash of the input, a hash of the output, and optionally the input itself. It names the
model by a fingerprint. The whole bundle is signed (sparse_computing.attest), so a changed line is detected.

Privacy: you can leave the inputs out (`keep_inputs=False`). The verifier then needs the inputs from you, and checks them
against the stored hash before replaying. This keeps personal data out of the record, for example where a person can
ask for erasure.

This module does not know how to run any model. The verifier is given a function `replay(model_fingerprint, inputs)` that
returns the output digest; Sparse only does the comparing and the signing.
"""
from __future__ import annotations

import time
from dataclasses import dataclass
from typing import Callable

from . import attest

SCHEMA = "sparse-replay/1"
LIMITS = (
    "A replay that matches shows the model reproduces this output on this input. It does not show the model is right, fair or "
    "fit for its use.",
    "It only works for a model whose arithmetic is exactly reproducible. For a floating-point model, replay on another "
    "machine can differ and then says nothing about tampering.",
    "A signature shows integrity, not identity: pin the expected public key. The producer chose what to record.",
)


def digest(obj) -> str:
    """SHA-256 of the canonical JSON of obj (the same form the signature uses)."""
    return attest._sha(obj)


def make_report(*, model_id: str, model_fingerprint: str, inputs: list, output_digests: list[str], keep_inputs: bool = True,
                prev_hash: str | None = None, now: float | None = None, meta: dict | None = None) -> dict:
    if len(inputs) != len(output_digests):
        raise ValueError("one output digest per input")
    from . import __version__
    ts = time.time() if now is None else now
    records = [{"input_sha256": digest(x), "output_sha256": d, **({"input": x} if keep_inputs else {})}
               for x, d in zip(inputs, output_digests)]
    return {"schema": SCHEMA, "created": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(ts)), "sparse_version": __version__,
            "model": {"id": model_id, "fingerprint": model_fingerprint}, "records": records, "meta": meta or {},
            "limits": list(LIMITS), "prev_hash": prev_hash}


@dataclass
class Replayed:
    ok: bool                     # signature valid and every replay matched
    signature_ok: bool
    checked: int
    mismatched: list[int]
    reason: str

    @property
    def exit_code(self) -> int:
        return 0 if self.ok else 1


def verify(signed: dict, replay: Callable[[str, object], str], inputs: list | None = None, expected_pubkey: str | None = None) -> Replayed:
    """Check the signature, then run every record again through `replay(model_fingerprint, input) -> output_digest`.

    `inputs`: the inputs for records stored without them, in the same order (each is checked against its stored hash)."""
    v = attest.verify(signed, expected_pubkey)
    if not v.ok:
        return Replayed(False, False, 0, [], v.reason)
    report = signed["report"]
    if report.get("schema") != SCHEMA:
        return Replayed(False, True, 0, [], "not a replay bundle")
    fp = report["model"]["fingerprint"]
    bad: list[int] = []
    for i, rec in enumerate(report["records"]):
        x = rec["input"] if "input" in rec else (inputs[i] if inputs is not None and i < len(inputs) else None)
        if x is None:
            return Replayed(False, True, i, bad, f"record {i} was stored without its input and none was given")
        if digest(x) != rec["input_sha256"]:
            return Replayed(False, True, i, bad, f"record {i}: the input you gave is not the one that was recorded")
        try:
            out = replay(fp, x)
        except Exception as e:
            return Replayed(False, True, i, bad, f"record {i}: replay failed: {type(e).__name__}: {e}")
        if out != rec["output_sha256"]:
            bad.append(i)
    n = len(report["records"])
    if bad:
        return Replayed(False, True, n, bad, f"{len(bad)} of {n} records give a different output when replayed: {bad[:10]}")
    return Replayed(True, True, n, [], f"all {n} records replay to the same output; {v.reason}")
