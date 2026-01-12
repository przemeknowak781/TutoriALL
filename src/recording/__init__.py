"""Recording module - screen capture and video encoding."""

from .screen_recorder import ScreenRecorder, RecordingResult
from .timestamp_logger import TimestampLogger, TimestampEntry

__all__ = ["ScreenRecorder", "RecordingResult", "TimestampLogger", "TimestampEntry"]
