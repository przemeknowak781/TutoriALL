"""Mouse control with smooth, human-like movements."""

import math
import random
import time
from dataclasses import dataclass

from loguru import logger


@dataclass
class MousePosition:
    """Current mouse position."""

    x: int
    y: int


class MouseController:
    """
    Mouse controller with human-like movement patterns.
    Uses Bezier curves for smooth, natural mouse movements.
    """

    def __init__(self):
        self._pyautogui = None
        self._init_pyautogui()

    def _init_pyautogui(self):
        """Initialize pyautogui with safety settings."""
        try:
            import pyautogui

            # Safety settings
            pyautogui.FAILSAFE = True  # Move to corner to abort
            pyautogui.PAUSE = 0.02  # Small pause between actions

            self._pyautogui = pyautogui
            logger.info("pyautogui initialized")
        except ImportError:
            logger.warning("pyautogui not available")

    def get_position(self) -> MousePosition:
        """Get current mouse position."""
        if self._pyautogui:
            x, y = self._pyautogui.position()
            return MousePosition(x=x, y=y)
        return MousePosition(x=0, y=0)

    def move_to(
        self,
        x: int,
        y: int,
        duration: float = 0.3,
        smooth: bool = True,
    ):
        """
        Move mouse to position.

        Args:
            x, y: Target coordinates
            duration: Movement duration in seconds
            smooth: Use smooth Bezier curve movement
        """
        if not self._pyautogui:
            logger.warning("pyautogui not available, skipping move")
            return

        if smooth and duration > 0.1:
            self._smooth_move(x, y, duration)
        else:
            self._pyautogui.moveTo(x, y, duration=duration)

    def click(
        self,
        x: int | None = None,
        y: int | None = None,
        button: str = "left",
        clicks: int = 1,
        move_first: bool = True,
    ):
        """
        Click at position.

        Args:
            x, y: Click coordinates (current position if None)
            button: 'left', 'right', or 'middle'
            clicks: Number of clicks (2 for double-click)
            move_first: Move to position before clicking
        """
        if not self._pyautogui:
            logger.warning("pyautogui not available, skipping click")
            return

        if x is not None and y is not None:
            if move_first:
                self.move_to(x, y, duration=0.2)
            else:
                self._pyautogui.moveTo(x, y, duration=0)

        self._pyautogui.click(button=button, clicks=clicks)
        logger.debug(f"Clicked {button} x{clicks} at ({x}, {y})")

    def double_click(self, x: int | None = None, y: int | None = None):
        """Double-click at position."""
        self.click(x, y, clicks=2)

    def right_click(self, x: int | None = None, y: int | None = None):
        """Right-click at position."""
        self.click(x, y, button="right")

    def drag_to(
        self,
        start_x: int,
        start_y: int,
        end_x: int,
        end_y: int,
        duration: float = 0.5,
        button: str = "left",
    ):
        """
        Drag from one position to another.

        Args:
            start_x, start_y: Starting position
            end_x, end_y: Ending position
            duration: Drag duration
            button: Mouse button to hold
        """
        if not self._pyautogui:
            return

        self.move_to(start_x, start_y, duration=0.2)
        self._pyautogui.drag(
            end_x - start_x,
            end_y - start_y,
            duration=duration,
            button=button,
        )
        logger.debug(f"Dragged from ({start_x}, {start_y}) to ({end_x}, {end_y})")

    def scroll(self, amount: int, x: int | None = None, y: int | None = None):
        """
        Scroll at position.

        Args:
            amount: Positive = up, negative = down
            x, y: Scroll at this position (current if None)
        """
        if not self._pyautogui:
            return

        if x is not None and y is not None:
            self.move_to(x, y, duration=0.1)

        self._pyautogui.scroll(amount)
        logger.debug(f"Scrolled {amount} at ({x}, {y})")

    def hover(self, x: int, y: int, duration: float = 0.5):
        """Move to position and wait (hover)."""
        self.move_to(x, y, duration=0.2)
        time.sleep(duration)

    def _smooth_move(self, target_x: int, target_y: int, duration: float):
        """
        Move mouse smoothly using Bezier curve.
        Creates natural, human-like movement.
        """
        start = self.get_position()
        start_x, start_y = start.x, start.y

        # Calculate control points for Bezier curve
        distance = math.sqrt((target_x - start_x) ** 2 + (target_y - start_y) ** 2)

        # Add some randomness to control points
        offset_x = random.randint(-50, 50) * (distance / 500)
        offset_y = random.randint(-50, 50) * (distance / 500)

        cp1_x = start_x + (target_x - start_x) / 3 + offset_x
        cp1_y = start_y + (target_y - start_y) / 3 + offset_y
        cp2_x = start_x + 2 * (target_x - start_x) / 3 - offset_x
        cp2_y = start_y + 2 * (target_y - start_y) / 3 - offset_y

        # Move along Bezier curve
        steps = max(10, int(distance / 10))
        step_duration = duration / steps

        for i in range(steps + 1):
            t = i / steps

            # Cubic Bezier formula
            x = (
                (1 - t) ** 3 * start_x
                + 3 * (1 - t) ** 2 * t * cp1_x
                + 3 * (1 - t) * t ** 2 * cp2_x
                + t ** 3 * target_x
            )
            y = (
                (1 - t) ** 3 * start_y
                + 3 * (1 - t) ** 2 * t * cp1_y
                + 3 * (1 - t) * t ** 2 * cp2_y
                + t ** 3 * target_y
            )

            self._pyautogui.moveTo(int(x), int(y), duration=0)
            time.sleep(step_duration)

        # Ensure we end at exact target
        self._pyautogui.moveTo(target_x, target_y, duration=0)
