"""UI Recognition module - detecting and interacting with UI elements."""

from .base import UIElement, UIElementType, BoundingBox
from .hybrid_detector import HybridUIDetector

__all__ = ["UIElement", "UIElementType", "BoundingBox", "HybridUIDetector"]
