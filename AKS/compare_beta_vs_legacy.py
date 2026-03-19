#!/usr/bin/env python3
"""
Compare beta vs legacy jenner-measles-mcp MCP servers.
Tests: version_info, search, and generate_code quality.
"""

import json
import re
import sys
import time
import requests

BETA_URL   = "http://4.155.180.84/mcp"
LEGACY_URL = "http://48.192.9.70/mcp"

SEARCH_QUERIES = [
    "how to create a compartmental SEIR model",
    "SIA vaccination campaign calendar",
    "ABM agent-based model vital dynamics",
    "biweekly model beta parameter scaling",
]

GENERATE_PROMPT = (
    "Write a minimal compartmental SEIR measles model for a single patch "
    "with 100,000 people, R0=15, 10 years, and print the peak infected count."
)


# ---------------------------------------------------------------------------
# MCP client helpers
# ---------------------------------------------------------------------------

def init_session(base_url: str) -> tuple[requests.Session, str]:
    """Initialize an MCP session and return (http_session, session_id)."""
    s = requests.Session()
    resp = s.post(
        base_url,
        headers={
            "Content-Type": "application/json",
            "Accept": "application/json, text/event-stream",
        },
        json={
            "jsonrpc": "2.0", "id": 1,
            "method": "initialize",
            "params": {
                "protocolVersion": "2024-11-05",
                "capabilities": {},
                "clientInfo": {"name": "compare-test", "version": "1.0"},
            },
        },
        stream=True,
        timeout=30,
    )
    session_id = resp.headers.get("mcp-session-id", "")
    # drain the SSE response to get the result
    data = _read_sse_result(resp)
    return s, session_id, data


def call_tool(s: requests.Session, base_url: str, session_id: str,
              tool_name: str, arguments: dict, req_id: int = 2) -> dict:
    """Call a tool and return the parsed result dict."""
    resp = s.post(
        base_url,
        headers={
            "Content-Type": "application/json",
            "Accept": "application/json, text/event-stream",
            "mcp-session-id": session_id,
        },
        json={
            "jsonrpc": "2.0", "id": req_id,
            "method": "tools/call",
            "params": {"name": tool_name, "arguments": arguments},
        },
        stream=True,
        timeout=60,
    )
    return _read_sse_result(resp)


def list_tools(s: requests.Session, base_url: str, session_id: str) -> dict:
    resp = s.post(
        base_url,
        headers={
            "Content-Type": "application/json",
            "Accept": "application/json, text/event-stream",
            "mcp-session-id": session_id,
        },
        json={
            "jsonrpc": "2.0", "id": 99,
            "method": "tools/list",
            "params": {},
        },
        stream=True,
        timeout=30,
    )
    return _read_sse_result(resp)


def _read_sse_result(resp: requests.Response) -> dict:
    """Read the first 'data:' line from an SSE stream and parse JSON."""
    # Raise an error for non-2xx HTTP responses before consuming the stream.
    resp.raise_for_status()

    for line in resp.iter_lines():
        if isinstance(line, bytes):
            line = line.decode()
        if line.startswith("data:"):
            return json.loads(line[5:].strip())

    # If we reach here, the SSE stream did not contain a 'data:' event.
    raise RuntimeError("No 'data:' event found in SSE response.")


# ---------------------------------------------------------------------------
# Main comparison
# ---------------------------------------------------------------------------

def compare(label: str, beta_val, legacy_val):
    match = "✅ SAME" if beta_val == legacy_val else "🔀 DIFFERENT"
    print(f"  {match}  {label}")
    if beta_val != legacy_val:
        print(f"    BETA  : {str(beta_val)[:200]}")
        print(f"    LEGACY: {str(legacy_val)[:200]}")


def run():
    print("=" * 60)
    print("jenner-measles-mcp: BETA vs LEGACY comparison")
    print("=" * 60)

    # --- Initialize sessions ---
    print("\n[1] Initializing sessions...")
    b_sess, b_sid, b_init = init_session(BETA_URL)
    l_sess, l_sid, l_init = init_session(LEGACY_URL)

    b_info = b_init.get("result", {}).get("serverInfo", {})
    l_info = l_init.get("result", {}).get("serverInfo", {})
    print(f"  BETA   server: {b_info}")
    print(f"  LEGACY server: {l_info}")

    # --- Tool list ---
    print("\n[2] Listing tools...")
    b_tools_resp = list_tools(b_sess, BETA_URL, b_sid)
    l_tools_resp = list_tools(l_sess, LEGACY_URL, l_sid)

    b_tools = sorted(t["name"] for t in b_tools_resp.get("result", {}).get("tools", []))
    l_tools = sorted(t["name"] for t in l_tools_resp.get("result", {}).get("tools", []))
    compare("tool names", b_tools, l_tools)

    # --- version_info ---
    print("\n[3] version_info tool...")
    b_ver = call_tool(b_sess, BETA_URL, b_sid, "version_info", {}, req_id=3)
    l_ver = call_tool(l_sess, LEGACY_URL, l_sid, "version_info", {}, req_id=3)

    def extract_version_content(resp):
        content = resp.get("result", {}).get("content", [{}])
        raw = content[0].get("text", "{}") if content else "{}"
        try:
            return json.loads(raw)
        except Exception:
            return raw

    b_v = extract_version_content(b_ver)
    l_v = extract_version_content(l_ver)
    print(f"  BETA   version_info: {b_v}")
    print(f"  LEGACY version_info: {l_v}")
    if isinstance(b_v, dict) and isinstance(l_v, dict):
        compare("server_version",     b_v.get("server_version"), l_v.get("server_version"))
        compare("generation_model",   b_v.get("generation_model"), l_v.get("generation_model"))
        compare("review_model",       b_v.get("review_model"), l_v.get("review_model"))
        compare("vectorstore_chunks", b_v.get("vectorstore_chunk_count"), l_v.get("vectorstore_chunk_count"))
    else:
        print("  ⚠  version_info not available on one or both servers (legacy may lack this tool)")

    # --- search quality ---
    print("\n[4] Search quality comparison...")
    for i, query in enumerate(SEARCH_QUERIES):
        print(f"\n  Query: '{query}'")
        t0 = time.time()
        b_search = call_tool(b_sess, BETA_URL, b_sid, "search", {"query": query}, req_id=10+i)
        b_elapsed = time.time() - t0

        t0 = time.time()
        l_search = call_tool(l_sess, LEGACY_URL, l_sid, "search", {"query": query}, req_id=10+i)
        l_elapsed = time.time() - t0

        def extract_search_text(resp):
            content = resp.get("result", {}).get("content", [{}])
            return content[0].get("text", "") if content else ""

        b_text = extract_search_text(b_search)
        l_text = extract_search_text(l_search)

        print(f"    BETA   ({b_elapsed:.1f}s): {len(b_text)} chars — first 120: {b_text[:120].replace(chr(10),' ')!r}")
        print(f"    LEGACY ({l_elapsed:.1f}s): {len(l_text)} chars — first 120: {l_text[:120].replace(chr(10),' ')!r}")

    # --- generate_code quality ---
    print(f"\n[5] generate_code comparison...")
    print(f"  Prompt: {GENERATE_PROMPT[:80]}...")
    print("  (this may take 30-60s per server)")

    t0 = time.time()
    b_gen = call_tool(b_sess, BETA_URL, b_sid, "generate_code", {"prompt": GENERATE_PROMPT}, req_id=20)
    b_elapsed = time.time() - t0

    t0 = time.time()
    l_gen = call_tool(l_sess, LEGACY_URL, l_sid, "generate_code", {"prompt": GENERATE_PROMPT}, req_id=20)
    l_elapsed = time.time() - t0

    def extract_gen_content(resp):
        content = resp.get("result", {}).get("content", [{}])
        return content[0].get("text", "") if content else str(resp)

    b_code = extract_gen_content(b_gen)
    l_code = extract_gen_content(l_gen)

    print(f"\n  BETA   ({b_elapsed:.1f}s): {len(b_code)} chars")
    print(f"  LEGACY ({l_elapsed:.1f}s): {len(l_code)} chars")

    # Check for import correctness (laser.measles vs laser_measles)
    def check_import(code, label):
        has_correct   = "laser.measles" in code or "import laser" in code
        has_incorrect = "laser_measles" in code
        print(f"  {label}: correct import={'✅' if has_correct else '❌'}  "
              f"incorrect import={'❌ FOUND' if has_incorrect else '✅ clean'}")

    check_import(b_code, "BETA   import check")
    check_import(l_code, "LEGACY import check")

    print("\n  --- BETA generated code (first 600 chars) ---")
    print(b_code[:600])
    print("\n  --- LEGACY generated code (first 600 chars) ---")
    print(l_code[:600])

    print("\n" + "=" * 60)
    print("Comparison complete.")
    print("=" * 60)


if __name__ == "__main__":
    run()
