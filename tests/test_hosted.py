"""Hosted layer: the verifier, the key registry, countersigned receipts, fork detection and the usage ledger.
No network beyond 127.0.0.1, no real GPU."""
import http.client
import json

import pytest

from sparse_computing import attest, hosted


def make_signed(tmp_path, name="k", prev=None, verdict="pass", schema="sparse-passport/1", extra=None):
    kp = tmp_path / f"{name}.key"
    if not kp.exists():
        attest.init_key(kp)
    priv = attest.load_key(kp)
    report = {"schema": schema, "verdict": verdict, "prev_hash": prev, "n": (extra or 0)}
    return attest.sign(report, priv), attest.public_hex(priv)


@pytest.fixture
def svc(tmp_path):
    notary = tmp_path / "notary.key"
    attest.init_key(notary)
    t = {"now": 1_000_000.0}
    s = hosted.Hosted(tmp_path / "h.db", notary, clock=lambda: t["now"])
    s.t = t
    yield s
    s.close()


def test_verify_needs_no_account_stores_nothing_and_reports_pin(svc, tmp_path):
    signed, pub = make_signed(tmp_path)
    r = svc.verify({"signed": signed})
    assert r["ok"] and not r["key_pinned"] and r["stored"] is False and r["known_schema"]
    assert r["key"]["registered"] is False
    assert svc.verify({"signed": signed, "expected_pubkey": "0" * 64})["ok"] is False      # other key than expected
    assert svc.verify({"signed": signed, "expected_pubkey": pub})["key_pinned"] is True
    assert svc.stats()["receipts"] == 0


def test_tampered_document_is_rejected_by_verify_and_gets_no_receipt(svc, tmp_path):
    signed, _ = make_signed(tmp_path)
    signed["report"]["verdict"] = "fail"                                                    # edited after signing
    assert svc.verify({"signed": signed})["ok"] is False
    acct = svc.account_for(svc.create_account("a"))
    with pytest.raises(hosted.HostedError) as e:
        svc.issue_receipt(acct, {"signed": signed})
    assert e.value.status == 422 and svc.usage(acct)["units"] == {}                         # nothing metered for a refusal


def test_unknown_schema_and_non_documents_are_refused(svc, tmp_path):
    acct = svc.account_for(svc.create_account("a"))
    signed, _ = make_signed(tmp_path, schema="made-up/1")
    with pytest.raises(hosted.HostedError):
        svc.issue_receipt(acct, {"signed": signed})
    with pytest.raises(hosted.HostedError):
        svc.verify({"hello": "world"})


def test_receipt_is_countersigned_and_checkable_offline_with_the_pinned_notary_key(svc, tmp_path):
    acct = svc.account_for(svc.create_account("lab"))
    signed, pub = make_signed(tmp_path)
    svc.register_key(acct, pub, "lab bench 1")
    out = svc.issue_receipt(acct, {"signed": signed})
    rec = out["receipt"]
    assert hosted.verify_receipt(rec, svc.notary_pubkey).ok
    assert not hosted.verify_receipt(rec, "1" * 64).ok                                      # wrong notary key
    body = rec["report"]
    assert body["key_registered"] and body["key_label"] == "lab bench 1" and body["verdict"] == "pass"
    assert body["report_sha256"] == signed["report_sha256"] and body["limits"]
    rec["report"]["verdict"] = "fail"
    assert not hosted.verify_receipt(rec, svc.notary_pubkey).ok                             # receipt cannot be edited
    assert svc.get_receipt(signed["report_sha256"])["report"]["verdict"] == "pass"          # public lookup by hash


def test_same_document_twice_gives_the_same_receipt_and_one_charge(svc, tmp_path):
    acct = svc.account_for(svc.create_account("a"))
    signed, _ = make_signed(tmp_path)
    a = svc.issue_receipt(acct, {"signed": signed})
    b = svc.issue_receipt(acct, {"signed": signed})
    assert b["already_issued"] and b["receipt"] == a["receipt"]
    assert svc.usage(acct)["units"] == {"receipt": 1}


def test_fork_is_detected_when_one_key_signs_two_reports_with_the_same_previous(svc, tmp_path):
    acct = svc.account_for(svc.create_account("a"))
    first, _ = make_signed(tmp_path, extra=1)
    svc.issue_receipt(acct, {"signed": first})
    nxt, _ = make_signed(tmp_path, prev=first["report_sha256"], extra=2)
    r = svc.issue_receipt(acct, {"signed": nxt})["receipt"]["report"]
    assert r["prev_seen"] is True and r["fork_detected"] is False
    other, _ = make_signed(tmp_path, prev=first["report_sha256"], extra=3)                   # same parent, different content
    r2 = svc.issue_receipt(acct, {"signed": other})["receipt"]["report"]
    assert r2["fork_detected"] is True
    orphan, _ = make_signed(tmp_path, prev="a" * 64, extra=4)
    assert svc.issue_receipt(acct, {"signed": orphan})["receipt"]["report"]["prev_seen"] is False


def test_key_registry_ownership_and_revocation(svc, tmp_path):
    a = svc.account_for(svc.create_account("a"))
    b = svc.account_for(svc.create_account("b"))
    signed, pub = make_signed(tmp_path)
    svc.register_key(a, pub, "mine")
    with pytest.raises(hosted.HostedError) as e:
        svc.register_key(b, pub, "stolen")
    assert e.value.status == 409
    with pytest.raises(hosted.HostedError):
        svc.register_key(a, "nothex", "x")
    svc.revoke_key(a, pub)
    assert svc.key_info(pub)["revoked"] is True
    with pytest.raises(hosted.HostedError) as e:
        svc.issue_receipt(a, {"signed": signed})
    assert e.value.status == 409
    with pytest.raises(hosted.HostedError):
        svc.register_key(a, pub, "again")                                                    # revoked stays revoked


def test_api_keys_are_stored_only_as_hashes(svc, tmp_path):
    token = svc.create_account("a")
    rows = svc.db.execute("SELECT key_hash FROM accounts").fetchall()
    assert token.startswith("sk_") and token not in json.dumps([dict(r) for r in rows])
    with pytest.raises(hosted.HostedError) as e:
        svc.account_for("sk_wrong")
    assert e.value.status == 401


def test_default_is_free_and_pricing_comes_only_from_a_file(svc, tmp_path):
    acct = svc.account_for(svc.create_account("a"))
    signed, _ = make_signed(tmp_path)
    out = svc.issue_receipt(acct, {"signed": signed}, archive=True)
    assert [c["charged_usd"] for c in out["charges"]] == [0.0, 0.0] and svc.usage(acct)["usd_if_charged"] == 0
    bad = tmp_path / "bad.json"
    bad.write_text('{"receipt": -1}')
    with pytest.raises(hosted.HostedError):
        hosted.Pricing.load(bad)
    bad.write_text('{"nonsense": 1}')
    with pytest.raises(hosted.HostedError):
        hosted.Pricing.load(bad)


def test_trial_window_records_free_usage_with_what_it_would_have_cost(tmp_path):
    notary = tmp_path / "n.key"
    attest.init_key(notary)
    pf = tmp_path / "p.json"
    pf.write_text('{"receipt": 3, "archive": 2}')
    t = {"now": 100.0}
    s = hosted.Hosted(tmp_path / "t.db", notary, hosted.Pricing.load(pf), trial_ends=1000.0, clock=lambda: t["now"])
    acct = s.account_for(s.create_account("a"))
    one, _ = make_signed(tmp_path, extra=1)
    out = s.issue_receipt(acct, {"signed": one}, archive=True)
    assert [c["charged_usd"] for c in out["charges"]] == [0.0, 0.0] and all(c["free_during_trial"] for c in out["charges"])
    u = s.usage(acct)
    assert u["usd_if_charged"] == 5.0 and u["charged_usd"] == 0.0 and u["trial_active"] is True
    t["now"] = 2000.0                                                                         # trial over
    two, _ = make_signed(tmp_path, extra=2)
    out = s.issue_receipt(acct, {"signed": two})
    assert out["charges"][0]["charged_usd"] == 3.0 and not out["charges"][0]["free_during_trial"]
    u = s.usage(acct)
    assert u["charged_usd"] == 3.0 and u["trial_active"] is False and "no payment" in u["note"].lower()
    s.close()


def test_archive_body_only_for_the_owning_account(svc, tmp_path):
    a = svc.account_for(svc.create_account("a"))
    b = svc.account_for(svc.create_account("b"))
    signed, _ = make_signed(tmp_path)
    svc.issue_receipt(a, {"signed": signed}, archive=True)
    assert svc.get_body(a, signed["report_sha256"])["report_sha256"] == signed["report_sha256"]
    with pytest.raises(hosted.HostedError):
        svc.get_body(b, signed["report_sha256"])
    plain, _ = make_signed(tmp_path, extra=9)
    svc.issue_receipt(a, {"signed": plain})                                                   # not archived by default
    with pytest.raises(hosted.HostedError):
        svc.get_body(a, plain["report_sha256"])


def test_rate_limit_window():
    r = hosted.RateLimit(2, 60)
    assert r.allow("x", 0) and r.allow("x", 1) and not r.allow("x", 2)
    assert r.allow("y", 2) and r.allow("x", 61)


# ---- over HTTP ----

def call(port, method, path, body=None, token=None, raw=None, headers=None):
    c = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
    h = dict(headers or {})
    if token:
        h["Authorization"] = f"Bearer {token}"
    data = raw if raw is not None else (json.dumps(body).encode() if body is not None else None)
    if data is not None:
        h["Content-Type"] = "application/json"
    c.request(method, path, body=data, headers=h)
    r = c.getresponse()
    return r.status, json.loads(r.read() or b"{}")


@pytest.fixture
def web(tmp_path):
    notary = tmp_path / "wn.key"
    attest.init_key(notary)
    s = hosted.Server(hosted.Hosted(tmp_path / "w.db", notary), verify_per_min=1000, write_per_min=1000).start()
    token = s.svc.create_account("web")
    yield s, token
    s.stop()


def test_http_flow_verify_receipt_lookup_usage(web, tmp_path):
    s, token = web
    signed, pub = make_signed(tmp_path)
    st, health = call(s.port, "GET", "/v1/health")
    assert st == 200 and health["notary_pubkey"] == s.svc.notary_pubkey
    st, v = call(s.port, "POST", "/v1/verify", {"signed": signed})
    assert st == 200 and v["ok"]
    assert call(s.port, "POST", "/v1/receipts", {"signed": signed})[0] == 401                  # needs an account
    assert call(s.port, "POST", "/v1/keys", {"pubkey": pub, "label": "bench"}, token)[0] == 200
    st, r = call(s.port, "POST", "/v1/receipts", {"signed": signed, "archive": True}, token)
    assert st == 200 and r["receipt"]["report"]["key_label"] == "bench"
    st, got = call(s.port, "GET", "/v1/receipts/" + signed["report_sha256"])                   # a third party, no account
    assert st == 200 and hosted.verify_receipt(got, health["notary_pubkey"]).ok
    assert call(s.port, "GET", "/v1/receipts/" + "0" * 64)[0] == 404
    st, u = call(s.port, "GET", "/v1/usage", token=token)
    assert st == 200 and u["units"] == {"archive": 1, "receipt": 1}
    st, body = call(s.port, "GET", f"/v1/reports/{signed['report_sha256']}/body", token=token)
    assert st == 200 and body["pubkey"] == pub
    assert call(s.port, "GET", f"/v1/reports/{signed['report_sha256']}/body")[0] == 401


def test_http_refuses_bad_input_without_leaking(web):
    s, token = web
    assert call(s.port, "POST", "/v1/verify", raw=b"not json")[0] == 400
    assert call(s.port, "POST", "/v1/verify", body={"x": 1})[0] == 400
    c = http.client.HTTPConnection("127.0.0.1", s.port, timeout=10)                       # announces a huge body, sends none
    c.putrequest("POST", "/v1/verify")
    c.putheader("Content-Length", str(hosted.MAX_BODY + 1))
    c.endheaders()
    assert c.getresponse().status == 413
    assert call(s.port, "GET", "/v1/nothing", token=token)[0] == 404
    st, out = call(s.port, "POST", "/v1/receipts", {"signed": {"report": {}}}, token)
    assert st == 422 and "Traceback" not in json.dumps(out)


def test_http_rate_limit(tmp_path):
    notary = tmp_path / "rn.key"
    attest.init_key(notary)
    s = hosted.Server(hosted.Hosted(tmp_path / "r.db", notary), verify_per_min=2).start()
    try:
        signed, _ = make_signed(tmp_path)
        codes = [call(s.port, "POST", "/v1/verify", {"signed": signed})[0] for _ in range(4)]
        assert codes == [200, 200, 429, 429]
    finally:
        s.stop()


def test_server_binds_loopback_by_default(web):
    assert web[0].httpd.server_address[0] == "127.0.0.1"
