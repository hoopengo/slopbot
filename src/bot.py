"""
Telegram bot handlers and commands for SlopBot
"""

import asyncio
from typing import Optional

from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.filters import Command
from aiogram.types import InputMediaPhoto, Message

from src.config import settings
from src.content_generator import get_content_generator
from src.models import PostStats


class TelegramBot:
    """Main Telegram bot class"""

    def __init__(self):
        self.bot = Bot(
            token=settings.telegram_bot_token,
            default=DefaultBotProperties(parse_mode=ParseMode.HTML),
        )
        self.dp = Dispatcher()
        self.content_generator = get_content_generator()
        self.stats = PostStats()
        self._setup_handlers()

    def _setup_handlers(self):
        """Setup all bot command handlers"""

        @self.dp.message(Command("start"))
        async def start_handler(message: Message):
            """Handle /start command"""
            await message.reply(
                "🤖 <b>SlopBot is ready!</b>\n\n"
                "I'll post absurd shitposts every 12 hours with random images!\n\n"
                "Available commands:\n"
                "/postnow - Force immediate post\n"
                "/stats - Show statistics\n"
                "/help - Show this help"
            )

        @self.dp.message(Command("help"))
        async def help_handler(message: Message):
            """Handle /help command"""
            help_text = """
🤖 <b>SlopBot Help</b>

<b>Commands:</b>
• /start - Initialize the bot
• /postnow - Force immediate post
• /stats - Show posting statistics
• /help - Show this help message

<b>How it works:</b>
• Posts every 12 hours with random ±30 minute offset
• Generates absurd text using Google Gemini Flash
• Fetches random images from Pinterest
• All content is completely random and nonsensical!

<b>Example posts:</b>
• "cosmic potatoes. 🚀🌙" + random images
• "quantum bananas. ⚡🍌" + random images
            """
            await message.reply(help_text)

        @self.dp.message(Command("postnow"))
        async def post_now_handler(message: Message):
            """Handle /postnow command"""
            # Check if user is authorized (you can implement user whitelist here)
            if not await self._is_authorized(message):
                await message.reply("❌ You're not authorized to use this command.")
                return

            await message.reply("🔄 Generating post...")

            try:
                success = await self._post_to_channel()
                if success:
                    await message.reply("✅ Post sent successfully!")
                else:
                    await message.reply(
                        "❌ Failed to send post. Check logs for details."
                    )
            except Exception as e:
                await message.reply(f"❌ Error: {str(e)}")

        @self.dp.message(Command("stats"))
        async def stats_handler(message: Message):
            """Handle /stats command"""
            if not await self._is_authorized(message):
                await message.reply("❌ You're not authorized to use this command.")
                return

            stats_text = self._format_stats()
            await message.reply(stats_text)

        @self.dp.message(Command("test"))
        async def test_handler(message: Message):
            """Handle /test command for testing"""
            if not await self._is_authorized(message):
                await message.reply("❌ You're not authorized to use this command.")
                return

            await message.reply("🧪 Testing content generation...")

            try:
                post = await self.content_generator.generate_post_with_fallback()
                if post:
                    preview = f"""
🧪 <b>Test Generation Success!</b>

<b>Text:</b> {post.text}
<b>Images:</b> {len(post.image_urls)}
<b>Generated:</b> {post.generated_at.strftime("%H:%M:%S")}

Use /postnow to actually post this.
                    """
                    await message.reply(preview)
                else:
                    await message.reply("❌ Test generation failed.")
            except Exception as e:
                await message.reply(f"❌ Test error: {str(e)}")

    async def _is_authorized(self, message: Message) -> bool:
        """
        Check if user is authorized to use admin commands
        For now, return True (you can implement user whitelist)
        """
        # You can implement authorization logic here
        # For example: return message.from_user.id in settings.admin_user_ids
        return True

    async def _post_to_channel(self) -> bool:
        """
        Post generated content to the target channel

        Returns:
            True if successful, False otherwise
        """
        try:
            # Generate content
            content = await self.content_generator.generate_post_with_fallback()
            if not content:
                self.stats.record_failure("Failed to generate content")
                return False

            # Post based on number of images
            if len(content.image_urls) == 0:
                # Text only post
                await self.bot.send_message(
                    chat_id=settings.target_channel_id, text=content.text
                )
            elif len(content.image_urls) == 1:
                # Single image post
                await self.bot.send_photo(
                    chat_id=settings.target_channel_id,
                    photo=content.image_urls[0],
                    caption=content.text,
                )
            else:
                # Multiple images as album
                media_group = []
                for i, url in enumerate(content.image_urls):
                    if i == 0:
                        # First image gets the caption
                        media_group.append(
                            InputMediaPhoto(media=url, caption=content.text)
                        )
                    else:
                        # Subsequent images have no caption
                        media_group.append(InputMediaPhoto(media=url))

                await self.bot.send_media_group(
                    chat_id=settings.target_channel_id, media=media_group
                )

            # Record success
            self.stats.record_success()
            print(
                f"Successfully posted: '{content.text}' with {len(content.image_urls)} images"
            )
            return True

        except Exception as e:
            error_msg = str(e)
            self.stats.record_failure(error_msg)
            print(f"Error posting to channel: {error_msg}")
            return False

    def _format_stats(self) -> str:
        """Format statistics for display"""
        success_rate = self.stats.success_rate

        stats_text = f"""
📊 <b>SlopBot Statistics</b>

📈 <b>Posts:</b> {self.stats.total_posts}
✅ <b>Successful:</b> {self.stats.successful_posts}
❌ <b>Failed:</b> {self.stats.failed_posts}
📊 <b>Success Rate:</b> {success_rate:.1f}%

🕐 <b>Last Post:</b> {self._format_last_post_time()}
🔁 <b>Consecutive Failures:</b> {self.stats.consecutive_failures}
        """

        if self.stats.last_error:
            stats_text += f"\n⚠️ <b>Last Error:</b> {self.stats.last_error}"

        return stats_text

    def _format_last_post_time(self) -> str:
        """Format the last post time"""
        if not self.stats.last_post_time:
            return "Never"

        now = asyncio.get_event_loop().time()
        diff = now - self.stats.last_post_time.timestamp()

        if diff < 60:
            return "Just now"
        elif diff < 3600:
            minutes = int(diff // 60)
            return f"{minutes} minute{'s' if minutes != 1 else ''} ago"
        elif diff < 86400:
            hours = int(diff // 3600)
            return f"{hours} hour{'s' if hours != 1 else ''} ago"
        else:
            days = int(diff // 86400)
            return f"{days} day{'s' if days != 1 else ''} ago"

    async def start_polling(self):
        """Start the bot polling"""
        print("Starting Telegram bot polling...")
        await self.dp.start_polling(self.bot)

    async def stop(self):
        """Stop the bot"""
        print("Stopping Telegram bot...")
        await self.bot.session.close()

    def get_stats(self) -> PostStats:
        """Get current statistics"""
        return self.stats


# Global bot instance
telegram_bot: Optional[TelegramBot] = None


def get_telegram_bot() -> TelegramBot:
    """Get or create the global Telegram bot"""
    global telegram_bot
    if telegram_bot is None:
        telegram_bot = TelegramBot()
    return telegram_bot
