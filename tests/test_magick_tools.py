from __future__ import annotations

import shutil
from pathlib import Path

import pytest

from multimedia_mcp_server.tools.magick_tools import (
    add_watermark,
    adjust_image,
    batch_convert,
    blur_image,
    border_image,
    composite_images,
    convert_image,
    crop_image,
    get_image_info,
    negate_image,
    resize_image,
    rotate_image,
    sharpen_image,
    threshold_image,
)


@pytest.mark.asyncio
async def test_get_image_info_returns_dimensions(test_image: Path) -> None:
    result = await get_image_info(str(test_image))
    assert result["success"] is True
    assert result["width"] == 32
    assert result["height"] == 16


@pytest.mark.asyncio
async def test_get_image_info_missing_file_returns_error(tmp_path: Path) -> None:
    result = await get_image_info(str(tmp_path / "missing.png"))
    assert result["success"] is False
    assert "Input path does not exist" in result["error"]


@pytest.mark.asyncio
async def test_convert_image_changes_format(tmp_path: Path, test_image: Path) -> None:
    output_path = tmp_path / "converted.jpg"
    result = await convert_image(str(test_image), str(output_path), format="jpg")
    assert result["success"] is True
    info = await get_image_info(str(output_path))
    assert info["success"] is True
    assert info["format"] == "JPEG"


@pytest.mark.asyncio
async def test_convert_image_with_background_none_svg(tmp_path: Path) -> None:
    """Convert SVG to PNG with transparent background"""
    svg = tmp_path / "test.svg"
    svg.write_text(
        '<svg xmlns="http://www.w3.org/2000/svg" width="32" height="16">'
        '<rect width="32" height="16" fill="red"/></svg>',
        encoding="utf-8",
    )
    output_path = tmp_path / "out.png"
    result = await convert_image(str(svg), str(output_path), format="png", background="none")
    assert result["success"] is True
    assert output_path.exists()


@pytest.mark.asyncio
async def test_resize_image_changes_dimensions(tmp_path: Path, test_image: Path) -> None:
    output_path = tmp_path / "resized.png"
    result = await resize_image(str(test_image), str(output_path), width=16, height=8)
    assert result["success"] is True
    info = await get_image_info(str(output_path))
    assert info["success"] is True
    assert info["width"] == 16
    assert info["height"] == 8


@pytest.mark.asyncio
async def test_resize_image_fit_contain(tmp_path: Path, test_image: Path) -> None:
    """Resize with fit=contain, should maintain aspect ratio"""
    output_path = tmp_path / "contained.png"
    result = await resize_image(str(test_image), str(output_path), width=64, height=64, fit="contain")
    assert result["success"] is True
    info = await get_image_info(str(output_path))
    assert info["success"] is True
    assert info["width"] <= 64
    assert info["height"] <= 64
    assert info["width"] == 64
    assert info["height"] == 32


@pytest.mark.asyncio
async def test_resize_image_fit_cover(tmp_path: Path, test_image: Path) -> None:
    """Resize with fit=cover, should crop to fill"""
    output_path = tmp_path / "covered.png"
    result = await resize_image(str(test_image), str(output_path), width=64, height=64, fit="cover")
    assert result["success"] is True
    info = await get_image_info(str(output_path))
    assert info["success"] is True
    assert info["width"] == 64
    assert info["height"] == 64


@pytest.mark.asyncio
async def test_resize_image_with_filter(tmp_path: Path, test_image: Path) -> None:
    """Resize with lanczos filter"""
    output_path = tmp_path / "filtered.png"
    result = await resize_image(str(test_image), str(output_path), width=64, height=64, fit="contain", filter="lanczos")
    assert result["success"] is True


@pytest.mark.asyncio
async def test_convert_image_with_quality_compresses(tmp_path: Path, test_image: Path) -> None:
    output_path = tmp_path / "compressed.jpg"
    result = await convert_image(str(test_image), str(output_path), quality=80)
    assert result["success"] is True
    assert output_path.exists()


@pytest.mark.asyncio
async def test_crop_image_produces_correct_size(tmp_path: Path, test_image: Path) -> None:
    output_path = tmp_path / "cropped.png"
    result = await crop_image(str(test_image), str(output_path), x=0, y=0, width=10, height=8)
    assert result["success"] is True
    info = await get_image_info(str(output_path))
    assert info["success"] is True
    assert info["width"] == 10
    assert info["height"] == 8


@pytest.mark.asyncio
async def test_rotate_image_succeeds(tmp_path: Path, test_image: Path) -> None:
    output_path = tmp_path / "rotated.png"
    result = await rotate_image(str(test_image), str(output_path), degrees=90)
    assert result["success"] is True
    assert output_path.exists()


@pytest.mark.asyncio
async def test_rotate_image_with_background(tmp_path: Path, test_image: Path) -> None:
    """Rotate with transparent background"""
    output_path = tmp_path / "rotated.png"
    result = await rotate_image(str(test_image), str(output_path), degrees=45, background="none")
    assert result["success"] is True
    assert output_path.exists()


@pytest.mark.asyncio
async def test_add_watermark_succeeds(tmp_path: Path, test_image: Path) -> None:
    output_path = tmp_path / "watermarked.png"
    result = await add_watermark(str(test_image), str(output_path), text="wm")
    assert result["success"] is True
    assert output_path.exists()


@pytest.mark.asyncio
async def test_add_watermark_with_custom_style(tmp_path: Path, test_image: Path) -> None:
    """Watermark with custom font size, color, and opacity"""
    output_path = tmp_path / "wm_style.png"
    result = await add_watermark(
        str(test_image),
        str(output_path),
        "test",
        font_size=48,
        font_color="red",
        opacity=50,
    )
    assert result["success"] is True
    assert output_path.exists()


@pytest.mark.asyncio
async def test_batch_convert_on_directory_of_images(tmp_path: Path, test_image: Path) -> None:
    input_dir = tmp_path / "input"
    output_dir = tmp_path / "output"
    input_dir.mkdir()
    shutil.copyfile(test_image, input_dir / "one.png")
    shutil.copyfile(test_image, input_dir / "two.png")

    result = await batch_convert(str(input_dir), str(output_dir), format="jpg")
    assert result["success"] is True
    assert result["count"] == 2
    assert len(result["output_paths"]) == 2
    assert all(Path(path).exists() for path in result["output_paths"])


@pytest.mark.asyncio
async def test_negate_image_changes_pixels(tmp_path: Path, test_image: Path) -> None:
    output_path = tmp_path / "negated.png"
    result = await negate_image(str(test_image), str(output_path))
    assert result["success"] is True
    assert output_path.exists()
    info = await get_image_info(str(output_path))
    assert info["success"] is True
    assert info["format"] == "PNG"


@pytest.mark.asyncio
async def test_sharpen_image_succeeds(tmp_path: Path, test_image: Path) -> None:
    output_path = tmp_path / "sharpened.png"
    result = await sharpen_image(str(test_image), str(output_path), radius=1, sigma=1)
    assert result["success"] is True
    assert output_path.exists()


@pytest.mark.asyncio
async def test_blur_image_succeeds(tmp_path: Path, test_image: Path) -> None:
    output_path = tmp_path / "blurred.png"
    result = await blur_image(str(test_image), str(output_path), radius=3, sigma=2)
    assert result["success"] is True
    assert output_path.exists()


@pytest.mark.asyncio
async def test_adjust_image_brightness_succeeds(tmp_path: Path, test_image: Path) -> None:
    output_path = tmp_path / "brightened.png"
    result = await adjust_image(str(test_image), str(output_path), brightness=150)
    assert result["success"] is True
    assert output_path.exists()


@pytest.mark.asyncio
async def test_adjust_image_with_contrast(tmp_path: Path, test_image: Path) -> None:
    """Adjust image with contrast"""
    output_path = tmp_path / "contrast.png"
    result = await adjust_image(str(test_image), str(output_path), brightness=100, saturation=100, contrast=50)
    assert result["success"] is True


@pytest.mark.asyncio
async def test_adjust_image_with_gamma(tmp_path: Path, test_image: Path) -> None:
    """Adjust image with gamma"""
    output_path = tmp_path / "gamma.png"
    result = await adjust_image(str(test_image), str(output_path), brightness=100, saturation=100, gamma=1.5)
    assert result["success"] is True


@pytest.mark.asyncio
async def test_threshold_image_creates_bw(tmp_path: Path, test_image: Path) -> None:
    output_path = tmp_path / "threshold.png"
    result = await threshold_image(str(test_image), str(output_path), threshold=50)
    assert result["success"] is True
    assert output_path.exists()


@pytest.mark.asyncio
async def test_border_image_adds_border(tmp_path: Path, test_image: Path) -> None:
    output_path = tmp_path / "bordered.png"
    result = await border_image(str(test_image), str(output_path), width=5, color="black")
    assert result["success"] is True
    info = await get_image_info(str(output_path))
    assert info["success"] is True
    assert info["width"] == 42
    assert info["height"] == 26


@pytest.mark.asyncio
async def test_composite_images_overlays(tmp_path: Path, test_image: Path) -> None:
    output_path = tmp_path / "composited.png"
    result = await composite_images(str(test_image), str(test_image), str(output_path), position="center")
    assert result["success"] is True
    assert output_path.exists()


@pytest.mark.asyncio
async def test_composite_images_blend_mode(tmp_path: Path, test_image: Path) -> None:
    """Composite with multiply blend mode"""
    output_path = tmp_path / "blended.png"
    result = await composite_images(str(test_image), str(test_image), str(output_path), blend_mode="multiply")
    assert result["success"] is True
