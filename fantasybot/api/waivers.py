from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from typing import List, Dict, Any, Optional
from core.db import get_db, League, Roster
from core.logging import logger
from domain.waivers import get_waiver_suggestions, get_team_waiver_analysis, suggest_drop_candidate

router = APIRouter(prefix="/waivers", tags=["waivers"])


@router.get("/")
async def get_waiver_suggestions_endpoint(
    league_id: str = Query(..., description="League ID"),
    week: int = Query(..., description="Week number"),
    max_suggestions: int = Query(10, description="Maximum number of suggestions"),
    db: Session = Depends(get_db)
) -> Dict[str, Any]:
    """
    Get waiver wire suggestions for a league.
    
    Args:
        league_id: League ID
        week: Week number
        max_suggestions: Maximum number of suggestions to return
    
    Returns:
        Waiver suggestions with VOR analysis
    """
    try:
        # Validate league exists
        league = db.query(League).filter(League.league_id == league_id).first()
        if not league:
            raise HTTPException(status_code=404, detail="League not found")
        
        # Get waiver suggestions
        suggestions = get_waiver_suggestions(db, league_id, week, max_suggestions)
        
        if not suggestions:
            return {
                'league_id': league_id,
                'week': week,
                'suggestions': [],
                'count': 0,
                'message': 'No waiver suggestions available'
            }
        
        return {
            'league_id': league_id,
            'week': week,
            'suggestions': suggestions,
            'count': len(suggestions)
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error getting waiver suggestions: {e}")
        raise HTTPException(status_code=500, detail="Internal server error")


@router.get("/team")
async def get_team_waiver_analysis_endpoint(
    league_id: str = Query(..., description="League ID"),
    roster_id: str = Query(..., description="Roster ID"),
    week: int = Query(..., description="Week number"),
    max_suggestions: int = Query(10, description="Maximum number of suggestions"),
    db: Session = Depends(get_db)
) -> Dict[str, Any]:
    """
    Get comprehensive waiver analysis for a specific team.
    
    Args:
        league_id: League ID
        roster_id: Roster ID
        week: Week number
        max_suggestions: Maximum number of suggestions
    
    Returns:
        Team waiver analysis with suggestions and drop candidate
    """
    try:
        # Validate league exists
        league = db.query(League).filter(League.league_id == league_id).first()
        if not league:
            raise HTTPException(status_code=404, detail="League not found")
        
        # Validate roster exists
        roster = db.query(Roster).filter(
            Roster.league_id == league_id,
            Roster.roster_id == roster_id
        ).first()
        if not roster:
            raise HTTPException(status_code=404, detail="Roster not found")
        
        # Get team waiver analysis
        analysis = get_team_waiver_analysis(db, league_id, roster_id, week)
        
        # Limit suggestions if needed
        if len(analysis.get('suggestions', [])) > max_suggestions:
            analysis['suggestions'] = analysis['suggestions'][:max_suggestions]
        
        return analysis
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error getting team waiver analysis: {e}")
        raise HTTPException(status_code=500, detail="Internal server error")


@router.get("/drop-candidate")
async def get_drop_candidate_endpoint(
    league_id: str = Query(..., description="League ID"),
    roster_id: str = Query(..., description="Roster ID"),
    week: int = Query(..., description="Week number"),
    db: Session = Depends(get_db)
) -> Dict[str, Any]:
    """
    Get suggested drop candidate for a team.
    
    Args:
        league_id: League ID
        roster_id: Roster ID
        week: Week number
    
    Returns:
        Drop candidate information
    """
    try:
        # Validate league exists
        league = db.query(League).filter(League.league_id == league_id).first()
        if not league:
            raise HTTPException(status_code=404, detail="League not found")
        
        # Validate roster exists
        roster = db.query(Roster).filter(
            Roster.league_id == league_id,
            Roster.roster_id == roster_id
        ).first()
        if not roster:
            raise HTTPException(status_code=404, detail="Roster not found")
        
        # Get drop candidate
        drop_candidate = suggest_drop_candidate(db, league_id, roster_id, week)
        
        if not drop_candidate:
            return {
                'league_id': league_id,
                'roster_id': roster_id,
                'week': week,
                'drop_candidate': None,
                'message': 'No drop candidate found'
            }
        
        return {
            'league_id': league_id,
            'roster_id': roster_id,
            'week': week,
            'drop_candidate': drop_candidate
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error getting drop candidate: {e}")
        raise HTTPException(status_code=500, detail="Internal server error")


@router.get("/league-analysis")
async def get_league_waiver_analysis(
    league_id: str = Query(..., description="League ID"),
    week: int = Query(..., description="Week number"),
    max_suggestions: int = Query(5, description="Maximum suggestions per team"),
    db: Session = Depends(get_db)
) -> Dict[str, Any]:
    """
    Get waiver analysis for all teams in a league.
    
    Args:
        league_id: League ID
        week: Week number
        max_suggestions: Maximum suggestions per team
    
    Returns:
        League-wide waiver analysis
    """
    try:
        # Validate league exists
        league = db.query(League).filter(League.league_id == league_id).first()
        if not league:
            raise HTTPException(status_code=404, detail="League not found")
        
        # Get all rosters in the league
        rosters = db.query(Roster).filter(Roster.league_id == league_id).all()
        
        if not rosters:
            raise HTTPException(status_code=404, detail="No rosters found for this league")
        
        # Get analysis for each team
        team_analyses = []
        for roster in rosters:
            try:
                analysis = get_team_waiver_analysis(db, league_id, roster.roster_id, week)
                
                # Limit suggestions
                if len(analysis.get('suggestions', [])) > max_suggestions:
                    analysis['suggestions'] = analysis['suggestions'][:max_suggestions]
                
                team_analyses.append(analysis)
                
            except Exception as e:
                logger.error(f"Error analyzing team {roster.roster_id}: {e}")
                continue
        
        return {
            'league_id': league_id,
            'week': week,
            'league_name': league.name,
            'teams': team_analyses,
            'total_teams': len(team_analyses)
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error getting league waiver analysis: {e}")
        raise HTTPException(status_code=500, detail="Internal server error")
