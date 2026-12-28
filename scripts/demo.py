"""Demo: talk to the server over the real MCP protocol (stdio).

Spawns server.py as a subprocess, lists its tools, and calls each one
once with sample inputs. Run:

    .venv/bin/python scripts/demo.py
"""

import asyncio
import json
import os
import sys

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

CALLS = [
    ("dataset_overview", {}),
    ("prevalence_by", {"factor": "age_band"}),
    ("prevalence_by", {"factor": "hba1c_band"}),
    ("prevalence_by", {"factor": "bmi_category"}),
    ("compare_groups", {"factor": "smoking_history",
                        "value_a": "Current smoker",
                        "value_b": "Never smoked"}),
    ("compare_groups", {"factor": "hypertension",
                        "value_a": "High blood pressure",
                        "value_b": "No high blood pressure"}),
    ("risk_profile", {"age_band": "60-69", "bmi_category": "Obese",
                      "smoking_history": "Former smoker",
                      "hypertension": True}),
    ("top_correlations", {"n": 5}),
    # A deliberately invalid call, to show the guarded-tool pattern:
    ("prevalence_by", {"factor": "zipcode"}),
]


async def main():
    params = StdioServerParameters(
        command=sys.executable,
        args=[os.path.join(ROOT, "server.py")],
        cwd=ROOT,
    )
    async with stdio_client(params) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            tools = await session.list_tools()
            print("TOOLS:", ", ".join(t.name for t in tools.tools))
            for name, args in CALLS:
                result = await session.call_tool(name, args)
                payload = json.loads(result.content[0].text)
                print(f"\n### {name}({json.dumps(args)})")
                print(json.dumps(payload, indent=2))


if __name__ == "__main__":
    asyncio.run(main())
