from __future__ import annotations

import shutil
import subprocess
from collections.abc import Iterator
from pathlib import Path

import pytest


def _run_fixture_command(cmd: list[str]) -> None:
    subprocess.run(cmd, shell=False, capture_output=True, text=True, check=True)


@pytest.fixture(scope="session")
def media_tmp_dir(tmp_path_factory: pytest.TempPathFactory) -> Iterator[Path]:
    media_dir = tmp_path_factory.mktemp("generated_media")
    yield media_dir
    shutil.rmtree(media_dir, ignore_errors=True)


@pytest.fixture(scope="session")
def test_video(media_tmp_dir: Path) -> Path:
    output_path = media_tmp_dir / "tmp_test_video.mp4"
    _run_fixture_command(
        [
            "ffmpeg",
            "-y",
            "-f",
            "lavfi",
            "-i",
            "testsrc=duration=1:size=32x16:rate=30",
            "-c:v",
            "libx264",
            "-pix_fmt",
            "yuv420p",
            str(output_path),
        ]
    )
    return output_path


@pytest.fixture(scope="session")
def test_image(media_tmp_dir: Path) -> Path:
    output_path = media_tmp_dir / "tmp_test_image.png"
    _run_fixture_command(["magick", "-size", "32x16", "xc:red", str(output_path)])
    return output_path


@pytest.fixture(scope="session")
def test_audio(media_tmp_dir: Path) -> Path:
    output_path = media_tmp_dir / "tmp_test_audio.wav"
    _run_fixture_command(["sox", "-n", str(output_path), "synth", "1", "sine", "440"])
    return output_path


@pytest.fixture(scope="session")
def test_video_with_audio(media_tmp_dir: Path, test_video: Path, test_audio: Path) -> Path:
    output_path = media_tmp_dir / "tmp_test_video_with_audio.mp4"
    _run_fixture_command(
        [
            "ffmpeg",
            "-y",
            "-i",
            str(test_video),
            "-i",
            str(test_audio),
            "-c:v",
            "copy",
            "-c:a",
            "aac",
            "-shortest",
            str(output_path),
        ]
    )
    return output_path
