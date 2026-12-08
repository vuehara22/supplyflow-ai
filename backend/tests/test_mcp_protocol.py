import asyncio
import sys

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client


def test_real_mcp_stdio_exchange():
    async def exchange():
        server = StdioServerParameters(
            command=sys.executable, args=["-m", "app.mcp_server"]
        )
        async with (
            stdio_client(server) as (reader, writer),
            ClientSession(reader, writer) as client,
        ):
            await client.initialize()
            catalog = await client.list_tools()
            tools = {tool.name: tool for tool in catalog.tools}
            assert len(tools) == 11
            assert tools["get_inventory_levels"].outputSchema
            inventory = await client.call_tool("get_inventory_levels", {"limit": 2})
            assert not inventory.isError
            assert inventory.structuredContent["count"] == 2
            invalid = await client.call_tool("get_inventory_levels", {"limit": 0})
            assert invalid.isError
            missing = await client.call_tool(
                "compare_suppliers", {"scenario_id": "unknown"}
            )
            assert not missing.isError
            assert missing.structuredContent["error"]["code"] == "unknown_scenario"
            bad_weights = await client.call_tool(
                "compare_suppliers", {"overrides": {"weights": {"bad": 25}}}
            )
            assert bad_weights.structuredContent["error"]["code"] == "invalid_overrides"
            delayed = await client.call_tool(
                "get_open_purchase_orders", {"sku": "SF-1047"}
            )
            assert any(
                row["status"] == "Delayed"
                for row in delayed.structuredContent["records"]
            )
            draft = await client.call_tool("create_draft_purchase_order")
            assert not draft.isError
            assert draft.structuredContent["status"] == "draft"
            draft_id = draft.structuredContent["draft_id"]
            approval = await client.call_tool(
                "request_human_approval", {"draft_id": draft_id}
            )
            assert approval.structuredContent["status"] == "pending_approval"

    asyncio.run(exchange())
