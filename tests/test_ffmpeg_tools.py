from __future__ import annotations

from pathlib import Path

import subprocess

import pytest

from multimedia_mcp_server.tools.ffmpeg_tools import (
    add_text_overlay,
    add_subtitle,
    adjust_volume,
    compress_video,
    concat_videos,
    convert_video,
    extract_audio,
    extract_frames,
    extract_subtitle,
    get_media_info,
    merge_audio_video,
    resize_video,
    speed_change,
    trim_video,
    video_crop,
    video_reverse,
    video_rotate,
)
from multimedia_mcp_server.tools.magick_tools import get_image_info


@pytest.fixture
def test_subtitle(tmp_path: Path) -> str:
    srt = tmp_path / "test.srt"
    srt.write_text("1\n00:00:00,000 --> 00:00:01,000\nTest subtitle\n", encoding="utf-8")
    return str(srt)


@pytest.mark.asyncio
async def test_get_media_info_returns_codec_duration_and_resolution(test_video: Path) -> None:
    result = await get_media_info(str(test_video))
    assert result["success"] is True
    assert result["video_codec"] == "h264"
    assert result["duration"] == pytest.approx(1.0, abs=0.2)
    assert result["resolution"] == {"width": 32, "height": 16}


@pytest.mark.asyncio
async def test_get_media_info_missing_file_returns_error(tmp_path: Path) -> None:
    result = await get_media_info(str(tmp_path / "missing.mp4"))
    assert result["success"] is False
    assert "Input path does not exist" in result["error"]


@pytest.mark.asyncio
async def test_convert_video_produces_output_file(tmp_path: Path, test_video: Path) -> None:
    output_path = tmp_path / "converted.mp4"
    result = await convert_video(str(test_video), str(output_path))
    assert result["success"] is True
    assert output_path.exists()


@pytest.mark.asyncio
async def test_compress_video_with_valid_crf_succeeds(tmp_path: Path, test_video: Path) -> None:
    output_path = tmp_path / "compressed.mp4"
    result = await compress_video(str(test_video), str(output_path), crf=28, preset="ultrafast")
    assert result["success"] is True
    assert output_path.exists()


@pytest.mark.asyncio
async def test_trim_video_with_start_time_succeeds(tmp_path: Path, test_video: Path) -> None:
    output_path = tmp_path / "trimmed.mp4"
    result = await trim_video(str(test_video), str(output_path), start="0")
    assert result["success"] is True
    assert output_path.exists()


@pytest.mark.asyncio
async def test_trim_video_with_end_time(tmp_path: Path, test_video: Path) -> None:
    """Trim using end time instead of duration"""
    output_path = tmp_path / "trim_end.mp4"
    result = await trim_video(str(test_video), str(output_path), start="0", end="0.5")
    assert result["success"] is True
    assert output_path.exists()
    info = await get_media_info(str(output_path))
    assert info["duration"] <= 0.6


@pytest.mark.asyncio
async def test_extract_audio_produces_audio_file(tmp_path: Path, test_video_with_audio: Path) -> None:
    output_path = tmp_path / "audio.wav"
    result = await extract_audio(str(test_video_with_audio), str(output_path), format="wav")
    assert result["success"] is True
    assert output_path.exists()


@pytest.mark.asyncio
async def test_resize_video_changes_dimensions(tmp_path: Path, test_video: Path) -> None:
    output_path = tmp_path / "resized.mp4"
    result = await resize_video(str(test_video), str(output_path), width=16, height=8)
    assert result["success"] is True
    info = await get_media_info(str(output_path))
    assert info["success"] is True
    assert info["resolution"] == {"width": 16, "height": 8}


@pytest.mark.asyncio
async def test_concat_videos_with_two_copies_succeeds(tmp_path: Path, test_video: Path) -> None:
    output_path = tmp_path / "concatenated.mp4"
    result = await concat_videos([str(test_video), str(test_video)], str(output_path))
    assert result["success"] is True
    assert output_path.exists()


@pytest.mark.asyncio
async def test_speed_change_with_audio_adjusts_duration(tmp_path: Path, test_video_with_audio: Path) -> None:
    output_path = tmp_path / "speed.mp4"
    result = await speed_change(str(test_video_with_audio), str(output_path), speed=2.0)
    assert result["success"] is True
    assert output_path.exists()
    info = await get_media_info(str(output_path))
    assert info["success"] is True
    assert info["video_codec"] is not None
    assert info["audio_codec"] is not None
    assert info["duration"] < 0.7


@pytest.mark.asyncio
async def test_speed_change_no_audio_handling(tmp_path: Path, test_video: Path) -> None:
    output_path = tmp_path / "speed_no_audio.mp4"
    result = await speed_change(str(test_video), str(output_path), speed=2.0)
    assert result["success"] is True
    assert output_path.exists()
    info = await get_media_info(str(output_path))
    assert info["success"] is True
    assert info["audio_codec"] is None, "no-audio path should not produce audio stream"


@pytest.mark.asyncio
async def test_merge_audio_video_has_both_streams(tmp_path: Path, test_video: Path, test_audio: Path) -> None:
    output_path = tmp_path / "merged.mp4"
    result = await merge_audio_video(str(test_video), str(test_audio), str(output_path))
    assert result["success"] is True
    assert output_path.exists()
    info = await get_media_info(str(output_path))
    assert info["success"] is True
    assert info["video_codec"] == "h264"
    assert info["audio_codec"] is not None


@pytest.mark.asyncio
async def test_merge_audio_video_with_offset(tmp_path: Path, test_video: Path, test_audio: Path) -> None:
    """Merge with audio offset"""
    output_path = tmp_path / "merged_offset.mp4"
    result = await merge_audio_video(str(test_video), str(test_audio), str(output_path), offset=0.5)
    assert result["success"] is True
    assert output_path.exists()


@pytest.mark.asyncio
async def test_add_subtitle_burns_subtitle(tmp_path: Path, test_video: Path, test_subtitle: str) -> None:
    output_path = tmp_path / "subtitled.mp4"
    result = await add_subtitle(str(test_video), str(output_path), test_subtitle)
    assert result["success"] is True
    assert output_path.exists()


@pytest.mark.asyncio
async def test_add_subtitle_changes_video_frame(tmp_path: Path, test_video: Path, test_subtitle: str) -> None:
    """Verify subtitle burning actually changes the video content"""
    output_path = tmp_path / "subtitled_verify.mp4"
    result = await add_subtitle(str(test_video), str(output_path), test_subtitle)
    assert result["success"] is True

    frame_before = tmp_path / "before.png"
    frame_after = tmp_path / "after.png"

    # Extract first frame from input
    subprocess.run(
        ["ffmpeg", "-y", "-i", str(test_video), "-vf", "select=eq(n\\,0)", "-vframes", "1",
         str(frame_before)],
        check=True, capture_output=True, timeout=15
    )
    # Extract first frame from subtitled output
    subprocess.run(
        ["ffmpeg", "-y", "-i", str(output_path), "-vf", "select=eq(n\\,0)", "-vframes", "1",
         str(frame_after)],
        check=True, capture_output=True, timeout=15
    )

    # Use ImageMagick compare to detect pixel differences
    # metric AE prints the number of different pixels to stderr
    compare = subprocess.run(
        ["magick", "compare", "-metric", "AE", str(frame_before), str(frame_after), "null:"],
        capture_output=True, text=True, timeout=15
    )
    # If returncode != 0, frames are different (subtitle was burned)
    # If returncode == 0, frames are identical (no subtitle visible - bad)
    pixel_diff = compare.stderr.strip()
    if compare.returncode == 0:
        pytest.fail(f"Subtitle test: frames are identical, subtitle was not burned in (pixel diff: {pixel_diff})")


@pytest.mark.asyncio
async def test_extract_frames_produces_images(tmp_path: Path, test_video: Path) -> None:
    output_pattern = tmp_path / "frame_%04d.jpg"
    result = await extract_frames(str(test_video), str(output_pattern), fps=1)
    assert result["success"] is True
    assert list(tmp_path.glob("frame_*.jpg"))


@pytest.mark.asyncio
async def test_extract_frames_single_frame_at_time(tmp_path: Path, test_video: Path) -> None:
    """Extract single frame with seek_time and max_count=1"""
    output_path = tmp_path / "frame.jpg"
    result = await extract_frames(str(test_video), str(output_path), seek_time="0", max_count=1)
    assert result["success"] is True
    assert output_path.exists()


@pytest.mark.asyncio
async def test_extract_frames_png_format(tmp_path: Path, test_video: Path) -> None:
    """Extract frames as PNG instead of default JPG"""
    output_path = tmp_path / "frame_%04d.png"
    result = await extract_frames(str(test_video), str(output_path), seek_time="0", max_count=1, format="png")
    assert result["success"] is True
    png_outputs = list(tmp_path.glob("*.png"))
    assert png_outputs
    info = await get_image_info(str(png_outputs[0]))
    assert info["success"] is True
    assert info["format"] == "PNG"


@pytest.mark.asyncio
async def test_extract_frames_with_quality(tmp_path: Path, test_video: Path) -> None:
    """Extract frames with specific quality"""
    output_path = tmp_path / "qframe.jpg"
    result = await extract_frames(str(test_video), str(output_path), seek_time="0", max_count=1, quality=90)
    assert result["success"] is True
    assert output_path.exists()


@pytest.mark.asyncio
async def test_add_text_overlay_succeeds(tmp_path: Path, test_video: Path) -> None:
    output_path = tmp_path / "text_overlay.mp4"
    result = await add_text_overlay(str(test_video), str(output_path), text="hello", font_size=8)
    assert result["success"] is True
    assert output_path.exists()


@pytest.mark.asyncio
async def test_add_text_overlay_custom_style(tmp_path: Path, test_video: Path) -> None:
    """Text overlay with custom color and opacity"""
    output_path = tmp_path / "text_styled.mp4"
    result = await add_text_overlay(str(test_video), str(output_path), "hello", font_color="red", box_opacity=0.8)
    assert result["success"] is True
    assert output_path.exists()


@pytest.mark.asyncio
async def test_video_crop_changes_dimensions(tmp_path: Path, test_video: Path) -> None:
    output_path = tmp_path / "cropped.mp4"
    result = await video_crop(str(test_video), str(output_path), width=16, height=8, x=0, y=0)
    assert result["success"] is True
    info = await get_media_info(str(output_path))
    assert info["success"] is True
    assert info["resolution"] == {"width": 16, "height": 8}


@pytest.mark.asyncio
async def test_video_rotate_swaps_dimensions(tmp_path: Path, test_video: Path) -> None:
    output_path = tmp_path / "rotated.mp4"
    result = await video_rotate(str(test_video), str(output_path), degrees=90)
    assert result["success"] is True
    info = await get_media_info(str(output_path))
    assert info["success"] is True
    assert info["resolution"] == {"width": 16, "height": 32}


@pytest.mark.asyncio
async def test_adjust_volume_zero_mutes_audio(tmp_path: Path, test_video_with_audio: Path) -> None:
    output_path = tmp_path / "muted.mp4"
    result = await adjust_volume(str(test_video_with_audio), str(output_path), volume=0)
    assert result["success"] is True
    info = await get_media_info(str(output_path))
    assert info["success"] is True
    assert info["audio_codec"] is None


@pytest.mark.asyncio
async def test_adjust_volume_succeeds(tmp_path: Path, test_video_with_audio: Path) -> None:
    output_path = tmp_path / "volume.mp4"
    result = await adjust_volume(str(test_video_with_audio), str(output_path), volume=0.5)
    assert result["success"] is True
    assert output_path.exists()


@pytest.mark.asyncio
async def test_extract_subtitle_no_subtitle_returns_error(tmp_path: Path, test_video: Path) -> None:
    output_path = tmp_path / "subtitle.srt"
    result = await extract_subtitle(str(test_video), str(output_path))
    assert result["success"] is False
    assert "No subtitle stream found" in result["error"]
    assert not output_path.exists()


@pytest.mark.asyncio
async def test_video_reverse_succeeds(tmp_path: Path, test_video: Path) -> None:
    output_path = tmp_path / "reversed.mp4"
    result = await video_reverse(str(test_video), str(output_path))
    assert result["success"] is True
    assert output_path.exists()
