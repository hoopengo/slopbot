"""
SlopBot - Telegram bot that posts absurd shitposts

A Telegram bot that automatically posts every 12 hours a random, absurd "shitpost" with:
- 1-3 random Pinterest images
- 1-4 nonsense words/phrases (always ending with a dot, maybe with emojis)
- Text + images are generated via Gemini Flash (returns JSON)
"""

__version__ = "0.1.0"
__author__ = "SlopBot Team"
__description__ = "Telegram bot that posts absurd shitposts with random images"

from src.bot import get_telegram_bot
from src.config import settings
from src.content_generator import get_content_generator
from src.gemini_client import get_gemini_client
from src.models import PostContent, PostStats, ShitpostResponse
from src.pinterest_scraper import pinterest_scraper
from src.scheduler import get_scheduler_service

__all__ = [
    "settings",
    "PostContent",
    "PostStats",
    "ShitpostResponse",
    "get_telegram_bot",
    "get_scheduler_service",
    "get_content_generator",
    "pinterest_scraper",
    "get_gemini_client",
]
