from __future__ import annotations

import json
import math
import tempfile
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


_CODEC_ALLOWLIST = {"libx264", "libx265", "libvpx", "libvpx-vp9", "aac", "mp3", "libmp3lame", "libopus", "pcm_s16le", "copy"}
_PRESET_ALLOWLIST = {"ultrafast", "superfast", "veryfast", "faster", "fast", "medium", "slow", "slower", "veryslow"}
_VIDEO_FORMAT_ALLOWLIST = {"mp4", "mkv", "avi", "mov", "webm", "gif", "ts", "m4v"}


async def get_media_info(file_path: str) -> dict[str, Any]:
    """Get codec, duration, resolution, fps, bitrate, and audio channel details"""
    try:
        input_file = validate_input_path(file_path)
        ffprobe = resolve_tool("ffprobe")
        result = await run_command_async(
            [
                ffprobe,
                "-v",
                "error",
                "-show_entries",
                "format=duration,bit_rate:stream=codec_type,codec_name,width,height,r_frame_rate,avg_frame_rate,channels,bit_rate",
                "-of",
                "json",
                input_file,
            ]
        )
        if not result["success"]:
            return {"success": False, "error": format_error("ffprobe", result)}

        payload = json.loads(str(result["stdout"] or "{}"))
        streams = payload.get("streams", [])
        video_stream = next((stream for stream in streams if stream.get("codec_type") == "video"), {})
        audio_stream = next((stream for stream in streams if stream.get("codec_type") == "audio"), {})
        media_format = payload.get("format", {})

        width = video_stream.get("width")
        height = video_stream.get("height")
        return {
            "success": True,
            "file_path": input_file,
            "video_codec": video_stream.get("codec_name"),
            "audio_codec": audio_stream.get("codec_name"),
            "duration": _parse_float(media_format.get("duration")),
            "resolution": {"width": width, "height": height} if width and height else None,
            "fps": _parse_frame_rate(video_stream.get("avg_frame_rate") or video_stream.get("r_frame_rate")),
            "bitrate": _parse_int(media_format.get("bit_rate") or video_stream.get("bit_rate")),
            "audio_channels": _parse_int(audio_stream.get("channels")),
        }
    except (OSError, ValueError, json.JSONDecodeError, TimeoutError) as exc:
        return {"success": False, "error": str(exc)}


async def convert_video(
    input_path: str,
    output_path: str,
    format: str | None = None,
    codec: str | None = None,
) -> dict[str, Any]:
    """Convert a video to another container or codec"""
    try:
        if codec and codec not in _CODEC_ALLOWLIST:
            raise ValueError(f"Unsupported codec: {codec}")
        normalized_format = format.lower().lstrip(".") if format else None
        if normalized_format and normalized_format not in _VIDEO_FORMAT_ALLOWLIST:
            raise ValueError(f"Unsupported format: {format}")
        input_file = validate_input_path(input_path)
        target_file = resolve_output_path(output_path, f"{Path(input_file).stem}_converted")
        if normalized_format == "gif":
            return await _convert_to_gif(input_file, target_file, codec)

        ffmpeg = resolve_tool("ffmpeg")
        cmd = [ffmpeg, "-y", "-i", input_file]
        if codec:
            cmd.extend(["-c:v", codec])
        else:
            cmd.extend(["-c", "copy"])
        if normalized_format:
            cmd.extend(["-f", normalized_format])
        cmd.append(target_file)
        return await _run_mutating_tool(cmd, "ffmpeg", target_file)
    except (OSError, ValueError, TimeoutError) as exc:
        return {"success": False, "error": str(exc)}


async def compress_video(
    input_path: str,
    output_path: str,
    crf: int = 23,
    preset: str = "medium",
) -> dict[str, Any]:
    """Compress a video with CRF and preset controls"""
    try:
        if not 0 <= crf <= 51:
            raise ValueError("crf must be between 0 and 51")
        if preset not in _PRESET_ALLOWLIST:
            raise ValueError(f"Unsupported preset: {preset}")
        input_file = validate_input_path(input_path)
        target_file = resolve_output_path(output_path, f"{Path(input_file).stem}_compressed.mp4")
        ffmpeg = resolve_tool("ffmpeg")
        cmd = [
            ffmpeg,
            "-y",
            "-i",
            input_file,
            "-c:v",
            "libx264",
            "-crf",
            str(crf),
            "-preset",
            preset,
            "-c:a",
            "copy",
            target_file,
        ]
        return await _run_mutating_tool(cmd, "ffmpeg", target_file)
    except (OSError, ValueError, TimeoutError) as exc:
        return {"success": False, "error": str(exc)}


async def trim_video(
    input_path: str,
    output_path: str,
    start: str | None = None,
    duration: str | None = None,
    end: str | None = None,
) -> dict[str, Any]:
    """Trim a video by start time, duration, or end time"""
    try:
        if duration is not None and end is not None:
            raise ValueError("end and duration are mutually exclusive")
        if start is None and duration is None and end is None:
            raise ValueError("start, duration, or end is required")
        input_file = validate_input_path(input_path)
        target_file = resolve_output_path(output_path, f"{Path(input_file).stem}_trimmed.mp4")
        ffmpeg = resolve_tool("ffmpeg")
        cmd = [ffmpeg, "-y"]
        if start is not None:
            cmd.extend(["-ss", start])
        cmd.extend(["-i", input_file])
        if duration is not None:
            cmd.extend(["-t", duration])
        if end is not None:
            cmd.extend(["-to", end])
        cmd.extend(["-c", "copy", target_file])
        return await _run_mutating_tool(cmd, "ffmpeg", target_file)
    except (OSError, ValueError, TimeoutError) as exc:
        return {"success": False, "error": str(exc)}


async def extract_audio(
    input_path: str,
    output_path: str,
    format: str = "mp3",
    codec: str | None = None,
) -> dict[str, Any]:
    """Extract the audio track from a media file"""
    try:
        if codec and codec not in _CODEC_ALLOWLIST:
            raise ValueError(f"Unsupported codec: {codec}")
        input_file = validate_input_path(input_path)
        default_name = f"{Path(input_file).stem}_audio.{format.lstrip('.')}"
        target_file = resolve_output_path(output_path, default_name)
        ffmpeg = resolve_tool("ffmpeg")
        cmd = [ffmpeg, "-y", "-i", input_file, "-vn"]
        if codec:
            cmd.extend(["-c:a", codec])
        if format:
            cmd.extend(["-f", format])
        cmd.append(target_file)
        return await _run_mutating_tool(cmd, "ffmpeg", target_file)
    except (OSError, ValueError, TimeoutError) as exc:
        return {"success": False, "error": str(exc)}


async def resize_video(input_path: str, output_path: str, width: int, height: int) -> dict[str, Any]:
    """Scale a video to a target width and height"""
    try:
        if width <= 0 or height <= 0:
            raise ValueError("width and height must be greater than 0")
        input_file = validate_input_path(input_path)
        target_file = resolve_output_path(output_path, f"{Path(input_file).stem}_resized.mp4")
        ffmpeg = resolve_tool("ffmpeg")
        cmd = [
            ffmpeg,
            "-y",
            "-i",
            input_file,
            "-vf",
            f"scale={width}:{height}",
            "-c:a",
            "copy",
            target_file,
        ]
        return await _run_mutating_tool(cmd, "ffmpeg", target_file)
    except (OSError, ValueError, TimeoutError) as exc:
        return {"success": False, "error": str(exc)}


async def extract_frames(
    input_path: str,
    output_path: str,
    fps: float = 1.0,
    seek_time: str | None = None,
    max_count: int | None = None,
    format: str | None = None,
    quality: int | None = None,
) -> dict[str, Any]:
    """Extract video frames as image files"""
    try:
        if fps <= 0:
            raise ValueError("fps must be greater than 0")
        if max_count is not None and max_count <= 0:
            raise ValueError("max_count must be greater than 0")
        normalized_format = format.lower().lstrip(".") if format is not None else "jpg"
        if normalized_format not in {"jpg", "png"}:
            raise ValueError(f"Unsupported format: {format}")
        if quality is not None and not 1 <= quality <= 100:
            raise ValueError("quality must be between 1 and 100")
        input_file = validate_input_path(input_path)
        target_file = resolve_output_path(output_path, f"{Path(input_file).stem}_frame_%04d.{normalized_format}")
        if normalized_format == "png":
            target_file = str(Path(target_file).with_suffix(".png"))
        ffmpeg = resolve_tool("ffmpeg")
        if seek_time is not None and max_count == 1:
            cmd = [ffmpeg, "-y", "-ss", seek_time, "-i", input_file, "-frames:v", "1"]
        else:
            cmd = [ffmpeg, "-y", "-i", input_file, "-vf", f"fps={fps}"]
            if max_count is not None:
                cmd.extend(["-frames:v", str(max_count)])
        if quality is not None:
            cmd.extend(["-q:v", str(quality)])
        cmd.append(target_file)
        result = await run_command_async(cmd)
        if not result["success"]:
            return {"success": False, "error": format_error("ffmpeg", result)}
        if not _frame_outputs_exist(target_file):
            return {"success": False, "error": f"Output file was not created: {target_file}"}
        return {"output_path": target_file, "success": True}
    except (OSError, ValueError, TimeoutError) as exc:
        return {"success": False, "error": str(exc)}


async def concat_videos(input_paths: list[str], output_path: str) -> dict[str, Any]:
    """Concatenate multiple videos in order"""
    try:
        if len(input_paths) < 2:
            raise ValueError("at least two input paths are required")
        input_files = [validate_input_path(path) for path in input_paths]
        target_file = resolve_output_path(output_path, "concatenated.mp4")
        ffmpeg = resolve_tool("ffmpeg")
        with tempfile.NamedTemporaryFile("w", suffix=".txt", delete=False, encoding="utf-8") as list_file:
            list_path = list_file.name
            for input_file in input_files:
                list_file.write(f"file '{_escape_concat_path(input_file)}'\n")
        try:
            cmd = [ffmpeg, "-y", "-f", "concat", "-safe", "0", "-i", list_path, "-c", "copy", target_file]
            return await _run_mutating_tool(cmd, "ffmpeg", target_file)
        finally:
            Path(list_path).unlink(missing_ok=True)
    except (OSError, ValueError, TimeoutError) as exc:
        return {"success": False, "error": str(exc)}


async def add_subtitle(input_path: str, output_path: str, subtitle_path: str) -> dict[str, Any]:
    """Burn subtitles into a video"""
    try:
        input_file = validate_input_path(input_path)
        subtitle_file = validate_input_path(subtitle_path)
        target_file = resolve_output_path(output_path, f"{Path(input_file).stem}_subtitled.mp4")
        ffmpeg = resolve_tool("ffmpeg")
        cmd = [
            ffmpeg,
            "-y",
            "-i",
            input_file,
            "-vf",
            f"subtitles={_escape_filter_path(subtitle_file)}",
            "-c:a",
            "copy",
            target_file,
        ]
        return await _run_mutating_tool(cmd, "ffmpeg", target_file)
    except (OSError, ValueError, TimeoutError) as exc:
        return {"success": False, "error": str(exc)}


async def speed_change(input_path: str, output_path: str, speed: float) -> dict[str, Any]:
    """Change video and audio playback speed"""
    try:
        if speed <= 0:
            raise ValueError("speed must be greater than 0")
        input_file = validate_input_path(input_path)
        target_file = resolve_output_path(output_path, f"{Path(input_file).stem}_speed.mp4")
        ffmpeg = resolve_tool("ffmpeg")
        has_audio_result = await run_command_async(
            [
                resolve_tool("ffprobe"),
                "-v",
                "error",
                "-select_streams",
                "a:0",
                "-show_entries",
                "stream=codec_type",
                "-of",
                "csv=p=0",
                input_file,
            ]
        )
        if not has_audio_result["success"]:
            return {"success": False, "error": format_error("ffprobe", has_audio_result)}

        has_audio = bool(str(has_audio_result["stdout"] or "").strip())
        if has_audio:
            cmd = [
                ffmpeg,
                "-y",
                "-i",
                input_file,
                "-filter_complex",
                f"[0:v]setpts={1 / speed}*PTS[v];[0:a]{_atempo_filter(speed)}[a]",
                "-map",
                "[v]",
                "-map",
                "[a]",
                target_file,
            ]
        else:
            cmd = [ffmpeg, "-y", "-i", input_file, "-vf", f"setpts={1 / speed}*PTS", target_file]
        return await _run_mutating_tool(cmd, "ffmpeg", target_file)
    except (OSError, ValueError, TimeoutError) as exc:
        return {"success": False, "error": str(exc)}


async def merge_audio_video(
    video_path: str,
    audio_path: str,
    output_path: str,
    offset: float | None = None,
    volume: float | None = None,
) -> dict[str, Any]:
    """Merge a video stream with a separate audio stream"""
    try:
        if volume is not None and (not math.isfinite(volume) or volume <= 0):
            raise ValueError("volume must be greater than 0")
        video_file = validate_input_path(video_path)
        audio_file = validate_input_path(audio_path)
        target_file = resolve_output_path(output_path, f"{Path(video_file).stem}_merged.mp4")
        ffmpeg = resolve_tool("ffmpeg")
        cmd = [
            ffmpeg,
            "-y",
            "-i",
            video_file,
        ]
        if offset is not None:
            cmd.extend(["-itsoffset", str(offset)])
        cmd.extend([
            "-i",
            audio_file,
            "-map",
            "0:v:0",
            "-map",
            "1:a:0",
            "-c:v",
            "copy",
            "-shortest",
        ])
        if volume is not None:
            cmd.extend(["-filter:a", f"volume={volume}"])
        cmd.extend([
            target_file,
        ])
        return await _run_mutating_tool(cmd, "ffmpeg", target_file)
    except (OSError, ValueError, TimeoutError) as exc:
        return {"success": False, "error": str(exc)}


async def add_text_overlay(
    input_path: str,
    output_path: str,
    text: str,
    position: str = "center",
    font_size: int = 24,
    font_color: str = "white",
    font: str | None = None,
    box_opacity: float | None = None,
) -> dict[str, Any]:
    """Add text overlay to video"""
    try:
        if not text:
            raise ValueError("text is required")
        if font_size <= 0:
            raise ValueError("font_size must be greater than 0")
        if box_opacity is not None and (not math.isfinite(box_opacity) or not 0.0 <= box_opacity <= 1.0):
            raise ValueError("box_opacity must be between 0.0 and 1.0")
        coordinates = _drawtext_position(position)
        input_file = validate_input_path(input_path)
        fontfile = validate_input_path(font) if font is not None else _drawtext_fontfile()
        target_file = resolve_output_path(output_path, f"{Path(input_file).stem}_text.mp4")
        ffmpeg = resolve_tool("ffmpeg")
        font_option = f"fontfile={_escape_filter_path(fontfile)}:" if fontfile else ""
        opacity = 0.5 if box_opacity is None else box_opacity
        drawtext = (
            f"drawtext={font_option}text='{_escape_drawtext_text(text)}':fontcolor={font_color}:fontsize={font_size}:"
            f"box=1:boxcolor=black@{opacity}:boxborderw=8:x={coordinates[0]}:y={coordinates[1]}"
        )
        cmd = [ffmpeg, "-y", "-i", input_file, "-vf", drawtext, "-c:a", "copy", target_file]
        return await _run_mutating_tool(cmd, "ffmpeg", target_file)
    except (OSError, ValueError, TimeoutError) as exc:
        return {"success": False, "error": str(exc)}


async def video_crop(input_path: str, output_path: str, width: int, height: int, x: int = 0, y: int = 0) -> dict[str, Any]:
    """Crop a region from the video frame"""
    try:
        if width <= 0 or height <= 0:
            raise ValueError("width and height must be greater than 0")
        if x < 0 or y < 0:
            raise ValueError("x and y must be 0 or greater")
        input_file = validate_input_path(input_path)
        target_file = resolve_output_path(output_path, f"{Path(input_file).stem}_cropped.mp4")
        ffmpeg = resolve_tool("ffmpeg")
        cmd = [ffmpeg, "-y", "-i", input_file, "-vf", f"crop={width}:{height}:{x}:{y}", "-c:a", "copy", target_file]
        return await _run_mutating_tool(cmd, "ffmpeg", target_file)
    except (OSError, ValueError, TimeoutError) as exc:
        return {"success": False, "error": str(exc)}


async def video_rotate(input_path: str, output_path: str, degrees: float = 90) -> dict[str, Any]:
    """Rotate video by degrees"""
    try:
        if not math.isfinite(degrees):
            raise ValueError("degrees must be finite")
        input_file = validate_input_path(input_path)
        target_file = resolve_output_path(output_path, f"{Path(input_file).stem}_rotated.mp4")
        ffmpeg = resolve_tool("ffmpeg")
        normalized = degrees % 360
        if normalized == 0:
            video_filter = "null"
        elif normalized == 90:
            video_filter = "transpose=1"
        elif normalized == 180:
            video_filter = "hflip,vflip"
        elif normalized == 270:
            video_filter = "transpose=2"
        else:
            video_filter = f"rotate={degrees}*PI/180:fillcolor=black"
        cmd = [ffmpeg, "-y", "-i", input_file, "-vf", video_filter, "-c:a", "copy", target_file]
        return await _run_mutating_tool(cmd, "ffmpeg", target_file)
    except (OSError, ValueError, TimeoutError) as exc:
        return {"success": False, "error": str(exc)}


async def adjust_volume(input_path: str, output_path: str, volume: float = 1.0) -> dict[str, Any]:
    """Adjust audio volume"""
    try:
        if not math.isfinite(volume) or volume < 0:
            raise ValueError("volume must be 0 or greater")
        input_file = validate_input_path(input_path)
        target_file = resolve_output_path(output_path, f"{Path(input_file).stem}_volume.mp4")
        ffmpeg = resolve_tool("ffmpeg")
        if volume == 0:
            cmd = [ffmpeg, "-y", "-i", input_file, "-c:v", "copy", "-an", target_file]
        else:
            cmd = [ffmpeg, "-y", "-i", input_file, "-filter:a", f"volume={volume}", "-c:v", "copy", target_file]
        return await _run_mutating_tool(cmd, "ffmpeg", target_file)
    except (OSError, ValueError, TimeoutError) as exc:
        return {"success": False, "error": str(exc)}


async def extract_subtitle(input_path: str, output_path: str) -> dict[str, Any]:
    """Extract the first subtitle stream to an SRT file"""
    try:
        input_file = validate_input_path(input_path)
        subtitle_result = await _has_stream(input_file, "s:0")
        if not subtitle_result["success"]:
            return {"success": False, "error": subtitle_result["error"]}
        if not subtitle_result["has_stream"]:
            return {"success": False, "error": "No subtitle stream found"}

        target_file = resolve_output_path(output_path, f"{Path(input_file).stem}.srt")
        ffmpeg = resolve_tool("ffmpeg")
        cmd = [ffmpeg, "-y", "-i", input_file, "-map", "0:s:0", target_file]
        return await _run_mutating_tool(cmd, "ffmpeg", target_file)
    except (OSError, ValueError, TimeoutError) as exc:
        return {"success": False, "error": str(exc)}


async def video_reverse(input_path: str, output_path: str) -> dict[str, Any]:
    """Reverse video and audio when present"""
    try:
        input_file = validate_input_path(input_path)
        target_file = resolve_output_path(output_path, f"{Path(input_file).stem}_reversed.mp4")
        ffmpeg = resolve_tool("ffmpeg")
        audio_result = await _has_stream(input_file, "a:0")
        if not audio_result["success"]:
            return {"success": False, "error": audio_result["error"]}

        if audio_result["has_stream"]:
            cmd = [
                ffmpeg,
                "-y",
                "-i",
                input_file,
                "-filter_complex",
                "[0:v]reverse[v];[0:a]areverse[a]",
                "-map",
                "[v]",
                "-map",
                "[a]",
                target_file,
            ]
        else:
            cmd = [ffmpeg, "-y", "-i", input_file, "-vf", "reverse", target_file]
        return await _run_mutating_tool(cmd, "ffmpeg", target_file)
    except (OSError, ValueError, TimeoutError) as exc:
        return {"success": False, "error": str(exc)}


def register(mcp: FastMCP) -> None:
    """Register FFmpeg tools with FastMCP"""
    mcp.tool()(get_media_info)
    mcp.tool()(convert_video)
    mcp.tool()(compress_video)
    mcp.tool()(trim_video)
    mcp.tool()(extract_audio)
    mcp.tool()(resize_video)
    mcp.tool()(extract_frames)
    mcp.tool()(concat_videos)
    mcp.tool()(add_subtitle)
    mcp.tool()(speed_change)
    mcp.tool()(merge_audio_video)
    mcp.tool()(add_text_overlay)
    mcp.tool()(video_crop)
    mcp.tool()(video_rotate)
    mcp.tool()(adjust_volume)
    mcp.tool()(extract_subtitle)
    mcp.tool()(video_reverse)


async def _run_mutating_tool(cmd: list[str], cmd_name: str, output_path: str) -> dict[str, Any]:
    result = await run_command_async(cmd)
    if not result["success"]:
        return {"success": False, "error": format_error(cmd_name, result)}
    if not Path(output_path).exists():
        return {"success": False, "error": f"Output file was not created: {output_path}"}
    return {"output_path": output_path, "success": True}


async def _convert_to_gif(input_file: str, output_file: str, codec: str | None) -> dict[str, Any]:
    if codec:
        raise ValueError("codec is not supported for gif conversion")
    ffmpeg = resolve_tool("ffmpeg")
    filters = "fps=10"
    with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as palette_file:
        palette_path = palette_file.name
    try:
        palette_cmd = [ffmpeg, "-y", "-i", input_file, "-vf", f"{filters},palettegen", palette_path]
        palette_result = await _run_mutating_tool(palette_cmd, "ffmpeg", palette_path)
        if not palette_result["success"]:
            return palette_result

        cmd = [ffmpeg, "-y", "-i", input_file, "-i", palette_path, "-lavfi", f"{filters}[x];[x][1:v]paletteuse", output_file]
        return await _run_mutating_tool(cmd, "ffmpeg", output_file)
    finally:
        Path(palette_path).unlink(missing_ok=True)


def _parse_float(value: object) -> float | None:
    if value in (None, "N/A"):
        return None
    try:
        return float(str(value))
    except ValueError:
        return None


def _parse_int(value: object) -> int | None:
    if value in (None, "N/A"):
        return None
    try:
        return int(str(value))
    except ValueError:
        return None


def _parse_frame_rate(value: object) -> float | None:
    if value in (None, "N/A", "0/0"):
        return None
    parts = str(value).split("/", maxsplit=1)
    if len(parts) == 1:
        return _parse_float(parts[0])
    numerator = _parse_float(parts[0])
    denominator = _parse_float(parts[1])
    if numerator is None or denominator in (None, 0):
        return None
    return numerator / denominator


def _escape_concat_path(path: str) -> str:
    return path.replace("'", "'\\''")


def _escape_filter_path(path: str) -> str:
    normalized = path.replace("\\", "/")
    if len(normalized) >= 2 and normalized[1] == ":" and normalized[0].isalpha():
        normalized = f"{normalized[0]}\\\\:{normalized[2:]}"
    else:
        normalized = normalized.replace(":", "\\:")
    return (
        normalized.replace("'", "\\'")
        .replace(",", "\\,")
        .replace(";", "\\;")
        .replace("[", "\\[")
        .replace("]", "\\]")
    )


def _frame_outputs_exist(output_path: str) -> bool:
    path = Path(output_path)
    if "%" not in path.name:
        return path.exists()
    glob_pattern = path.name.replace("%04d", "*").replace("%d", "*")
    return any(path.parent.glob(glob_pattern))


def _atempo_filter(speed: float) -> str:
    values: list[float] = []
    remaining = speed
    while remaining > 2.0:
        values.append(2.0)
        remaining /= 2.0
    while remaining < 0.5:
        values.append(0.5)
        remaining /= 0.5
    values.append(remaining)
    return ",".join(f"atempo={value:.8g}" for value in values)


async def _has_stream(input_file: str, stream_selector: str) -> dict[str, Any]:
    result = await run_command_async(
        [
            resolve_tool("ffprobe"),
            "-v",
            "error",
            "-select_streams",
            stream_selector,
            "-show_entries",
            "stream=codec_type",
            "-of",
            "csv=p=0",
            input_file,
        ]
    )
    if not result["success"]:
        return {"success": False, "error": format_error("ffprobe", result)}
    return {"success": True, "has_stream": bool(str(result["stdout"] or "").strip())}


def _drawtext_position(position: str) -> tuple[str, str]:
    margin = "20"
    positions = {
        "center": ("(w-text_w)/2", "(h-text_h)/2"),
        "top": ("(w-text_w)/2", margin),
        "bottom": ("(w-text_w)/2", f"h-text_h-{margin}"),
        "left": (margin, "(h-text_h)/2"),
        "right": (f"w-text_w-{margin}", "(h-text_h)/2"),
        "top_left": (margin, margin),
        "top_right": (f"w-text_w-{margin}", margin),
        "bottom_left": (margin, f"h-text_h-{margin}"),
        "bottom_right": (f"w-text_w-{margin}", f"h-text_h-{margin}"),
    }
    if position not in positions:
        raise ValueError(f"Unsupported position: {position}")
    return positions[position]


def _drawtext_fontfile() -> str | None:
    candidates = [
        Path("C:/Windows/Fonts/arial.ttf"),
        Path("C:/Windows/Fonts/segoeui.ttf"),
        Path("/System/Library/Fonts/Supplemental/Arial.ttf"),
        Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"),
        Path("/usr/share/fonts/dejavu/DejaVuSans.ttf"),
    ]
    for candidate in candidates:
        if candidate.exists():
            return str(candidate)
    return None


def _escape_drawtext_text(text: str) -> str:
    return text.replace("\\", "\\\\").replace(":", "\\:").replace("'", "\\'").replace("%", "\\%")
