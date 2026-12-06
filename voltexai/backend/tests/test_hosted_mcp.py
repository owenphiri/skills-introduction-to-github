"""Hosted MCP server at /mcp: token auth, tool listing, analysis and the
propose -> confirm trading flow, all scoped to the token's owner."""
import asyncio

from backend.services import market_service

HEADERS = {"Accept": "application/json, text/event-stream",
           "Content-Type": "application/json"}


def _rpc(client, token, method, params=None, rid=1):
    body = {"jsonrpc": "2.0", "id": rid, "method": method, "params": params or {}}
    h = dict(HEADERS)
    if token is not None:
        h["Authorization"] = f"Bearer {token}"
    return client.post("/mcp", json=body, headers=h)


def _call(client, token, name, args=None):
    r = _rpc(client, token, "tools/call", {"name": name, "arguments": args or {}})
    assert r.status_code == 200, r.text
    return r.json()["result"]


def _token(client, user, name="test"):
    r = client.post("/api/mcp/tokens", json={"name": name}, headers=user["headers"])
    assert r.status_code == 201, r.text
    return r.json()


def test_mcp_rejects_missing_or_bad_token(client):
    assert _rpc(client, None, "tools/list").status_code == 401
    assert _rpc(client, "vxm_not-a-real-token", "tools/list").status_code == 401
    assert _rpc(client, "eyJ-a-jwt-is-not-an-mcp-token", "tools/list").status_code == 401


def test_token_lifecycle_and_hashing(client, free_user):
    t = _token(client, free_user, "laptop")
    assert t["token"].startswith("vxm_") and t["prefix"] == t["token"][:10]
    listed = client.get("/api/mcp/tokens", headers=free_user["headers"]).json()["tokens"]
    assert [x["id"] for x in listed] == [t["id"]] and "token" not in listed[0]
    assert _rpc(client, t["token"], "tools/list").status_code == 200
    assert client.delete(f"/api/mcp/tokens/{t['id']}", headers=free_user["headers"]).status_code == 204
    assert _rpc(client, t["token"], "tools/list").status_code == 401


def test_tools_list_matches_copilot_tools(client, free_user):
    token = _token(client, free_user)["token"]
    tools = {t["name"]: t for t in _rpc(client, token, "tools/list").json()["result"]["tools"]}
    for name in ("technical_signal", "top_down_analysis", "get_account", "propose_trade",
                 "confirm_trade", "reject_trade", "list_trade_proposals"):
        assert name in tools
    assert "show_on_chart" not in tools                       # UI-only tool stays in the app
    assert tools["confirm_trade"]["inputSchema"]["required"] == ["proposal_id"]
    info = client.get("/api/mcp/info").json()
    assert info["url"].endswith("/mcp") and len(info["tools"]) == len(tools)


def test_analysis_tool_and_invalid_input(client, free_user):
    token = _token(client, free_user)["token"]
    res = _call(client, token, "technical_signal", {"symbol": "EURUSD", "timeframe": "H1"})
    assert not res.get("isError") and res["structuredContent"]["data_source"]
    bad = _call(client, token, "technical_signal", {"symbol": "EURUSD", "timeframe": "Y9"})
    assert bad["isError"] is True


def test_propose_then_confirm_on_paper(client, paid_user):
    token = _token(client, paid_user)["token"]
    price = asyncio.run(market_service.get_price("EURUSD"))
    d = price * 0.002
    proposal = _call(client, token, "propose_trade", {
        "symbol": "EURUSD", "side": "buy", "order_type": "market", "entry": price,
        "stop_loss": round(price - d, 5), "take_profit": round(price + 2.5 * d, 5),
        "risk_percent": 1.0, "timeframe": "H1", "grade": "A",
        "rationale": "MCP test proposal."})
    assert not proposal.get("isError"), proposal
    pid = proposal["structuredContent"]["proposal_id"]

    pending = _call(client, token, "list_trade_proposals")["structuredContent"]["proposals"]
    assert pid in [p["id"] for p in pending]

    done = _call(client, token, "confirm_trade", {"proposal_id": pid})
    assert not done.get("isError"), done
    assert done["structuredContent"]["proposal"]["status"] == "executed"

    again = _call(client, token, "confirm_trade", {"proposal_id": pid})
    assert again["isError"] is True and "already executed" in again["content"][0]["text"]


def test_tokens_are_scoped_to_their_owner(client, paid_user, free_user):
    owner = _token(client, paid_user)["token"]
    other = _token(client, free_user)["token"]
    price = asyncio.run(market_service.get_price("EURUSD"))
    d = price * 0.002
    pid = _call(client, owner, "propose_trade", {
        "symbol": "EURUSD", "side": "buy", "order_type": "market", "entry": price,
        "stop_loss": round(price - d, 5), "take_profit": round(price + 2.5 * d, 5),
        "risk_percent": 1.0, "timeframe": "H1", "grade": "A",
        "rationale": "Scope test."})["structuredContent"]["proposal_id"]
    stolen = _call(client, other, "confirm_trade", {"proposal_id": pid})
    assert stolen["isError"] is True and "not found" in stolen["content"][0]["text"].lower()
