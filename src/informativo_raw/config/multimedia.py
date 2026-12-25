"""Optional multimedia and transcription settings."""

import functools
import os
import shutil
import subprocess

from .paths import PROJECT_ROOT


@functools.lru_cache(maxsize=1)
def _detect_gpu() -> bool:
    try:
        subprocess.run(
            ["nvidia-smi"],
            capture_output=True,
            check=True,
            timeout=5,
        )
        return True
    except (subprocess.SubprocessError, FileNotFoundError):
        return False


_HAS_GPU = _detect_gpu()
WHISPER_MODEL = os.environ.get("WHISPER_MODEL", "turbo" if _HAS_GPU else "tiny")
YT_DLP_CMD = str(PROJECT_ROOT / ".venv" / "bin" / "yt-dlp")
if not os.path.exists(YT_DLP_CMD):
    YT_DLP_CMD = "yt-dlp"
FFMPEG_CMD = shutil.which("ffmpeg") or "/usr/bin/ffmpeg"
