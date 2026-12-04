"""Call inventor-nastran MCP tools over stdio (testing / scripting without Claude).

  py mcp_call.py --list
  py mcp_call.py TOOL '{"arg": 1}' [TOOL2 '{...}' ...]      (one server session for all calls)
"""
import asyncio
import json
import os
import sys

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

SERVER = os.path.join(os.path.dirname(os.path.abspath(__file__)), "server.py")


async def main(argv):
    params = StdioServerParameters(command=sys.executable, args=[SERVER], env=dict(os.environ))
    async with stdio_client(params) as (r, w):
        async with ClientSession(r, w) as s:
            await s.initialize()
            if argv[:1] == ["--list"]:
                for t in (await s.list_tools()).tools:
                    print(f"{t.name}: {(t.description or '').splitlines()[0]}")
                return
            if argv[:1] == ["--script"]:  # steps.json = [["tool", {args}], ...]
                steps = json.load(open(argv[1], encoding="utf-8"))
                argv = []
                for name, args in steps:
                    argv += [name, json.dumps(args)]
            for i in range(0, len(argv), 2):
                name = argv[i]
                raw = argv[i + 1] if i + 1 < len(argv) else "{}"
                if raw.startswith("@"):  # @file.json
                    raw = open(raw[1:], encoding="utf-8").read()
                args = json.loads(raw)
                res = await s.call_tool(name, args)
                print(f"=== {name}")
                for c in res.content:
                    print(getattr(c, "text", c))


if __name__ == "__main__":
    asyncio.run(main(sys.argv[1:]))
