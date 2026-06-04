import re
from pathlib import Path
from typing import Any

from mcp.server.fastmcp import FastMCP

from multimedia_mcp_server.utils.media_utils import (
    format_error,
    resolve_output_path,
    resolve_tool,
    run_command_async,
    validate_input_path,
)


EFFECT_ALLOWLIST = {"fade", "reverse", "repeat", "phaser", "chorus", "reverb", "vol", "norm"}

_EFFECT_PARAMS: dict[str, tuple[str, ...]] = {
    "fade": ("type", "fade_in", "stop_time", "fade_out"),
    "reverse": (),
    "repeat": ("count",),
    "phaser": ("gain_in", "gain_out", "delay", "decay", "speed", "modulation"),
    "chorus": ("gain_in", "gain_out", "delay", "decay", "speed", "depth", "modulation"),
    "reverb": (
        "reverberance",
        "high_freq_damping",
        "room_scale",
        "stereo_depth",
        "pre_delay",
        "wet_gain",
        "wet_only",
    ),
    "vol": ("gain", "type", "limiter_gain"),
    "norm": ("level",),
}

_DURATION_RE = re.compile(r"(?:(?P<hours>\d+):)?(?P<minutes>\d+):(?P<seconds>\d+(?:\.\d+)?)")


async def get_audio_info(input_path: str) -> dict[str, Any]:
    """Get SoX audio duration, sample rate, channels, bit depth, and codec"""
    try:
        input_file = validate_input_path(input_path)
        sox = resolve_tool("sox")

        duration_result = await run_command_async([sox, "--i", "-d", input_file])
        if not duration_result["success"]:
            return {"success": False, "error": format_error("sox", duration_result)}

        info_result = await run_command_async([sox, "--i", input_file])
        if not info_result["success"]:
            return {"success": False, "error": format_error("sox", info_result)}

        info = _parse_info(str(info_result["stdout"] or ""))
        return {
            "success": True,
            "file_path": input_file,
            "duration": _parse_duration(str(duration_result["stdout"] or "")) or info.get("duration"),
            "sample_rate": info.get("sample_rate"),
            "channels": info.get("channels"),
            "bit_depth": info.get("bit_depth"),
            "codec": info.get("codec"),
        }
    except (OSError, ValueError, TimeoutError) as exc:
        return {"success": False, "error": str(exc)}


async def convert_audio(
    input_path: str,
    output_path: str,
    sample_rate: int | None = None,
    channels: int | None = None,
) -> dict[str, Any]:
    """Convert an audio file format, sample rate, or channel count"""
    try:
        if sample_rate is not None and sample_rate <= 0:
            raise ValueError("sample_rate must be greater than 0")
        if channels is not None and channels <= 0:
            raise ValueError("channels must be greater than 0")

        input_file = validate_input_path(input_path)
        target_file = resolve_output_path(output_path, f"{Path(input_file).stem}_converted")
        sox = resolve_tool("sox")
        cmd = [sox, input_file, target_file]
        if sample_rate is not None:
            cmd.extend(["rate", str(sample_rate)])
        if channels is not None:
            cmd.extend(["channels", str(channels)])
        return await _run_output_tool(cmd, target_file)
    except (OSError, ValueError, TimeoutError) as exc:
        return {"success": False, "error": str(exc)}


async def trim_audio(
    input_path: str,
    output_path: str,
    start: float = 0.0,
    duration: float | None = None,
) -> dict[str, Any]:
    """Trim an audio file from a start time with optional duration"""
    try:
        if start < 0:
            raise ValueError("start must be greater than or equal to 0")
        if duration is not None and duration <= 0:
            raise ValueError("duration must be greater than 0")

        input_file = validate_input_path(input_path)
        target_file = resolve_output_path(output_path, f"{Path(input_file).stem}_trimmed")
        sox = resolve_tool("sox")
        cmd = [sox, input_file, target_file, "trim", _format_number(start)]
        if duration is not None:
            cmd.append(_format_number(duration))
        return await _run_output_tool(cmd, target_file)
    except (OSError, ValueError, TimeoutError) as exc:
        return {"success": False, "error": str(exc)}


async def apply_effect(input_path: str, output_path: str, effect: str, **params: Any) -> dict[str, Any]:
    """Apply one allowed SoX audio effect with named parameters"""
    try:
        normalized_effect = effect.strip().lower()
        if normalized_effect not in EFFECT_ALLOWLIST:
            raise ValueError(f"Unsupported effect: {effect}")

        input_file = validate_input_path(input_path)
        target_file = resolve_output_path(output_path, f"{Path(input_file).stem}_{normalized_effect}")
        sox = resolve_tool("sox")
        cmd = [sox, input_file, target_file, normalized_effect]
        cmd.extend(_build_effect_args(normalized_effect, params))
        return await _run_output_tool(cmd, target_file)
    except (OSError, ValueError, TimeoutError) as exc:
        return {"success": False, "error": str(exc)}


async def spectrogram_audio(
    input_path: str,
    output_path: str,
    width: int | None = None,
    height: int | None = None,
    start: float | None = None,
    duration: float | None = None,
) -> dict[str, Any]:
    """Generate a spectrogram image from an audio file"""
    try:
        if width is not None and width <= 0:
            raise ValueError("width must be greater than 0")
        if height is not None and height <= 0:
            raise ValueError("height must be greater than 0")
        if start is not None and start < 0:
            raise ValueError("start must be greater than or equal to 0")
        if duration is not None and duration <= 0:
            raise ValueError("duration must be greater than 0")

        input_file = validate_input_path(input_path)
        target_file = resolve_output_path(output_path, f"{Path(input_file).stem}_spectrogram.png")
        sox = resolve_tool("sox")
        cmd = [sox, input_file, "-n", "spectrogram"]
        if width is not None:
            cmd.extend(["-x", str(width)])
        if height is not None:
            cmd.extend(["-y", str(height)])
        if start is not None:
            cmd.extend(["-S", _format_number(start)])
        if duration is not None:
            cmd.extend(["-d", _format_number(duration)])
        cmd.extend(["-o", target_file])
        return await _run_output_tool(cmd, target_file)
    except (OSError, ValueError, TimeoutError) as exc:
        return {"success": False, "error": str(exc)}


def register(mcp: FastMCP) -> None:
    """Register SoX tools with FastMCP"""
    mcp.tool()(get_audio_info)
    mcp.tool()(convert_audio)
    mcp.tool()(trim_audio)
    mcp.tool()(apply_effect)
    mcp.tool()(spectrogram_audio)


async def _run_output_tool(cmd: list[str], output_path: str) -> dict[str, Any]:
    result = await run_command_async(cmd)
    if not result["success"]:
        return {"success": False, "error": format_error("sox", result)}
    return {"success": True, "output_path": output_path}


def _parse_info(output: str) -> dict[str, Any]:
    info: dict[str, Any] = {}
    for line in output.splitlines():
        if ":" not in line:
            continue
        key, raw_value = line.split(":", maxsplit=1)
        normalized_key = key.strip().lower()
        value = raw_value.strip()
        if normalized_key == "channels":
            info["channels"] = _parse_int(value)
        elif normalized_key == "sample rate":
            info["sample_rate"] = _parse_int(value)
        elif normalized_key == "precision":
            info["bit_depth"] = _parse_bit_depth(value)
        elif normalized_key == "sample encoding":
            info["codec"] = value or None
        elif normalized_key == "duration":
            info["duration"] = _parse_duration(value)
    return info


def _build_effect_args(effect: str, params: dict[str, Any]) -> list[str]:
    allowed_params = _EFFECT_PARAMS[effect]
    unknown_params = sorted(set(params) - set(allowed_params))
    if unknown_params:
        raise ValueError(f"Unsupported parameters for {effect}: {', '.join(unknown_params)}")

    args: list[str] = []
    for name in allowed_params:
        if name not in params or params[name] is None:
            continue
        value = params[name]
        if name == "wet_only":
            if bool(value):
                args.append("-w")
            continue
        if name == "modulation":
            modulation = str(value).strip().lower()
            if modulation not in {"-s", "-t", "sine", "triangle"}:
                raise ValueError("modulation must be sine or triangle")
            args.append("-s" if modulation in {"-s", "sine"} else "-t")
            continue
        args.append(_format_param(value))
    return args


def _format_param(value: Any) -> str:
    if isinstance(value, bool):
        raise ValueError("boolean parameters are only supported where documented")
    if isinstance(value, int | float):
        return _format_number(float(value))
    text = str(value).strip()
    if not text:
        raise ValueError("effect parameters cannot be empty")
    if text.startswith("-"):
        raise ValueError("effect parameters cannot start with -")
    return text


def _parse_duration(value: str) -> float | None:
    text = value.strip()
    if not text:
        return None
    float_value = _parse_float(text)
    if float_value is not None:
        return float_value
    match = _DURATION_RE.search(text)
    if not match:
        return None
    hours = _parse_int(match.group("hours")) or 0
    minutes = _parse_int(match.group("minutes")) or 0
    seconds = _parse_float(match.group("seconds")) or 0.0
    return hours * 3600 + minutes * 60 + seconds


def _parse_bit_depth(value: str) -> int | None:
    match = re.search(r"(\d+)", value)
    if not match:
        return None
    return _parse_int(match.group(1))


def _parse_int(value: object) -> int | None:
    if value in (None, "N/A"):
        return None
    try:
        return int(str(value))
    except ValueError:
        return None


def _parse_float(value: object) -> float | None:
    if value in (None, "N/A"):
        return None
    try:
        return float(str(value))
    except ValueError:
        return None


def _format_number(value: float) -> str:
    return f"{value:.8g}"
