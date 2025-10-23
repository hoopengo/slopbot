"""
Configuration management for SlopBot
"""

from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    """Application settings"""

    # Telegram Configuration
    telegram_bot_token: str
    target_channel_id: str

    # Google Gemini Configuration
    gemini_api_key: str

    # Scheduling Configuration
    post_interval_hours: int = 12
    random_minutes_offset: int = 30
    timezone: str = "UTC"

    # Logging Configuration
    log_level: str = "INFO"

    # Database Configuration
    database_url: str = "sqlite:///data/jobs.sqlite"

    # Pinterest Scraping Configuration
    pinterest_timeout: int = 10
    pinterest_max_retries: int = 3
    pinterest_user_agent: str = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36"

    # Content Generation Configuration
    max_images_per_post: int = 3
    min_words_in_text: int = 1
    max_words_in_text: int = 4
    min_emojis: int = 2
    max_emojis: int = 4

    # Rate Limiting
    gemini_rate_limit_per_minute: int = 60
    pinterest_rate_limit_per_hour: int = 100

    class Config:
        env_file = ".env"
        case_sensitive = False
        env_file_encoding = "utf-8"


# Global settings instance
settings = Settings()
