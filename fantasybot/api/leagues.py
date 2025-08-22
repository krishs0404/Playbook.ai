from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from typing import List, Dict, Any, Optional
from core.db import get_db, League, Roster
from core.logging import logger
from core.config import settings
from data.providers.sleeper import SleeperProvider
import asyncio

router = APIRouter(prefix="/leagues", tags=["leagues"])


@router.get("/")
async def get_leagues(db: Session = Depends(get_db)) -> List[Dict[str, Any]]:
    """
    Get all leagues for the configured Sleeper user.
    
    Returns:
        List of league information
    """
    try:
        # Get user from Sleeper
        async with SleeperProvider() as sleeper:
            user = await sleeper.get_user(settings.SLEEPER_USERNAME)
            
            if not user:
                raise HTTPException(status_code=404, detail="Sleeper user not found")
            
            # Get user's leagues
            leagues = await sleeper.get_user_leagues(user['user_id'], settings.SEASON)
            
            if not leagues:
                return []
            
            # Process and upsert leagues
            league_data = []
            for league_info in leagues:
                try:
                    # Check if league already exists
                    existing_league = db.query(League).filter(
                        League.league_id == league_info['league_id']
                    ).first()
                    
                    if existing_league:
                        # Update existing league
                        existing_league.name = league_info.get('name', existing_league.name)
                        existing_league.scoring_settings = league_info.get('scoring_settings', {})
                        existing_league.roster_positions = league_info.get('roster_positions', {})
                        league_data.append({
                            'id': existing_league.id,
                            'league_id': existing_league.league_id,
                            'name': existing_league.name,
                            'season': existing_league.season,
                            'host': existing_league.host
                        })
                    else:
                        # Create new league
                        new_league = League(
                            host=league_info.get('host', 'unknown'),
                            league_id=league_info['league_id'],
                            season=league_info.get('season', settings.SEASON),
                            name=league_info.get('name', 'Unknown League'),
                            scoring_settings_json=league_info.get('scoring_settings', {}),
                            roster_positions_json=league_info.get('roster_positions', {})
                        )
                        db.add(new_league)
                        db.flush()  # Get the ID
                        
                        league_data.append({
                            'id': new_league.id,
                            'league_id': new_league.league_id,
                            'name': new_league.name,
                            'season': new_league.season,
                            'host': new_league.host
                        })
                        
                        # Get and store rosters for this league
                        rosters = await sleeper.get_league_rosters(league_info['league_id'])
                        for roster_info in rosters:
                            existing_roster = db.query(Roster).filter(
                                Roster.league_id == league_info['league_id'],
                                Roster.roster_id == roster_info['roster_id']
                            ).first()
                            
                            if not existing_roster:
                                new_roster = Roster(
                                    league_id=league_info['league_id'],
                                    roster_id=roster_info['roster_id'],
                                    team_name=roster_info.get('metadata', {}).get('team_name', f"Team {roster_info['roster_id']}"),
                                    owner_user_id=roster_info.get('owner_id', 'unknown')
                                )
                                db.add(new_roster)
                
                except Exception as e:
                    logger.error(f"Error processing league {league_info.get('league_id')}: {e}")
                    continue
            
            # Commit all changes
            db.commit()
            
            logger.info(f"Retrieved {len(league_data)} leagues for user {settings.SLEEPER_USERNAME}")
            return league_data
            
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error getting leagues: {e}")
        raise HTTPException(status_code=500, detail="Internal server error")


@router.get("/{league_id}")
async def get_league_details(
    league_id: str,
    db: Session = Depends(get_db)
) -> Dict[str, Any]:
    """
    Get detailed information for a specific league.
    
    Args:
        league_id: League ID
    
    Returns:
        League details
    """
    try:
        # Get league from database
        league = db.query(League).filter(League.league_id == league_id).first()
        
        if not league:
            raise HTTPException(status_code=404, detail="League not found")
        
        # Get additional info from Sleeper
        async with SleeperProvider() as sleeper:
            league_info = await sleeper.get_league_info(league_id)
            
            if league_info:
                # Update league with latest info
                league.name = league_info.get('name', league.name)
                league.scoring_settings = league_info.get('scoring_settings', {})
                league.roster_positions = league_info.get('roster_positions', {})
                db.commit()
        
        # Get rosters for this league
        rosters = db.query(Roster).filter(Roster.league_id == league_id).all()
        
        return {
            'id': league.id,
            'league_id': league.league_id,
            'name': league.name,
            'season': league.season,
            'host': league.host,
            'scoring_settings': league.scoring_settings,
            'roster_positions': league.roster_positions,
            'rosters': [
                {
                    'roster_id': roster.roster_id,
                    'team_name': roster.team_name,
                    'owner_user_id': roster.owner_user_id
                }
                for roster in rosters
            ]
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error getting league details for {league_id}: {e}")
        raise HTTPException(status_code=500, detail="Internal server error")


@router.get("/{league_id}/rosters")
async def get_league_rosters(
    league_id: str,
    db: Session = Depends(get_db)
) -> List[Dict[str, Any]]:
    """
    Get all rosters for a specific league.
    
    Args:
        league_id: League ID
    
    Returns:
        List of roster information
    """
    try:
        # Get rosters from database
        rosters = db.query(Roster).filter(Roster.league_id == league_id).all()
        
        if not rosters:
            raise HTTPException(status_code=404, detail="No rosters found for this league")
        
        return [
            {
                'roster_id': roster.roster_id,
                'team_name': roster.team_name,
                'owner_user_id': roster.owner_user_id
            }
            for roster in rosters
        ]
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error getting rosters for league {league_id}: {e}")
        raise HTTPException(status_code=500, detail="Internal server error")
