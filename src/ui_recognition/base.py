"""Base classes for UI element representation."""

from dataclasses import dataclass, field
from enum import Enum
from typing import Any


class UIElementType(Enum):
    """Types of UI elements."""

    BUTTON = "button"
    MENU = "menu"
    MENU_ITEM = "menu_item"
    TAB = "tab"
    TEXT_FIELD = "text_field"
    CHECKBOX = "checkbox"
    RADIO = "radio"
    DROPDOWN = "dropdown"
    LIST = "list"
    LIST_ITEM = "list_item"
    TREE = "tree"
    TREE_ITEM = "tree_item"
    TOOLBAR = "toolbar"
    PANEL = "panel"
    DIALOG = "dialog"
    WINDOW = "window"
    LABEL = "label"
    IMAGE = "image"
    LINK = "link"
    SCROLLBAR = "scrollbar"
    SLIDER = "slider"
    UNKNOWN = "unknown"


@dataclass
class BoundingBox:
    """Represents a rectangular area on screen."""

    x: int
    y: int
    width: int
    height: int

    @property
    def center(self) -> tuple[int, int]:
        """Get center point of bounding box."""
        return (self.x + self.width // 2, self.y + self.height // 2)

    @property
    def top_left(self) -> tuple[int, int]:
        """Get top-left corner."""
        return (self.x, self.y)

    @property
    def bottom_right(self) -> tuple[int, int]:
        """Get bottom-right corner."""
        return (self.x + self.width, self.y + self.height)

    def contains_point(self, x: int, y: int) -> bool:
        """Check if point is inside bounding box."""
        return self.x <= x <= self.x + self.width and self.y <= y <= self.y + self.height

    def to_dict(self) -> dict[str, int]:
        """Convert to dictionary."""
        return {"x": self.x, "y": self.y, "width": self.width, "height": self.height}


@dataclass
class UIElement:
    """Represents a UI element detected on screen."""

    # Identity
    name: str
    element_type: UIElementType
    text: str = ""

    # Location
    bounds: BoundingBox | None = None

    # Hierarchy
    parent: "UIElement | None" = None
    children: list["UIElement"] = field(default_factory=list)

    # Properties
    enabled: bool = True
    visible: bool = True
    focusable: bool = False
    focused: bool = False

    # Detection metadata
    detection_method: str = "unknown"  # uia, ocr, vision
    confidence: float = 1.0
    raw_data: dict[str, Any] = field(default_factory=dict)

    # Native handle (for pywinauto)
    native_handle: Any = None

    def __repr__(self) -> str:
        return f"UIElement(name='{self.name}', type={self.element_type.value}, text='{self.text[:20]}...')"

    def get_clickable_point(self) -> tuple[int, int] | None:
        """Get the best point to click on this element."""
        if self.bounds:
            return self.bounds.center
        return None

    def find_child(self, name: str = "", element_type: UIElementType | None = None) -> "UIElement | None":
        """Find a child element by name or type."""
        for child in self.children:
            if name and name.lower() in child.name.lower():
                return child
            if element_type and child.element_type == element_type:
                return child
            # Recursive search
            found = child.find_child(name, element_type)
            if found:
                return found
        return None

    def find_all(
        self,
        name: str = "",
        element_type: UIElementType | None = None,
        text: str = ""
    ) -> list["UIElement"]:
        """Find all matching child elements."""
        results = []
        for child in self.children:
            match = True
            if name and name.lower() not in child.name.lower():
                match = False
            if element_type and child.element_type != element_type:
                match = False
            if text and text.lower() not in child.text.lower():
                match = False
            if match:
                results.append(child)
            results.extend(child.find_all(name, element_type, text))
        return results

    def to_dict(self) -> dict[str, Any]:
        """Serialize to dictionary."""
        return {
            "name": self.name,
            "type": self.element_type.value,
            "text": self.text,
            "bounds": self.bounds.to_dict() if self.bounds else None,
            "enabled": self.enabled,
            "visible": self.visible,
            "detection_method": self.detection_method,
            "confidence": self.confidence,
            "children_count": len(self.children),
        }
