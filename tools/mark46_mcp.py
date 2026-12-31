# /// script
# requires-python = ">=3.11"
# dependencies = ["mcp==1.26.0"]
# ///
"""Project MCP and a Windows Codex MCP connectivity check."""

import asyncio
import json
import sys

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from mcp.server.fastmcp import FastMCP

from workbench import CAD_REPORT, DASHBOARD, MCP_REPORT, check_cad, command, read_json, timestamp, write_json


server = FastMCP('Mark 46 Workbench')


@server.tool()
def project_status() -> dict:
    """Read the Mark 46 workstreams, project inventory, and next build action."""
    project = read_json(DASHBOARD / 'project.json', {})
    return {key: project[key] for key in ('updated', 'next', 'workstreams', 'activity', 'files') if key in project}


@server.tool()
def cad_status() -> dict:
    """Read the latest workstation report for Fusion, OpenSCAD, Blender, PrusaSlicer and KiCad."""
    return read_json(CAD_REPORT, {'rows': [], 'checkedAt': None})


@server.tool()
def run_cad_checks() -> dict:
    """Run the local synthetic CAD and slicer checks and refresh the dashboard report."""
    return check_cad()


async def probe(config):
    transport = config['transport']
    params = StdioServerParameters(
        command=transport['command'], args=transport.get('args') or [],
        cwd=transport.get('cwd'), env=transport.get('env'),
    )
    async with stdio_client(params) as (receive, send):
        async with ClientSession(receive, send) as session:
            await session.initialize()
            tools = await session.list_tools()
            if config['name'] == 'mark46':
                for tool in ('project_status', 'cad_status'):
                    result = await session.call_tool(tool)
                    if result.isError:
                        raise RuntimeError(f'{tool} did not return data')
            return len(tools.tools)


async def check_servers():
    configured = json.loads(command('codex.exe', 'mcp', 'list', '--json'))
    checked_at = timestamp()

    async def check(config):
        name = config['name']
        if not config['enabled']:
            return dict(id=name, state='disabled', detail='Disabled in Codex configuration.')
        if name in ('cua_repl', 'node_repl'):
            return dict(id=name, state='limited', detail='Managed by Codex. Test it from an app session.')
        if config['transport']['type'] != 'stdio':
            return dict(id=name, state='unchecked', detail='Check this remote connection in Codex.')
        try:
            count = await asyncio.wait_for(probe(config), timeout=25)
        except Exception as error:
            print(f'{name}: {type(error).__name__}: {error}', file=sys.stderr)
            return dict(id=name, state='failed', detail='Initialization or tool listing failed.')
        detail = ('Project and CAD status calls passed.' if name == 'mark46'
                  else f'Initialized and listed {count} tools.')
        return dict(id=name, state='connected', detail=detail)

    rows = await asyncio.gather(*(check(config) for config in configured))
    report = dict(checkedAt=checked_at, rows=rows)
    write_json(MCP_REPORT, report)
    print(json.dumps(report, indent=2))
    return any(row['state'] == 'failed' for row in rows)


if __name__ == '__main__':
    if sys.argv[1:] == ['check']:
        raise SystemExit(asyncio.run(check_servers()))
    if sys.argv[1:]:
        raise SystemExit('Usage: uv run --script tools/mark46_mcp.py [check]')
    server.run(transport='stdio')
