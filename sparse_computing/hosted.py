"""Hosted layer: an online verifier, a public-key registry, countersigned receipts and a usage meter.

What it is for. A signed Sparse report (attestation, passport, acceptance, replay, waste, budget) can already be checked
offline with the open code. This service is for the person who does not want to install anything, and for the
sender who wants a third party to say "I saw this exact document, validly signed by this key, at this time".

What a receipt proves, and what it does not (the receipt carries this text itself):
- It proves the service saw a document with this hash, validly signed by this public key, at the service's clock time.
- It does NOT prove the measurement is true, who owns the key (the label is chosen by the account holder and is not
  checked), or that the machine ran unmodified software.
- It can reveal a fork: two different reports from one key that both claim the same previous report.

Safety: binds 127.0.0.1 unless --allow-remote is given (put TLS in front of it); bodies are capped; API keys are stored
only as SHA-256 hashes; the verifier endpoint needs no account and stores nothing; reports are stored only as metadata
(hash, key, schema, verdict) unless the account asks to archive the body. No payment is taken here: the meter is a
ledger, and during a trial window every charge is recorded as free with the amount it would have cost.
Standard library plus `cryptography` (already a dependency of attest).
"""
from __future__ import annotations

import hashlib
import hmac
import http.server
import json
import re
import secrets
import socketserver
import sqlite3
import threading
import time
from collections import defaultdict, deque
from dataclasses import dataclass, field
from pathlib import Path

from . import attest

RECEIPT_SCHEMA = "sparse-receipt/1"
KNOWN_SCHEMAS = frozenset({"sparse-attestation/1", "sparse-passport/1", "sparse-acceptance/1", "sparse-replay/1",
                           "sparse-waste/1", "sparse-budget/1"})
METERS = ("receipt", "archive")
MAX_BODY = 1024 * 1024
PUBKEY_RE = re.compile(r"^[0-9a-f]{64}$")
SHA_RE = re.compile(r"^[0-9a-f]{64}$")
LIMITS = (
    "A receipt proves this service saw a document with this hash, validly signed by this public key, at the time "
    "given by the service's own clock.",
    "It does not prove the measurement is true, who owns the key (the label is chosen by the account holder and is "
    "not checked), or that the machine ran unmodified software.",
    "A fork flag means two different reports from the same key claim the same previous report; a missing flag only "
    "means no fork was seen by this service.",
)


class HostedError(Exception):
    def __init__(self, message: str, status: int = 400):
        super().__init__(message)
        self.status = status


def _canon(obj) -> bytes:
    return json.dumps(obj, sort_keys=True, separators=(",", ":")).encode()


def _iso(ts: float) -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(ts))


def _hash_key(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


@dataclass(frozen=True)
class Pricing:
    """USD per unit of each meter. Default is free: prices come from a file you choose, never from the code."""
    prices: dict = field(default_factory=lambda: {m: 0.0 for m in METERS})

    @classmethod
    def load(cls, path: str | Path | None) -> "Pricing":
        if path is None:
            return cls()
        raw = json.loads(Path(path).read_text())
        prices = {m: 0.0 for m in METERS}
        for k, v in raw.items():
            if k not in METERS:
                raise HostedError(f"unknown meter {k!r}; known: {', '.join(METERS)}")
            if isinstance(v, bool) or not isinstance(v, (int, float)) or not (0 <= v <= 1000):
                raise HostedError(f"price for {k!r} must be a number from 0 to 1000")
            prices[k] = float(v)
        return cls(prices)


class RateLimit:
    """Sliding window per client, in memory. Behind a proxy every client shares the proxy's address: limit there too."""

    def __init__(self, limit: int, window_s: float = 60.0):
        self.limit, self.window = limit, window_s
        self._hits: dict[str, deque] = defaultdict(deque)
        self._lock = threading.Lock()

    def allow(self, who: str, now: float | None = None) -> bool:
        t = time.time() if now is None else now
        with self._lock:
            q = self._hits[who]
            while q and q[0] <= t - self.window:
                q.popleft()
            if len(q) >= self.limit:
                return False
            q.append(t)
            return True


SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS accounts(id INTEGER PRIMARY KEY, name TEXT NOT NULL, key_hash TEXT UNIQUE NOT NULL, created REAL NOT NULL);
CREATE TABLE IF NOT EXISTS keys(pubkey TEXT PRIMARY KEY, account_id INTEGER NOT NULL, label TEXT NOT NULL, registered REAL NOT NULL, revoked REAL);
CREATE TABLE IF NOT EXISTS reports(sha TEXT PRIMARY KEY, pubkey TEXT NOT NULL, schema TEXT NOT NULL, verdict TEXT, prev_hash TEXT,
                                   seen REAL NOT NULL, account_id INTEGER NOT NULL, receipt TEXT NOT NULL, body TEXT);
CREATE INDEX IF NOT EXISTS reports_prev ON reports(pubkey, prev_hash);
CREATE TABLE IF NOT EXISTS usage(id INTEGER PRIMARY KEY, account_id INTEGER NOT NULL, meter TEXT NOT NULL, units INTEGER NOT NULL,
                                 at REAL NOT NULL, free INTEGER NOT NULL, price_usd REAL NOT NULL);
"""


class Hosted:
    """The service logic, with no HTTP in it: tested directly and served by `serve`."""

    def __init__(self, db_path: str | Path, notary_key: str | Path, pricing: Pricing | None = None,
                 trial_ends: float | None = None, clock=time.time):
        self.pricing = pricing or Pricing()
        self.trial_ends = trial_ends
        self.clock = clock
        self._lock = threading.RLock()
        self.db = sqlite3.connect(str(db_path), check_same_thread=False)
        self.db.row_factory = sqlite3.Row
        self.db.executescript(SCHEMA_SQL)
        self.notary = attest.load_key(notary_key)
        self.notary_pubkey = attest.public_hex(self.notary)

    def close(self):
        self.db.close()

    # ---- accounts and keys ----
    def create_account(self, name: str) -> str:
        """Returns the API key ONCE; only its hash is stored."""
        name = (name or "").strip()
        if not 1 <= len(name) <= 80:
            raise HostedError("account name must be 1 to 80 characters")
        token = "sk_" + secrets.token_urlsafe(32)
        with self._lock, self.db:
            self.db.execute("INSERT INTO accounts(name,key_hash,created) VALUES(?,?,?)", (name, _hash_key(token), self.clock()))
        return token

    def account_for(self, token: str | None) -> sqlite3.Row:
        if not token:
            raise HostedError("missing API key", 401)
        with self._lock:
            row = self.db.execute("SELECT * FROM accounts WHERE key_hash=?", (_hash_key(token),)).fetchone()
        if row is None or not hmac.compare_digest(row["key_hash"], _hash_key(token)):
            raise HostedError("unknown API key", 401)
        return row

    def register_key(self, account: sqlite3.Row, pubkey: str, label: str) -> dict:
        pubkey = (pubkey or "").lower()
        label = (label or "").strip()
        if not PUBKEY_RE.match(pubkey):
            raise HostedError("pubkey must be 64 hex characters (an Ed25519 public key)")
        if not 1 <= len(label) <= 80:
            raise HostedError("label must be 1 to 80 characters")
        with self._lock, self.db:
            row = self.db.execute("SELECT * FROM keys WHERE pubkey=?", (pubkey,)).fetchone()
            if row is not None and row["account_id"] != account["id"]:
                raise HostedError("this key is already registered by another account", 409)
            if row is not None and row["revoked"] is not None:
                raise HostedError("this key was revoked; a revoked key cannot be registered again", 409)
            if row is None:
                self.db.execute("INSERT INTO keys(pubkey,account_id,label,registered) VALUES(?,?,?,?)",
                                (pubkey, account["id"], label, self.clock()))
            else:
                self.db.execute("UPDATE keys SET label=? WHERE pubkey=?", (label, pubkey))
        return {"pubkey": pubkey, "label": label, "registered": True}

    def revoke_key(self, account: sqlite3.Row, pubkey: str) -> dict:
        pubkey = (pubkey or "").lower()
        with self._lock, self.db:
            row = self.db.execute("SELECT * FROM keys WHERE pubkey=?", (pubkey,)).fetchone()
            if row is None or row["account_id"] != account["id"]:
                raise HostedError("no such key on this account", 404)
            if row["revoked"] is None:
                self.db.execute("UPDATE keys SET revoked=? WHERE pubkey=?", (self.clock(), pubkey))
        return {"pubkey": pubkey, "revoked": True}

    def key_info(self, pubkey: str) -> dict:
        with self._lock:
            row = self.db.execute("SELECT * FROM keys WHERE pubkey=?", (pubkey,)).fetchone()
        if row is None:
            return {"registered": False, "label": None, "revoked": False}
        return {"registered": True, "label": row["label"], "revoked": row["revoked"] is not None}

    # ---- verification (free, stores nothing) ----
    @staticmethod
    def _unwrap(body: dict) -> tuple[dict, str | None]:
        signed = body.get("signed", body) if isinstance(body, dict) else None
        pin = body.get("expected_pubkey") if isinstance(body, dict) else None
        if not isinstance(signed, dict) or "report" not in signed:
            raise HostedError("send a signed Sparse document: {\"report\": ..., \"report_sha256\": ..., \"pubkey\": ..., \"sig\": ...}")
        if pin is not None and (not isinstance(pin, str) or not PUBKEY_RE.match(pin.lower())):
            raise HostedError("expected_pubkey must be 64 hex characters")
        return signed, pin.lower() if pin else None

    def verify(self, body: dict) -> dict:
        signed, pin = self._unwrap(body)
        v = attest.verify(signed, pin)
        out = {"ok": v.ok, "key_pinned": v.key_pinned, "reason": v.reason, "stored": False}
        if isinstance(signed.get("report"), dict):
            out["schema"] = signed["report"].get("schema")
            out["known_schema"] = out["schema"] in KNOWN_SCHEMAS
        if v.ok:
            out["report_sha256"] = signed["report_sha256"]
            out.update({"key": self.key_info(signed["pubkey"])})
        return out

    # ---- receipts (account, metered) ----
    @staticmethod
    def _verdict(report: dict):
        if "verdict" in report:
            return str(report["verdict"])[:20]
        res = report.get("result")
        if isinstance(res, dict) and "healthy" in res:
            return "pass" if res["healthy"] else "fail"
        return None

    def _price(self, meter: str, units: int, now: float) -> tuple[int, float]:
        price = self.pricing.prices[meter] * units
        free = int(self.trial_ends is not None and now < self.trial_ends)
        return free, price

    def _record(self, account_id: int, meter: str, units: int, now: float) -> dict:
        free, price = self._price(meter, units, now)
        self.db.execute("INSERT INTO usage(account_id,meter,units,at,free,price_usd) VALUES(?,?,?,?,?,?)",
                        (account_id, meter, units, now, free, price))
        return {"meter": meter, "units": units, "usd_if_charged": round(price, 6), "charged_usd": 0.0 if free else round(price, 6),
                "free_during_trial": bool(free)}

    def issue_receipt(self, account: sqlite3.Row, body: dict, archive: bool = False) -> dict:
        signed, pin = self._unwrap(body)
        v = attest.verify(signed, pin)
        if not v.ok:
            raise HostedError(f"not issued: {v.reason}", 422)
        report, sha, pub = signed["report"], signed["report_sha256"], signed["pubkey"]
        schema = report.get("schema")
        if schema not in KNOWN_SCHEMAS:
            raise HostedError(f"not issued: unknown schema {schema!r}", 422)
        prev = report.get("prev_hash")
        if prev is not None and not (isinstance(prev, str) and SHA_RE.match(prev)):
            raise HostedError("not issued: prev_hash is not a SHA-256 hex string", 422)
        now = self.clock()
        with self._lock, self.db:
            info = self.db.execute("SELECT * FROM keys WHERE pubkey=?", (pub,)).fetchone()
            if info is not None and info["revoked"] is not None:
                raise HostedError("not issued: this key was revoked", 409)
            old = self.db.execute("SELECT receipt FROM reports WHERE sha=?", (sha,)).fetchone()
            if old is not None:                                              # same document again: same receipt, no new charge
                return {"receipt": json.loads(old["receipt"]), "charges": [], "already_issued": True}
            fork = False
            if prev is not None:
                fork = self.db.execute("SELECT 1 FROM reports WHERE pubkey=? AND prev_hash=? AND sha<>?", (pub, prev, sha)).fetchone() is not None
            prev_seen = None if prev is None else self.db.execute("SELECT 1 FROM reports WHERE sha=? AND pubkey=?", (prev, pub)).fetchone() is not None
            receipt = {
                "schema": RECEIPT_SCHEMA, "verified_at": _iso(now), "report_sha256": sha, "report_schema": schema, "pubkey": pub,
                "signature_valid": True, "key_registered": info is not None, "key_label": None if info is None else info["label"],
                "verdict": self._verdict(report), "prev_hash": prev, "prev_seen": prev_seen, "fork_detected": fork,
                "archived": bool(archive), "limits": list(LIMITS),
            }
            signed_receipt = attest.sign(receipt, self.notary)
            charges = [self._record(account["id"], "receipt", 1, now)]
            if archive:
                charges.append(self._record(account["id"], "archive", 1, now))
            self.db.execute("INSERT INTO reports(sha,pubkey,schema,verdict,prev_hash,seen,account_id,receipt,body) VALUES(?,?,?,?,?,?,?,?,?)",
                            (sha, pub, schema, receipt["verdict"], prev, now, account["id"], json.dumps(signed_receipt, sort_keys=True),
                             json.dumps(signed, sort_keys=True) if archive else None))
        return {"receipt": signed_receipt, "charges": charges, "already_issued": False}

    def get_receipt(self, sha: str) -> dict:
        with self._lock:
            row = self.db.execute("SELECT receipt FROM reports WHERE sha=?", (sha,)).fetchone()
        if row is None:
            raise HostedError("no receipt for this report hash", 404)
        return json.loads(row["receipt"])

    def get_body(self, account: sqlite3.Row, sha: str) -> dict:
        with self._lock:
            row = self.db.execute("SELECT body, account_id FROM reports WHERE sha=?", (sha,)).fetchone()
        if row is None or row["account_id"] != account["id"] or row["body"] is None:
            raise HostedError("no archived body for this hash on this account", 404)
        return json.loads(row["body"])

    # ---- usage ----
    def usage(self, account: sqlite3.Row) -> dict:
        with self._lock:
            rows = self.db.execute("SELECT meter, SUM(units) u, SUM(price_usd) p, SUM(CASE WHEN free=0 THEN price_usd ELSE 0 END) c "
                                   "FROM usage WHERE account_id=? GROUP BY meter", (account["id"],)).fetchall()
        now = self.clock()
        return {"account": account["name"], "units": {r["meter"]: r["u"] for r in rows},
                "usd_if_charged": round(sum(r["p"] for r in rows), 6), "charged_usd": round(sum(r["c"] for r in rows), 6),
                "trial_ends": None if self.trial_ends is None else _iso(self.trial_ends),
                "trial_active": bool(self.trial_ends is not None and now < self.trial_ends),
                "note": "This service takes no payment: the amounts are a ledger."}

    def stats(self) -> dict:
        """Counts only, no content: how many accounts, keys, receipts and active accounts (those with at least one receipt)."""
        with self._lock:
            q = lambda s: self.db.execute(s).fetchone()[0]
            return {"accounts": q("SELECT COUNT(*) FROM accounts"), "keys": q("SELECT COUNT(*) FROM keys"),
                    "receipts": q("SELECT COUNT(*) FROM reports"),
                    "active_accounts": q("SELECT COUNT(DISTINCT account_id) FROM reports")}


def verify_receipt(signed_receipt: dict, notary_pubkey: str) -> attest.Verified:
    """Offline check of a receipt against the service's public key, which the holder obtained another way."""
    v = attest.verify(signed_receipt, notary_pubkey)
    if not v.ok:
        return v
    if not isinstance(signed_receipt["report"], dict) or signed_receipt["report"].get("schema") != RECEIPT_SCHEMA:
        return attest.Verified(False, True, "not a Sparse receipt")
    return v


# ---------------------------------------------------------------- HTTP

def make_handler(svc: Hosted, verify_limit: RateLimit, write_limit: RateLimit):
    class H(http.server.BaseHTTPRequestHandler):
        server_version = "SparseHosted"
        protocol_version = "HTTP/1.1"

        def log_message(self, *a):                      # no request log: it would hold client addresses and report hashes
            pass

        def _send(self, status: int, obj):
            data = json.dumps(obj, sort_keys=True).encode()
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.end_headers()
            self.wfile.write(data)

        def _bearer(self) -> str | None:
            h = self.headers.get("Authorization", "")
            return h[7:].strip() if h.lower().startswith("bearer ") else None

        def _body(self) -> dict:
            try:
                n = int(self.headers.get("Content-Length", "0"))
            except ValueError:
                raise HostedError("bad Content-Length")
            if n <= 0:
                raise HostedError("empty body")
            if n > MAX_BODY:
                raise HostedError(f"body over {MAX_BODY} bytes", 413)
            try:
                obj = json.loads(self.rfile.read(n))
            except (json.JSONDecodeError, UnicodeDecodeError):
                raise HostedError("body is not valid JSON")
            if not isinstance(obj, dict):
                raise HostedError("body must be a JSON object")
            return obj

        def _run(self, method: str):
            path = self.path.split("?", 1)[0]
            who = self.client_address[0]
            try:
                if method == "GET" and path == "/v1/health":
                    return self._send(200, {"ok": True, "notary_pubkey": svc.notary_pubkey, "receipt_schema": RECEIPT_SCHEMA})
                if method == "POST" and path == "/v1/verify":
                    if not verify_limit.allow(who):
                        raise HostedError("rate limit: try again in a minute", 429)
                    return self._send(200, svc.verify(self._body()))
                m = re.fullmatch(r"/v1/receipts/([0-9a-f]{64})", path)
                if method == "GET" and m:
                    if not verify_limit.allow(who):
                        raise HostedError("rate limit: try again in a minute", 429)
                    return self._send(200, svc.get_receipt(m.group(1)))
                # everything below needs an account
                if not write_limit.allow(who):
                    raise HostedError("rate limit: try again in a minute", 429)
                acct = svc.account_for(self._bearer())
                if method == "POST" and path == "/v1/receipts":
                    body = self._body()
                    return self._send(200, svc.issue_receipt(acct, body, archive=body.get("archive") is True))
                if method == "POST" and path == "/v1/keys":
                    b = self._body()
                    return self._send(200, svc.register_key(acct, b.get("pubkey", ""), b.get("label", "")))
                if method == "POST" and path == "/v1/keys/revoke":
                    return self._send(200, svc.revoke_key(acct, self._body().get("pubkey", "")))
                if method == "GET" and path == "/v1/usage":
                    return self._send(200, svc.usage(acct))
                m = re.fullmatch(r"/v1/reports/([0-9a-f]{64})/body", path)
                if method == "GET" and m:
                    return self._send(200, svc.get_body(acct, m.group(1)))
                raise HostedError("not found", 404)
            except HostedError as e:
                self.close_connection = True                       # an unread body may still be on the socket
                self._send(e.status, {"error": str(e)})
            except Exception:                                           # never leak internals
                self._send(500, {"error": "internal error"})

        def do_GET(self):
            self._run("GET")

        def do_POST(self):
            self._run("POST")

    return H


class _Server(socketserver.ThreadingMixIn, http.server.HTTPServer):
    daemon_threads = True


class Server:
    def __init__(self, svc: Hosted, host: str = "127.0.0.1", port: int = 0, verify_per_min: int = 60, write_per_min: int = 120):
        self.svc = svc
        self.httpd = _Server((host, port), make_handler(svc, RateLimit(verify_per_min), RateLimit(write_per_min)))
        self.port = self.httpd.server_address[1]
        self._thread: threading.Thread | None = None

    def start(self) -> "Server":
        self._thread = threading.Thread(target=self.httpd.serve_forever, daemon=True)
        self._thread.start()
        return self

    def stop(self):
        self.httpd.shutdown()
        self.httpd.server_close()
        self.svc.close()
