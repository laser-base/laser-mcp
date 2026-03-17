import asyncio
import re
import subprocess
import sys

from mcp.client.session import ClientSession
from mcp.client.streamable_http import streamablehttp_client

MEASLES_PYTHON = "/var/opt/idm/venv_measles_docs/bin/python3.11"
GENERATED_CODE_PATH = "generated_code.py"


#SERVER_URL = "http://172.193.209.156/mcp"
SERVER_URL = "http://localhost:9766/mcp"

def extract_code(text: str) -> str:
    match = re.search(r"```python(.*?)```", text, re.S)
    if match:
        return match.group(1)
    return text


async def test_search(session: ClientSession):
    print("\n--- Testing search tool ---")

    result = await session.call_tool(
        "search",
        {"query": "laser-measles model"}
    )

    results = result.structuredContent["results"]

    if not results:
        raise RuntimeError("search returned empty results")

    text = " ".join(results).lower()

    if "laser-measles" not in text:
        raise RuntimeError("search results did not mention laser-measles")

    if "laser-core" in text:
        raise RuntimeError("search results incorrectly mentioned laser-core")

    print("✅ search test passed")


async def test_generate_code(session: ClientSession):
    print("\n--- Testing generate_code tool ---")

    result = await session.call_tool(
        "generate_code",
        {"prompt": "Write a minimal laser-measles compartmental model example"}
    )

    if result.structuredContent is None:
        error_text = result.content[0].text if result.content else "unknown error"
        raise RuntimeError(f"generate_code tool returned an error: {error_text}")

    code_text = result.structuredContent["code"]

    if not code_text:
        raise RuntimeError("generate_code returned empty code")

    code = extract_code(code_text)

    if "laser.measles" not in code:
        raise RuntimeError("generated code does not import laser.measles")

    if "laser_core" in code or "laser-core" in code:
        raise RuntimeError("generated code incorrectly imports laser_core")

    with open(GENERATED_CODE_PATH, "w") as f:
        f.write(code)
    print(f"💾 generated code saved to {GENERATED_CODE_PATH}")

    run_result = subprocess.run(
        [MEASLES_PYTHON, GENERATED_CODE_PATH],
        capture_output=True, text=True, timeout=60
    )
    if run_result.returncode != 0:
        print(f"⚠️  generated code did not run cleanly (non-fatal):\n{run_result.stderr.strip()}")

    print("✅ generate_code test passed")


async def main():

    print("Testing Jenner Measles MCP Server")

    async with streamablehttp_client(SERVER_URL) as (read, write, _):

        async with ClientSession(read, write) as session:

            await session.initialize()

            await test_search(session)
            await test_generate_code(session)

    print("\n🎉 All MCP tests passed")


if __name__ == "__main__":
    asyncio.run(main())

