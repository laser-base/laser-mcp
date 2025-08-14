# client_test.py

import asyncio
from fastmcp import Client

async def run():
    async with Client("http://localhost:8000/mcp") as client:
        result = await client.call_tool("search", {"query": "test"})
        print("Result:", result.data)

if __name__ == "__main__":
    asyncio.run(run())
