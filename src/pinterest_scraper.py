"""
Pinterest web scraper using pinscrape library

This module provides a simplified interface to Pinterest scraping using the pinscrape library.
"""

import asyncio
from typing import List, Optional

from pinscrape import Pinterest


class PinterestScraperError(Exception):
    """Base exception for Pinterest scraper errors"""

    pass


class PinterestRateLimitError(PinterestScraperError):
    """Raised when rate limit is exceeded"""

    pass


class PinterestNotFoundError(PinterestScraperError):
    """Raised when no images are found"""

    pass


class PinterestSessionError(PinterestScraperError):
    """Raised when session error occurs"""

    pass


class PinterestParseError(PinterestScraperError):
    """Raised when parsing error occurs"""

    pass


class PinterestScraper:
    """
    Pinterest scraper class using pinscrape library

    This class provides a simple interface to search for images on Pinterest.
    """

    def __init__(self, proxies: Optional[dict] = None, sleep_time: int = 2):
        """
        Initialize the scraper

        Args:
            proxies: Proxy configuration
            sleep_time: Sleep time between requests
        """
        self.proxies = proxies or {}
        self.sleep_time = sleep_time
        self._pinterest_client = None
        self.request_count = 0
        self.last_request_time = 0

    def _get_client(self) -> Pinterest:
        """Get or create Pinterest client"""
        if self._pinterest_client is None:
            self._pinterest_client = Pinterest(
                proxies=self.proxies, sleep_time=self.sleep_time
            )
        return self._pinterest_client

    async def _get_session(self):
        """Get session for backward compatibility"""
        # This method is kept for backward compatibility but not used internally
        return self._get_client()

    async def _rate_limit(self):
        """Apply rate limiting for backward compatibility"""
        # pinscrape handles rate limiting internally
        await asyncio.sleep(self.sleep_time)

    async def search_images(self, query: str, count: int = 1) -> List[str]:
        """
        Search for images on Pinterest and return URLs

        Args:
            query: Search query
            count: Number of images to return

        Returns:
            List of image URLs

        Raises:
            PinterestScraperError: If scraping fails
            PinterestRateLimitError: If rate limit is exceeded
            PinterestNotFoundError: If no images found
        """
        try:
            print(f"Pinterest: Starting search for query='{query}', count={count}")
            await self._rate_limit()
            client = self._get_client()

            # Search for images
            print(f"Pinterest: Calling client.search()...")
            image_urls = client.search(query, count)
            print(
                f"Pinterest: client.search() returned: {type(image_urls)} - {image_urls}"
            )

            # Update request tracking
            self.request_count += 1
            import time

            self.last_request_time = time.time()

            # Check if we got valid results
            if not image_urls:
                print(f"Pinterest: No images found for query: {query}")
                raise PinterestNotFoundError(f"No images found for query: {query}")

            # Ensure we have a list
            if not isinstance(image_urls, list):
                print(f"Pinterest: Unexpected response type: {type(image_urls)}")
                if isinstance(image_urls, str):
                    # If it's a single string, convert to list
                    image_urls = [image_urls]
                else:
                    # Try to convert to list if possible
                    try:
                        image_urls = list(image_urls)
                    except Exception as e:
                        print(f"Pinterest: Could not convert response to list: {e}")
                        raise PinterestNotFoundError(
                            f"Invalid response format for query: {query}"
                        )

            # Filter out empty or invalid URLs
            valid_urls = [
                url
                for url in image_urls
                if url
                and isinstance(url, str)
                and url.startswith(("http://", "https://"))
            ]
            print(
                f"Pinterest: Valid URLs after filtering: {len(valid_urls)}/{len(image_urls)} - {valid_urls}"
            )

            if not valid_urls:
                print(f"Pinterest: No valid URLs found for query: {query}")
                raise PinterestNotFoundError(
                    f"No valid image URLs found for query: {query}"
                )

            return valid_urls[:count]  # Ensure we don't return more than requested

        except PinterestScraperError:
            # Re-raise our custom exceptions
            raise
        except Exception as e:
            print(f"Pinterest: Unexpected error: {type(e).__name__}: {e}")
            if "rate limit" in str(e).lower():
                raise PinterestRateLimitError(f"Rate limit exceeded: {e}")
            elif "not found" in str(e).lower() or "no images" in str(e).lower():
                raise PinterestNotFoundError(f"No images found: {e}")
            else:
                raise PinterestScraperError(f"Failed to search images: {e}")

    async def get_random_image(self, query: str) -> Optional[str]:
        """Get a single random image for a query"""
        try:
            images = await self.search_images(query, 1)
            return images[0] if images else None
        except Exception:
            return None

    async def close(self):
        """Close the scraper and cleanup resources"""
        # pinscrape doesn't require explicit cleanup
        self._pinterest_client = None

    async def __aenter__(self):
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        await self.close()

    # Legacy properties for backward compatibility
    @property
    def base_url(self) -> str:
        """Get base URL"""
        return "https://www.pinterest.com"

    @property
    def search_url(self) -> str:
        """Get search URL"""
        return "https://www.pinterest.com/search/pins/"

    @property
    def session(self):
        """Get session for backward compatibility"""
        return self._get_client()


# Global scraper instance for backward compatibility
pinterest_scraper = PinterestScraper()


# Additional utility functions for enhanced functionality
async def create_custom_scraper(
    rate_limit_per_hour: int = 100,
    timeout: int = 10,
    max_connections: int = 10,
    enable_fallback_search: bool = True,
) -> PinterestScraper:
    """
    Create a custom Pinterest scraper with specific configuration

    Args:
        rate_limit_per_hour: Maximum requests per hour (converted to sleep_time)
        timeout: Request timeout in seconds (not used in pinscrape)
        max_connections: Maximum connections in pool (not used in pinscrape)
        enable_fallback_search: Enable fallback search functionality (not used in pinscrape)

    Returns:
        Configured PinterestScraper instance
    """
    # Convert rate_limit_per_hour to sleep_time
    sleep_time = max(1, 3600 // rate_limit_per_hour)

    return PinterestScraper(sleep_time=sleep_time)


async def get_scraper_statistics() -> dict:
    """
    Get statistics for the global scraper instance

    Returns:
        Dictionary with scraper statistics
    """
    return {
        "request_count": pinterest_scraper.request_count,
        "last_request_time": pinterest_scraper.last_request_time,
    }


async def health_check() -> dict:
    """
    Perform health check on the global scraper instance

    Returns:
        Dictionary with health status information
    """
    try:
        # Try a simple search to check if the scraper is working
        await pinterest_scraper.search_images("test", 1)
        return {
            "status": "healthy",
            "message": "Pinterest scraper is working correctly",
            "components": {
                "pinterest_scraper": {
                    "status": "healthy",
                    "message": "Scraper is functional",
                }
            },
        }
    except Exception as e:
        return {
            "status": "unhealthy",
            "message": f"Pinterest scraper error: {e}",
            "components": {
                "pinterest_scraper": {"status": "unhealthy", "message": str(e)}
            },
        }


# Export the main classes and functions for backward compatibility
__all__ = [
    "PinterestScraper",
    "PinterestScraperError",
    "PinterestRateLimitError",
    "PinterestNotFoundError",
    "PinterestSessionError",
    "PinterestParseError",
    "pinterest_scraper",
    "create_custom_scraper",
    "get_scraper_statistics",
    "health_check",
]
