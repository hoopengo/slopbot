"""
Content generation service for SlopBot
"""

import random
from datetime import datetime
from typing import List, Optional

from src.config import settings
from src.gemini_client import GeminiError, get_gemini_client
from src.models import PostContent, ShitpostResponse
from src.pinterest_scraper import PinterestScraperError, pinterest_scraper


class ContentGeneratorError(Exception):
    """Base exception for content generation errors"""

    pass


class ContentGenerator:
    """Service for generating complete post content"""

    def __init__(self):
        self.gemini_client = get_gemini_client()
        self.pinterest_scraper = pinterest_scraper
        self._recent_queries = []  # Store recent queries to avoid duplicates
        self._max_recent_queries = 100

    def _is_duplicate_query(self, query: str) -> bool:
        """Check if query was recently used"""
        return query.lower() in [q.lower() for q in self._recent_queries]

    def _add_recent_query(self, query: str):
        """Add query to recent queries list"""
        self._recent_queries.append(query)
        if len(self._recent_queries) > self._max_recent_queries:
            self._recent_queries.pop(0)

    async def _get_images_with_retry(
        self, queries: List[str], max_total: int
    ) -> List[str]:
        """
        Get images from Pinterest with retry logic

        Args:
            queries: List of search queries
            max_total: Maximum number of images to return

        Returns:
            List of image URLs
        """
        all_images = []
        print(f"Starting image search with queries: {queries}, max_total: {max_total}")

        for i, query in enumerate(queries):
            print(f"Processing query {i + 1}/{len(queries)}: '{query}'")

            # Skip duplicate queries
            if self._is_duplicate_query(query):
                print(f"Skipping duplicate query: '{query}'")
                continue

            try:
                # Try to get 1-2 images per query
                images_per_query = min(2, max_total - len(all_images))
                print(f"Searching for {images_per_query} images for query: '{query}'")

                images = await self.pinterest_scraper.search_images(
                    query, images_per_query
                )

                print(f"Got {len(images)} images for query '{query}': {images}")

                if images:
                    all_images.extend(images)
                    self._add_recent_query(query)
                    print(f"Added images. Total so far: {len(all_images)}")

                # If we have enough images, stop
                if len(all_images) >= max_total:
                    print(f"Reached max images ({max_total}), stopping search")
                    break

            except PinterestScraperError as e:
                # Log error but continue with other queries
                print(f"Failed to get images for query '{query}': {e}")
                continue
            except Exception as e:
                # Catch any unexpected errors
                print(
                    f"Unexpected error getting images for query '{query}': {type(e).__name__}: {e}"
                )
                continue

        print(f"Image search complete. Found {len(all_images)} images total")
        # Shuffle and limit results
        random.shuffle(all_images)
        return all_images[:max_total]

    async def _compose_final_text(self, response: ShitpostResponse) -> str:
        """
        Compose the final text with emojis

        Args:
            response: Response from Gemini

        Returns:
            Final text with emojis
        """
        base_text = response.text

        # Add random emojis at the end
        if response.emojis:
            # Select 2-3 random emojis
            emoji_count = min(len(response.emojis), random.randint(2, 3))
            selected_emojis = random.sample(response.emojis, emoji_count)
            emoji_str = " ".join(selected_emojis)
            final_text = f"{base_text} {emoji_str}"
        else:
            final_text = base_text

        return final_text

    async def generate_post(self) -> Optional[PostContent]:
        """
        Generate complete post content

        Returns:
            PostContent with text and image URLs, or None if generation fails
        """
        try:
            # Step 1: Generate base content with Gemini
            print("Generating content with Gemini...")
            response = await self.gemini_client.generate_shitpost()
            print(f"Got response from Gemini: {response}")

            # Step 2: Get images from Pinterest (in parallel for different queries)
            print(f"Searching for images with queries: {response.image_queries}")
            image_urls = await self._get_images_with_retry(
                response.image_queries, settings.max_images_per_post
            )

            if not image_urls:
                print("Warning: No images found, will post text only")
            else:
                print(f"Successfully found {len(image_urls)} images")

            # Step 3: Compose final text
            final_text = await self._compose_final_text(response)

            # Step 4: Create and return post content
            post_content = PostContent(
                text=final_text, image_urls=image_urls, generated_at=datetime.now()
            )

            print(f"Generated post: '{final_text}' with {len(image_urls)} images")
            return post_content

        except GeminiError as e:
            print(f"Gemini API error: {e}")
            return None
        except PinterestScraperError as e:
            print(f"Pinterest scraping error: {e}")
            return None
        except Exception as e:
            print(f"Unexpected error in content generation: {e}")
            return None

    async def generate_post_with_fallback(self) -> Optional[PostContent]:
        """
        Generate post with fallback strategies

        Returns:
            PostContent or None if all strategies fail
        """
        # Try normal generation first
        post = await self.generate_post()
        if post:
            return post

        # Fallback 1: Try with fewer images
        print("Trying fallback: fewer images")
        try:
            response = await self.gemini_client.generate_shitpost()
            image_urls = await self._get_images_with_retry(response.image_queries, 1)

            if image_urls:
                final_text = await self._compose_final_text(response)
                return PostContent(
                    text=final_text, image_urls=image_urls, generated_at=datetime.now()
                )
        except Exception as e:
            print(f"Fallback 1 failed: {e}")

        # Fallback 2: Text only post
        print("Trying fallback: text only")
        try:
            response = await self.gemini_client.generate_shitpost()
            final_text = await self._compose_final_text(response)
            return PostContent(
                text=final_text, image_urls=[], generated_at=datetime.now()
            )
        except Exception as e:
            print(f"Fallback 2 failed: {e}")

        # Fallback 3: Predefined content
        print("Using fallback: predefined content")
        fallback_texts = [
            "cosmic potatoes. 🌙🚀",
            "quantum bananas. ⚡🍌",
            "digital frogs. 💻🐸",
            "neon clouds. 🌈☁️",
            "robot dreams. 🤖💭",
        ]

        fallback_text = random.choice(fallback_texts)
        return PostContent(
            text=fallback_text, image_urls=[], generated_at=datetime.now()
        )

    async def test_generation(self) -> bool:
        """Test the content generation pipeline"""
        try:
            post = await self.generate_post_with_fallback()
            return post is not None
        except Exception:
            return False

    def get_recent_queries(self) -> List[str]:
        """Get list of recent queries for debugging"""
        return self._recent_queries.copy()

    def clear_recent_queries(self):
        """Clear the recent queries list"""
        self._recent_queries.clear()


# Global content generator instance
content_generator: Optional[ContentGenerator] = None


def get_content_generator() -> ContentGenerator:
    """Get or create the global content generator"""
    global content_generator
    if content_generator is None:
        content_generator = ContentGenerator()
    return content_generator
