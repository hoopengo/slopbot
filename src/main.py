"""
Main entry point for SlopBot
"""

import asyncio
import signal
import sys

from src.bot import get_telegram_bot
from src.pinterest_scraper import pinterest_scraper
from src.scheduler import get_scheduler_service
from src.utils import get_logger, health_check, setup_logging


class SlopBot:
    """Main SlopBot application"""

    def __init__(self):
        self.logger = get_logger("main")
        self.bot = None
        self.scheduler = None
        self._shutdown_event = asyncio.Event()

    async def initialize(self):
        """Initialize all components"""
        self.logger.info("Initializing SlopBot...")

        # Setup logging
        setup_logging()

        # Initialize bot
        self.bot = get_telegram_bot()
        self.logger.info("Telegram bot initialized")

        # Initialize scheduler
        self.scheduler = get_scheduler_service()
        self.logger.info("Scheduler initialized")

        # Test health
        health = await health_check()
        self.logger.info("Health check completed", status=health["status"])

        if health["status"] == "unhealthy":
            self.logger.warning(
                "Some components are unhealthy", components=health["components"]
            )

    async def start(self):
        """Start the bot and scheduler"""
        await self.initialize()

        # Start scheduler
        self.scheduler.start()
        self.logger.info("Scheduler started")

        # Setup signal handlers
        self._setup_signal_handlers()

        # Start bot polling
        self.logger.info("Starting bot polling...")
        try:
            await self.bot.start_polling()
        except Exception as e:
            self.logger.error("Bot polling failed", error=str(e))
            raise

    async def stop(self, signal=None):
        """Graceful shutdown"""
        self.logger.info("Shutting down SlopBot...", signal=signal)

        # Stop scheduler
        if self.scheduler:
            self.scheduler.stop()
            self.logger.info("Scheduler stopped")

        # Stop bot
        if self.bot:
            await self.bot.stop()
            self.logger.info("Bot stopped")

        # Close Pinterest scraper
        await pinterest_scraper.close()
        self.logger.info("Pinterest scraper closed")

        self._shutdown_event.set()
        self.logger.info("SlopBot shutdown complete")

    def _setup_signal_handlers(self):
        """Setup signal handlers for graceful shutdown"""

        def signal_handler(signum, frame):
            self.logger.info("Received signal", signal=signum)
            asyncio.create_task(self.stop(signum))

        # Register signal handlers
        signal.signal(signal.SIGINT, signal_handler)
        signal.signal(signal.SIGTERM, signal_handler)

    async def run(self):
        """Run the bot"""
        try:
            await self.start()
        except KeyboardInterrupt:
            self.logger.info("Received keyboard interrupt")
        except Exception as e:
            self.logger.error("Fatal error", error=str(e))
            raise
        finally:
            await self.stop()


async def run_health_check():
    """Run health check and exit"""
    health = await health_check()
    print(f"Health Status: {health['status']}")
    print("Components:")
    for name, info in health["components"].items():
        print(f"  {name}: {info['status']} - {info['message']}")
    sys.exit(0 if health["status"] == "healthy" else 1)


async def run_test():
    """Run a test generation"""
    from src.content_generator import get_content_generator

    print("Running test generation...")
    content_generator = get_content_generator()

    try:
        post = await content_generator.generate_post_with_fallback()
        if post:
            print("✅ Test successful!")
            print(f"Text: {post.text}")
            print(f"Images: {len(post.image_urls)}")
            for i, url in enumerate(post.image_urls, 1):
                print(f"  {i}. {url}")
        else:
            print("❌ Test failed - no content generated")
    except Exception as e:
        print(f"❌ Test failed with error: {e}")
        import traceback

        traceback.print_exc()


def print_help():
    """Print help information"""
    print("""
SlopBot - Telegram bot that posts absurd shitposts

Usage:
  python -m src.main [COMMAND]

Commands:
  (no command)    - Run the bot normally
  --health        - Run health check and exit
  --test          - Test content generation and exit
  --help          - Show this help message

Environment Variables:
  TELEGRAM_BOT_TOKEN      - Telegram bot token
  TARGET_CHANNEL_ID       - Target channel ID
  GEMINI_API_KEY          - Google Gemini API key
  LOG_LEVEL               - Logging level (DEBUG, INFO, WARNING, ERROR)

Examples:
  python -m src.main                    # Run bot
  python -m src.main --health           # Check health
  python -m src.main --test             # Test generation
    """)


async def main():
    """Main entry point"""
    # Parse command line arguments
    if len(sys.argv) > 1:
        command = sys.argv[1]
        if command == "--help" or command == "-h":
            print_help()
            return
        elif command == "--health":
            await run_health_check()
            return
        elif command == "--test":
            await run_test()
            return
        else:
            print(f"Unknown command: {command}")
            print_help()
            sys.exit(1)

    # Run the bot
    bot = SlopBot()
    await bot.run()


if __name__ == "__main__":
    # Run the main function
    asyncio.run(main())
