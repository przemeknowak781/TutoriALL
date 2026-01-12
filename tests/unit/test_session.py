"""Tests for TutorialSession."""

import pytest
from src.core.session import TutorialSession, SessionStatus, Step


def test_session_creation():
    """Test basic session creation."""
    session = TutorialSession(
        task="Test task",
        application="Notepad",
    )

    assert session.task == "Test task"
    assert session.application == "Notepad"
    assert session.status == SessionStatus.CREATED
    assert session.id is not None
    assert len(session.id) == 8


def test_session_timestamps():
    """Test timestamp management."""
    session = TutorialSession(task="Test", application="Test")

    session.add_timestamp("event_1", 5.5, "First event")
    session.add_timestamp("event_2", 10.0, "Second event")

    assert len(session.timestamps) == 2
    assert session.timestamps[0]["time"] == 5.5
    assert session.timestamps[0]["time_formatted"] == "00:00:05"
    assert session.timestamps[1]["time_formatted"] == "00:00:10"


def test_session_to_dict():
    """Test session serialization."""
    session = TutorialSession(task="Test", application="Notepad")
    data = session.to_dict()

    assert data["task"] == "Test"
    assert data["application"] == "Notepad"
    assert data["status"] == "created"
    assert "id" in data
    assert "created_at" in data


def test_step_creation():
    """Test Step dataclass."""
    step = Step(
        id="step_1",
        description="Click button",
        action_type="click",
        parameters={"text": "OK"},
    )

    assert step.id == "step_1"
    assert step.action_type == "click"
    assert step.executed is False
    assert step.success is None
