"""Tests for TimestampLogger."""

import pytest
import time
from src.recording.timestamp_logger import TimestampLogger, TimestampEntry


def test_timestamp_entry():
    """Test TimestampEntry formatting."""
    entry = TimestampEntry(
        time_seconds=65.5,
        event="test_event",
        description="Test description",
    )

    assert entry.time_formatted == "00:01:05.500"
    assert entry.time_short == "01:05"


def test_logger_basic_usage():
    """Test basic logger usage."""
    logger = TimestampLogger()

    logger.start()
    logger.mark("event_1", "First event")
    time.sleep(0.1)
    logger.mark("event_2", "Second event")
    logger.stop()

    assert len(logger.entries) >= 3  # start + 2 events + stop
    assert logger.entries[0].event == "recording_start"


def test_logger_json_export():
    """Test JSON export."""
    logger = TimestampLogger()

    logger.start()
    logger.mark("test", "Test event", narration="Narration text")
    logger.stop()

    json_output = logger.to_json()

    assert "entries" in json_output
    assert "test" in json_output
    assert "duration" in json_output


def test_srt_generation():
    """Test SRT subtitle generation."""
    logger = TimestampLogger()

    # Manually add entries with narration
    logger.entries = [
        TimestampEntry(
            time_seconds=0,
            event="start",
            narration="Welcome to the tutorial",
        ),
        TimestampEntry(
            time_seconds=5,
            event="step_1",
            narration="First step explanation",
        ),
    ]

    srt = logger.generate_srt()

    assert "00:00:00,000" in srt
    assert "Welcome to the tutorial" in srt
    assert "First step explanation" in srt
