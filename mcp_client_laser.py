# client_test.py

import asyncio
from fastmcp import Client

async def run():
    #async with Client("http://localhost:8000/mcp") as client:
    async with Client("https://laser-mcp.onrender.com/mcp") as client:

        result = await client.call_tool("search", {"query": "Tell me about LASER and what it can do for me. I've used EMOD and need to build large spatial agent-based disease models."})
        print("Result:", result.data)

if __name__ == "__main__":
    asyncio.run(run())
