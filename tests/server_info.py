"""
server_info.py — print server identity info from a version_info MCP tool call.

Usage:
    python3.11 server_info.py <server_url>

Exits 0 on success, 1 on failure.
Prints JSON to stdout.
"""
import asyncio
import json
import sys

from mcp.client.session import ClientSession
from mcp.client.streamable_http import streamablehttp_client


async def main(server_url: str):
    try:
        async with streamablehttp_client(server_url) as (r, w, _):
            async with ClientSession(r, w) as s:
                await s.initialize()
                result = await s.call_tool("version_info", {})
                if result.structuredContent is not None:
                    print(json.dumps(result.structuredContent))
                    return 0
    except Exception as e:
        print(f"ERROR: {e}", file=sys.stderr)
    return 1


if __name__ == "__main__":
    if len(sys.argv) != 2:
        print("Usage: server_info.py <server_url>", file=sys.stderr)
        sys.exit(1)
    sys.exit(asyncio.run(main(sys.argv[1])))
