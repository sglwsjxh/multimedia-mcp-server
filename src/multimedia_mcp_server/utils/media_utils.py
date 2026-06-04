from __future__ import annotations

import asyncio
import os
import shutil
import subprocess
import tempfile
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from uuid import uuid4


CommandResult = dict[str, bool | int | str]

_TOOL_ENV_VARS = {
    "ffmpeg": "FFMPEG_PATH",
    "ffprobe": "FFPROBE_PATH",
    "magick": "MAGICK_PATH",
    "sox": "SOX_PATH",
}


def resolve_tool(tool_name: str) -> str:
    """Resolve a supported media executable from an env override or PATH"""
    normalized_name = tool_name.strip().lower()
    if normalized_name not in _TOOL_ENV_VARS:
        raise ValueError(f"Unsupported tool: {tool_name}")

    env_value = os.environ.get(_TOOL_ENV_VARS[normalized_name])
    if env_value:
        env_tool = shutil.which(os.path.expanduser(env_value))
        if env_tool:
            return str(Path(env_tool).resolve())
        env_path = Path(env_value).expanduser()
        if env_path.exists():
            return str(env_path.resolve())
        raise ValueError(f"{_TOOL_ENV_VARS[normalized_name]} does not point to an executable")

    resolved = shutil.which(normalized_name)
    if not resolved:
        raise ValueError(f"Required executable not found on PATH: {normalized_name}")

    return str(Path(resolved).resolve())


def run_command(cmd: list[str], *, timeout: int = 300) -> CommandResult:
    """Run a command safely and return captured output"""
    if not cmd:
        raise ValueError("Command cannot be empty")

    try:
        completed = subprocess.run(
            cmd,
            shell=False,
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
        )
    except subprocess.TimeoutExpired:
        raise TimeoutError(f"Command timed out after {timeout} seconds") from None
    except OSError as exc:
        return {
            "success": False,
            "stdout": "",
            "stderr": str(exc),
            "return_code": -1,
        }

    return {
        "success": completed.returncode == 0,
        "stdout": completed.stdout,
        "stderr": completed.stderr,
        "return_code": completed.returncode,
    }


async def run_command_async(cmd: list[str], *, timeout: int = 300) -> CommandResult:
    """Run a command asynchronously and return captured output"""
    if not cmd:
        raise ValueError("Command cannot be empty")

    try:
        process = await asyncio.create_subprocess_exec(
            *cmd,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
    except OSError as exc:
        return {
            "success": False,
            "stdout": "",
            "stderr": str(exc),
            "return_code": -1,
        }

    try:
        stdout_bytes, stderr_bytes = await asyncio.wait_for(process.communicate(), timeout=timeout)
    except asyncio.TimeoutError:
        process.kill()
        await process.communicate()
        raise TimeoutError(f"Command timed out after {timeout} seconds") from None

    stdout = stdout_bytes.decode(errors="replace") if stdout_bytes else ""
    stderr = stderr_bytes.decode(errors="replace") if stderr_bytes else ""
    return_code = process.returncode if process.returncode is not None else -1

    return {
        "success": return_code == 0,
        "stdout": stdout,
        "stderr": stderr,
        "return_code": return_code,
    }


def validate_input_path(path: str) -> str:
    """Resolve an input file path and ensure it exists"""
    resolved = Path(path).expanduser().resolve()
    if not resolved.exists():
        raise ValueError(f"Input path does not exist: {path}")
    if not resolved.is_file():
        raise ValueError(f"Input path is not a file: {path}")

    return str(resolved)


def resolve_output_path(path: str | None, default_name: str) -> str:
    """Resolve an output path or create a temporary target path"""
    if path:
        resolved = Path(path).expanduser().resolve()
    else:
        temp_name = f"{uuid4().hex}_{default_name}"
        resolved = Path(tempfile.gettempdir(), "multimedia-mcp-server", temp_name).resolve()

    resolved.parent.mkdir(parents=True, exist_ok=True)
    return str(resolved)


def format_error(cmd_name: str, result: dict) -> str:
    """Format a failed command result for MCP responses"""
    return_code = result.get("return_code", "unknown")
    stderr = _last_meaningful_lines(str(result.get("stderr", "")))
    stdout = _last_meaningful_lines(str(result.get("stdout", "")))
    detail = stderr or stdout or "No output captured"

    if len(detail) > 500:
        detail = f"{detail[:497]}..."

    return f"{cmd_name} failed with exit code {return_code}: {detail}"


@contextmanager
def temp_dir() -> Iterator[Path]:
    """Create a temporary directory that cleans itself up"""
    with tempfile.TemporaryDirectory(prefix="multimedia-mcp-") as directory:
        yield Path(directory)


def _last_meaningful_lines(value: str, *, max_lines: int = 5) -> str:
    lines = [line.strip() for line in value.splitlines() if line.strip()]
    return "\n".join(lines[-max_lines:])
