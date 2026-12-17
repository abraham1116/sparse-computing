"""AI and compute bills you can predict and explain.

`forecast`: before you launch a job, turn the planner's cost estimate into a range using how wrong its past estimates
were (the planner already records estimate and actual cost for every job it runs in the ledger). It needs at least 5
past jobs; with fewer it says "not measured" and shows the raw estimate only.

`reconcile`: compare an invoice (CSV) with the jobs you know you ran (JSON lines). It lists invoice lines no job
explains, jobs that were never billed, and the money in each group.

Neither one knows prices. They compare numbers you give them, and say so.
"""
from __future__ import annotations

import csv
import datetime as dt
import json
import math
from pathlib import Path

SCHEMA = "sparse-budget/1"
MIN_HISTORY = 5
LIMITS = (
    "The range comes from the spread of this machine's own past estimates; a job unlike the past ones can miss it.",
    "A matched pair means same amount (within the tolerance) and same period, not proof the job caused the charge.",
    "One invoice line is matched to one job: a line that bundles many jobs shows up as unexplained. Group your jobs first.",
)


def ratios_from_ledger(path, kind: str | None = None) -> list[float]:
    """actual cost / estimated cost for each successful planner execution in a ledger file."""
    out = []
    p = Path(path)
    if not p.exists():
        return out
    for line in p.read_text().splitlines():
        try:
            r = json.loads(line)
        except json.JSONDecodeError:
            continue
        m = r.get("metrics") or {}
        est, act = m.get("est_cost_usd"), r.get("cost_usd")
        if r.get("type") == "measurement" and r.get("engine") == "planner" and r.get("ok") and est and act and est > 0 and act > 0:
            if kind is None or r.get("experiment") == kind:
                out.append(act / est)
    return out


def _quantile(sorted_vals: list[float], q: float) -> float:
    return sorted_vals[min(len(sorted_vals) - 1, max(0, math.ceil(q * len(sorted_vals)) - 1))]


def forecast(estimate_usd: float, ratios: list[float], ceiling_usd: float | None = None, min_history: int = MIN_HISTORY) -> dict:
    """status: ok (even the pessimistic case fits), risk (the typical case fits, the pessimistic one does not), over (not even
    the typical case fits), info (no ceiling given), not_measured (too little history)."""
    out = {"schema": SCHEMA, "estimate_usd": estimate_usd, "history": len(ratios), "ceiling_usd": ceiling_usd, "limits": list(LIMITS)}
    if len(ratios) < min_history:
        return {**out, "status": "not_measured", "p50_usd": None, "p90_usd": None,
                "note": f"{len(ratios)} past jobs; {min_history} are needed to say how wrong estimates usually are"}
    r = sorted(ratios)
    p50, p90 = _quantile(r, 0.5) * estimate_usd, _quantile(r, 0.9) * estimate_usd
    status = "info" if ceiling_usd is None else "ok" if p90 <= ceiling_usd else "risk" if p50 <= ceiling_usd else "over"
    return {**out, "status": status, "p50_usd": p50, "p90_usd": p90,
            "note": "p50 and p90: half and nine in ten of past jobs cost no more than this, scaled to your estimate"}


def _money(s) -> float:
    return float(str(s).replace("$", "").replace(",", "").strip())


def _day(v) -> dt.date:
    if isinstance(v, (int, float)):
        return dt.datetime.fromtimestamp(float(v), dt.timezone.utc).date()
    return dt.date.fromisoformat(str(v).strip()[:10])


def read_invoice(path) -> list[dict]:
    """CSV with columns date, amount and (optionally) id, description. A bad row raises: a bill must not lose lines silently."""
    rows = []
    with Path(path).open(newline="") as f:
        for i, r in enumerate(csv.DictReader(f), start=2):
            try:
                rows.append({"id": (r.get("id") or "").strip() or None, "date": _day(r["date"]), "amount": _money(r["amount"]),
                             "description": (r.get("description") or "").strip(), "line": i})
            except (KeyError, ValueError) as e:
                raise ValueError(f"invoice line {i}: {e}") from e
    return rows


def read_jobs(path) -> list[dict]:
    """JSON lines with `date` (YYYY-MM-DD) or `ts` (seconds), `cost_usd`, and optionally `name`, `invoice_id`."""
    rows = []
    for i, line in enumerate(Path(path).read_text().splitlines(), start=1):
        if not line.strip():
            continue
        try:
            r = json.loads(line)
            rows.append({"invoice_id": r.get("invoice_id"), "date": _day(r.get("date", r.get("ts"))), "amount": float(r["cost_usd"]),
                         "name": r.get("name", ""), "line": i})
        except (KeyError, ValueError, TypeError) as e:
            raise ValueError(f"job line {i}: {e}") from e
    return rows


def _show(r: dict) -> dict:
    return {**r, "date": r["date"].isoformat()}


def reconcile(invoice: list[dict], jobs: list[dict], tolerance_pct: float = 2.0, window_days: int = 2) -> dict:
    left_i, left_j, matched = list(invoice), list(jobs), []
    for inv in list(left_i):                                            # first by explicit id
        if inv["id"]:
            hit = next((j for j in left_j if j["invoice_id"] == inv["id"]), None)
            if hit:
                matched.append((inv, hit, "id"))
                left_i.remove(inv), left_j.remove(hit)
    for inv in sorted(left_i, key=lambda r: -abs(r["amount"])):         # then by amount and date, closest first
        best, best_gap = None, None
        for j in left_j:
            if abs((inv["date"] - j["date"]).days) > window_days:
                continue
            gap = abs(inv["amount"] - j["amount"])
            if gap <= abs(inv["amount"]) * tolerance_pct / 100 and (best is None or gap < best_gap):
                best, best_gap = j, gap
        if best is not None:
            matched.append((inv, best, "amount+date"))
            left_i.remove(inv), left_j.remove(best)
    inv_total, job_total = sum(r["amount"] for r in invoice), sum(r["amount"] for r in jobs)
    return {"schema": SCHEMA, "tolerance_pct": tolerance_pct, "window_days": window_days,
            "matched": [{"invoice": _show(i), "job": _show(j), "by": by, "difference_usd": round(i["amount"] - j["amount"], 6)} for i, j, by in matched],
            "unexplained_invoice_lines": [_show(r) for r in left_i], "unbilled_jobs": [_show(r) for r in left_j],
            "totals": {"invoice_usd": inv_total, "jobs_usd": job_total, "unexplained_usd": sum(r["amount"] for r in left_i),
                       "unbilled_usd": sum(r["amount"] for r in left_j), "invoice_minus_jobs_usd": inv_total - job_total},
            "limits": list(LIMITS)}
