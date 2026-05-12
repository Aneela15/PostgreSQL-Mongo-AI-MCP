import asyncio
from mcp.client.stdio import stdio_client, StdioServerParameters
from mcp.client.session import ClientSession


async def main():
    # Step 1: Define how to start the server (same as Claude would)
    server_params = StdioServerParameters(
        command="python",
        args=["src/server.py"],
    )

    # Step 2: Connect to the server via stdio
    async with stdio_client(server_params) as (read_stream, write_stream):
        async with ClientSession(read_stream, write_stream) as session:
            # Step 3: Initialize the connection (required handshake)
            await session.initialize()
            print("Connected to server!\n")

            # Step 4: Discover tools (like Claude does on startup)
            tools = await session.list_tools()
            print("Available tools:")
            for tool in tools.tools:
                print(f"  - {tool.name}: {tool.description}")
            print()

            # Step 5: Call the hello tool
            result = await session.call_tool("hello", {"name": "Aneela"})
            print(f"Hello tool response: {result.content[0].text}\n")

            # Step 6: Call the query_postgres tool
            result = await session.call_tool(
                "query_postgres", {"sql": "SELECT version();"}
            )
            print(f"Postgres query response:\n{result.content[0].text}")


if __name__ == "__main__":
    asyncio.run(main())
