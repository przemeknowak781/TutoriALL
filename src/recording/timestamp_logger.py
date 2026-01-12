"""Timestamp logging for tutorial narration."""

import json
import time
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any


@dataclass
class TimestampEntry:
    """A single timestamp entry."""

    time_seconds: float
    event: str
    description: str = ""
    narration: str = ""
    action_type: str = ""
    metadata: dict[str, Any] = field(default_factory=dict)

    @property
    def time_formatted(self) -> str:
        """Format time as HH:MM:SS.mmm"""
        hours = int(self.time_seconds // 3600)
        minutes = int((self.time_seconds % 3600) // 60)
        seconds = int(self.time_seconds % 60)
        millis = int((self.time_seconds % 1) * 1000)
        return f"{hours:02d}:{minutes:02d}:{seconds:02d}.{millis:03d}"

    @property
    def time_short(self) -> str:
        """Format time as MM:SS"""
        minutes = int(self.time_seconds // 60)
        seconds = int(self.time_seconds % 60)
        return f"{minutes:02d}:{seconds:02d}"

    def to_dict(self) -> dict[str, Any]:
        """Convert to dictionary."""
        return {
            "time": self.time_seconds,
            "time_formatted": self.time_formatted,
            "event": self.event,
            "description": self.description,
            "narration": self.narration,
            "action_type": self.action_type,
            "metadata": self.metadata,
        }


class TimestampLogger:
    """
    Manages timestamps during recording.

    Tracks events with precise timing for later narration generation.
    """

    def __init__(self):
        self.entries: list[TimestampEntry] = []
        self._start_time: float | None = None
        self._is_running = False

    def start(self):
        """Start the timestamp logger."""
        self._start_time = time.time()
        self._is_running = True
        self.entries = []

        # Add start marker
        self.mark("recording_start", "Recording started")

    def stop(self):
        """Stop the timestamp logger."""
        if self._is_running:
            self.mark("recording_end", "Recording ended")
            self._is_running = False

    def mark(
        self,
        event: str,
        description: str = "",
        narration: str = "",
        action_type: str = "",
        **metadata,
    ) -> TimestampEntry:
        """
        Mark a timestamp event.

        Args:
            event: Event identifier (e.g., 'click_button')
            description: Human-readable description
            narration: Suggested narration text
            action_type: Type of action (click, type, etc.)
            **metadata: Additional metadata

        Returns:
            The created TimestampEntry
        """
        if not self._is_running or self._start_time is None:
            # If not running, create entry with 0 time
            elapsed = 0.0
        else:
            elapsed = time.time() - self._start_time

        entry = TimestampEntry(
            time_seconds=elapsed,
            event=event,
            description=description,
            narration=narration,
            action_type=action_type,
            metadata=metadata,
        )
        self.entries.append(entry)
        return entry

    def get_elapsed(self) -> float:
        """Get elapsed time since start."""
        if self._start_time is None:
            return 0.0
        return time.time() - self._start_time

    def get_duration(self) -> float:
        """Get total duration from first to last entry."""
        if not self.entries:
            return 0.0
        return self.entries[-1].time_seconds - self.entries[0].time_seconds

    def to_json(self, indent: int = 2) -> str:
        """Export timestamps to JSON."""
        data = {
            "created_at": datetime.now().isoformat(),
            "duration": self.get_duration(),
            "entry_count": len(self.entries),
            "entries": [entry.to_dict() for entry in self.entries],
        }
        return json.dumps(data, indent=indent)

    def save(self, path: Path | str):
        """Save timestamps to JSON file."""
        path = Path(path)
        path.write_text(self.to_json(), encoding="utf-8")

    def load(self, path: Path | str):
        """Load timestamps from JSON file."""
        path = Path(path)
        data = json.loads(path.read_text(encoding="utf-8"))

        self.entries = []
        for entry_data in data.get("entries", []):
            self.entries.append(TimestampEntry(
                time_seconds=entry_data["time"],
                event=entry_data["event"],
                description=entry_data.get("description", ""),
                narration=entry_data.get("narration", ""),
                action_type=entry_data.get("action_type", ""),
                metadata=entry_data.get("metadata", {}),
            ))

    def generate_srt(self) -> str:
        """
        Generate SRT subtitle format for narration.

        Each entry with narration becomes a subtitle.
        """
        srt_lines = []
        index = 1

        for i, entry in enumerate(self.entries):
            if not entry.narration:
                continue

            # Determine end time (next entry or +3 seconds)
            if i + 1 < len(self.entries):
                end_time = self.entries[i + 1].time_seconds
            else:
                end_time = entry.time_seconds + 3.0

            # Format times for SRT
            start_srt = self._seconds_to_srt_time(entry.time_seconds)
            end_srt = self._seconds_to_srt_time(end_time)

            srt_lines.append(f"{index}")
            srt_lines.append(f"{start_srt} --> {end_srt}")
            srt_lines.append(entry.narration)
            srt_lines.append("")

            index += 1

        return "\n".join(srt_lines)

    @staticmethod
    def _seconds_to_srt_time(seconds: float) -> str:
        """Convert seconds to SRT time format (HH:MM:SS,mmm)."""
        hours = int(seconds // 3600)
        minutes = int((seconds % 3600) // 60)
        secs = int(seconds % 60)
        millis = int((seconds % 1) * 1000)
        return f"{hours:02d}:{minutes:02d}:{secs:02d},{millis:03d}"

    def __len__(self) -> int:
        return len(self.entries)

    def __iter__(self):
        return iter(self.entries)
