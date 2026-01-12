"""Claude API client wrapper."""

import base64
from typing import Any

from loguru import logger

from ..core.config import settings


class ClaudeClient:
    """
    Wrapper for Anthropic Claude API.

    Provides methods for:
    - Text generation
    - Vision analysis (screenshots)
    - Structured output parsing
    """

    def __init__(self, api_key: str | None = None):
        self.api_key = api_key or settings.anthropic_api_key
        self.model = settings.claude_model
        self._client = None
        self._async_client = None
        self._init_client()

    def _init_client(self):
        """Initialize Anthropic client."""
        if not self.api_key:
            logger.warning("No Anthropic API key configured")
            return

        try:
            from anthropic import Anthropic, AsyncAnthropic

            self._client = Anthropic(api_key=self.api_key)
            self._async_client = AsyncAnthropic(api_key=self.api_key)
            logger.info("Claude client initialized")
        except ImportError:
            logger.error("anthropic package not installed")
        except Exception as e:
            logger.error(f"Failed to initialize Claude client: {e}")

    @property
    def is_available(self) -> bool:
        """Check if client is available."""
        return self._async_client is not None

    async def generate(
        self,
        prompt: str,
        system: str = "",
        max_tokens: int = 4096,
        temperature: float = 0.7,
    ) -> str:
        """
        Generate text response.

        Args:
            prompt: User message
            system: System message
            max_tokens: Maximum tokens in response
            temperature: Sampling temperature

        Returns:
            Generated text
        """
        if not self._async_client:
            logger.error("Claude client not initialized")
            return ""

        try:
            messages = [{"role": "user", "content": prompt}]

            kwargs = {
                "model": self.model,
                "max_tokens": max_tokens,
                "messages": messages,
            }

            if system:
                kwargs["system"] = system

            response = await self._async_client.messages.create(**kwargs)
            return response.content[0].text

        except Exception as e:
            logger.error(f"Generation failed: {e}")
            return ""

    async def analyze_image(
        self,
        image: bytes,
        prompt: str,
        system: str = "",
        max_tokens: int = 4096,
    ) -> str:
        """
        Analyze an image with a prompt.

        Args:
            image: Image bytes (PNG or JPEG)
            prompt: Analysis prompt
            system: System message
            max_tokens: Maximum tokens in response

        Returns:
            Analysis text
        """
        if not self._async_client:
            logger.error("Claude client not initialized")
            return ""

        try:
            image_data = base64.b64encode(image).decode()

            messages = [{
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
                        "text": prompt,
                    },
                ],
            }]

            kwargs = {
                "model": self.model,
                "max_tokens": max_tokens,
                "messages": messages,
            }

            if system:
                kwargs["system"] = system

            response = await self._async_client.messages.create(**kwargs)
            return response.content[0].text

        except Exception as e:
            logger.error(f"Image analysis failed: {e}")
            return ""

    async def generate_json(
        self,
        prompt: str,
        system: str = "",
        max_tokens: int = 4096,
    ) -> dict[str, Any] | list[Any] | None:
        """
        Generate structured JSON response.

        Args:
            prompt: Prompt requesting JSON output
            system: System message
            max_tokens: Maximum tokens

        Returns:
            Parsed JSON or None
        """
        import json

        # Add JSON instruction to prompt
        json_prompt = f"{prompt}\n\nRespond with valid JSON only, no other text."

        response = await self.generate(json_prompt, system, max_tokens, temperature=0.3)

        if not response:
            return None

        # Try to extract JSON from response
        try:
            # Handle code blocks
            text = response.strip()
            if text.startswith("```"):
                lines = text.split("\n")
                text = "\n".join(lines[1:-1])

            return json.loads(text)
        except json.JSONDecodeError as e:
            logger.error(f"Failed to parse JSON response: {e}")
            logger.debug(f"Response was: {response[:500]}")
            return None

    async def chat(
        self,
        messages: list[dict[str, Any]],
        system: str = "",
        max_tokens: int = 4096,
    ) -> str:
        """
        Multi-turn conversation.

        Args:
            messages: List of message dicts with 'role' and 'content'
            system: System message
            max_tokens: Maximum tokens

        Returns:
            Assistant response
        """
        if not self._async_client:
            return ""

        try:
            kwargs = {
                "model": self.model,
                "max_tokens": max_tokens,
                "messages": messages,
            }

            if system:
                kwargs["system"] = system

            response = await self._async_client.messages.create(**kwargs)
            return response.content[0].text

        except Exception as e:
            logger.error(f"Chat failed: {e}")
            return ""
