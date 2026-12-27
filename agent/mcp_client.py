
import os
import asyncio
from dotenv import load_dotenv
from mcp import ClientSession
from mcp.client.streamable_http import streamablehttp_client

load_dotenv()

MCP_URL = os.getenv("MCP_URL", "http://127.0.0.1:8001/mcp")


async def connect_mcp():
    token = os.getenv("TWIGGY_ACCESS_TOKEN")

    if not token:
        raise ValueError("TWIGGY_ACCESS_TOKEN not found in .env")

    headers = {
        "Authorization": f"Bearer {token}"
    }

    async with streamablehttp_client(
        MCP_URL,
        headers=headers
    ) as (read_stream, write_stream, get_session_id):

        async with ClientSession(
            read_stream,
            write_stream
        ) as session:

            await session.initialize()

            tools_response = await session.list_tools()

            print("\nConnected to Twiggy Genie MCP Server!")
            print("\nAvailable MCP Tools:")

            for tool in tools_response.tools:
                print(f"- {tool.name}")


if __name__ == "__main__":
    asyncio.run(connect_mcp())
