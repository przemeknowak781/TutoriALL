"""Keyboard control for typing and hotkeys."""

import time
from dataclasses import dataclass

from loguru import logger


@dataclass
class KeyCombo:
    """Represents a key combination."""

    keys: list[str]
    description: str = ""


# Common keyboard shortcuts
SHORTCUTS = {
    "save": KeyCombo(["ctrl", "s"], "Save"),
    "copy": KeyCombo(["ctrl", "c"], "Copy"),
    "paste": KeyCombo(["ctrl", "v"], "Paste"),
    "cut": KeyCombo(["ctrl", "x"], "Cut"),
    "undo": KeyCombo(["ctrl", "z"], "Undo"),
    "redo": KeyCombo(["ctrl", "y"], "Redo"),
    "select_all": KeyCombo(["ctrl", "a"], "Select All"),
    "find": KeyCombo(["ctrl", "f"], "Find"),
    "new": KeyCombo(["ctrl", "n"], "New"),
    "open": KeyCombo(["ctrl", "o"], "Open"),
    "close": KeyCombo(["ctrl", "w"], "Close"),
    "quit": KeyCombo(["alt", "f4"], "Quit"),
    "tab_next": KeyCombo(["ctrl", "tab"], "Next Tab"),
    "tab_prev": KeyCombo(["ctrl", "shift", "tab"], "Previous Tab"),
}


class KeyboardController:
    """Keyboard controller for typing and hotkeys."""

    def __init__(self):
        self._pyautogui = None
        self._pynput_keyboard = None
        self._init_libraries()

    def _init_libraries(self):
        """Initialize keyboard libraries."""
        try:
            import pyautogui
            self._pyautogui = pyautogui
            logger.info("pyautogui keyboard initialized")
        except ImportError:
            logger.warning("pyautogui not available for keyboard")

        try:
            from pynput.keyboard import Controller, Key
            self._pynput_keyboard = Controller()
            self._pynput_key = Key
            logger.info("pynput keyboard initialized")
        except ImportError:
            logger.warning("pynput not available for keyboard")

    def type_text(
        self,
        text: str,
        interval: float = 0.02,
        human_like: bool = True,
    ):
        """
        Type text character by character.

        Args:
            text: Text to type
            interval: Base delay between characters
            human_like: Add random variation to typing speed
        """
        if not self._pyautogui:
            logger.warning("pyautogui not available, skipping type")
            return

        if human_like:
            import random
            for char in text:
                self._pyautogui.write(char, interval=0)
                # Add human-like variation
                delay = interval * random.uniform(0.5, 1.5)
                time.sleep(delay)
        else:
            self._pyautogui.write(text, interval=interval)

        logger.debug(f"Typed: {text[:30]}{'...' if len(text) > 30 else ''}")

    def press_key(self, key: str):
        """Press and release a single key."""
        if not self._pyautogui:
            return

        self._pyautogui.press(key)
        logger.debug(f"Pressed: {key}")

    def hotkey(self, *keys: str):
        """
        Press a key combination.

        Args:
            keys: Keys to press together (e.g., 'ctrl', 's')
        """
        if not self._pyautogui:
            return

        self._pyautogui.hotkey(*keys)
        logger.debug(f"Hotkey: {'+'.join(keys)}")

    def shortcut(self, name: str) -> bool:
        """
        Execute a named shortcut.

        Args:
            name: Shortcut name (e.g., 'save', 'copy')

        Returns:
            True if shortcut was executed
        """
        combo = SHORTCUTS.get(name.lower())
        if combo:
            self.hotkey(*combo.keys)
            logger.debug(f"Executed shortcut: {name} ({combo.description})")
            return True

        logger.warning(f"Unknown shortcut: {name}")
        return False

    def hold_key(self, key: str):
        """Hold a key down (don't release)."""
        if self._pynput_keyboard:
            # Use pynput for key holding
            try:
                k = getattr(self._pynput_key, key, key)
                self._pynput_keyboard.press(k)
                logger.debug(f"Holding: {key}")
            except Exception as e:
                logger.error(f"Failed to hold key: {e}")
        elif self._pyautogui:
            self._pyautogui.keyDown(key)

    def release_key(self, key: str):
        """Release a held key."""
        if self._pynput_keyboard:
            try:
                k = getattr(self._pynput_key, key, key)
                self._pynput_keyboard.release(k)
                logger.debug(f"Released: {key}")
            except Exception as e:
                logger.error(f"Failed to release key: {e}")
        elif self._pyautogui:
            self._pyautogui.keyUp(key)

    def enter(self):
        """Press Enter key."""
        self.press_key("enter")

    def escape(self):
        """Press Escape key."""
        self.press_key("escape")

    def tab(self):
        """Press Tab key."""
        self.press_key("tab")

    def backspace(self, count: int = 1):
        """Press Backspace key."""
        for _ in range(count):
            self.press_key("backspace")
            time.sleep(0.05)

    def delete(self, count: int = 1):
        """Press Delete key."""
        for _ in range(count):
            self.press_key("delete")
            time.sleep(0.05)

    def arrow(self, direction: str, count: int = 1):
        """
        Press arrow key.

        Args:
            direction: 'up', 'down', 'left', 'right'
            count: Number of times to press
        """
        key = direction.lower()
        if key not in ("up", "down", "left", "right"):
            logger.warning(f"Invalid arrow direction: {direction}")
            return

        for _ in range(count):
            self.press_key(key)
            time.sleep(0.05)

    def function_key(self, number: int):
        """Press function key (F1-F12)."""
        if 1 <= number <= 12:
            self.press_key(f"f{number}")
        else:
            logger.warning(f"Invalid function key: F{number}")
