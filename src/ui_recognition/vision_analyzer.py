"""Claude Vision-based UI analysis."""

import base64
from io import BytesIO
from typing import Any

from loguru import logger
from PIL import Image

from .base import BoundingBox, UIElement, UIElementType


class VisionAnalyzer:
    """Analyzes screenshots using Claude Vision to identify UI elements."""

    # Prompt for UI analysis
    ANALYSIS_PROMPT = """Analyze this screenshot of a desktop application. Identify all visible UI elements.

For each element, provide:
1. name: A descriptive name for the element
2. type: One of: button, menu, menu_item, tab, text_field, checkbox, dropdown, toolbar, panel, label, dialog, window
3. text: Any visible text on the element
4. bounds: Approximate bounding box as {"x": int, "y": int, "width": int, "height": int} in pixels
5. confidence: How confident you are (0.0 to 1.0)

Focus on:
- Toolbar buttons and icons
- Menu items
- Tabs
- Input fields
- Important labels and text

Return a JSON array of elements. Example:
[
  {"name": "File Menu", "type": "menu", "text": "File", "bounds": {"x": 10, "y": 5, "width": 40, "height": 20}, "confidence": 0.95},
  {"name": "Save Button", "type": "button", "text": "Save", "bounds": {"x": 100, "y": 50, "width": 60, "height": 30}, "confidence": 0.9}
]

Return ONLY the JSON array, no other text."""

    ELEMENT_FINDER_PROMPT = """Look at this screenshot and find the UI element described as: "{description}"

If you find it:
1. Return its approximate location as a JSON object with:
   - found: true
   - name: element name
   - type: element type (button, menu, tab, text_field, etc.)
   - bounds: {{"x": int, "y": int, "width": int, "height": int}}
   - confidence: 0.0 to 1.0

If you cannot find it:
1. Return: {{"found": false, "reason": "explanation why not found"}}

Return ONLY the JSON object, no other text."""

    def __init__(self, claude_client: Any = None):
        self._client = claude_client
        self._initialized = claude_client is not None

    def set_client(self, client: Any):
        """Set the Claude client."""
        self._client = client
        self._initialized = True

    async def analyze_screenshot(self, screenshot: Image.Image | bytes) -> list[UIElement]:
        """Analyze a screenshot and return detected UI elements."""
        if not self._initialized:
            logger.warning("Vision analyzer not initialized - no Claude client")
            return []

        try:
            # Convert to base64
            image_data = self._image_to_base64(screenshot)

            response = await self._client.messages.create(
                model="claude-sonnet-4-20250514",
                max_tokens=4096,
                messages=[{
                    "role": "user",
                    "content": [
                        {
                            "type": "image",
                            "source": {
                                "type": "base64",
                                "media_type": "image/png",
                                "data": image_data,
                            },
                        },
                        {
                            "type": "text",
                            "text": self.ANALYSIS_PROMPT,
                        },
                    ],
                }],
            )

            # Parse response
            return self._parse_elements(response.content[0].text)

        except Exception as e:
            logger.error(f"Vision analysis failed: {e}")
            return []

    async def find_element(
        self,
        screenshot: Image.Image | bytes,
        description: str
    ) -> UIElement | None:
        """Find a specific element by description."""
        if not self._initialized:
            logger.warning("Vision analyzer not initialized")
            return None

        try:
            image_data = self._image_to_base64(screenshot)

            response = await self._client.messages.create(
                model="claude-sonnet-4-20250514",
                max_tokens=1024,
                messages=[{
                    "role": "user",
                    "content": [
                        {
                            "type": "image",
                            "source": {
                                "type": "base64",
                                "media_type": "image/png",
                                "data": image_data,
                            },
                        },
                        {
                            "type": "text",
                            "text": self.ELEMENT_FINDER_PROMPT.format(description=description),
                        },
                    ],
                }],
            )

            return self._parse_single_element(response.content[0].text)

        except Exception as e:
            logger.error(f"Element finding failed: {e}")
            return None

    def _image_to_base64(self, image: Image.Image | bytes) -> str:
        """Convert image to base64 string."""
        if isinstance(image, bytes):
            return base64.b64encode(image).decode()

        buffer = BytesIO()
        image.save(buffer, format="PNG")
        return base64.b64encode(buffer.getvalue()).decode()

    def _parse_elements(self, response_text: str) -> list[UIElement]:
        """Parse Claude's response into UIElement list."""
        import json

        try:
            # Try to extract JSON from response
            text = response_text.strip()
            if text.startswith("```"):
                # Remove code block markers
                lines = text.split("\n")
                text = "\n".join(lines[1:-1])

            elements_data = json.loads(text)
            elements = []

            for data in elements_data:
                element = self._data_to_element(data)
                if element:
                    elements.append(element)

            return elements

        except json.JSONDecodeError as e:
            logger.error(f"Failed to parse vision response: {e}")
            return []

    def _parse_single_element(self, response_text: str) -> UIElement | None:
        """Parse single element finding response."""
        import json

        try:
            text = response_text.strip()
            if text.startswith("```"):
                lines = text.split("\n")
                text = "\n".join(lines[1:-1])

            data = json.loads(text)

            if not data.get("found", False):
                logger.debug(f"Element not found: {data.get('reason', 'unknown')}")
                return None

            return self._data_to_element(data)

        except json.JSONDecodeError as e:
            logger.error(f"Failed to parse element response: {e}")
            return None

    def _data_to_element(self, data: dict) -> UIElement | None:
        """Convert parsed data to UIElement."""
        try:
            bounds_data = data.get("bounds", {})
            bounds = BoundingBox(
                x=bounds_data.get("x", 0),
                y=bounds_data.get("y", 0),
                width=bounds_data.get("width", 0),
                height=bounds_data.get("height", 0),
            ) if bounds_data else None

            type_str = data.get("type", "unknown").upper()
            try:
                element_type = UIElementType[type_str]
            except KeyError:
                element_type = UIElementType.UNKNOWN

            return UIElement(
                name=data.get("name", "Unknown"),
                element_type=element_type,
                text=data.get("text", ""),
                bounds=bounds,
                detection_method="vision",
                confidence=data.get("confidence", 0.8),
            )

        except Exception as e:
            logger.debug(f"Failed to convert data to element: {e}")
            return None
