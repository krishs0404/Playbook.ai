import pandas as pd
import numpy as np
from typing import Dict, List, Any, Optional, Tuple
from sqlalchemy.orm import Session
from core.db import WeeklyStats, ProjectionsWeekly, Player
from core.logging import logger
from domain.scoring import compute_points, normalize_sleeper_scoring


def compute_defense_vs_pos(df_weekly_stats: pd.DataFrame) -> Dict[Tuple[str, str], float]:
    """
    Compute opponent difficulty: average fantasy points allowed to that position vs league average.
    
    Args:
        df_weekly_stats: DataFrame with columns [player_id, week, fantasy_points, opp_team, position]
    
    Returns:
        Dictionary mapping (opp_team, position) -> adjustment_factor (capped to [0.8, 1.2])
    """
    try:
        if df_weekly_stats.empty:
            return {}
        
        # Calculate league average by position
        league_avg = df_weekly_stats.groupby('position')['fantasy_points'].mean()
        
        # Calculate team average by position
        team_avg = df_weekly_stats.groupby(['opp_team', 'position'])['fantasy_points'].mean()
        
        # Calculate adjustment factors
        adj_factors = {}
        for (team, pos), avg_points in team_avg.items():
            if pos in league_avg and league_avg[pos] > 0:
                adj_factor = avg_points / league_avg[pos]
                # Cap adjustment factor between 0.8 and 1.2
                adj_factor = max(0.8, min(1.2, adj_factor))
                adj_factors[(team, pos)] = adj_factor
        
        logger.info(f"Computed defense adjustments for {len(adj_factors)} team-position combinations")
        return adj_factors
        
    except Exception as e:
        logger.error(f"Error computing defense adjustments: {e}")
        return {}


def rolling_projection(db: Session, player_id: int, week: int, window: int = 3) -> float:
    """
    Calculate rolling average projection for a player.
    
    Args:
        db: Database session
        player_id: Player ID
        week: Target week
        window: Number of recent games to average
    
    Returns:
        Rolling average fantasy points
    """
    try:
        # Get recent weekly stats for the player
        recent_stats = db.query(WeeklyStats).filter(
            WeeklyStats.player_id == player_id,
            WeeklyStats.week < week,
            WeeklyStats.fantasy_points.isnot(None)
        ).order_by(WeeklyStats.week.desc()).limit(window).all()
        
        if not recent_stats:
            logger.warning(f"No recent stats found for player {player_id}")
            return 0.0
        
        # Calculate average
        avg_points = sum(stat.fantasy_points for stat in recent_stats) / len(recent_stats)
        
        logger.debug(f"Rolling projection for player {player_id}: {avg_points:.2f} (last {len(recent_stats)} games)")
        return round(avg_points, 2)
        
    except Exception as e:
        logger.error(f"Error calculating rolling projection for player {player_id}: {e}")
        return 0.0


def project_week(
    db: Session,
    player_id: int,
    week: int,
    position: str,
    opp_team: Optional[str] = None,
    base_projection: Optional[float] = None,
    adj_factor: float = 1.0
) -> Dict[str, float]:
    """
    Generate weekly projection for a player.
    
    Args:
        db: Database session
        player_id: Player ID
        week: Target week
        position: Player position
        opp_team: Opponent team
        base_projection: Base projection (if None, calculated from rolling average)
        adj_factor: Opponent adjustment factor
    
    Returns:
        Dictionary with mean, p10, p50, p90 projections
    """
    try:
        # Calculate base projection if not provided
        if base_projection is None:
            base_projection = rolling_projection(db, player_id, week)
        
        # Apply opponent adjustment
        mean = base_projection * adj_factor
        
        # Set simple quantiles (MVP heuristic)
        p10 = mean * 0.6  # Floor
        p50 = mean        # Median
        p90 = mean * 1.4  # Ceiling
        
        projection = {
            'mean': round(mean, 2),
            'p10': round(p10, 2),
            'p50': round(p50, 2),
            'p90': round(p90, 2)
        }
        
        logger.debug(f"Projection for player {player_id} week {week}: {projection}")
        return projection
        
    except Exception as e:
        logger.error(f"Error projecting week for player {player_id}: {e}")
        return {'mean': 0.0, 'p10': 0.0, 'p50': 0.0, 'p90': 0.0}


def generate_all_projections(db: Session, league_id: str, week: int) -> Dict[int, Dict[str, float]]:
    """
    Generate projections for all rostered players in a league.
    
    Args:
        db: Database session
        league_id: League ID
        week: Target week
    
    Returns:
        Dictionary mapping player_id -> projection
    """
    try:
        from core.db import Roster, RosterPlayer
        
        # Get all rostered players for the league
        rostered_players = db.query(RosterPlayer).join(Roster).filter(
            Roster.league_id == league_id,
            RosterPlayer.week == week
        ).all()
        
        if not rostered_players:
            logger.warning(f"No rostered players found for league {league_id} week {week}")
            return {}
        
        # Get defense adjustments
        weekly_stats = db.query(WeeklyStats).filter(
            WeeklyStats.week < week
        ).all()
        
        if weekly_stats:
            df_stats = pd.DataFrame([
                {
                    'player_id': stat.player_id,
                    'week': stat.week,
                    'fantasy_points': stat.fantasy_points,
                    'opp_team': stat.stats.get('opp_team'),
                    'position': stat.stats.get('position')
                }
                for stat in weekly_stats
                if stat.stats.get('opp_team') and stat.stats.get('position')
            ])
            
            defense_adjustments = compute_defense_vs_pos(df_stats)
        else:
            defense_adjustments = {}
        
        projections = {}
        
        for roster_player in rostered_players:
            player = db.query(Player).filter(Player.id == roster_player.player_id).first()
            if not player:
                continue
            
            # Get opponent adjustment factor
            adj_factor = 1.0
            if player.team and (player.team, player.position) in defense_adjustments:
                adj_factor = defense_adjustments[(player.team, player.position)]
            
            # Generate projection
            projection = project_week(
                db=db,
                player_id=player.id,
                week=week,
                position=player.position,
                opp_team=player.team,
                adj_factor=adj_factor
            )
            
            projections[player.id] = projection
            
            # Upsert projection to database
            existing_proj = db.query(ProjectionsWeekly).filter(
                ProjectionsWeekly.player_id == player.id,
                ProjectionsWeekly.week == week
            ).first()
            
            if existing_proj:
                existing_proj.mean = projection['mean']
                existing_proj.p10 = projection['p10']
                existing_proj.p50 = projection['p50']
                existing_proj.p90 = projection['p90']
            else:
                new_proj = ProjectionsWeekly(
                    player_id=player.id,
                    week=week,
                    season=2024,  # TODO: Get from config
                    mean=projection['mean'],
                    p10=projection['p10'],
                    p50=projection['p50'],
                    p90=projection['p90'],
                    model_tag='rolling_avg'
                )
                db.add(new_proj)
        
        db.commit()
        logger.info(f"Generated projections for {len(projections)} players in league {league_id} week {week}")
        return projections
        
    except Exception as e:
        logger.error(f"Error generating projections for league {league_id}: {e}")
        db.rollback()
        return {}


def get_player_projection(db: Session, player_id: int, week: int) -> Optional[Dict[str, float]]:
    """
    Get existing projection for a player, or generate if not exists.
    
    Args:
        db: Database session
        player_id: Player ID
        week: Target week
    
    Returns:
        Projection dictionary or None
    """
    try:
        # Check if projection exists
        projection = db.query(ProjectionsWeekly).filter(
            ProjectionsWeekly.player_id == player_id,
            ProjectionsWeekly.week == week
        ).first()
        
        if projection:
            return {
                'mean': projection.mean,
                'p10': projection.p10,
                'p50': projection.p50,
                'p90': projection.p90
            }
        
        # Generate new projection
        player = db.query(Player).filter(Player.id == player_id).first()
        if not player:
            return None
        
        return project_week(db, player_id, week, player.position)
        
    except Exception as e:
        logger.error(f"Error getting projection for player {player_id}: {e}")
        return None
