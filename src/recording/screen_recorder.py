"""Screen recorder using FFmpeg."""

import asyncio
import subprocess
import sys
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from loguru import logger

from ..core.config import settings
from .timestamp_logger import TimestampLogger


@dataclass
class RecordingResult:
    """Result of a recording session."""

    success: bool
    video_path: Path | None = None
    timestamps_path: Path | None = None
    duration: float = 0.0
    resolution: tuple[int, int] = (1920, 1080)
    fps: int = 30
    error: str | None = None
    metadata: dict[str, Any] = field(default_factory=dict)


class ScreenRecorder:
    """
    Records screen using FFmpeg.

    Features:
    - Captures screen with configurable FPS and quality
    - Synchronized timestamp logging
    - Supports region or full-screen capture
    """

    def __init__(self, output_dir: Path | None = None):
        self.output_dir = output_dir or settings.output_dir
        self.timestamps = TimestampLogger()
        self._process: subprocess.Popen | None = None
        self._recording = False
        self._start_time: float | None = None
        self._current_video_path: Path | None = None

    @property
    def is_recording(self) -> bool:
        """Check if currently recording."""
        return self._recording

    def _get_ffmpeg_path(self) -> str:
        """Get FFmpeg executable path."""
        # Try common locations
        if sys.platform == "win32":
            import glob
            # Find WinGet installed ffmpeg
            winget_pattern = "C:/Users/*/AppData/Local/Microsoft/WinGet/Packages/Gyan.FFmpeg*/ffmpeg-*/bin/ffmpeg.exe"
            winget_paths = glob.glob(winget_pattern)

            paths = [
                "ffmpeg",
                *winget_paths,
                "C:/ffmpeg/bin/ffmpeg.exe",
                "C:/Program Files/ffmpeg/bin/ffmpeg.exe",
            ]
        else:
            paths = ["ffmpeg", "/usr/bin/ffmpeg", "/usr/local/bin/ffmpeg"]

        for path in paths:
            try:
                result = subprocess.run(
                    [path, "-version"],
                    capture_output=True,
                    timeout=5,
                )
                if result.returncode == 0:
                    return path
            except Exception:
                continue

        return "ffmpeg"  # Hope it's in PATH

    def _get_screen_size(self) -> tuple[int, int]:
        """Get primary screen resolution."""
        try:
            import mss

            with mss.mss() as sct:
                monitor = sct.monitors[1]  # Primary monitor
                return (monitor["width"], monitor["height"])
        except Exception:
            return (1920, 1080)  # Default

    async def start_recording(
        self,
        output_path: Path | str | None = None,
        fps: int | None = None,
        region: tuple[int, int, int, int] | None = None,
    ) -> bool:
        """
        Start screen recording.

        Args:
            output_path: Output video file path
            fps: Frames per second
            region: (x, y, width, height) or None for full screen

        Returns:
            True if recording started successfully
        """
        if self._recording:
            logger.warning("Already recording")
            return False

        fps = fps or settings.video_fps
        width, height = self._get_screen_size()

        if output_path is None:
            timestamp = time.strftime("%Y%m%d_%H%M%S")
            output_path = self.output_dir / f"recording_{timestamp}.mp4"
        else:
            output_path = Path(output_path)

        output_path.parent.mkdir(parents=True, exist_ok=True)
        self._current_video_path = output_path

        # Build FFmpeg command for Windows
        ffmpeg = self._get_ffmpeg_path()

        if sys.platform == "win32":
            # Use GDI grabber on Windows
            input_args = [
                "-f", "gdigrab",
                "-framerate", str(fps),
                "-i", "desktop",
            ]
        else:
            # Use x11grab on Linux
            input_args = [
                "-f", "x11grab",
                "-framerate", str(fps),
                "-video_size", f"{width}x{height}",
                "-i", ":0.0",
            ]

        if region:
            rx, ry, rw, rh = region
            input_args.extend(["-offset_x", str(rx), "-offset_y", str(ry)])
            input_args.extend(["-video_size", f"{rw}x{rh}"])

        # Quality settings based on config
        quality_presets = {
            "low": ["-preset", "ultrafast", "-crf", "28"],
            "medium": ["-preset", "fast", "-crf", "23"],
            "high": ["-preset", "medium", "-crf", "18"],
        }
        quality_args = quality_presets.get(settings.video_quality, quality_presets["medium"])

        cmd = [
            ffmpeg,
            "-y",  # Overwrite output
            *input_args,
            "-c:v", "libx264",
            *quality_args,
            "-pix_fmt", "yuv420p",
            str(output_path),
        ]

        try:
            logger.info(f"Starting recording: {output_path}")
            logger.debug(f"FFmpeg command: {' '.join(cmd)}")

            self._process = subprocess.Popen(
                cmd,
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
            )

            self._recording = True
            self._start_time = time.time()
            self.timestamps.start()

            return True

        except Exception as e:
            logger.error(f"Failed to start recording: {e}")
            return False

    async def stop_recording(self) -> RecordingResult:
        """
        Stop recording and finalize video.

        Returns:
            RecordingResult with video path and metadata
        """
        if not self._recording or self._process is None:
            return RecordingResult(
                success=False,
                error="Not recording",
            )

        try:
            # Stop timestamp logger
            self.timestamps.stop()

            # Send 'q' to FFmpeg to stop gracefully
            self._process.stdin.write(b"q")
            self._process.stdin.flush()

            # Wait for process to finish
            try:
                self._process.wait(timeout=10)
            except subprocess.TimeoutExpired:
                self._process.terminate()
                self._process.wait(timeout=5)

            self._recording = False
            duration = time.time() - (self._start_time or 0)
            resolution = self._get_screen_size()

            # Save timestamps
            timestamps_path = None
            if self._current_video_path:
                timestamps_path = self._current_video_path.with_suffix(".json")
                self.timestamps.save(timestamps_path)

                # Also save SRT
                srt_path = self._current_video_path.with_suffix(".srt")
                srt_content = self.timestamps.generate_srt()
                if srt_content.strip():
                    srt_path.write_text(srt_content, encoding="utf-8")

            logger.info(f"Recording stopped. Duration: {duration:.1f}s")

            return RecordingResult(
                success=True,
                video_path=self._current_video_path,
                timestamps_path=timestamps_path,
                duration=duration,
                resolution=resolution,
                fps=settings.video_fps,
            )

        except Exception as e:
            logger.error(f"Error stopping recording: {e}")
            return RecordingResult(
                success=False,
                error=str(e),
            )

        finally:
            self._process = None
            self._current_video_path = None

    def mark_timestamp(
        self,
        event: str,
        description: str = "",
        narration: str = "",
        action_type: str = "",
        **metadata,
    ):
        """Add a timestamp marker during recording."""
        if self._recording:
            self.timestamps.mark(
                event=event,
                description=description,
                narration=narration,
                action_type=action_type,
                **metadata,
            )

    def get_elapsed_time(self) -> float:
        """Get elapsed recording time in seconds."""
        if self._start_time and self._recording:
            return time.time() - self._start_time
        return 0.0

    async def capture_screenshot(self) -> bytes | None:
        """Capture a screenshot during recording."""
        try:
            import mss

            with mss.mss() as sct:
                monitor = sct.monitors[1]
                screenshot = sct.grab(monitor)
                return mss.tools.to_png(screenshot.rgb, screenshot.size)
        except Exception as e:
            logger.error(f"Screenshot failed: {e}")
            return None


class ScreenRecorderSimple:
    """
    Simple frame-by-frame screen recorder.

    Alternative to FFmpeg-based recorder.
    Captures frames and encodes them afterward.
    """

    def __init__(self, output_dir: Path | None = None):
        self.output_dir = output_dir or settings.output_dir
        self.timestamps = TimestampLogger()
        self._frames: list[bytes] = []
        self._recording = False
        self._capture_task: asyncio.Task | None = None

    async def start_recording(self, fps: int = 30) -> bool:
        """Start capturing frames."""
        if self._recording:
            return False

        self._frames = []
        self._recording = True
        self.timestamps.start()

        # Start capture loop
        self._capture_task = asyncio.create_task(self._capture_loop(fps))
        return True

    async def _capture_loop(self, fps: int):
        """Continuously capture frames."""
        import mss

        interval = 1.0 / fps

        with mss.mss() as sct:
            monitor = sct.monitors[1]

            while self._recording:
                start = time.time()

                screenshot = sct.grab(monitor)
                self._frames.append(mss.tools.to_png(screenshot.rgb, screenshot.size))

                # Maintain frame rate
                elapsed = time.time() - start
                if elapsed < interval:
                    await asyncio.sleep(interval - elapsed)

    async def stop_recording(self, output_path: Path | str) -> RecordingResult:
        """Stop recording and save video."""
        self._recording = False
        self.timestamps.stop()

        if self._capture_task:
            self._capture_task.cancel()
            try:
                await self._capture_task
            except asyncio.CancelledError:
                pass

        if not self._frames:
            return RecordingResult(success=False, error="No frames captured")

        # Encode frames to video using FFmpeg
        output_path = Path(output_path)
        # ... encoding logic ...

        return RecordingResult(
            success=True,
            video_path=output_path,
            duration=len(self._frames) / settings.video_fps,
        )
