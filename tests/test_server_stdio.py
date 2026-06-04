from __future__ import annotations

import asyncio
import json
import sys

import pytest


@pytest.mark.asyncio
async def test_stdio_server_lists_all_tools() -> None:
    process = await asyncio.create_subprocess_exec(
        sys.executable,
        "-m",
        "multimedia_mcp_server",
        stdin=asyncio.subprocess.PIPE,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
    )
    try:
        assert process.stdin is not None
        assert process.stdout is not None

        initialize_request = {
            "jsonrpc": "2.0",
            "id": 1,
            "method": "initialize",
            "params": {
                "protocolVersion": "2025-06-18",
                "capabilities": {},
                "clientInfo": {"name": "pytest", "version": "0"},
            },
        }
        tools_request = {"jsonrpc": "2.0", "id": 2, "method": "tools/list"}

        for request in (initialize_request, {"jsonrpc": "2.0", "method": "notifications/initialized"}, tools_request):
            process.stdin.write(json.dumps(request).encode("utf-8") + b"\n")
        await process.stdin.drain()

        response = await _read_json_rpc_response(process.stdout, response_id=2)
        tools = response["result"]["tools"]
        tool_names = {tool["name"] for tool in tools}

        assert len(tools) >= 25
        assert "convert_video" in tool_names
        assert "resize_image" in tool_names
        assert "convert_audio" in tool_names
    finally:
        if process.returncode is None:
            process.kill()
            await process.wait()


async def _read_json_rpc_response(stdout: asyncio.StreamReader, response_id: int) -> dict:
    while True:
        line = await asyncio.wait_for(stdout.readline(), timeout=15)
        response = json.loads(line.decode("utf-8"))
        if response.get("id") == response_id:
            return response
