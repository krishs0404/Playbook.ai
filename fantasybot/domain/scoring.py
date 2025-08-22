from typing import Dict, Any, Optional
from core.logging import logger


def normalize_sleeper_scoring(scoring_settings: Dict[str, Any]) -> Dict[str, float]:
    """
    Normalize Sleeper scoring settings into a standardized format.
    """
    normalized = {
        'pass_yd': 0.04,
        'pass_td': 4.0,
        'pass_int': -2.0,
        'rush_yd': 0.1,
        'rush_td': 6.0,
        'rec_yd': 0.1,
        'rec_td': 6.0,
        'rec': 0.0,  # PPR
        'fum': -2.0,
        'fum_lost': -2.0,
        'fg_0_19': 3.0,
        'fg_20_29': 3.0,
        'fg_30_39': 3.0,
        'fg_40_49': 4.0,
        'fg_50': 5.0,
        'pat': 1.0,
        'def_td': 6.0,
        'def_int': 2.0,
        'def_fum_rec': 2.0,
        'def_sack': 1.0,
        'def_safe': 2.0,
        'def_pa_0': 10.0,
        'def_pa_1_6': 7.0,
        'def_pa_7_13': 4.0,
        'def_pa_14_20': 1.0,
        'def_pa_21_27': 0.0,
        'def_pa_28_34': -1.0,
        'def_pa_35': -4.0,
        'def_yds_0_99': 5.0,
        'def_yds_100_199': 3.0,
        'def_yds_200_299': 2.0,
        'def_yds_300_349': 0.0,
        'def_yds_350_399': -1.0,
        'def_yds_400_449': -3.0,
        'def_yds_450': -5.0,
    }
    
    # Override with league-specific settings
    if scoring_settings:
        for key, value in scoring_settings.items():
            if key in normalized:
                normalized[key] = float(value)
    
    return normalized


def compute_points(statline: Dict[str, Any], scoring: Dict[str, float]) -> float:
    """
    Compute fantasy points from player statistics using scoring settings.
    
    Args:
        statline: Dictionary containing player statistics
        scoring: Dictionary containing scoring rules
    
    Returns:
        Total fantasy points
    """
    try:
        points = 0.0
        
        # Passing stats
        if 'pass_yd' in statline:
            points += statline.get('pass_yd', 0) * scoring.get('pass_yd', 0.04)
        if 'pass_td' in statline:
            points += statline.get('pass_td', 0) * scoring.get('pass_td', 4.0)
        if 'pass_int' in statline:
            points += statline.get('pass_int', 0) * scoring.get('pass_int', -2.0)
        
        # Rushing stats
        if 'rush_yd' in statline:
            points += statline.get('rush_yd', 0) * scoring.get('rush_yd', 0.1)
        if 'rush_td' in statline:
            points += statline.get('rush_td', 0) * scoring.get('rush_td', 6.0)
        
        # Receiving stats
        if 'rec_yd' in statline:
            points += statline.get('rec_yd', 0) * scoring.get('rec_yd', 0.1)
        if 'rec_td' in statline:
            points += statline.get('rec_td', 0) * scoring.get('rec_td', 6.0)
        if 'rec' in statline:
            points += statline.get('rec', 0) * scoring.get('rec', 1.0)  # PPR
        
        # Fumbles
        if 'fum' in statline:
            points += statline.get('fum', 0) * scoring.get('fum', -2.0)
        if 'fum_lost' in statline:
            points += statline.get('fum_lost', 0) * scoring.get('fum_lost', -2.0)
        
        # Kicking stats
        if 'fg_0_19' in statline:
            points += statline.get('fg_0_19', 0) * scoring.get('fg_0_19', 3.0)
        if 'fg_20_29' in statline:
            points += statline.get('fg_20_29', 0) * scoring.get('fg_20_29', 3.0)
        if 'fg_30_39' in statline:
            points += statline.get('fg_30_39', 0) * scoring.get('fg_30_39', 3.0)
        if 'fg_40_49' in statline:
            points += statline.get('fg_40_49', 0) * scoring.get('fg_40_49', 4.0)
        if 'fg_50' in statline:
            points += statline.get('fg_50', 0) * scoring.get('fg_50', 5.0)
        if 'pat' in statline:
            points += statline.get('pat', 0) * scoring.get('pat', 1.0)
        
        # Defense stats
        if 'def_td' in statline:
            points += statline.get('def_td', 0) * scoring.get('def_td', 6.0)
        if 'def_int' in statline:
            points += statline.get('def_int', 0) * scoring.get('def_int', 2.0)
        if 'def_fum_rec' in statline:
            points += statline.get('def_fum_rec', 0) * scoring.get('def_fum_rec', 2.0)
        if 'def_sack' in statline:
            points += statline.get('def_sack', 0) * scoring.get('def_sack', 1.0)
        if 'def_safe' in statline:
            points += statline.get('def_safe', 0) * scoring.get('def_safe', 2.0)
        
        # Defense stats - only process if any defense stat is present
        has_defense_stats = any(key.startswith('def_') for key in statline.keys())
        if has_defense_stats:
            # Defense points against
            pa = statline.get('def_pa', 0)
            if pa == 0:
                points += scoring.get('def_pa_0', 10.0)
            elif 1 <= pa <= 6:
                points += scoring.get('def_pa_1_6', 7.0)
            elif 7 <= pa <= 13:
                points += scoring.get('def_pa_7_13', 4.0)
            elif 14 <= pa <= 20:
                points += scoring.get('def_pa_14_20', 1.0)
            elif 21 <= pa <= 27:
                points += scoring.get('def_pa_21_27', 0.0)
            elif 28 <= pa <= 34:
                points += scoring.get('def_pa_28_34', -1.0)
            elif pa >= 35:
                points += scoring.get('def_pa_35', -4.0)
            
            # Defense yards against
            ya = statline.get('def_yds', 0)
            if ya <= 99:
                points += scoring.get('def_yds_0_99', 5.0)
            elif 100 <= ya <= 199:
                points += scoring.get('def_yds_100_199', 3.0)
            elif 200 <= ya <= 299:
                points += scoring.get('def_yds_200_299', 2.0)
            elif 300 <= ya <= 349:
                points += scoring.get('def_yds_300_349', 0.0)
            elif 350 <= ya <= 399:
                points += scoring.get('def_yds_350_399', -1.0)
            elif 400 <= ya <= 449:
                points += scoring.get('def_yds_400_449', -3.0)
            elif ya >= 450:
                points += scoring.get('def_yds_450', -5.0)
        
        return round(points, 2)
        
    except Exception as e:
        logger.error(f"Error computing points for statline {statline}: {e}")
        return 0.0


def get_default_scoring() -> Dict[str, float]:
    """Get default PPR scoring settings."""
    return {
        'pass_yd': 0.04,
        'pass_td': 4.0,
        'pass_int': -2.0,
        'rush_yd': 0.1,
        'rush_td': 6.0,
        'rec_yd': 0.1,
        'rec_td': 6.0,
        'rec': 1.0,  # PPR
        'fum': -2.0,
        'fum_lost': -2.0,
        'fg_0_19': 3.0,
        'fg_20_29': 3.0,
        'fg_30_39': 3.0,
        'fg_40_49': 4.0,
        'fg_50': 5.0,
        'pat': 1.0,
        'def_td': 6.0,
        'def_int': 2.0,
        'def_fum_rec': 2.0,
        'def_sack': 1.0,
        'def_safe': 2.0,
        'def_pa_0': 10.0,
        'def_pa_1_6': 7.0,
        'def_pa_7_13': 4.0,
        'def_pa_14_20': 1.0,
        'def_pa_21_27': 0.0,
        'def_pa_28_34': -1.0,
        'def_pa_35': -4.0,
        'def_yds_0_99': 5.0,
        'def_yds_100_199': 3.0,
        'def_yds_200_299': 2.0,
        'def_yds_300_349': 0.0,
        'def_yds_350_399': -1.0,
        'def_yds_400_449': -3.0,
        'def_yds_450': -5.0,
    }
