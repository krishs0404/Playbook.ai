"""
Sync API endpoints for data synchronization.
"""

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from typing import Dict, Any
from core.db import get_db
from core.logging import logger
from core.config import settings
from data.sync import data_sync
import asyncio

router = APIRouter(prefix="/sync", tags=["sync"])


@router.post("/full")
async def trigger_full_sync(
    username: str = Query(None, description="Sleeper username (defaults to config)"),
    season: int = Query(None, description="NFL season (defaults to config)"),
    week: int = Query(..., description="Current week number"),
    db: Session = Depends(get_db)
) -> Dict[str, Any]:
    """
    Trigger full data synchronization from Sleeper API.
    
    Args:
        username: Sleeper username (optional, uses config default)
        season: NFL season (optional, uses config default)
        week: Current week number
    
    Returns:
        Sync results summary
    """
    try:
        # Use defaults from config if not provided
        sync_username = username or settings.SLEEPER_USERNAME
        sync_season = season or settings.SEASON
        
        logger.info(f"Triggering full sync for user {sync_username} season {sync_season} week {week}")
        
        # Run sync
        results = await data_sync.full_sync(sync_username, sync_season, week)
        
        # Add metadata
        results['username'] = sync_username
        results['season'] = sync_season
        results['week'] = week
        results['status'] = 'completed'
        
        logger.info(f"Full sync completed: {results}")
        return results
        
    except Exception as e:
        logger.error(f"Error in full sync: {e}")
        raise HTTPException(status_code=500, detail=f"Sync failed: {str(e)}")


@router.get("/status")
async def get_sync_status(db: Session = Depends(get_db)) -> Dict[str, Any]:
    """
    Get current sync status and data counts.
    
    Returns:
        Current data status
    """
    try:
        from core.db import League, Roster, Player, RosterPlayer
        
        # Get counts
        league_count = db.query(League).count()
        roster_count = db.query(Roster).count()
        player_count = db.query(Player).count()
        roster_player_count = db.query(RosterPlayer).count()
        
        return {
            'status': 'ready',
            'data_counts': {
                'leagues': league_count,
                'rosters': roster_count,
                'players': player_count,
                'roster_players': roster_player_count
            },
            'config': {
                'sleeper_username': settings.SLEEPER_USERNAME,
                'season': settings.SEASON
            }
        }
        
    except Exception as e:
        logger.error(f"Error getting sync status: {e}")
        raise HTTPException(status_code=500, detail="Failed to get sync status")


@router.post("/leagues")
async def sync_leagues(
    username: str = Query(None, description="Sleeper username (defaults to config)"),
    season: int = Query(None, description="NFL season (defaults to config)"),
    db: Session = Depends(get_db)
) -> Dict[str, Any]:
    """
    Sync only leagues from Sleeper API.
    
    Args:
        username: Sleeper username (optional, uses config default)
        season: NFL season (optional, uses config default)
    
    Returns:
        League sync results
    """
    try:
        sync_username = username or settings.SLEEPER_USERNAME
        sync_season = season or settings.SEASON
        
        logger.info(f"Syncing leagues for user {sync_username} season {sync_season}")
        
        leagues = await data_sync.sync_user_leagues(sync_username, sync_season)
        
        return {
            'status': 'completed',
            'leagues_synced': len(leagues),
            'leagues': leagues,
            'username': sync_username,
            'season': sync_season
        }
        
    except Exception as e:
        logger.error(f"Error syncing leagues: {e}")
        raise HTTPException(status_code=500, detail=f"League sync failed: {str(e)}")


@router.post("/rosters/{league_id}")
async def sync_rosters(
    league_id: str,
    db: Session = Depends(get_db)
) -> Dict[str, Any]:
    """
    Sync rosters for a specific league.
    
    Args:
        league_id: Sleeper league ID
    
    Returns:
        Roster sync results
    """
    try:
        logger.info(f"Syncing rosters for league {league_id}")
        
        rosters = await data_sync.sync_league_rosters(league_id)
        
        return {
            'status': 'completed',
            'league_id': league_id,
            'rosters_synced': len(rosters),
            'rosters': rosters
        }
        
    except Exception as e:
        logger.error(f"Error syncing rosters for league {league_id}: {e}")
        raise HTTPException(status_code=500, detail=f"Roster sync failed: {str(e)}")


@router.post("/players/{league_id}/{week}")
async def sync_roster_players(
    league_id: str,
    week: int,
    db: Session = Depends(get_db)
) -> Dict[str, Any]:
    """
    Sync roster players for a specific league and week.
    
    Args:
        league_id: Sleeper league ID
        week: Week number
    
    Returns:
        Player sync results
    """
    try:
        logger.info(f"Syncing roster players for league {league_id} week {week}")
        
        stats = await data_sync.sync_roster_players(league_id, week)
        
        return {
            'status': 'completed',
            'league_id': league_id,
            'week': week,
            'stats': stats
        }
        
    except Exception as e:
        logger.error(f"Error syncing roster players for league {league_id} week {week}: {e}")
        raise HTTPException(status_code=500, detail=f"Player sync failed: {str(e)}")
