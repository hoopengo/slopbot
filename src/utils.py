"""
Utilities and error handling for SlopBot
"""

import asyncio
import logging
import sys
import traceback
from datetime import datetime
from typing import Any, Optional

import structlog

from src.config import settings


class SlopBotError(Exception):
    """Base exception for SlopBot"""

    pass


class ConfigurationError(SlopBotError):
    """Raised when configuration is invalid"""

    pass


class APIError(SlopBotError):
    """Base class for API errors"""

    pass


class RetryableError(APIError):
    """Error that can be retried"""

    pass


class NonRetryableError(APIError):
    """Error that should not be retried"""

    pass


def setup_logging():
    """Setup structured logging"""
    # Configure structlog
    structlog.configure(
        processors=[
            structlog.stdlib.filter_by_level,
            structlog.stdlib.add_logger_name,
            structlog.stdlib.add_log_level,
            structlog.stdlib.PositionalArgumentsFormatter(),
            structlog.processors.TimeStamper(fmt="iso"),
            structlog.processors.StackInfoRenderer(),
            structlog.processors.format_exc_info,
            structlog.processors.UnicodeDecoder(),
            structlog.processors.JSONRenderer(),
        ],
        context_class=dict,
        logger_factory=structlog.stdlib.LoggerFactory(),
        wrapper_class=structlog.stdlib.BoundLogger,
        cache_logger_on_first_use=True,
    )

    # Configure standard logging
    logging.basicConfig(
        format="%(message)s",
        stream=sys.stdout,
        level=getattr(logging, settings.log_level.upper()),
    )


def get_logger(name: str = None):
    """Get a structured logger"""
    return structlog.get_logger(name)


async def retry_with_backoff(
    func,
    max_retries: int = 3,
    base_delay: float = 1.0,
    max_delay: float = 60.0,
    backoff_factor: float = 2.0,
    exceptions: tuple = (Exception,),
) -> Any:
    """
    Retry a function with exponential backoff

    Args:
        func: Async function to retry
        max_retries: Maximum number of retries
        base_delay: Initial delay between retries
        max_delay: Maximum delay between retries
        backoff_factor: Multiplier for delay after each retry
        exceptions: Tuple of exceptions to catch and retry on

    Returns:
        Result of the function call

    Raises:
        Last exception if all retries fail
    """
    logger = get_logger("retry")

    for attempt in range(max_retries + 1):
        try:
            return await func()
        except exceptions as e:
            if attempt == max_retries:
                logger.error(
                    "All retries failed",
                    function=func.__name__,
                    attempts=attempt + 1,
                    error=str(e),
                )
                raise

            delay = min(base_delay * (backoff_factor**attempt), max_delay)
            logger.warning(
                "Retry attempt failed",
                function=func.__name__,
                attempt=attempt + 1,
                max_retries=max_retries,
                delay=delay,
                error=str(e),
            )
            await asyncio.sleep(delay)


def sanitize_text(text: str, max_length: int = 1024) -> str:
    """
    Sanitize text for Telegram

    Args:
        text: Text to sanitize
        max_length: Maximum length of text

    Returns:
        Sanitized text
    """
    if not text:
        return ""

    # Remove any control characters except newlines and tabs
    sanitized = "".join(char for char in text if char.isprintable() or char in "\n\t")

    # Limit length
    if len(sanitized) > max_length:
        sanitized = sanitized[: max_length - 3] + "..."

    return sanitized.strip()


def validate_image_url(url: str) -> bool:
    """
    Validate if URL is a valid image URL

    Args:
        url: URL to validate

    Returns:
        True if valid image URL
    """
    if not url or not isinstance(url, str):
        return False

    # Basic URL validation
    if not (url.startswith("http://") or url.startswith("https://")):
        return False

    # Check image file extensions
    image_extensions = (".jpg", ".jpeg", ".png", ".gif", ".webp", ".bmp")
    lower_url = url.lower()

    return any(lower_url.endswith(ext) for ext in image_extensions)


def format_duration(seconds: float) -> str:
    """
    Format duration in seconds to human readable string

    Args:
        seconds: Duration in seconds

    Returns:
        Formatted duration string
    """
    if seconds < 60:
        return f"{seconds:.1f}s"
    elif seconds < 3600:
        minutes = seconds / 60
        return f"{minutes:.1f}m"
    elif seconds < 86400:
        hours = seconds / 3600
        return f"{hours:.1f}h"
    else:
        days = seconds / 86400
        return f"{days:.1f}d"


def truncate_string(text: str, max_length: int = 50, suffix: str = "...") -> str:
    """
    Truncate string to specified length

    Args:
        text: String to truncate
        max_length: Maximum length
        suffix: Suffix to add if truncated

    Returns:
        Truncated string
    """
    if not text or len(text) <= max_length:
        return text

    return text[: max_length - len(suffix)] + suffix


def safe_extract_json(text: str) -> Optional[dict]:
    """
    Safely extract JSON from text that might contain other content

    Args:
        text: Text containing JSON

    Returns:
        Parsed JSON dict or None
    """
    import json
    import re

    try:
        # Try to parse as-is first
        return json.loads(text)
    except json.JSONDecodeError:
        pass

    # Try to find JSON in the text
    json_pattern = r"\{.*\}"
    matches = re.findall(json_pattern, text, re.DOTALL)

    for match in matches:
        try:
            return json.loads(match)
        except json.JSONDecodeError:
            continue

    return None


def get_error_traceback(error: Exception) -> str:
    """
    Get formatted traceback for an error

    Args:
        error: Exception to get traceback for

    Returns:
        Formatted traceback string
    """
    return "".join(traceback.format_exception(type(error), error, error.__traceback__))


async def health_check() -> dict:
    """
    Perform health check on all components

    Returns:
        Health check results
    """
    from src.content_generator import get_content_generator
    from src.gemini_client import get_gemini_client
    from src.pinterest_scraper import health_check as pinterest_health_check
    from src.scheduler import get_scheduler_service

    logger = get_logger("health")

    results = {
        "status": "unhealthy",
        "timestamp": datetime.now().isoformat(),
        "components": {},
    }

    # Check Gemini
    try:
        gemini_client = get_gemini_client()
        gemini_healthy = await gemini_client.test_connection()
        results["components"]["gemini"] = {
            "status": "healthy" if gemini_healthy else "unhealthy",
            "message": "Connected" if gemini_healthy else "Connection failed",
        }
    except Exception as e:
        results["components"]["gemini"] = {"status": "unhealthy", "message": str(e)}

    # Check Pinterest scraper
    try:
        pinterest_health = await pinterest_health_check()
        results["components"]["pinterest_scraper"] = pinterest_health["components"][
            "pinterest_scraper"
        ]
    except Exception as e:
        results["components"]["pinterest_scraper"] = {
            "status": "unhealthy",
            "message": str(e),
        }

    # Check content generator
    try:
        content_generator = get_content_generator()
        content_healthy = await content_generator.test_generation()
        results["components"]["content_generator"] = {
            "status": "healthy" if content_healthy else "unhealthy",
            "message": "Working" if content_healthy else "Generation failed",
        }
    except Exception as e:
        results["components"]["content_generator"] = {
            "status": "unhealthy",
            "message": str(e),
        }

    # Check scheduler
    try:
        scheduler = get_scheduler_service()
        scheduler_status = scheduler.get_health_status()
        results["components"]["scheduler"] = {
            "status": scheduler_status.status,
            "message": f"Next post: {scheduler.get_next_post_time()}",
        }
    except Exception as e:
        results["components"]["scheduler"] = {"status": "unhealthy", "message": str(e)}

    # Determine overall status
    healthy_components = sum(
        1 for c in results["components"].values() if c["status"] == "healthy"
    )
    total_components = len(results["components"])

    if healthy_components == total_components:
        results["status"] = "healthy"
    elif healthy_components > 0:
        results["status"] = "degraded"

    logger.info("Health check completed", **results)
    return results
