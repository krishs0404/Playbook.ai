import pytest
from domain.scoring import compute_points, normalize_sleeper_scoring, get_default_scoring


class TestScoring:
    """Test cases for fantasy football scoring calculations."""
    
    def test_default_scoring(self):
        """Test default PPR scoring settings."""
        scoring = get_default_scoring()
        
        assert scoring['pass_yd'] == 0.04
        assert scoring['pass_td'] == 4.0
        assert scoring['rush_yd'] == 0.1
        assert scoring['rush_td'] == 6.0
        assert scoring['rec_yd'] == 0.1
        assert scoring['rec_td'] == 6.0
        assert scoring['rec'] == 1.0  # PPR
        assert scoring['fum'] == -2.0
    
    def test_compute_points_passing(self):
        """Test passing statistics scoring."""
        scoring = get_default_scoring()
        
        # Test QB performance
        qb_stats = {
            'pass_yd': 300,
            'pass_td': 2,
            'pass_int': 1
        }
        
        points = compute_points(qb_stats, scoring)
        expected = (300 * 0.04) + (2 * 4.0) + (1 * -2.0)  # 12 + 8 - 2 = 18
        assert points == 18.0
    
    def test_compute_points_rushing(self):
        """Test rushing statistics scoring."""
        scoring = get_default_scoring()
        
        # Test RB performance
        rb_stats = {
            'rush_yd': 120,
            'rush_td': 1,
            'rec': 3,
            'rec_yd': 25
        }
        
        points = compute_points(rb_stats, scoring)
        expected = (120 * 0.1) + (1 * 6.0) + (3 * 1.0) + (25 * 0.1)  # 12 + 6 + 3 + 2.5 = 23.5
        assert points == 23.5
    
    def test_compute_points_receiving(self):
        """Test receiving statistics scoring."""
        scoring = get_default_scoring()
        
        # Test WR performance
        wr_stats = {
            'rec': 8,
            'rec_yd': 95,
            'rec_td': 1
        }
        
        points = compute_points(wr_stats, scoring)
        expected = (8 * 1.0) + (95 * 0.1) + (1 * 6.0)  # 8 + 9.5 + 6 = 23.5
        assert points == 23.5
    
    def test_compute_points_kicking(self):
        """Test kicking statistics scoring."""
        scoring = get_default_scoring()
        
        # Test K performance
        k_stats = {
            'fg_20_29': 1,
            'fg_40_49': 2,
            'pat': 3
        }
        
        points = compute_points(k_stats, scoring)
        expected = (1 * 3.0) + (2 * 4.0) + (3 * 1.0)  # 3 + 8 + 3 = 14
        assert points == 14.0
    
    def test_compute_points_defense(self):
        """Test defense statistics scoring."""
        scoring = get_default_scoring()
        
        # Test DEF performance
        def_stats = {
            'def_td': 1,
            'def_int': 2,
            'def_sack': 3,
            'def_pa': 14,
            'def_yds': 250
        }
        
        points = compute_points(def_stats, scoring)
        # 6 + 4 + 3 + 1 + 2 = 16 (def_pa_14_20 = 1, def_yds_200_299 = 2)
        expected = 6.0 + 4.0 + 3.0 + 1.0 + 2.0
        assert points == expected
    
    def test_compute_points_missing_stats(self):
        """Test scoring with missing statistics."""
        scoring = get_default_scoring()
        
        # Test with minimal stats
        minimal_stats = {'rush_yd': 50}
        points = compute_points(minimal_stats, scoring)
        assert points == 5.0  # 50 * 0.1
        
        # Test with empty stats
        empty_stats = {}
        points = compute_points(empty_stats, scoring)
        assert points == 0.0
    
    def test_normalize_sleeper_scoring(self):
        """Test Sleeper scoring normalization."""
        sleeper_scoring = {
            'pass_yd': 0.05,  # Custom passing yards
            'rec': 0.5,       # Half PPR
            'rush_td': 7.0    # Custom rushing TD
        }
        
        normalized = normalize_sleeper_scoring(sleeper_scoring)
        
        # Custom values should be applied
        assert normalized['pass_yd'] == 0.05
        assert normalized['rec'] == 0.5
        assert normalized['rush_td'] == 7.0
        
        # Default values should remain
        assert normalized['pass_td'] == 4.0
        assert normalized['rush_yd'] == 0.1
        assert normalized['fum'] == -2.0
    
    def test_normalize_empty_scoring(self):
        """Test normalization with empty scoring settings."""
        normalized = normalize_sleeper_scoring({})
        
        # Should use all defaults
        assert normalized['pass_yd'] == 0.04
        assert normalized['rec'] == 0.0  # No PPR by default
        assert normalized['rush_td'] == 6.0


if __name__ == "__main__":
    pytest.main([__file__])
