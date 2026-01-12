"""Tutorial session management."""

import uuid
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from pathlib import Path
from typing import Any

from .config import settings


class SessionStatus(Enum):
    """Status of a tutorial session."""

    CREATED = "created"
    PLANNING = "planning"
    DISCOVERING = "discovering"
    RECORDING = "recording"
    GENERATING_SCRIPT = "generating_script"
    COMPLETED = "completed"
    FAILED = "failed"


@dataclass
class Step:
    """A single step in the tutorial."""

    id: str
    description: str
    action_type: str  # click, type, scroll, hotkey, etc.
    target: dict[str, Any] | None = None  # element locator
    parameters: dict[str, Any] = field(default_factory=dict)
    timestamp: float | None = None
    screenshot_before: Path | None = None
    screenshot_after: Path | None = None
    executed: bool = False
    success: bool | None = None
    error: str | None = None


@dataclass
class TutorialPlan:
    """Plan for executing a tutorial."""

    task: str
    application: str
    steps: list[Step] = field(default_factory=list)
    estimated_duration: float | None = None
    created_at: datetime = field(default_factory=datetime.now)


@dataclass
class TutorialSession:
    """Manages a single tutorial creation session."""

    id: str = field(default_factory=lambda: str(uuid.uuid4())[:8])
    task: str = ""
    application: str = ""
    status: SessionStatus = SessionStatus.CREATED
    plan: TutorialPlan | None = None
    output_dir: Path = field(default_factory=lambda: settings.output_dir)
    video_path: Path | None = None
    script_path: Path | None = None
    timestamps: list[dict[str, Any]] = field(default_factory=list)
    created_at: datetime = field(default_factory=datetime.now)
    error: str | None = None

    def __post_init__(self):
        """Initialize session directory."""
        self.session_dir = self.output_dir / f"session_{self.id}"
        self.session_dir.mkdir(parents=True, exist_ok=True)
        self.screenshots_dir = self.session_dir / "screenshots"
        self.screenshots_dir.mkdir(exist_ok=True)

    def add_timestamp(self, event: str, time_seconds: float, narration: str = ""):
        """Add a timestamp marker."""
        self.timestamps.append({
            "time": time_seconds,
            "time_formatted": self._format_time(time_seconds),
            "event": event,
            "narration": narration,
        })

    @staticmethod
    def _format_time(seconds: float) -> str:
        """Format seconds to HH:MM:SS."""
        hours = int(seconds // 3600)
        minutes = int((seconds % 3600) // 60)
        secs = int(seconds % 60)
        return f"{hours:02d}:{minutes:02d}:{secs:02d}"

    def to_dict(self) -> dict[str, Any]:
        """Serialize session to dictionary."""
        return {
            "id": self.id,
            "task": self.task,
            "application": self.application,
            "status": self.status.value,
            "video_path": str(self.video_path) if self.video_path else None,
            "script_path": str(self.script_path) if self.script_path else None,
            "timestamps": self.timestamps,
            "created_at": self.created_at.isoformat(),
            "error": self.error,
        }
