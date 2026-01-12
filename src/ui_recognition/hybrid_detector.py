"""Hybrid UI detector combining multiple detection methods."""

from typing import Any

from loguru import logger
from PIL import Image

from .base import UIElement
from .vision_analyzer import VisionAnalyzer
from .windows_uia import WindowsUIAutomation


class HybridUIDetector:
    """
    Combines multiple UI detection methods with fallback chain:
    1. Windows UI Automation (fastest, most reliable for native apps)
    2. Claude Vision (fallback for complex/custom UIs)
    3. OCR (last resort for text-based identification)
    """

    def __init__(self, claude_client: Any = None):
        self.uia = WindowsUIAutomation()
        self.vision = VisionAnalyzer(claude_client)
        self._current_window: UIElement | None = None

    def set_claude_client(self, client: Any):
        """Set Claude client for vision analysis."""
        self.vision.set_client(client)

    def connect_to_application(self, title: str = "", process: int = 0) -> bool:
        """Connect to an application window."""
        return self.uia.connect_to_application(title=title, process=process)

    def get_active_window(self) -> UIElement | None:
        """Get the currently active window."""
        window = self.uia.get_active_window()
        if window:
            self._current_window = window
        return window

    def find_window(self, title: str) -> UIElement | None:
        """Find a window by title."""
        window = self.uia.find_window(title)
        if window:
            self._current_window = window
        return window

    def list_windows(self) -> list[dict[str, Any]]:
        """List all visible windows."""
        return self.uia.list_windows()

    async def find_element(
        self,
        description: str,
        window: UIElement | None = None,
        use_vision: bool = True,
        screenshot: Image.Image | bytes | None = None,
    ) -> UIElement | None:
        """
        Find a UI element using hybrid approach.

        Args:
            description: Natural language description of the element
            window: Window to search in (uses current if None)
            use_vision: Whether to use Vision AI as fallback
            screenshot: Screenshot for vision analysis (auto-captured if None)

        Returns:
            Found UIElement or None
        """
        target_window = window or self._current_window

        # Step 1: Try UIA first (fast path)
        if target_window:
            element = self._uia_search(target_window, description)
            if element:
                logger.debug(f"Found via UIA: {element.name}")
                return element

        # Step 2: Try Vision analysis
        if use_vision:
            logger.debug("UIA failed, trying vision analysis...")
            if screenshot is None:
                screenshot = self._capture_screenshot()

            if screenshot:
                element = await self.vision.find_element(screenshot, description)
                if element:
                    logger.debug(f"Found via Vision: {element.name}")
                    return element

        logger.warning(f"Element not found: {description}")
        return None

    async def analyze_screen(
        self,
        window: UIElement | None = None,
        screenshot: Image.Image | bytes | None = None,
    ) -> list[UIElement]:
        """
        Get all UI elements on screen.

        Combines UIA tree with Vision analysis for complete coverage.
        """
        elements = []
        target_window = window or self._current_window

        # Get UIA elements
        if target_window:
            self.uia.get_window_tree(target_window, max_depth=4)
            elements.extend(self._flatten_tree(target_window))

        # Supplement with Vision analysis for elements UIA might miss
        if screenshot is None:
            screenshot = self._capture_screenshot()

        if screenshot:
            vision_elements = await self.vision.analyze_screenshot(screenshot)

            # Add vision elements that don't overlap with UIA elements
            for ve in vision_elements:
                if not self._has_overlap(ve, elements):
                    elements.append(ve)

        return elements

    def find_element_uia(
        self,
        window: UIElement | None = None,
        name: str = "",
        control_type: str = "",
        automation_id: str = "",
    ) -> UIElement | None:
        """Direct UIA search - faster but less flexible."""
        target_window = window or self._current_window
        if not target_window:
            return None

        return self.uia.find_element(
            target_window,
            name=name,
            control_type=control_type,
            automation_id=automation_id,
        )

    def wait_for_element(
        self,
        name: str = "",
        control_type: str = "",
        timeout: float = 10.0,
        window: UIElement | None = None,
    ) -> UIElement | None:
        """Wait for element to appear (UIA only)."""
        target_window = window or self._current_window
        if not target_window:
            return None

        return self.uia.wait_for_element(
            target_window,
            name=name,
            control_type=control_type,
            timeout=timeout,
        )

    def _uia_search(self, window: UIElement, description: str) -> UIElement | None:
        """Search using UIA with natural language description parsing."""
        # Simple keyword extraction
        keywords = description.lower().split()

        # Try different search strategies
        strategies = [
            # Direct name search
            lambda: self.uia.find_element(window, name=description),
            # Keyword search in tree
            lambda: self._search_tree_by_keywords(window, keywords),
        ]

        for strategy in strategies:
            result = strategy()
            if result:
                return result

        return None

    def _search_tree_by_keywords(
        self,
        window: UIElement,
        keywords: list[str]
    ) -> UIElement | None:
        """Search UI tree for elements matching keywords."""
        # Build tree first
        self.uia.get_window_tree(window, max_depth=4)

        # Search for matching elements
        def score_element(element: UIElement) -> int:
            text = f"{element.name} {element.text}".lower()
            return sum(1 for kw in keywords if kw in text)

        best_match = None
        best_score = 0

        for element in self._flatten_tree(window):
            score = score_element(element)
            if score > best_score:
                best_score = score
                best_match = element

        return best_match if best_score > 0 else None

    def _flatten_tree(self, root: UIElement) -> list[UIElement]:
        """Flatten UI tree to list."""
        result = [root]
        for child in root.children:
            result.extend(self._flatten_tree(child))
        return result

    def _has_overlap(self, element: UIElement, existing: list[UIElement]) -> bool:
        """Check if element overlaps with any existing element."""
        if not element.bounds:
            return False

        for ex in existing:
            if not ex.bounds:
                continue

            # Check center point overlap
            cx, cy = element.bounds.center
            if ex.bounds.contains_point(cx, cy):
                return True

        return False

    def _capture_screenshot(self) -> bytes | None:
        """Capture current screen."""
        try:
            import mss

            with mss.mss() as sct:
                monitor = sct.monitors[1]  # Primary monitor
                screenshot = sct.grab(monitor)
                return mss.tools.to_png(screenshot.rgb, screenshot.size)
        except Exception as e:
            logger.error(f"Screenshot capture failed: {e}")
            return None
