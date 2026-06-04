from __future__ import annotations

import json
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


_IMAGE_FORMAT_ALLOWLIST = {"jpg", "jpeg", "png", "gif", "bmp", "tiff", "tif", "webp", "avif", "heic"}
_RESIZE_FILTER_ALLOWLIST = {"lanczos", "mitchell", "cubic", "triangle", "gaussian"}
_BLEND_MODE_ALLOWLIST = {"over", "multiply", "screen", "difference", "exclusion", "darken", "lighten"}
_WATERMARK_POSITIONS = {"northwest", "north", "northeast", "west", "center", "east", "southwest", "south", "southeast"}


async def convert_image(
    input_path: str,
    output_path: str,
    format: str | None = None,
    quality: int | None = None,
    background: str | None = None,
) -> dict:
    """Convert an image to another format"""
    try:
        image_format = _normalize_format(format) if format else None
        background_color = _validate_background(background)
        input_file = validate_input_path(input_path)
        default_name = _default_output_name(input_file, "converted", image_format)
        target_file = resolve_output_path(output_path, default_name)
        cmd = [_magick()]
        if background_color is not None:
            cmd.extend(["-background", background_color])
        cmd.append(input_file)
        if quality is not None:
            if not 1 <= quality <= 100:
                raise ValueError("quality must be between 1 and 100")
            cmd.extend(["-strip", "-quality", str(quality)])
        if background_color is not None:
            cmd.extend(["-flatten"])
        cmd.append(_output_target(target_file, image_format))
        return await _run_mutating_tool(cmd, target_file)
    except (OSError, ValueError, TimeoutError) as exc:
        return {"success": False, "error": str(exc)}


async def resize_image(
    input_path: str,
    output_path: str,
    width: int,
    height: int,
    fit: str | None = None,
    background: str | None = None,
    filter: str | None = None,
    quality: int | None = None,
) -> dict:
    """Resize an image to exact dimensions"""
    try:
        _validate_dimensions(width, height)
        resize_fit = _normalize_fit(fit)
        background_color = _validate_background(background)
        resize_filter = _normalize_resize_filter(filter)
        if quality is not None and not 1 <= quality <= 100:
            raise ValueError("quality must be between 1 and 100")
        input_file = validate_input_path(input_path)
        target_file = resolve_output_path(
            output_path,
            f"{Path(input_file).stem}_resized{Path(input_file).suffix}",
        )
        geometry = f"{width}x{height}"
        cmd = [_magick(), input_file]
        if resize_filter is not None:
            cmd.extend(["-filter", resize_filter])
        if resize_fit == "cover":
            cmd.extend(["-resize", f"{geometry}^", "-gravity", "center", "-extent", geometry])
        elif resize_fit == "contain":
            cmd.extend(["-resize", geometry])
            if background_color is not None:
                cmd.extend(["-background", background_color, "-gravity", "center", "-extent", geometry])
        else:
            cmd.extend(["-resize", f"{geometry}!"])
        if quality is not None:
            cmd.extend(["-quality", str(quality)])
        cmd.append(target_file)
        return await _run_mutating_tool(cmd, target_file)
    except (OSError, ValueError, TimeoutError) as exc:
        return {"success": False, "error": str(exc)}


async def crop_image(input_path: str, output_path: str, x: int, y: int, width: int, height: int) -> dict:
    """Crop a rectangular image region"""
    try:
        _validate_dimensions(width, height)
        if x < 0 or y < 0:
            raise ValueError("x and y must be greater than or equal to 0")
        input_file = validate_input_path(input_path)
        target_file = resolve_output_path(
            output_path,
            f"{Path(input_file).stem}_cropped{Path(input_file).suffix}",
        )
        cmd = [
            _magick(),
            input_file,
            "-crop",
            f"{width}x{height}+{x}+{y}",
            "+repage",
            target_file,
        ]
        return await _run_mutating_tool(cmd, target_file)
    except (OSError, ValueError, TimeoutError) as exc:
        return {"success": False, "error": str(exc)}


async def rotate_image(input_path: str, output_path: str, degrees: float, background: str | None = None) -> dict:
    """Rotate an image by degrees"""
    try:
        background_color = _validate_background(background)
        input_file = validate_input_path(input_path)
        target_file = resolve_output_path(
            output_path,
            f"{Path(input_file).stem}_rotated{Path(input_file).suffix}",
        )
        cmd = [_magick(), input_file]
        if background_color is not None:
            cmd.extend(["-background", background_color])
        cmd.extend(["-rotate", str(degrees), target_file])
        return await _run_mutating_tool(cmd, target_file)
    except (OSError, ValueError, TimeoutError) as exc:
        return {"success": False, "error": str(exc)}


async def add_watermark(
    input_path: str,
    output_path: str,
    text: str,
    position: str = "southeast",
    font_size: int = 36,
    font_color: str = "white",
    opacity: int | None = None,
) -> dict:
    """Add a text watermark to an image"""
    try:
        if not text:
            raise ValueError("text is required")
        if font_size <= 0:
            raise ValueError("font_size must be greater than 0")
        watermark_color = font_color.strip()
        if not watermark_color:
            raise ValueError("font_color must be a non-empty string")
        if opacity is not None and not 0 <= opacity <= 100:
            raise ValueError("opacity must be between 0 and 100")
        watermark_position = position.strip().lower()
        if watermark_position not in _WATERMARK_POSITIONS:
            raise ValueError(f"Unsupported watermark position: {position}")
        input_file = validate_input_path(input_path)
        target_file = resolve_output_path(
            output_path,
            f"{Path(input_file).stem}_watermarked{Path(input_file).suffix}",
        )
        cmd = [_magick(), input_file]
        if opacity is not None:
            cmd.extend(["(", input_file])
        cmd.extend(
            [
                "-gravity",
                watermark_position,
                "-pointsize",
                str(font_size),
                "-fill",
                watermark_color,
            ]
        )
        if opacity is None:
            cmd.extend(["-undercolor", "#00000080"])
        cmd.extend(["-annotate", "+10+10", text])
        if opacity is not None:
            cmd.extend([")", "-define", f"compose:args={opacity}%", "-compose", "dissolve", "-composite"])
        cmd.append(target_file)
        return await _run_mutating_tool(cmd, target_file)
    except (OSError, ValueError, TimeoutError) as exc:
        return {"success": False, "error": str(exc)}


async def batch_convert(input_dir: str, output_dir: str, format: str) -> dict:
    """Convert all image files in a directory"""
    try:
        image_format = _normalize_format(format)
        source_dir = Path(input_dir).expanduser().resolve()
        if not source_dir.exists():
            raise ValueError(f"Input directory does not exist: {input_dir}")
        if not source_dir.is_dir():
            raise ValueError(f"Input path is not a directory: {input_dir}")
        target_dir = Path(output_dir).expanduser().resolve()
        target_dir.mkdir(parents=True, exist_ok=True)

        output_paths: list[str] = []
        for path in sorted(source_dir.iterdir()):
            if not path.is_file() or path.suffix.lower() not in _IMAGE_EXTENSIONS:
                continue
            input_file = validate_input_path(str(path))
            target_file = str(target_dir / f"{path.stem}.{image_format}")
            result = await _run_mutating_tool(
                [_magick(), input_file, _output_target(target_file, image_format)],
                target_file,
            )
            if not result["success"]:
                return {
                    "success": False,
                    "error": result["error"],
                    "output_path": str(target_dir),
                    "output_paths": output_paths,
                }
            output_paths.append(target_file)

        return {
            "success": True,
            "output_path": str(target_dir),
            "output_paths": output_paths,
            "count": len(output_paths),
        }
    except (OSError, ValueError, TimeoutError) as exc:
        return {"success": False, "error": str(exc)}


async def get_image_info(input_path: str) -> dict:
    """Get image dimensions, format, colorspace, and filesize"""
    try:
        input_file = validate_input_path(input_path)
        result = await run_command_async(
            [
                _magick(),
                "identify",
                "-format",
                '{"format":"%m","width":%w,"height":%h,"colorspace":"%[colorspace]"}',
                input_file,
            ]
        )
        if not result["success"]:
            return {"success": False, "error": format_error("magick", result)}

        payload = json.loads(str(result["stdout"] or "{}"))
        return {
            "success": True,
            "input_path": input_file,
            "width": payload.get("width"),
            "height": payload.get("height"),
            "format": payload.get("format"),
            "colorspace": payload.get("colorspace"),
            "filesize": Path(input_file).stat().st_size,
        }
    except (OSError, ValueError, json.JSONDecodeError, TimeoutError) as exc:
        return {"success": False, "error": str(exc)}


async def negate_image(input_path: str, output_path: str) -> dict:
    """Invert image colors while preserving transparency"""
    try:
        input_file = validate_input_path(input_path)
        target_file = resolve_output_path(
            output_path,
            f"{Path(input_file).stem}_negated{Path(input_file).suffix}",
        )
        cmd = [_magick(), input_file, "-channel", "RGB", "-negate", target_file]
        return await _run_mutating_tool(cmd, target_file)
    except (OSError, ValueError, TimeoutError) as exc:
        return {"success": False, "error": str(exc)}


async def sharpen_image(input_path: str, output_path: str, radius: float = 1.0, sigma: float = 1.0) -> dict:
    """Sharpen image using an unsharp mask"""
    try:
        _validate_positive_pair(radius, sigma, "radius", "sigma")
        input_file = validate_input_path(input_path)
        target_file = resolve_output_path(
            output_path,
            f"{Path(input_file).stem}_sharpened{Path(input_file).suffix}",
        )
        cmd = [_magick(), input_file, "-unsharp", f"{radius}x{sigma}+1+0", target_file]
        return await _run_mutating_tool(cmd, target_file)
    except (OSError, ValueError, TimeoutError) as exc:
        return {"success": False, "error": str(exc)}


async def blur_image(input_path: str, output_path: str, radius: float = 3.0, sigma: float = 2.0) -> dict:
    """Apply gaussian blur to image"""
    try:
        _validate_positive_pair(radius, sigma, "radius", "sigma")
        input_file = validate_input_path(input_path)
        target_file = resolve_output_path(
            output_path,
            f"{Path(input_file).stem}_blurred{Path(input_file).suffix}",
        )
        cmd = [_magick(), input_file, "-gaussian-blur", f"{radius}x{sigma}", target_file]
        return await _run_mutating_tool(cmd, target_file)
    except (OSError, ValueError, TimeoutError) as exc:
        return {"success": False, "error": str(exc)}


async def adjust_image(
    input_path: str,
    output_path: str,
    brightness: float = 100,
    saturation: float = 100,
    hue: int = 0,
    contrast: float | None = None,
    gamma: float | None = None,
) -> dict:
    """Adjust image brightness, saturation, and hue"""
    try:
        if brightness <= 0:
            raise ValueError("brightness must be greater than 0")
        if saturation <= 0:
            raise ValueError("saturation must be greater than 0")
        if contrast is not None and not isinstance(contrast, (int, float)):
            raise ValueError("contrast must be a number")
        if gamma is not None:
            if not isinstance(gamma, (int, float)):
                raise ValueError("gamma must be a number")
            if gamma <= 0:
                raise ValueError("gamma must be greater than 0")
        input_file = validate_input_path(input_path)
        target_file = resolve_output_path(
            output_path,
            f"{Path(input_file).stem}_adjusted{Path(input_file).suffix}",
        )
        cmd = [_magick(), input_file, "-modulate", f"{brightness},{saturation},{hue}"]
        if contrast is not None:
            cmd.extend(["-brightness-contrast", f"{brightness}x{contrast}"])
        if gamma is not None:
            cmd.extend(["-gamma", str(gamma)])
        cmd.append(target_file)
        return await _run_mutating_tool(cmd, target_file)
    except (OSError, ValueError, TimeoutError) as exc:
        return {"success": False, "error": str(exc)}


async def threshold_image(input_path: str, output_path: str, threshold: int = 50) -> dict:
    """Convert image to black and white by threshold percentage"""
    try:
        if not 0 <= threshold <= 100:
            raise ValueError("threshold must be between 0 and 100")
        input_file = validate_input_path(input_path)
        target_file = resolve_output_path(
            output_path,
            f"{Path(input_file).stem}_threshold{Path(input_file).suffix}",
        )
        cmd = [_magick(), input_file, "-threshold", f"{threshold}%", target_file]
        return await _run_mutating_tool(cmd, target_file)
    except (OSError, ValueError, TimeoutError) as exc:
        return {"success": False, "error": str(exc)}


async def border_image(input_path: str, output_path: str, width: int = 5, color: str = "black") -> dict:
    """Add a solid border around the image"""
    try:
        if width <= 0:
            raise ValueError("width must be greater than 0")
        input_file = validate_input_path(input_path)
        target_file = resolve_output_path(
            output_path,
            f"{Path(input_file).stem}_bordered{Path(input_file).suffix}",
        )
        cmd = [_magick(), input_file, "-border", f"{width}x{width}", "-bordercolor", color, target_file]
        return await _run_mutating_tool(cmd, target_file)
    except (OSError, ValueError, TimeoutError) as exc:
        return {"success": False, "error": str(exc)}


async def composite_images(
    input_path: str,
    overlay_path: str,
    output_path: str,
    position: str = "center",
    opacity: float = 100,
    blend_mode: str | None = None,
) -> dict:
    """Overlay one image on top of another"""
    try:
        if not 0 <= opacity <= 100:
            raise ValueError("opacity must be between 0 and 100")
        composite_position = _normalize_composite_position(position)
        compose_mode = _normalize_blend_mode(blend_mode)
        input_file = validate_input_path(input_path)
        overlay_file = validate_input_path(overlay_path)
        target_file = resolve_output_path(
            output_path,
            f"{Path(input_file).stem}_composited{Path(input_file).suffix}",
        )
        cmd = [
            _magick(),
            input_file,
            overlay_file,
            "-gravity",
            composite_position,
            "-geometry",
            "+0+0",
            "-compose",
            compose_mode,
            "-define",
            f"compose:args={opacity}",
            "-composite",
            target_file,
        ]
        return await _run_mutating_tool(cmd, target_file)
    except (OSError, ValueError, TimeoutError) as exc:
        return {"success": False, "error": str(exc)}


def register(mcp: FastMCP) -> None:
    """Register ImageMagick tools with FastMCP"""
    mcp.tool()(convert_image)
    mcp.tool()(resize_image)
    mcp.tool()(crop_image)
    mcp.tool()(rotate_image)
    mcp.tool()(add_watermark)
    mcp.tool()(batch_convert)
    mcp.tool()(get_image_info)
    mcp.tool()(negate_image)
    mcp.tool()(sharpen_image)
    mcp.tool()(blur_image)
    mcp.tool()(adjust_image)
    mcp.tool()(threshold_image)
    mcp.tool()(border_image)
    mcp.tool()(composite_images)


async def _run_mutating_tool(cmd: list[str], output_path: str) -> dict[str, Any]:
    result = await run_command_async(cmd)
    if not result["success"]:
        return {"success": False, "error": format_error("magick", result)}
    return {"success": True, "output_path": output_path}


def _magick() -> str:
    return resolve_tool("magick")


def _default_output_name(input_path: str, suffix: str, format: str | None = None) -> str:
    path = Path(input_path)
    extension = f".{_normalize_format(format)}" if format else path.suffix
    return f"{path.stem}_{suffix}{extension}"


def _output_target(output_path: str, format: str | None) -> str:
    if not format:
        return output_path
    return f"{_normalize_format(format)}:{output_path}"


def _normalize_format(format: str) -> str:
    image_format = format.strip().lower().lstrip(".")
    if not image_format:
        raise ValueError("format is required")
    if image_format not in _IMAGE_FORMAT_ALLOWLIST:
        raise ValueError(f"Unsupported format: {format}")
    return image_format


def _validate_dimensions(width: int, height: int) -> None:
    if width <= 0 or height <= 0:
        raise ValueError("width and height must be greater than 0")


def _validate_background(background: str | None) -> str | None:
    if background is None:
        return None
    background_color = background.strip()
    if not background_color:
        raise ValueError("background must be a non-empty string")
    return background_color


def _normalize_fit(fit: str | None) -> str:
    if fit is None:
        return "fill"
    resize_fit = fit.strip().lower()
    if resize_fit not in {"fill", "contain", "cover"}:
        raise ValueError(f"Unsupported resize fit: {fit}")
    return resize_fit


def _normalize_resize_filter(filter: str | None) -> str | None:
    if filter is None:
        return None
    resize_filter = filter.strip().lower()
    if resize_filter not in _RESIZE_FILTER_ALLOWLIST:
        raise ValueError(f"Unsupported resize filter: {filter}")
    return resize_filter


def _normalize_blend_mode(blend_mode: str | None) -> str:
    if blend_mode is None:
        return "over"
    compose_mode = blend_mode.strip().lower()
    if compose_mode not in _BLEND_MODE_ALLOWLIST:
        raise ValueError(f"Unsupported blend mode: {blend_mode}")
    return compose_mode


def _validate_positive_pair(first: float, second: float, first_name: str, second_name: str) -> None:
    if first <= 0:
        raise ValueError(f"{first_name} must be greater than 0")
    if second <= 0:
        raise ValueError(f"{second_name} must be greater than 0")


def _normalize_composite_position(position: str) -> str:
    composite_position = position.strip().lower()
    composite_positions = {
        "top_left": "northwest",
        "top_right": "northeast",
        "bottom_left": "southwest",
        "bottom_right": "southeast",
    }
    composite_position = composite_positions.get(composite_position, composite_position)
    if composite_position not in _WATERMARK_POSITIONS:
        raise ValueError(f"Unsupported composite position: {position}")
    return composite_position


_IMAGE_EXTENSIONS = {
    ".avif",
    ".bmp",
    ".gif",
    ".heic",
    ".jpeg",
    ".jpg",
    ".png",
    ".tif",
    ".tiff",
    ".webp",
}
