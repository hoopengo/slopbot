"""
Scheduler service for automated posting using APScheduler
"""

import random
from datetime import datetime, timedelta
from typing import Optional

from apscheduler.events import EVENT_JOB_ERROR, EVENT_JOB_EXECUTED
from apscheduler.executors.asyncio import AsyncIOExecutor
from apscheduler.jobstores.sqlalchemy import SQLAlchemyJobStore
from apscheduler.schedulers.asyncio import AsyncIOScheduler

from src.bot import get_telegram_bot
from src.config import settings
from src.models import HealthStatus, PostStats


async def execute_scheduled_post_job():
    """Standalone function for executing scheduled posts (avoids serialization issues)"""
    print(f"🔄 Executing scheduled post job at {datetime.now()}")

    try:
        # Get required services at runtime (avoids serialization)
        from src.bot import get_telegram_bot
        from src.scheduler import get_scheduler_service

        bot = get_telegram_bot()
        scheduler_service = get_scheduler_service()

        success = await bot._post_to_channel()

        if success:
            scheduler_service.stats.record_success()
            print("✅ Scheduled post successful")
        else:
            scheduler_service.stats.record_failure("Post execution failed")
            print("❌ Scheduled post failed")

    except Exception as e:
        # Try to get scheduler service to record error
        try:
            from src.scheduler import get_scheduler_service

            scheduler_service = get_scheduler_service()
            scheduler_service.stats.record_failure(str(e))
        except:
            pass  # Fallback if scheduler service is unavailable

        print(f"❌ Scheduled post error: {e}")

    # Schedule next post
    try:
        from src.scheduler import get_scheduler_service

        scheduler_service = get_scheduler_service()
        scheduler_service._schedule_next_post()
    except Exception as e:
        print(f"❌ Failed to schedule next post: {e}")


class SchedulerService:
    """Service for managing automated posting schedule"""

    def __init__(self):
        self.bot = get_telegram_bot()
        self.stats = PostStats()
        self.start_time = datetime.now()

        # Configure scheduler
        jobstores = {"default": SQLAlchemyJobStore(url=settings.database_url)}
        executors = {"default": AsyncIOExecutor()}
        job_defaults = {
            "coalesce": False,  # Don't combine missed jobs
            "max_instances": 1,  # Only one instance of each job
            "misfire_grace_time": 300,  # 5 minutes grace time
        }

        self.scheduler = AsyncIOScheduler(
            jobstores=jobstores,
            executors=executors,
            job_defaults=job_defaults,
            timezone=settings.timezone,
        )

        # Add event listeners
        self.scheduler.add_listener(self._job_executed, EVENT_JOB_EXECUTED)
        self.scheduler.add_listener(self._job_error, EVENT_JOB_ERROR)

    def _job_executed(self, event):
        """Handle successful job execution"""
        if event.job_id == "scheduled_post":
            print(f"✅ Scheduled post executed successfully at {datetime.now()}")

    def _job_error(self, event):
        """Handle job execution error"""
        if event.job_id == "scheduled_post":
            print(f"❌ Scheduled post failed at {datetime.now()}: {event.exception}")
            self.stats.record_failure(str(event.exception))

    def _calculate_next_post_time(self) -> datetime:
        """Calculate the next post time with random offset"""
        now = datetime.now()

        # Calculate base interval
        base_interval = timedelta(hours=settings.post_interval_hours)

        # Add random offset
        random_offset_minutes = random.randint(
            -settings.random_minutes_offset, settings.random_minutes_offset
        )
        random_offset = timedelta(minutes=random_offset_minutes)

        # Calculate next post time
        next_time = now + base_interval + random_offset

        # Ensure it's in the future
        if next_time <= now:
            next_time = now + timedelta(minutes=5)

        return next_time

    async def _execute_scheduled_post(self):
        """Execute a scheduled post"""
        print(f"🔄 Executing scheduled post at {datetime.now()}")

        try:
            success = await self.bot._post_to_channel()

            if success:
                self.stats.record_success()
                print("✅ Scheduled post successful")
            else:
                self.stats.record_failure("Post execution failed")
                print("❌ Scheduled post failed")

        except Exception as e:
            self.stats.record_failure(str(e))
            print(f"❌ Scheduled post error: {e}")

        # Schedule next post
        self._schedule_next_post()

    def _schedule_next_post(self):
        """Schedule the next post"""
        next_time = self._calculate_next_post_time()

        try:
            # Use the standalone function to avoid serialization issues
            print(
                f"🔍 DEBUG: Using standalone function to avoid SSLContext pickling issues"
            )

            self.scheduler.add_job(
                execute_scheduled_post_job,
                trigger="date",
                run_date=next_time,
                id="scheduled_post",
                name="Scheduled shitpost",
                replace_existing=True,
            )

            print(
                f"📅 Next post scheduled for {next_time} (in {next_time - datetime.now()})"
            )

        except Exception as e:
            print(f"❌ Failed to schedule next post: {e}")
            # Fallback: schedule for 5 minutes from now
            fallback_time = datetime.now() + timedelta(minutes=5)
            self.scheduler.add_job(
                execute_scheduled_post_job,
                trigger="date",
                run_date=fallback_time,
                id="scheduled_post",
                name="Scheduled shitpost (fallback)",
                replace_existing=True,
            )

    def start(self):
        """Start the scheduler"""
        try:
            self.scheduler.start()
            print("🚀 Scheduler started")

            # Schedule first post if no existing jobs
            if not self.scheduler.get_job("scheduled_post"):
                self._schedule_next_post()
                print("📅 Initial post scheduled")
            else:
                job = self.scheduler.get_job("scheduled_post")
                print(f"📅 Existing post scheduled for {job.next_run_time}")

        except Exception as e:
            print(f"❌ Failed to start scheduler: {e}")
            raise

    def stop(self):
        """Stop the scheduler"""
        try:
            self.scheduler.shutdown(wait=True)
            print("🛑 Scheduler stopped")
        except Exception as e:
            print(f"❌ Error stopping scheduler: {e}")

    def pause(self):
        """Pause the scheduler"""
        self.scheduler.pause()
        print("⏸️ Scheduler paused")

    def resume(self):
        """Resume the scheduler"""
        self.scheduler.resume()
        print("▶️ Scheduler resumed")

    def get_next_post_time(self) -> Optional[datetime]:
        """Get the next scheduled post time"""
        job = self.scheduler.get_job("scheduled_post")
        return job.next_run_time if job else None

    def get_stats(self) -> PostStats:
        """Get current statistics"""
        # Update stats from bot
        bot_stats = self.bot.get_stats()
        self.stats = bot_stats
        return self.stats

    def get_health_status(self) -> HealthStatus:
        """Get health status of the scheduler"""
        now = datetime.now()
        uptime = (now - self.start_time).total_seconds()

        # Check scheduler health
        scheduler_healthy = self.scheduler.running

        # Check if next post is scheduled
        next_post = self.get_next_post_time()
        has_next_post = next_post is not None

        # Check if posts are happening regularly
        if self.stats.last_post_time:
            time_since_last_post = (now - self.stats.last_post_time).total_seconds()
            max_expected_interval = (
                settings.post_interval_hours + 1
            ) * 3600  # +1 hour buffer
            posts_regular = time_since_last_post < max_expected_interval
        else:
            posts_regular = False

        # Determine overall status
        if scheduler_healthy and has_next_post and posts_regular:
            status = "healthy"
        elif scheduler_healthy and has_next_post:
            status = "degraded"
        else:
            status = "unhealthy"

        services = {
            "scheduler": "healthy" if scheduler_healthy else "unhealthy",
            "next_post_scheduled": "healthy" if has_next_post else "unhealthy",
            "post_frequency": "healthy" if posts_regular else "unhealthy",
            "consecutive_failures": "healthy"
            if self.stats.consecutive_failures < 3
            else "unhealthy",
        }

        return HealthStatus(
            status=status, services=services, timestamp=now, uptime_seconds=uptime
        )

    def force_post_now(self):
        """Force a post to execute immediately"""
        self.scheduler.add_job(
            execute_scheduled_post_job,
            trigger="date",
            run_date=datetime.now() + timedelta(seconds=5),
            id="force_post",
            name="Force post",
        )
        print("🔄 Force post scheduled")

    def clear_all_jobs(self):
        """Clear all scheduled jobs"""
        self.scheduler.remove_all_jobs()
        print("🗑️ All jobs cleared")

    def get_job_info(self) -> dict:
        """Get information about scheduled jobs"""
        jobs = []
        for job in self.scheduler.get_jobs():
            jobs.append(
                {
                    "id": job.id,
                    "name": job.name,
                    "next_run_time": job.next_run_time
                    if hasattr(job, "next_run_time")
                    else None,
                    "trigger": str(job.trigger),
                }
            )

        return {
            "running": self.scheduler.running,
            "jobs": jobs,
            "next_post": self.get_next_post_time(),
        }


# Global scheduler instance
scheduler_service: Optional[SchedulerService] = None


def get_scheduler_service() -> SchedulerService:
    """Get or create the global scheduler service"""
    global scheduler_service
    if scheduler_service is None:
        scheduler_service = SchedulerService()
    return scheduler_service
