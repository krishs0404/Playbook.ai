from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from typing import List, Dict, Any, Optional
from core.db import get_db, League, Roster, RosterPlayer, Player
from core.logging import logger
from domain.projections import generate_all_projections, get_player_projection
from domain.optimizer import optimize_league_lineup
import time

router = APIRouter(prefix="/lineup", tags=["lineup"])


@router.get("/suggestion")
async def get_lineup_suggestion(
    league_id: str = Query(..., description="League ID"),
    week: int = Query(..., description="Week number"),
    roster_id: Optional[str] = Query(None, description="Specific roster ID (optional)"),
    db: Session = Depends(get_db)
) -> Dict[str, Any]:
    """
    Get optimal lineup suggestion for a league and week.
    
    Args:
        league_id: League ID
        week: Week number
        roster_id: Optional specific roster ID
    
    Returns:
        Lineup suggestion with projected points
    """
    start_time = time.time()
    
    try:
        # Validate league exists
        league = db.query(League).filter(League.league_id == league_id).first()
        if not league:
            raise HTTPException(status_code=404, detail="League not found")
        
        # Get roster positions from league settings
        roster_positions = league.roster_positions
        if not roster_positions:
            # Use default slots if not configured
            slots = ['QB', 'RB', 'RB', 'WR', 'WR', 'TE', 'FLEX', 'DST', 'K']
        else:
            # Convert roster positions to slot list
            slots = []
            for pos, count in roster_positions.items():
                if pos == 'RB' and count > 1:
                    slots.extend(['RB'] * count)
                elif pos == 'WR' and count > 1:
                    slots.extend(['WR'] * count)
                else:
                    slots.append(pos)
        
        # Get rosters to process
        if roster_id:
            # Specific roster
            rosters = db.query(Roster).filter(
                Roster.league_id == league_id,
                Roster.roster_id == roster_id
            ).all()
        else:
            # All rosters in league
            rosters = db.query(Roster).filter(Roster.league_id == league_id).all()
        
        if not rosters:
            raise HTTPException(status_code=404, detail="No rosters found")
        
        results = []
        
        for roster in rosters:
            try:
                # Get roster players for this week
                roster_players = db.query(RosterPlayer).filter(
                    RosterPlayer.roster_id == roster.roster_id,
                    RosterPlayer.week == week
                ).all()
                
                if not roster_players:
                    logger.warning(f"No roster players found for roster {roster.roster_id} week {week}")
                    continue
                
                # Get player info and projections
                player_projections = {}
                player_info = {}
                
                for rp in roster_players:
                    player = db.query(Player).filter(Player.id == rp.player_id).first()
                    if not player:
                        continue
                    
                    # Get or generate projection
                    projection = get_player_projection(db, player.id, week)
                    if projection:
                        player_projections[player.id] = projection
                        player_info[player.id] = {
                            'name': player.name,
                            'position': player.position,
                            'team': player.team
                        }
                
                if not player_projections:
                    logger.warning(f"No projections available for roster {roster.roster_id}")
                    continue
                
                # Optimize lineup
                optimal_lineup = optimize_league_lineup(player_projections, player_info, slots)
                
                if not optimal_lineup:
                    logger.warning(f"No optimal lineup found for roster {roster.roster_id}")
                    continue
                
                # Calculate total projected points
                total_projected = sum(proj for _, _, proj in optimal_lineup)
                
                # Format lineup by position
                lineup_by_position = {}
                for player_id, slot, projection in optimal_lineup:
                    player = player_info[player_id]
                    lineup_by_position[slot] = {
                        'player_id': player_id,
                        'name': player['name'],
                        'position': player['position'],
                        'team': player['team'],
                        'projection': projection
                    }
                
                # Get current starters (if available)
                current_starters = []
                for rp in roster_players:
                    if rp.status == 'starter':
                        player = db.query(Player).filter(Player.id == rp.player_id).first()
                        if player:
                            proj = player_projections.get(player.id, {}).get('mean', 0.0)
                            current_starters.append({
                                'player_id': player.id,
                                'name': player.name,
                                'position': player.position,
                                'team': player.team,
                                'projection': proj
                            })
                
                current_total = sum(starter['projection'] for starter in current_starters)
                improvement = total_projected - current_total
                
                roster_result = {
                    'roster_id': roster.roster_id,
                    'team_name': roster.team_name,
                    'week': week,
                    'total_projected': round(total_projected, 2),
                    'current_total': round(current_total, 2),
                    'improvement': round(improvement, 2),
                    'optimal_lineup': lineup_by_position,
                    'current_starters': current_starters
                }
                
                results.append(roster_result)
                
            except Exception as e:
                logger.error(f"Error processing roster {roster.roster_id}: {e}")
                continue
        
        if not results:
            raise HTTPException(status_code=404, detail="No lineup suggestions generated")
        
        # If specific roster requested, return single result
        if roster_id and len(results) == 1:
            result = results[0]
        else:
            # Return all results
            result = {
                'league_id': league_id,
                'week': week,
                'rosters': results
            }
        
        # Add timing info
        result['processing_time_ms'] = round((time.time() - start_time) * 1000, 2)
        
        logger.info(f"Generated lineup suggestions for {len(results)} roster(s) in {result['processing_time_ms']}ms")
        return result
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error generating lineup suggestion: {e}")
        raise HTTPException(status_code=500, detail="Internal server error")


@router.get("/projections")
async def get_player_projections(
    league_id: str = Query(..., description="League ID"),
    week: int = Query(..., description="Week number"),
    db: Session = Depends(get_db)
) -> Dict[str, Any]:
    """
    Get projections for all rostered players in a league.
    
    Args:
        league_id: League ID
        week: Week number
    
    Returns:
        Player projections
    """
    try:
        # Validate league exists
        league = db.query(League).filter(League.league_id == league_id).first()
        if not league:
            raise HTTPException(status_code=404, detail="League not found")
        
        # Generate projections for all rostered players
        projections = generate_all_projections(db, league_id, week)
        
        if not projections:
            raise HTTPException(status_code=404, detail="No projections available")
        
        # Get player info for projections
        player_info = {}
        for player_id in projections.keys():
            player = db.query(Player).filter(Player.id == player_id).first()
            if player:
                player_info[player_id] = {
                    'name': player.name,
                    'position': player.position,
                    'team': player.team
                }
        
        # Format response
        formatted_projections = {}
        for player_id, projection in projections.items():
            if player_id in player_info:
                info = player_info[player_id]
                formatted_projections[player_id] = {
                    'name': info['name'],
                    'position': info['position'],
                    'team': info['team'],
                    'projection': projection
                }
        
        return {
            'league_id': league_id,
            'week': week,
            'projections': formatted_projections,
            'count': len(formatted_projections)
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error getting projections: {e}")
        raise HTTPException(status_code=500, detail="Internal server error")
