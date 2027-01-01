# /// script
# requires-python = ">=3.11"
# dependencies = ["mcp==1.26.0"]
# ///
"""Mark 43 and Mark 46 project MCP and a local Codex connectivity check."""

import argparse
import asyncio
import json
import logging
from datetime import datetime, timezone, timedelta
import os
from pathlib import Path
import subprocess
import sys

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from mcp.server.fastmcp import FastMCP

from workbench import CAD_REPORT, DASHBOARD, MCP_REPORT, ROOT, check_cad, read_json, timestamp, write_json


server = FastMCP('Mark 43 and Mark 46 Workbench')
WORKSHOP_MANIFEST = ROOT / 'private' / 'Workshop' / 'manifest.json'
READ_TOOLS = ('project_status', 'cad_status', 'workshop_status')


@server.tool()
def project_status() -> dict:
    """Read the Mark 43 and Mark 46 workstreams, tracked inventory and next build action."""
    project = read_json(DASHBOARD / 'project.json', {})
    status = {'marks': [43, 46], 'workshop': workshop_status()}
    if isinstance(project, dict):
        fields = ('updated', 'next', 'workstreams', 'activity', 'files')
        status.update({key: project[key] for key in fields if key in project})
    return status


@server.tool()
def cad_status() -> dict:
    """Read the latest workstation report for Fusion, OpenSCAD, Blender, PrusaSlicer and KiCad."""
    report = read_json(CAD_REPORT)
    return report if isinstance(report, dict) else {'rows': [], 'checkedAt': None}


@server.tool()
def workshop_status() -> dict:
    """Count Workshop parts and printable flags by suit without returning entry details."""
    try:
        manifest = json.loads(WORKSHOP_MANIFEST.read_text(encoding='utf-8-sig'))
    except FileNotFoundError:
        return {'state': 'missing'}
    except (OSError, ValueError):
        return {'state': 'unavailable'}

    if not isinstance(manifest, dict) or not isinstance(manifest.get('parts'), list):
        return {'state': 'invalid'}

    counts = {mark: {'parts': 0, 'printable': 0} for mark in ('Common', '43', '46', 'unclassified')}
    for part in manifest['parts']:
        mark = part.get('mark') if isinstance(part, dict) else None
        if type(mark) is int:
            mark = str(mark)
        key = mark if isinstance(mark, str) and mark in counts else 'unclassified'
        counts[key]['parts'] += 1
        if isinstance(part, dict) and part.get('printable') is True:
            counts[key]['printable'] += 1

    return {'state': 'available', 'parts': len(manifest['parts']),
            'printable': sum(count['printable'] for count in counts.values()), 'byMark': counts}


@server.tool()
def run_cad_checks() -> dict:
    """Run the local synthetic CAD and slicer checks and refresh the dashboard report."""
    return check_cad()


def read_result(tool, result):
    """Validate the response we claim to have tested without printing its data."""
    payload = result.structuredContent
    if payload is None and len(result.content) == 1:
        entry = result.content[0]
        if getattr(entry, 'type', None) == 'text':
            payload = json.loads(entry.text)
    if result.isError or not isinstance(payload, dict):
        raise ValueError('Project read tool returned no status object')
    if tool == 'project_status':
        ok = payload.get('marks') == [43, 46] and isinstance(payload.get('workshop'), dict)
    elif tool == 'cad_status':
        ok = isinstance(payload.get('rows'), list) and 'checkedAt' in payload
    else:
        state = payload.get('state')
        ok = state in ('available', 'missing', 'unavailable', 'invalid')
        if state == 'available':
            counts = payload.get('byMark')
            ok = isinstance(counts, dict) and set(counts) == {'Common','43','46','unclassified'}
            if ok:
                ok = all(isinstance(item, dict)
                         and all(type(item.get(key)) is int and item[key] >= 0
                                 for key in ('parts','printable'))
                         and item['printable'] <= item['parts'] for item in counts.values())
            if ok:
                ok = all(type(payload.get(key)) is int
                         and payload[key] == sum(item[key] for item in counts.values())
                         for key in ('parts','printable'))
    if not ok:
        raise ValueError('Project read tool returned an unexpected status format')


async def probe(config):
    transport = config['transport']
    params = StdioServerParameters(
        command=transport['command'], args=transport.get('args') or [],
        cwd=transport.get('cwd'), env=transport.get('env'),
    )
    with open(os.devnull, 'w', encoding='utf-8') as diagnostics:
        async with stdio_client(params, errlog=diagnostics) as (receive, send):
            async with ClientSession(receive, send) as session:
                await session.initialize()
                tools = await session.list_tools()
                if config['name'] == 'mark46':
                    for tool in READ_TOOLS:
                        result = await session.call_tool(tool)
                        read_result(tool,result)
                return len(tools.tools)


def managed_check(name):
    """Codex owns these two sessions. Use separately dated, short-lived observations only."""
    unchecked=dict(id=name,state='unchecked',detail='Managed by Codex. Test it from an app session.')
    evidence={
        'native-only': ('cua_repl','limited','Native access passed. Browser access host unavailable.'),
        'native-and-browser': ('cua_repl','connected','Native and browser access passed.'),
        'expression': ('node_repl','connected','The session evaluated a read-only expression.'),
    }
    try:
        obs=read_json(MCP_REPORT.with_name('managed.json'),{})[name]
        when=datetime.fromisoformat(obs['checkedAt'])
        if when.utcoffset() is None:
            return unchecked
        when=when.astimezone(timezone.utc)
        expected,status,detail=evidence[obs['test']]
        if expected != name or not timedelta(0) <= datetime.now(timezone.utc)-when <= timedelta(hours=24):
            return unchecked
        return dict(id=name,state=status,detail=detail+" Session check "+when.strftime('%b %d, %H:%M UTC')+".",
                    checkedAt=when.isoformat())
    except (KeyError,TypeError,OSError,ValueError,AttributeError):
        return unchecked


async def check_servers(report_path=MCP_REPORT):
    checked_at = timestamp()
    try:
        executable = 'codex.exe' if os.name == 'nt' else 'codex'
        listing = subprocess.run([executable, 'mcp', 'list', '--json'], cwd=ROOT, check=True, timeout=20,
                                 capture_output=True, text=True, encoding='utf-8')
        configured = json.loads(listing.stdout)
        if not isinstance(configured, list) or any(
            not isinstance(item, dict)
            or not isinstance(item.get('name'), str)
            or not isinstance(item.get('enabled'), bool)
            or not isinstance(item.get('transport'), dict)
            for item in configured
        ):
            raise ValueError('Unexpected Codex MCP configuration format')
    except (OSError, ValueError, subprocess.SubprocessError):
        configured = None

    async def check(config):
        name = config['name']
        if not config['enabled']:
            return dict(id=name, state='disabled', detail='Disabled in Codex configuration.')
        if name in ('cua_repl', 'node_repl'):
            return managed_check(name)
        if config['transport'].get('type') != 'stdio':
            return dict(id=name, state='unchecked', detail='Check this remote connection in Codex.')
        try:
            count = await asyncio.wait_for(probe(config), timeout=30)
        except TimeoutError:
            return dict(id=name, state='failed', detail='Timed out during the local MCP handshake or read checks.')
        except Exception:
            detail = ('Initialization, tool listing or a project read failed.' if name == 'mark46'
                      else 'Initialization or tool listing failed.')
            return dict(id=name, state='failed', detail=detail)
        detail = ('Project, CAD and aggregate Workshop status calls passed.' if name == 'mark46'
                  else f'Initialized and listed {count} tools.')
        return dict(id=name, state='connected', detail=detail)

    if configured is None:
        rows = [dict(id='codex_config', state='failed', detail='Could not read the Codex MCP configuration.')]
    else:
        rows = await asyncio.gather(*(check(config) for config in configured))
    report = dict(checkedAt=checked_at, rows=rows)
    write_json(report_path, report)
    print(json.dumps(report, indent=2))
    return any(row['state'] == 'failed' for row in rows)


if __name__ == '__main__':
    if sys.argv[1:]:
        parser = argparse.ArgumentParser(description=__doc__)
        parser.add_argument('action', choices=('check',))
        parser.add_argument('--output', type=Path, default=MCP_REPORT, help='Write the status report to this file')
        arguments = parser.parse_args()
        # Other servers' diagnostics can contain credentials or private paths.
        logging.disable(logging.CRITICAL)
        raise SystemExit(asyncio.run(check_servers(arguments.output)))
    server.run(transport='stdio')
