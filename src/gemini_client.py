"""
Google Gemini Flash client for content generation
"""

import asyncio
import time
from typing import Optional

from google import genai
from google.genai import types as genai_types

from src.config import settings
from src.models import ShitpostResponse


class GeminiError(Exception):
    """Base exception for Gemini API errors"""

    pass


class GeminiRateLimitError(GeminiError):
    """Raised when rate limit is exceeded"""

    pass


class GeminiContentError(GeminiError):
    """Raised when content generation fails"""

    pass


class GeminiClient:
    """Client for Google Gemini Flash API using google-genai module"""

    def __init__(self, api_key: str):
        self.api_key = api_key
        self.client = genai.Client(api_key=api_key)
        self.request_count = 0
        self.last_request_time = 0
        self._rate_limit_lock = asyncio.Lock()

    async def _rate_limit(self):
        """Implement rate limiting"""
        async with self._rate_limit_lock:
            current_time = time.time()
            time_since_last_request = current_time - self.last_request_time

            # Calculate minimum time between requests (60 requests per minute = 1 per second)
            min_interval = 1.0

            if time_since_last_request < min_interval:
                await asyncio.sleep(min_interval - time_since_last_request)

            # Check if we've hit the rate limit
            if self.request_count >= settings.gemini_rate_limit_per_minute:
                # Wait until next minute
                current_minute = int(current_time // 60)
                next_minute = (current_minute + 1) * 60
                wait_time = next_minute - current_time
                if wait_time > 0:
                    await asyncio.sleep(wait_time)
                    self.request_count = 0

            self.last_request_time = time.time()
            self.request_count += 1

    def _create_generation_prompt(self) -> str:
        """Create the prompt for generating absurd content"""
        return f"""
You are to generate a completely absurd, drain-like, post-ironic shitpost. Follow these rules exactly.

### Output Requirements:
Respond **only** with a valid JSON object.  
Do **not** include any extra text, markdown, or explanations.

### JSON Structure:
{{
    "text": "absurd phrase ending with dot",
    "image_queries": ["random query 1", "random query 2", "random query 3"],
    "emojis": ["😀", "🚀", "🌙"]
}}

### Rules:

1. **Text**
   - Must be a nonsense phrase between `{settings.min_words_in_text}` and `{settings.max_words_in_text}` words.
   - Must end with a single period (`.`).
   - The text must feel **drain-like**, **post-ironic**, and **emotionally hollow** — something between surreal digital poetry and absurd meme culture.
   - It should make no logical sense but feel “aesthetic” or “vibe-heavy”.
   - Example *vibe* (do not reuse): eerie minimalism, vague sadness, hyperpop absurdity, low-effort existentialism.

2. **Image Queries**
   - Include **1–3** random search queries.
   - Each must sound **weird, aesthetic, and nonsensical** — as if pulled from surreal Pinterest boards or vaporwave TikTok.
   - Must match the **drain/post-irony** aesthetic (e.g. trash beauty, surreal loneliness, broken digital culture, liminal spaces).
   - Each query must be completely unrelated to the others.

3. **Emojis**
   - Include `{settings.min_emojis}`–`{settings.max_emojis}` random emojis.
   - Prefer emojis that add to absurdity or emotional emptiness (e.g. 😶, 🧍, 🌪️, 💿, 🫧, 🪩).
   - Avoid repeating the same emoji unless it happens naturally.

4. **Formatting**
   - Output must be **valid JSON**.
   - No extra text, no comments, no code fences, no markdown.
   - No trailing commas or invalid characters.

### Style Goal
Output should feel like a **weird digital dream** — meaningless yet emotionally charged, minimal yet chaotic.  
Think “AI-core drain art meets ironic depression meme.”

---
"""

    async def generate_shitpost(self) -> ShitpostResponse:
        """
        Generate absurd shitpost content

        Returns:
            ShitpostResponse with text, image queries, and emojis

        Raises:
            GeminiRateLimitError: If rate limit is exceeded
            GeminiContentError: If content generation fails
            GeminiError: For other API errors
        """
        await self._rate_limit()

        try:
            prompt = self._create_generation_prompt()

            # Use google-genai client
            print(f"Sending prompt to Gemini (length: {len(prompt)})")
            response = self.client.models.generate_content(
                model="gemini-2.5-flash",
                contents=prompt,
                config=genai_types.GenerateContentConfig(
                    temperature=1.0,  # Maximum randomness
                    top_p=0.95,
                    top_k=40,
                    response_mime_type="application/json",
                ),
            )

            print(f"Gemini response received. Has text: {bool(response.text)}")
            print(f"Response type: {type(response)}")
            if hasattr(response, "candidates"):
                print(f"Candidates: {response.candidates}")
            if hasattr(response, "prompt_feedback"):
                print(f"Prompt feedback: {response.prompt_feedback}")

            if not response.text:
                raise GeminiContentError("Empty response from Gemini")

            # Log the raw response for debugging
            print(f"Raw Gemini response: {response.text}")

            # Parse JSON response
            import json

            try:
                response_data = json.loads(response.text)
                print(f"Parsed JSON data type: {type(response_data)}")
                print(f"Parsed JSON data: {response_data}")
            except json.JSONDecodeError as e:
                raise GeminiContentError(f"Invalid JSON response: {e}")

            # Validate response is a dictionary, not a list
            if not isinstance(response_data, dict):
                raise GeminiContentError(
                    f"Expected JSON object, got {type(response_data).__name__}"
                )

            # Validate required fields exist
            required_fields = ["text", "image_queries", "emojis"]
            missing_fields = [
                field for field in required_fields if field not in response_data
            ]
            if missing_fields:
                raise GeminiContentError(
                    f"Missing required fields in response: {missing_fields}"
                )

            # Validate and create response object
            try:
                shitpost_response = ShitpostResponse(**response_data)
                print(f"Successfully created ShitpostResponse: {shitpost_response}")
            except Exception as e:
                raise GeminiContentError(f"Invalid response format: {e}")

            return shitpost_response

        except Exception as e:
            # Handle various exception types
            error_str = str(e).lower()
            if "rate limit" in error_str or "quota" in error_str:
                raise GeminiRateLimitError(f"Rate limit exceeded: {e}")
            elif "blocked" in error_str or "safety" in error_str:
                raise GeminiContentError(f"Content blocked: {e}")
            elif "json" in error_str or "parse" in error_str:
                raise GeminiContentError(f"Response parsing failed: {e}")
            else:
                raise GeminiError(f"Generation failed: {e}")

    async def test_connection(self) -> bool:
        """Test if the Gemini API is accessible"""
        try:
            response = self.client.models.generate_content(
                model="gemini-2.0-flash-001",
                contents="Respond with just 'OK'",
                config=genai_types.GenerateContentConfig(
                    temperature=0.1,
                    max_output_tokens=10,
                ),
            )
            return response.text.strip() == "OK"

        except Exception:
            return False


# Global client instance
gemini_client: Optional[GeminiClient] = None


def get_gemini_client() -> GeminiClient:
    """Get or create the global Gemini client"""
    global gemini_client
    if gemini_client is None:
        gemini_client = GeminiClient(settings.gemini_api_key)
    return gemini_client
