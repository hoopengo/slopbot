"""
Data models for SlopBot
"""

import re
from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel, Field, validator


class ImageQuery(BaseModel):
    """Search query for Pinterest images"""

    query: str = Field(description="Search query for Pinterest")
    count: int = Field(default=1, description="Number of images to fetch")

    @validator("query")
    def validate_query(cls, v):
        if not v or len(v.strip()) == 0:
            raise ValueError("Query cannot be empty")
        if len(v) > 100:
            raise ValueError("Query too long")
        return v.strip()


class ShitpostResponse(BaseModel):
    """Response from Gemini Flash API"""

    text: str = Field(description="Absurd nonsense phrase ending with dot")
    image_queries: List[str] = Field(
        description="1-3 random search queries for Pinterest"
    )
    emojis: List[str] = Field(description="2-4 random emojis")

    @validator("text")
    def validate_text(cls, v):
        if not v or len(v.strip()) == 0:
            raise ValueError("Text cannot be empty")
        if not v.endswith("."):
            raise ValueError("Text must end with a dot")
        # Check if it's 1-4 words
        words = v.strip(".").split()
        if len(words) < 1 or len(words) > 4:
            raise ValueError("Text must be 1-4 words")
        return v

    @validator("image_queries")
    def validate_image_queries(cls, v):
        if len(v) < 1 or len(v) > 3:
            raise ValueError("Must have 1-3 image queries")
        return [q.strip() for q in v if q.strip()]

    @validator("emojis")
    def validate_emojis(cls, v):
        # If only 1 emoji, duplicate it to meet minimum requirement
        if len(v) == 1:
            v = v * 2
        # If more than 4, truncate to 4
        elif len(v) > 4:
            v = v[:4]

        # Validate that each is actually an emoji
        # Extended regex to include newer emojis
        emoji_pattern = re.compile(
            r"^[\U0001F600-\U0001F64F\U0001F300-\U0001F5FF\U0001F680-\U0001F6FF\U0001F1E0-\U0001F1FF\U00002702-\U000027B0\U000024C2-\U0001F251\U0001F900-\U0001F9FF\U0001FA70-\U0001FAFF\U00002600-\U000026FF\U00002700-\U000027BF]+$"
        )
        for emoji in v:
            if not emoji_pattern.match(emoji):
                raise ValueError(f"Invalid emoji: {emoji}")
        return v


class PostContent(BaseModel):
    """Complete post content ready for Telegram"""

    text: str = Field(description="Final caption text with emojis")
    image_urls: List[str] = Field(description="URLs of images to post")
    generated_at: datetime = Field(default_factory=datetime.now)

    @validator("image_urls")
    def validate_image_urls(cls, v):
        # Basic URL validation
        url_pattern = re.compile(
            r"^https?://(?:[-\w.])+(?:\:[0-9]+)?(?:/(?:[\w/_.])*(?:\?(?:[\w&=%.])*)?(?:\#(?:[\w.])*)?)?$"
        )
        for url in v:
            if not url_pattern.match(url):
                raise ValueError(f"Invalid URL: {url}")
        return v


class PostStats(BaseModel):
    """Statistics about posted content"""

    total_posts: int = 0
    successful_posts: int = 0
    failed_posts: int = 0
    last_post_time: Optional[datetime] = None
    last_error: Optional[str] = None
    consecutive_failures: int = 0

    @property
    def success_rate(self) -> float:
        """Calculate success rate as percentage"""
        if self.total_posts == 0:
            return 0.0
        return (self.successful_posts / self.total_posts) * 100

    def record_success(self):
        """Record a successful post"""
        self.total_posts += 1
        self.successful_posts += 1
        self.last_post_time = datetime.now()
        self.last_error = None
        self.consecutive_failures = 0

    def record_failure(self, error: str):
        """Record a failed post"""
        self.total_posts += 1
        self.failed_posts += 1
        self.last_error = error
        self.consecutive_failures += 1


class HealthStatus(BaseModel):
    """Health check status"""

    status: str = Field(
        description="overall health status: healthy, unhealthy, degraded"
    )
    services: dict = Field(description="status of individual services")
    timestamp: datetime = Field(default_factory=datetime.now)
    uptime_seconds: float = Field(description="bot uptime in seconds")
