"""`sparse home`: the arithmetic, the matching, and the local server's gates. No network, no real GPU."""
import http.client
import json

import pytest

from sparse_computing import home
from sparse_computing.market import Offer


def get(port, path, host=None, method="GET", headers=None):
    c = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
    c.putrequest(method, path, skip_host=host is not None)
    if host is not None:
        c.putheader("Host", host)
    for k, v in (headers or {}).items():
        c.putheader(k, v)
    c.endheaders()
    r = c.getresponse()
    return r.status, r.read()


@pytest.fixture
def server():
    h = home.Home().start()
    yield h
    h.stop()


def test_electricity_is_plain_arithmetic_and_never_a_guess():
    r = home.electricity_month(60, 24, 0.20)
    assert r["kwh"] == pytest.approx(43.8) and r["cost"] == pytest.approx(8.76)
    assert home.electricity_month(None, 24, 0.2)["cost"] is None          # no draw given: no cost
    assert home.electricity_month(60, 24, None)["cost"] is None           # no tariff: kWh only
    assert home.electricity_month(60, 30, 0.2)["kwh"] is None             # impossible hours


def test_rent_estimate_says_almost_nothing_when_that_is_the_truth():
    r = home.rent_estimate(0.12, 30, 300, 0.40)                           # cheap card, dear electricity
    assert r["net"] < -1 and "more in electricity" in r["verdict"]
    r = home.rent_estimate(0.12, 30, 300, 0.30)
    assert 0 < r["net"] <= 5                                              # a few dollars a month at best
    assert home.rent_estimate(None, 30, 300, 0.3)["net"] is None
    assert home.rent_estimate(0.5, 30, None, None)["net"] is None         # income shown, net not invented
    assert home.rent_estimate(0.5, 30, None, None)["gross"] == pytest.approx(0.5 * 730 * 0.3 * 0.85)


def test_gpu_name_matching():
    assert home.gpu_search_term("NVIDIA GeForce RTX 3090") == "RTX 3090"
    assert home.gpu_search_term("NVIDIA GeForce RTX 4070 Ti") == "RTX 4070 TI"
    assert home.gpu_search_term("NVIDIA A100-SXM4-80GB") == "A100"
    assert home.gpu_search_term("Intel Iris Plus Graphics 640") is None
    assert home.gpu_search_term("Apple M2 Pro") is None


def test_price_summary_uses_reliable_whole_gpu_prices_only():
    offers = [Offer("RTX 3090", 1, 1.0, 0.30, 0.9, "x"), Offer("RTX 3090", 2, 1.0, 0.80, 0.9, "x"),
              Offer("RTX 3090", 1, 1.0, 0.05, 0.1, "x"),                    # unreliable host: left out
              Offer("RTX 4090", 1, 1.0, 0.60, 0.9, "x")]
    s = home.price_summary(offers, "RTX 3090")
    assert s["offers"] == 2 and s["cheapest"] == pytest.approx(0.30) and s["median"] == pytest.approx(0.55)
    assert home.price_summary(offers, "RTX 5090") is None


def test_server_binds_loopback_only_and_needs_the_key(server):
    assert server._http.server_address[0] == "127.0.0.1"
    assert get(server.port, "/")[0] == 403
    assert get(server.port, "/?key=wrong")[0] == 403
    st, body = get(server.port, f"/?key={server.key}")
    assert st == 200 and b"My PC" in body


def test_server_refuses_foreign_host_origin_and_unsafe_methods(server):
    k = server.key
    assert get(server.port, f"/?key={k}", host="evil.example")[0] == 403           # DNS rebinding
    assert get(server.port, f"/api/power?key={k}", headers={"Origin": "http://evil.example"})[0] == 403
    assert get(server.port, f"/api/speed?key={k}", method="POST", headers={"Origin": "http://evil.example", "Content-Length": "0"})[0] == 403
    assert get(server.port, f"/?key={k}", method="DELETE")[0] == 405


def test_api_cost_and_rent_and_machine(server):
    k = server.key
    st, body = get(server.port, f"/api/cost?key={k}&w=60&h=24&t=0.2")
    assert st == 200 and json.loads(body)["cost"] == pytest.approx(8.76)
    st, body = get(server.port, f"/api/rent?key={k}&price=0.5&u=50&w=300&t=0.1&s=0.85")
    r = json.loads(body)
    assert st == 200 and r["gross"] == pytest.approx(0.5 * 730 * 0.5 * 0.85) and r["net"] is not None
    st, body = get(server.port, f"/api/machine?key={k}")
    m = json.loads(body)
    assert st == 200 and "cores" in m and "gpus" in m and "hostname" not in json.dumps(m).lower()   # no host name leaves the reading


def test_actions_are_post_only_and_one_at_a_time(server, monkeypatch):
    k = server.key
    monkeypatch.setattr(home, "speed_test", lambda: {"kernel": "x", "n": 1, "choice": "cpu", "ways": {}, "elements": 1, "cpu_backend": "vector"})
    assert get(server.port, f"/api/speed?key={k}")[0] == 404                      # GET does not run it
    st, body = get(server.port, f"/api/speed?key={k}", method="POST", headers={"Content-Length": "0"})
    assert st == 200 and json.loads(body)["choice"] == "cpu"
    server._lock.acquire()
    try:
        st, body = get(server.port, f"/api/speed?key={k}", method="POST", headers={"Content-Length": "0"})
        assert "another action" in json.loads(body)["error"]
    finally:
        server._lock.release()


def test_market_without_nvidia_is_honest_and_makes_no_request(monkeypatch):
    def boom():
        raise AssertionError("must not ask the network when there is no NVIDIA GPU")
    monkeypatch.setattr("sparse_computing.market.fetch_offers", boom)
    r = home.market("Intel Iris Plus Graphics 640")
    assert r["status"] == "no_nvidia"


def test_passport_without_a_key_says_how_to_make_one(tmp_path):
    r = home.passport(tmp_path / "missing.key")
    assert r["status"] == "no_key" and "sparse attest init" in r["note"]


def test_passport_with_a_key_is_signed_and_verifies(tmp_path):
    from sparse_computing import attest
    key = tmp_path / "k"
    attest.init_key(key)
    r = home.passport(key)
    assert r["status"] == "ok" and r["verdict"] in ("pass", "incomplete", "fail")
    assert attest.verify(r["signed"], r["pubkey"]).ok


def test_watcher_counts_only_observed_time(tmp_path):
    t = [1000.0]
    w = home.Watcher(tmp_path / "w.jsonl", 10.0, reader=lambda: [{"device": "gpu0", "util_pct": 2.0}], clock=lambda: t[0])
    for _ in range(4):
        w.tick(); t[0] += 10
    t[0] += 3600                                                          # the machine was off for an hour: a gap, not idle time
    for _ in range(3):
        w.tick(); t[0] += 10
    s = w.status(usd_per_hour=0.5)["summary"]
    assert s["total"]["observed_h"] == pytest.approx(50 / 3600) and s["total"]["idle_pct"] == pytest.approx(100)
    assert s["total"]["idle_cost_usd"] == pytest.approx(50 / 3600 * 0.5) and s["skipped_gaps"] == 1
    assert w.status()["summary"]["total"]["idle_cost_usd"] is None        # no price: no money figure


def test_watch_endpoint_starts_stops_and_reports(tmp_path):
    h = home.Home(watch_path=tmp_path / "w.jsonl", watch_interval=0.05, watch_reader=lambda: [{"device": "cpu", "util_pct": 50.0}]).start()
    try:
        k = h.key
        st, body = get(h.port, f"/api/watch?key={k}&on=1", method="POST", headers={"Content-Length": "0"})
        assert st == 200 and json.loads(body)["running"] is True
        import time
        time.sleep(0.4)
        st, body = get(h.port, f"/api/watch?key={k}")
        r = json.loads(body)
        assert r["readings"] >= 3 and r["summary"]["devices"][0]["device"] == "cpu"
        st, body = get(h.port, f"/api/watch?key={k}&on=0", method="POST", headers={"Content-Length": "0"})
        assert json.loads(body)["running"] is False
        assert get(h.port, f"/api/watch?key={k}", host="evil.example")[0] == 403
    finally:
        h.stop()


def test_agent_panel_gives_copyable_strings_and_runs_nothing(server):
    import base64
    from urllib.parse import parse_qs, urlparse
    k = server.key
    st, body = get(server.port, f"/api/agent?key={k}")
    a = json.loads(body)
    assert st == 200 and a["claude_code"].startswith("claude mcp add sparse -- ") and a["claude_code"].endswith(" mcp")
    srv = a["json"]["mcpServers"]["sparse"]
    assert srv["args"] == ["mcp"]
    link = urlparse(a["cursor_link"])
    assert link.scheme == "cursor" and parse_qs(link.query)["name"] == ["sparse"]
    assert json.loads(base64.b64decode(parse_qs(link.query)["config"][0])) == srv       # the link carries exactly the JSON shown
    assert "read-only" in a["note"].lower() and a["asks"]
    assert get(server.port, f"/api/agent?key={k}", method="POST", headers={"Content-Length": "0"})[0] in (404, 405)
    st, page = get(server.port, f"/?key={k}")
    assert b"Connect your AI agent" in page


def test_heat_endpoint_reads_only_and_returns_a_verdict(server):
    k = server.key
    st, body = get(server.port, f"/api/heat?key={k}")
    body = json.loads(body)
    assert st == 200 and body["verdict"] in ("ok", "warm", "hot") and "using_the_machine" in body and "advice" in body
    assert get(server.port, f"/api/heat?key={k}", headers={"Origin": "http://evil.example"})[0] == 403
    assert get(server.port, f"/api/heat?key={k}", method="POST", headers={"Content-Length": "0"})[0] in (404, 405)


def test_page_is_an_app_shell_with_one_view_per_section_and_a_theme_switch(server):
    st, page = get(server.port, f"/?key={server.key}")
    html = page.decode()
    views = ["s-now", "s-using", "s-idle", "s-cost", "s-rent", "s-speed", "s-passport", "s-agent"]
    for v in views:
        assert f'id="{v}"' in html and f'href="#{v}"' in html            # every view has a section and a sidebar link
    assert 'id="theme"' in html and "sparse_theme" in html and "http://" not in html.replace("http://127.0.0.1", "")   # no outside request


def test_toolbox_lists_every_tool_and_runs_only_fixed_read_only_commands(server):
    k = server.key
    st, body = get(server.port, f"/api/tools?key={k}")
    tools = json.loads(body)
    assert st == 200 and len(tools) >= 12
    for t in tools:
        assert t["how"].startswith("sparse ") and t["does"] and len(t["fr"]) == 2 and t["docs"].startswith("https://sparse-computing.vercel.app/docs/")
        assert "run" not in t                                       # the argument list is never sent to the page
    assert {t["id"] for t in tools if t["runnable"]} == {"cool", "audit", "status", "devices", "algos"}
    st, body = get(server.port, f"/api/tool?key={k}&id=devices", method="POST", headers={"Content-Length": "0"})
    r = json.loads(body)
    assert st == 200 and r["rc"] == 0 and "cpu" in r["output"]
    for bad in ("speed", "rm%20-rf", "audit%3Bls", ""):                 # an id that is not a runnable tool runs nothing
        st, body = get(server.port, f"/api/tool?key={k}&id={bad}", method="POST", headers={"Content-Length": "0"})
        assert "error" in json.loads(body)
    assert get(server.port, f"/api/tool?key={k}&id=audit", headers={})[0] == 404            # GET never runs a tool
