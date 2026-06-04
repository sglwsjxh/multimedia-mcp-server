from __future__ import annotations

from pathlib import Path

import pytest

from multimedia_mcp_server.tools.sox_tools import (
    apply_effect,
    convert_audio,
    get_audio_info,
    spectrogram_audio,
    trim_audio,
)


@pytest.mark.asyncio
async def test_get_audio_info_returns_duration_and_channels(test_audio: Path) -> None:
    result = await get_audio_info(str(test_audio))
    assert result["success"] is True
    assert result["duration"] == pytest.approx(1.0, abs=0.1)
    assert result["channels"] == 1


@pytest.mark.asyncio
async def test_get_audio_info_missing_file_returns_error(tmp_path: Path) -> None:
    result = await get_audio_info(str(tmp_path / "missing.wav"))
    assert result["success"] is False
    assert "Input path does not exist" in result["error"]


@pytest.mark.asyncio
async def test_convert_audio_with_sample_rate_succeeds(tmp_path: Path, test_audio: Path) -> None:
    output_path = tmp_path / "converted.wav"
    result = await convert_audio(str(test_audio), str(output_path), sample_rate=8000)
    assert result["success"] is True
    assert output_path.exists()

    info = await get_audio_info(str(output_path))
    assert info["success"] is True
    assert info["sample_rate"] == 8000


@pytest.mark.asyncio
async def test_trim_audio_with_start_and_duration_succeeds(tmp_path: Path, test_audio: Path) -> None:
    output_path = tmp_path / "trimmed.wav"
    result = await trim_audio(str(test_audio), str(output_path), start=0.1, duration=0.4)
    assert result["success"] is True
    assert output_path.exists()


@pytest.mark.asyncio
async def test_apply_effect_with_valid_effect_succeeds(tmp_path: Path, test_audio: Path) -> None:
    output_path = tmp_path / "effect.wav"
    result = await apply_effect(str(test_audio), str(output_path), "vol", gain=0.5)
    assert result["success"] is True
    assert output_path.exists()


@pytest.mark.asyncio
async def test_apply_effect_with_unknown_effect_returns_error(tmp_path: Path, test_audio: Path) -> None:
    output_path = tmp_path / "unknown.wav"
    result = await apply_effect(str(test_audio), str(output_path), "unknown")
    assert result["success"] is False
    assert "Unsupported effect" in result["error"]


@pytest.mark.asyncio
async def test_spectrogram_audio_produces_png(tmp_path: Path, test_audio: Path) -> None:
    output_path = tmp_path / "spectrogram.png"
    result = await spectrogram_audio(str(test_audio), str(output_path))
    assert result["success"] is True
    assert output_path.exists()


@pytest.mark.asyncio
async def test_spectrogram_audio_with_dimensions(tmp_path: Path, test_audio: Path) -> None:
    """Generate spectrogram with custom width and height"""
    output_path = tmp_path / "spec_dim.png"
    result = await spectrogram_audio(str(test_audio), str(output_path), width=400, height=200)
    assert result["success"] is True
    assert output_path.exists()


@pytest.mark.asyncio
async def test_spectrogram_audio_with_time_range(tmp_path: Path, test_audio: Path) -> None:
    """Generate spectrogram with specific start and duration"""
    output_path = tmp_path / "spec_time.png"
    result = await spectrogram_audio(str(test_audio), str(output_path), start=0.1, duration=0.5)
    assert result["success"] is True
    assert output_path.exists()
