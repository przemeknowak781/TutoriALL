"""Windows UI Automation integration using pywinauto."""

import time
from typing import Any

from loguru import logger

from .base import BoundingBox, UIElement, UIElementType

# Mapping from pywinauto control types to our types
CONTROL_TYPE_MAP = {
    "Button": UIElementType.BUTTON,
    "CheckBox": UIElementType.CHECKBOX,
    "ComboBox": UIElementType.DROPDOWN,
    "Edit": UIElementType.TEXT_FIELD,
    "ListItem": UIElementType.LIST_ITEM,
    "ListView": UIElementType.LIST,
    "Menu": UIElementType.MENU,
    "MenuBar": UIElementType.MENU,
    "MenuItem": UIElementType.MENU_ITEM,
    "Pane": UIElementType.PANEL,
    "RadioButton": UIElementType.RADIO,
    "TabControl": UIElementType.TAB,
    "TabItem": UIElementType.TAB,
    "Text": UIElementType.LABEL,
    "ToolBar": UIElementType.TOOLBAR,
    "Tree": UIElementType.TREE,
    "TreeItem": UIElementType.TREE_ITEM,
    "Window": UIElementType.WINDOW,
    "Dialog": UIElementType.DIALOG,
    "Image": UIElementType.IMAGE,
    "Hyperlink": UIElementType.LINK,
    "ScrollBar": UIElementType.SCROLLBAR,
    "Slider": UIElementType.SLIDER,
}


class WindowsUIAutomation:
    """Windows UI Automation wrapper using pywinauto."""

    def __init__(self):
        self._app = None
        self._pywinauto_available = False
        self._init_pywinauto()

    def _init_pywinauto(self):
        """Initialize pywinauto."""
        try:
            from pywinauto import Application
            self._Application = Application
            self._pywinauto_available = True
            logger.info("pywinauto initialized successfully")
        except ImportError:
            logger.warning("pywinauto not available - UI Automation disabled")

    def connect_to_application(self, title: str = "", process: int = 0) -> bool:
        """Connect to an existing application window."""
        if not self._pywinauto_available:
            return False

        try:
            if process:
                self._app = self._Application(backend="uia").connect(process=process)
            elif title:
                self._app = self._Application(backend="uia").connect(title_re=f".*{title}.*")
            else:
                return False

            logger.info(f"Connected to application: {title or process}")
            return True
        except Exception as e:
            logger.error(f"Failed to connect to application: {e}")
            return False

    def get_active_window(self) -> UIElement | None:
        """Get the currently active/focused window."""
        if not self._pywinauto_available:
            return None

        try:
            from pywinauto import Desktop
            desktop = Desktop(backend="uia")
            windows = desktop.windows()

            for win in windows:
                try:
                    if win.is_active():
                        return self._wrap_to_uielement(win)
                except Exception:
                    continue

            return None
        except Exception as e:
            logger.error(f"Failed to get active window: {e}")
            return None

    def find_window(self, title: str) -> UIElement | None:
        """Find a window by title."""
        if not self._pywinauto_available:
            return None

        try:
            from pywinauto import Desktop
            desktop = Desktop(backend="uia")
            windows = desktop.windows(title_re=f".*{title}.*")

            if windows:
                return self._wrap_to_uielement(windows[0])
            return None
        except Exception as e:
            logger.error(f"Failed to find window '{title}': {e}")
            return None

    def get_window_tree(self, window: UIElement, max_depth: int = 5) -> UIElement:
        """Build complete UI tree for a window."""
        if window.native_handle is None:
            return window

        self._build_tree(window, window.native_handle, depth=0, max_depth=max_depth)
        return window

    def _build_tree(self, parent: UIElement, handle: Any, depth: int, max_depth: int):
        """Recursively build UI element tree."""
        if depth >= max_depth:
            return

        try:
            children = handle.children()
            for child in children:
                try:
                    element = self._wrap_to_uielement(child)
                    element.parent = parent
                    parent.children.append(element)
                    self._build_tree(element, child, depth + 1, max_depth)
                except Exception:
                    continue
        except Exception as e:
            logger.debug(f"Error building tree at depth {depth}: {e}")

    def find_element(
        self,
        window: UIElement,
        name: str = "",
        control_type: str = "",
        automation_id: str = "",
    ) -> UIElement | None:
        """Find element within a window."""
        if window.native_handle is None:
            return None

        try:
            kwargs = {}
            if name:
                kwargs["title_re"] = f".*{name}.*"
            if control_type:
                kwargs["control_type"] = control_type
            if automation_id:
                kwargs["auto_id"] = automation_id

            found = window.native_handle.child_window(**kwargs)
            if found.exists():
                return self._wrap_to_uielement(found.wrapper_object())
            return None
        except Exception as e:
            logger.debug(f"Element not found: {e}")
            return None

    def find_elements(
        self,
        window: UIElement,
        name: str = "",
        control_type: str = "",
    ) -> list[UIElement]:
        """Find all matching elements within a window."""
        if window.native_handle is None:
            return []

        try:
            kwargs = {}
            if name:
                kwargs["title_re"] = f".*{name}.*"
            if control_type:
                kwargs["control_type"] = control_type

            found = window.native_handle.children(**kwargs)
            return [self._wrap_to_uielement(el) for el in found]
        except Exception as e:
            logger.debug(f"Elements search failed: {e}")
            return []

    def wait_for_element(
        self,
        window: UIElement,
        name: str = "",
        control_type: str = "",
        timeout: float = 10.0,
    ) -> UIElement | None:
        """Wait for an element to appear."""
        start = time.time()
        while time.time() - start < timeout:
            element = self.find_element(window, name, control_type)
            if element:
                return element
            time.sleep(0.2)
        return None

    def _wrap_to_uielement(self, pywin_element: Any) -> UIElement:
        """Convert pywinauto element to UIElement."""
        try:
            rect = pywin_element.rectangle()
            bounds = BoundingBox(
                x=rect.left,
                y=rect.top,
                width=rect.width(),
                height=rect.height(),
            )
        except Exception:
            bounds = None

        try:
            control_type = pywin_element.element_info.control_type
            element_type = CONTROL_TYPE_MAP.get(control_type, UIElementType.UNKNOWN)
        except Exception:
            element_type = UIElementType.UNKNOWN

        try:
            name = pywin_element.element_info.name or ""
        except Exception:
            name = ""

        try:
            # Try to get text content
            text = ""
            if hasattr(pywin_element, "texts"):
                texts = pywin_element.texts()
                text = " ".join(t for t in texts if t)
            elif hasattr(pywin_element, "window_text"):
                text = pywin_element.window_text() or ""
        except Exception:
            text = ""

        try:
            enabled = pywin_element.is_enabled()
        except Exception:
            enabled = True

        try:
            visible = pywin_element.is_visible()
        except Exception:
            visible = True

        return UIElement(
            name=name,
            element_type=element_type,
            text=text,
            bounds=bounds,
            enabled=enabled,
            visible=visible,
            detection_method="uia",
            confidence=1.0,
            native_handle=pywin_element,
        )

    def list_windows(self) -> list[dict[str, Any]]:
        """List all visible windows."""
        if not self._pywinauto_available:
            return []

        try:
            from pywinauto import Desktop
            desktop = Desktop(backend="uia")
            windows = desktop.windows()

            result = []
            for win in windows:
                try:
                    rect = win.rectangle()
                    result.append({
                        "title": win.window_text(),
                        "process_id": win.process_id(),
                        "bounds": {
                            "x": rect.left,
                            "y": rect.top,
                            "width": rect.width(),
                            "height": rect.height(),
                        },
                        "visible": win.is_visible(),
                    })
                except Exception:
                    continue
            return result
        except Exception as e:
            logger.error(f"Failed to list windows: {e}")
            return []
