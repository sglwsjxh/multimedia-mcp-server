from __future__ import annotations

from pathlib import Path

import pytest

from multimedia_mcp_server.utils.media_utils import (
    format_error,
    resolve_output_path,
    resolve_tool,
    run_command,
    run_command_async,
    temp_dir,
    validate_input_path,
)


def test_resolve_known_tools_returns_valid_paths() -> None:
    for tool_name in ("ffmpeg", "magick", "sox"):
        tool_path = Path(resolve_tool(tool_name))
        assert tool_path.exists()
        assert tool_path.name.lower().startswith(tool_name)


def test_resolve_unknown_tool_raises_value_error() -> None:
    with pytest.raises(ValueError, match="Unsupported tool"):
        resolve_tool("nonexistent")


def test_run_command_success_returns_stdout() -> None:
    result = run_command(["python", "-c", "print('ok')"])
    assert result["success"] is True
    assert result["stdout"].strip() == "ok"


def test_run_command_failure_returns_result() -> None:
    result = run_command(["python", "-c", "import sys; sys.exit(1)"])
    assert result["success"] is False
    assert result["return_code"] == 1


def test_run_command_empty_command_raises_value_error() -> None:
    with pytest.raises(ValueError, match="Command cannot be empty"):
        run_command([])


def test_run_command_timeout_raises_timeout_error() -> None:
    with pytest.raises(TimeoutError, match="Command timed out"):
        run_command(["python", "-c", "import time; time.sleep(1)"], timeout=0.01)


@pytest.mark.asyncio
async def test_run_command_async_success_returns_stdout() -> None:
    result = await run_command_async(["python", "-c", "print('ok')"])
    assert result["success"] is True
    assert result["stdout"].strip() == "ok"


@pytest.mark.asyncio
async def test_run_command_async_failure_returns_result() -> None:
    result = await run_command_async(["python", "-c", "import sys; sys.exit(1)"])
    assert result["success"] is False
    assert result["return_code"] == 1


@pytest.mark.asyncio
async def test_run_command_async_empty_command_raises_value_error() -> None:
    with pytest.raises(ValueError, match="Command cannot be empty"):
        await run_command_async([])


@pytest.mark.asyncio
async def test_run_command_async_timeout_raises_timeout_error() -> None:
    with pytest.raises(TimeoutError, match="Command timed out"):
        await run_command_async(["python", "-c", "import time; time.sleep(1)"], timeout=0.01)


def test_validate_input_path_existing_file_returns_resolved_path(tmp_path: Path) -> None:
    input_path = tmp_path / "input.txt"
    input_path.write_text("ok", encoding="utf-8")
    assert validate_input_path(str(input_path)) == str(input_path.resolve())


def test_validate_input_path_missing_file_raises_value_error(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="Input path does not exist"):
        validate_input_path(str(tmp_path / "missing.txt"))


def test_resolve_output_path_none_creates_parent_dir() -> None:
    output_path = Path(resolve_output_path(None, "test.txt"))
    assert output_path.parent.exists()
    assert output_path.name.endswith("test.txt")


def test_resolve_output_path_given_path_returns_resolved_path(tmp_path: Path) -> None:
    output_path = tmp_path / "nested" / "out.txt"
    resolved = resolve_output_path(str(output_path), "test.txt")
    assert resolved == str(output_path.resolve())
    assert output_path.parent.exists()


def test_format_error_returns_command_and_stderr() -> None:
    message = format_error("cmd", {"return_code": 1, "stderr": "error"})
    assert message == "cmd failed with exit code 1: error"


def test_temp_dir_creates_dir_and_cleans_up() -> None:
    with temp_dir() as directory:
        created_dir = directory
        assert created_dir.exists()
        assert created_dir.is_dir()
    assert not created_dir.exists()
