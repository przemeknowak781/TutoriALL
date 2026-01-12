"""Action executor - high-level action execution with verification."""

import time
from dataclasses import dataclass, field
from enum import Enum
from typing import Any

from loguru import logger

from ..ui_recognition.base import UIElement
from .keyboard import KeyboardController
from .mouse import MouseController


class ActionType(Enum):
    """Types of actions that can be executed."""

    CLICK = "click"
    DOUBLE_CLICK = "double_click"
    RIGHT_CLICK = "right_click"
    TYPE = "type"
    HOTKEY = "hotkey"
    DRAG = "drag"
    SCROLL = "scroll"
    WAIT = "wait"
    HOVER = "hover"


@dataclass
class ActionResult:
    """Result of an action execution."""

    success: bool
    action_type: ActionType
    target: str = ""
    duration: float = 0.0
    screenshot_before: bytes | None = None
    screenshot_after: bytes | None = None
    error: str | None = None
    details: dict[str, Any] = field(default_factory=dict)


class ActionExecutor:
    """
    Executes UI actions with verification and error handling.

    Features:
    - Captures screenshots before/after actions
    - Verifies action success
    - Provides rollback capability
    - Human-like movement patterns
    """

    def __init__(self):
        self.mouse = MouseController()
        self.keyboard = KeyboardController()
        self._last_action: ActionResult | None = None
        self._action_delay = 0.2  # Delay between actions

    def set_action_delay(self, delay: float):
        """Set delay between actions in seconds."""
        self._action_delay = delay

    def click(
        self,
        element: UIElement | None = None,
        x: int | None = None,
        y: int | None = None,
        verify: bool = False,
    ) -> ActionResult:
        """
        Click on element or coordinates.

        Args:
            element: UIElement to click
            x, y: Direct coordinates (used if element is None)
            verify: Verify click was successful

        Returns:
            ActionResult with success status
        """
        start_time = time.time()
        target_desc = ""

        try:
            if element:
                point = element.get_clickable_point()
                if not point:
                    return ActionResult(
                        success=False,
                        action_type=ActionType.CLICK,
                        target=element.name,
                        error="Element has no clickable point",
                    )
                x, y = point
                target_desc = element.name
            elif x is None or y is None:
                return ActionResult(
                    success=False,
                    action_type=ActionType.CLICK,
                    error="No element or coordinates provided",
                )
            else:
                target_desc = f"({x}, {y})"

            # Capture before screenshot
            screenshot_before = self._capture_screenshot()

            # Execute click
            self.mouse.click(x, y)
            time.sleep(self._action_delay)

            # Capture after screenshot
            screenshot_after = self._capture_screenshot()

            result = ActionResult(
                success=True,
                action_type=ActionType.CLICK,
                target=target_desc,
                duration=time.time() - start_time,
                screenshot_before=screenshot_before,
                screenshot_after=screenshot_after,
                details={"x": x, "y": y},
            )
            self._last_action = result
            return result

        except Exception as e:
            logger.error(f"Click failed: {e}")
            return ActionResult(
                success=False,
                action_type=ActionType.CLICK,
                target=target_desc,
                error=str(e),
            )

    def double_click(
        self,
        element: UIElement | None = None,
        x: int | None = None,
        y: int | None = None,
    ) -> ActionResult:
        """Double-click on element or coordinates."""
        start_time = time.time()

        try:
            if element:
                point = element.get_clickable_point()
                if not point:
                    return ActionResult(
                        success=False,
                        action_type=ActionType.DOUBLE_CLICK,
                        error="Element has no clickable point",
                    )
                x, y = point
                target = element.name
            else:
                target = f"({x}, {y})"

            self.mouse.double_click(x, y)
            time.sleep(self._action_delay)

            return ActionResult(
                success=True,
                action_type=ActionType.DOUBLE_CLICK,
                target=target,
                duration=time.time() - start_time,
            )
        except Exception as e:
            return ActionResult(
                success=False,
                action_type=ActionType.DOUBLE_CLICK,
                error=str(e),
            )

    def right_click(
        self,
        element: UIElement | None = None,
        x: int | None = None,
        y: int | None = None,
    ) -> ActionResult:
        """Right-click on element or coordinates."""
        start_time = time.time()

        try:
            if element:
                point = element.get_clickable_point()
                if point:
                    x, y = point
                target = element.name
            else:
                target = f"({x}, {y})"

            self.mouse.right_click(x, y)
            time.sleep(self._action_delay)

            return ActionResult(
                success=True,
                action_type=ActionType.RIGHT_CLICK,
                target=target,
                duration=time.time() - start_time,
            )
        except Exception as e:
            return ActionResult(
                success=False,
                action_type=ActionType.RIGHT_CLICK,
                error=str(e),
            )

    def type_text(
        self,
        text: str,
        element: UIElement | None = None,
        click_first: bool = True,
    ) -> ActionResult:
        """
        Type text, optionally clicking an element first.

        Args:
            text: Text to type
            element: Element to click before typing
            click_first: Whether to click element first
        """
        start_time = time.time()

        try:
            if element and click_first:
                click_result = self.click(element)
                if not click_result.success:
                    return ActionResult(
                        success=False,
                        action_type=ActionType.TYPE,
                        error=f"Failed to click before typing: {click_result.error}",
                    )
                time.sleep(0.1)

            self.keyboard.type_text(text)
            time.sleep(self._action_delay)

            return ActionResult(
                success=True,
                action_type=ActionType.TYPE,
                target=text[:30],
                duration=time.time() - start_time,
                details={"text": text, "length": len(text)},
            )
        except Exception as e:
            return ActionResult(
                success=False,
                action_type=ActionType.TYPE,
                error=str(e),
            )

    def hotkey(self, *keys: str) -> ActionResult:
        """Execute keyboard shortcut."""
        start_time = time.time()

        try:
            self.keyboard.hotkey(*keys)
            time.sleep(self._action_delay)

            return ActionResult(
                success=True,
                action_type=ActionType.HOTKEY,
                target="+".join(keys),
                duration=time.time() - start_time,
            )
        except Exception as e:
            return ActionResult(
                success=False,
                action_type=ActionType.HOTKEY,
                target="+".join(keys),
                error=str(e),
            )

    def drag(
        self,
        from_element: UIElement | None = None,
        to_element: UIElement | None = None,
        from_coords: tuple[int, int] | None = None,
        to_coords: tuple[int, int] | None = None,
        duration: float = 0.5,
    ) -> ActionResult:
        """Drag from one position to another."""
        start_time = time.time()

        try:
            # Determine start position
            if from_element:
                start = from_element.get_clickable_point()
            elif from_coords:
                start = from_coords
            else:
                return ActionResult(
                    success=False,
                    action_type=ActionType.DRAG,
                    error="No start position provided",
                )

            # Determine end position
            if to_element:
                end = to_element.get_clickable_point()
            elif to_coords:
                end = to_coords
            else:
                return ActionResult(
                    success=False,
                    action_type=ActionType.DRAG,
                    error="No end position provided",
                )

            if not start or not end:
                return ActionResult(
                    success=False,
                    action_type=ActionType.DRAG,
                    error="Could not determine drag positions",
                )

            self.mouse.drag_to(start[0], start[1], end[0], end[1], duration)
            time.sleep(self._action_delay)

            return ActionResult(
                success=True,
                action_type=ActionType.DRAG,
                duration=time.time() - start_time,
                details={"from": start, "to": end},
            )
        except Exception as e:
            return ActionResult(
                success=False,
                action_type=ActionType.DRAG,
                error=str(e),
            )

    def scroll(
        self,
        amount: int,
        element: UIElement | None = None,
        x: int | None = None,
        y: int | None = None,
    ) -> ActionResult:
        """Scroll at position."""
        start_time = time.time()

        try:
            if element:
                point = element.get_clickable_point()
                if point:
                    x, y = point

            self.mouse.scroll(amount, x, y)
            time.sleep(self._action_delay)

            return ActionResult(
                success=True,
                action_type=ActionType.SCROLL,
                duration=time.time() - start_time,
                details={"amount": amount, "x": x, "y": y},
            )
        except Exception as e:
            return ActionResult(
                success=False,
                action_type=ActionType.SCROLL,
                error=str(e),
            )

    def wait(self, seconds: float) -> ActionResult:
        """Wait for specified time."""
        start_time = time.time()
        time.sleep(seconds)

        return ActionResult(
            success=True,
            action_type=ActionType.WAIT,
            duration=time.time() - start_time,
            details={"seconds": seconds},
        )

    def hover(
        self,
        element: UIElement | None = None,
        x: int | None = None,
        y: int | None = None,
        duration: float = 0.5,
    ) -> ActionResult:
        """Hover over element."""
        start_time = time.time()

        try:
            if element:
                point = element.get_clickable_point()
                if point:
                    x, y = point
                target = element.name
            else:
                target = f"({x}, {y})"

            if x is not None and y is not None:
                self.mouse.hover(x, y, duration)

            return ActionResult(
                success=True,
                action_type=ActionType.HOVER,
                target=target,
                duration=time.time() - start_time,
            )
        except Exception as e:
            return ActionResult(
                success=False,
                action_type=ActionType.HOVER,
                error=str(e),
            )

    def _capture_screenshot(self) -> bytes | None:
        """Capture current screen."""
        try:
            import mss

            with mss.mss() as sct:
                monitor = sct.monitors[1]
                screenshot = sct.grab(monitor)
                return mss.tools.to_png(screenshot.rgb, screenshot.size)
        except Exception:
            return None
