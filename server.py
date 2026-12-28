"""MCP Health Research Data Server — entrypoint.

One architecture, many industries: this file wires the reusable server
core (``core/``) to ONE dataset module (``datasets/``). To stand up the
same server for another industry, write a new dataset module with the
same shape (load_rows / register_tools) and swap the import below —
the core does not change.

Active instance: the recent Diabetes Prediction Dataset (Kaggle,
2023), served by ``datasets/health_diabetes_recent.py``. The first
healthcare instance (CDC BRFSS 2015, ``datasets/health_diabetes.py``)
is kept in place, unwired, as the series' first dataset.

Run:  python server.py        (stdio transport, for MCP clients)
"""

from mcp.server.fastmcp import FastMCP

from datasets import health_diabetes_recent

mcp = FastMCP("mcp-health-data")

_rows, _columns, _missing = health_diabetes_recent.load_rows()
health_diabetes_recent.register_tools(mcp, _rows, _columns, _missing)

if __name__ == "__main__":
    mcp.run()  # stdio transport by default
