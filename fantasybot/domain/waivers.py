from typing import Dict, List, Any, Optional, Tuple
from sqlalchemy.orm import Session
from core.db import Player, Roster, RosterPlayer, ProjectionsWeekly
from core.logging import logger
from domain.projections import get_player_projection
import pandas as pd


def build_available_pool(db: Session, league_id: str, week: int) -> List[Player]:
    """
    Build available player pool (all players minus rostered players).
    
    Args:
        db: Database session
        league_id: League ID
        week: Current week
    
    Returns:
        List of available players
    """
    try:
        # Get all rostered player IDs for the league
        rostered_players = db.query(RosterPlayer).join(Roster).filter(
            Roster.league_id == league_id,
            RosterPlayer.week == week
        ).all()
        
        rostered_player_ids = {rp.player_id for rp in rostered_players}
        
        # Get all players not on rosters
        available_players = db.query(Player).filter(
            ~Player.id.in_(rostered_player_ids),
            Player.position.in_(['QB', 'RB', 'WR', 'TE', 'K', 'DEF'])
        ).all()
        
        logger.info(f"Available pool: {len(available_players)} players")
        return available_players
        
    except Exception as e:
        logger.error(f"Error building available pool: {e}")
        return []


def compute_replacement_level(
    db: Session,
    league_id: str,
    position: str,
    week: int
) -> float:
    """
    Compute replacement level for a position in a league.
    
    Args:
        db: Database session
        league_id: League ID
        position: Player position
        week: Current week
    
    Returns:
        Replacement level projection
    """
    try:
        # Get league info to determine roster positions
        league = db.query(Roster).filter(Roster.league_id == league_id).first()
        if not league:
            return 0.0
        
        # Get all players of this position
        position_players = db.query(Player).filter(Player.position == position).all()
        
        if not position_players:
            return 0.0
        
        # Get projections for all players of this position
        projections = []
        for player in position_players:
            proj = get_player_projection(db, player.id, week)
            if proj and proj.get('mean', 0) > 0:
                projections.append(proj['mean'])
        
        if not projections:
            return 0.0
        
        # Sort projections and find replacement level
        projections.sort(reverse=True)
        
        # Estimate replacement level based on league size
        # For MVP, use a simple heuristic: 20th percentile for most positions
        replacement_index = min(len(projections) - 1, int(len(projections) * 0.2))
        replacement_level = projections[replacement_index]
        
        logger.debug(f"Replacement level for {position}: {replacement_level:.2f}")
        return replacement_level
        
    except Exception as e:
        logger.error(f"Error computing replacement level for {position}: {e}")
        return 0.0


def calculate_vor(
    db: Session,
    player_id: int,
    position: str,
    league_id: str,
    week: int
) -> float:
    """
    Calculate Value Over Replacement (VOR) for a player.
    
    Args:
        db: Database session
        player_id: Player ID
        position: Player position
        league_id: League ID
        week: Current week
    
    Returns:
        VOR value
    """
    try:
        # Get player projection
        projection = get_player_projection(db, player_id, week)
        if not projection:
            return 0.0
        
        player_proj = projection.get('mean', 0.0)
        
        # Get replacement level
        replacement_level = compute_replacement_level(db, league_id, position, week)
        
        # Calculate VOR
        vor = player_proj - replacement_level
        
        logger.debug(f"VOR for player {player_id}: {vor:.2f} (proj: {player_proj:.2f}, replacement: {replacement_level:.2f})")
        return vor
        
    except Exception as e:
        logger.error(f"Error calculating VOR for player {player_id}: {e}")
        return 0.0


def suggest_drop_candidate(
    db: Session,
    league_id: str,
    roster_id: str,
    week: int
) -> Optional[Dict[str, Any]]:
    """
    Suggest a drop candidate from a roster.
    
    Args:
        db: Database session
        league_id: League ID
        roster_id: Roster ID
        week: Current week
    
    Returns:
        Drop candidate info or None
    """
    try:
        # Get roster players
        roster_players = db.query(RosterPlayer).filter(
            RosterPlayer.roster_id == roster_id,
            RosterPlayer.week == week,
            RosterPlayer.status.in_(['bench'])  # Only consider bench players
        ).all()
        
        if not roster_players:
            return None
        
        # Get projections for bench players
        bench_projections = []
        for rp in roster_players:
            player = db.query(Player).filter(Player.id == rp.player_id).first()
            if not player:
                continue
            
            proj = get_player_projection(db, player.id, week)
            if proj:
                bench_projections.append({
                    'player_id': player.id,
                    'name': player.name,
                    'position': player.position,
                    'team': player.team,
                    'projection': proj.get('mean', 0.0)
                })
        
        if not bench_projections:
            return None
        
        # Find player with lowest projection
        worst_player = min(bench_projections, key=lambda x: x['projection'])
        
        logger.info(f"Suggested drop: {worst_player['name']} ({worst_player['projection']:.2f} pts)")
        return worst_player
        
    except Exception as e:
        logger.error(f"Error suggesting drop candidate: {e}")
        return None


def get_waiver_suggestions(
    db: Session,
    league_id: str,
    week: int,
    max_suggestions: int = 10
) -> List[Dict[str, Any]]:
    """
    Get waiver wire suggestions using VOR.
    
    Args:
        db: Database session
        league_id: League ID
        week: Current week
        max_suggestions: Maximum number of suggestions to return
    
    Returns:
        List of waiver suggestions
    """
    try:
        # Build available pool
        available_players = build_available_pool(db, league_id, week)
        
        if not available_players:
            logger.warning("No available players found for waiver suggestions")
            return []
        
        # Calculate VOR for each available player
        suggestions = []
        for player in available_players:
            vor = calculate_vor(db, player.id, player.position, league_id, week)
            
            if vor > 0:  # Only suggest players with positive VOR
                proj = get_player_projection(db, player.id, week)
                suggestions.append({
                    'player_id': player.id,
                    'name': player.name,
                    'position': player.position,
                    'team': player.team,
                    'projection': proj.get('mean', 0.0) if proj else 0.0,
                    'vor': vor,
                    'justification': f"Projected {proj.get('mean', 0.0):.1f} points with {vor:.1f} VOR"
                })
        
        # Sort by VOR (descending)
        suggestions.sort(key=lambda x: x['vor'], reverse=True)
        
        # Limit to max suggestions
        suggestions = suggestions[:max_suggestions]
        
        logger.info(f"Generated {len(suggestions)} waiver suggestions")
        return suggestions
        
    except Exception as e:
        logger.error(f"Error getting waiver suggestions: {e}")
        return []


def get_team_waiver_analysis(
    db: Session,
    league_id: str,
    roster_id: str,
    week: int
) -> Dict[str, Any]:
    """
    Get comprehensive waiver analysis for a specific team.
    
    Args:
        db: Database session
        league_id: League ID
        roster_id: Roster ID
        week: Current week
    
    Returns:
        Team waiver analysis
    """
    try:
        # Get waiver suggestions
        suggestions = get_waiver_suggestions(db, league_id, week)
        
        # Get drop candidate
        drop_candidate = suggest_drop_candidate(db, league_id, roster_id, week)
        
        # Get roster info
        roster = db.query(Roster).filter(Roster.roster_id == roster_id).first()
        
        analysis = {
            'team_name': roster.team_name if roster else 'Unknown',
            'suggestions': suggestions,
            'drop_candidate': drop_candidate,
            'week': week
        }
        
        logger.info(f"Generated waiver analysis for team {roster.team_name if roster else 'Unknown'}")
        return analysis
        
    except Exception as e:
        logger.error(f"Error getting team waiver analysis: {e}")
        return {
            'team_name': 'Unknown',
            'suggestions': [],
            'drop_candidate': None,
            'week': week
        }
