from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.cron import CronTrigger
from typing import Dict, List, Any, Optional
from sqlalchemy.orm import Session
from core.db import get_db, init_db
from core.logging import logger
from core.config import settings
from data.providers.sleeper import SleeperProvider
from data.id_map import upsert_players_from_sleeper_map
from domain.projections import generate_all_projections
from domain.waivers import get_waiver_suggestions
import asyncio


class FantasyScheduler:
    """Scheduler for fantasy football data refresh and processing jobs."""
    
    def __init__(self):
        self.scheduler = AsyncIOScheduler()
        self.sleeper_provider = None
    
    async def setup_provider(self):
        """Setup Sleeper provider."""
        if not self.sleeper_provider:
            self.sleeper_provider = SleeperProvider()
    
    async def daily_refresh_job(self):
        """Daily job to refresh players map and regenerate projections."""
        try:
            logger.info("Starting daily refresh job")
            
            await self.setup_provider()
            
            # Get database session
            db = next(get_db())
            
            try:
                # Refresh players map from Sleeper
                logger.info("Refreshing players map from Sleeper")
                player_mapping = await upsert_players_from_sleeper_map(db, self.sleeper_provider)
                
                if player_mapping:
                    logger.info(f"Successfully updated {len(player_mapping)} players")
                else:
                    logger.warning("Failed to update players map")
                
                # TODO: Get current week from NFL schedule or config
                current_week = 1  # Placeholder
                
                # Regenerate projections for upcoming week
                logger.info(f"Regenerating projections for week {current_week}")
                
                # Get all leagues for the user
                user = await self.sleeper_provider.get_user(settings.SLEEPER_USERNAME)
                if user:
                    leagues = await self.sleeper_provider.get_user_leagues(user['user_id'], settings.SEASON)
                    
                    for league in leagues:
                        league_id = league['league_id']
                        logger.info(f"Generating projections for league {league_id}")
                        
                        projections = generate_all_projections(db, league_id, current_week)
                        logger.info(f"Generated {len(projections)} projections for league {league_id}")
                
                logger.info("Daily refresh job completed successfully")
                
            finally:
                db.close()
                
        except Exception as e:
            logger.error(f"Error in daily refresh job: {e}")
    
    async def weekly_waivers_job(self):
        """Weekly job to compute waivers for each linked league."""
        try:
            logger.info("Starting weekly waivers job")
            
            await self.setup_provider()
            
            # Get database session
            db = next(get_db())
            
            try:
                # Get current week
                current_week = 1  # Placeholder
                
                # Get all leagues for the user
                user = await self.sleeper_provider.get_user(settings.SLEEPER_USERNAME)
                if user:
                    leagues = await self.sleeper_provider.get_user_leagues(user['user_id'], settings.SEASON)
                    
                    for league in leagues:
                        league_id = league['league_id']
                        logger.info(f"Computing waivers for league {league_id}")
                        
                        # Get waiver suggestions
                        suggestions = get_waiver_suggestions(db, league_id, current_week)
                        
                        # TODO: Store waiver suggestions in database or cache
                        logger.info(f"Generated {len(suggestions)} waiver suggestions for league {league_id}")
                
                logger.info("Weekly waivers job completed successfully")
                
            finally:
                db.close()
                
        except Exception as e:
            logger.error(f"Error in weekly waivers job: {e}")
    
    def start(self):
        """Start the scheduler with configured jobs."""
        try:
            # Daily refresh job at 6:00 AM
            self.scheduler.add_job(
                self.daily_refresh_job,
                CronTrigger(hour=6, minute=0),
                id='daily_refresh',
                name='Daily Data Refresh',
                replace_existing=True
            )
            
            # Weekly waivers job on Tuesday at 7:00 AM
            self.scheduler.add_job(
                self.weekly_waivers_job,
                CronTrigger(day_of_week='tue', hour=7, minute=0),
                id='weekly_waivers',
                name='Weekly Waiver Processing',
                replace_existing=True
            )
            
            # Start the scheduler
            self.scheduler.start()
            logger.info("Fantasy football scheduler started successfully")
            
        except Exception as e:
            logger.error(f"Error starting scheduler: {e}")
    
    def stop(self):
        """Stop the scheduler."""
        try:
            self.scheduler.shutdown()
            logger.info("Fantasy football scheduler stopped")
        except Exception as e:
            logger.error(f"Error stopping scheduler: {e}")
    
    def get_job_status(self) -> Dict[str, Any]:
        """Get status of scheduled jobs."""
        try:
            jobs = []
            for job in self.scheduler.get_jobs():
                jobs.append({
                    'id': job.id,
                    'name': job.name,
                    'next_run': job.next_run_time.isoformat() if job.next_run_time else None,
                    'trigger': str(job.trigger)
                })
            
            return {
                'scheduler_running': self.scheduler.running,
                'jobs': jobs
            }
        except Exception as e:
            logger.error(f"Error getting job status: {e}")
            return {'scheduler_running': False, 'jobs': []}


# Global scheduler instance
fantasy_scheduler = FantasyScheduler()


def start_scheduler():
    """Start the fantasy football scheduler."""
    fantasy_scheduler.start()


def stop_scheduler():
    """Stop the fantasy football scheduler."""
    fantasy_scheduler.stop()


def get_scheduler_status() -> Dict[str, Any]:
    """Get scheduler status."""
    return fantasy_scheduler.get_job_status()


async def manual_refresh():
    """Manually trigger a refresh job."""
    await fantasy_scheduler.daily_refresh_job()


async def manual_waivers():
    """Manually trigger a waivers job."""
    await fantasy_scheduler.weekly_waivers_job()
