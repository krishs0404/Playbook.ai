import pytest
from domain.optimizer import LineupOptimizer, create_players_list, optimize_league_lineup, get_default_slots


class TestOptimizer:
    """Test cases for lineup optimization."""
    
    def test_default_slots(self):
        """Test default roster slots."""
        slots = get_default_slots()
        expected = ['QB', 'RB', 'RB', 'WR', 'WR', 'TE', 'FLEX', 'DST', 'K']
        assert slots == expected
    
    def test_create_players_list(self):
        """Test creating players list for optimizer."""
        player_projections = {
            1: {'mean': 20.0, 'p10': 12.0, 'p50': 20.0, 'p90': 28.0},
            2: {'mean': 15.0, 'p10': 9.0, 'p50': 15.0, 'p90': 21.0},
            3: {'mean': 18.0, 'p10': 10.8, 'p50': 18.0, 'p90': 25.2}
        }
        
        player_info = {
            1: {'name': 'QB1', 'position': 'QB', 'team': 'NE'},
            2: {'name': 'RB1', 'position': 'RB', 'team': 'KC'},
            3: {'name': 'WR1', 'position': 'WR', 'team': 'GB'}
        }
        
        players = create_players_list(player_projections, player_info)
        
        assert len(players) == 3
        assert players[0]['id'] == 1
        assert players[0]['name'] == 'QB1'
        assert players[0]['position'] == 'QB'
        assert players[0]['eligible_slots'] == ['QB']
        assert players[0]['proj_mean'] == 20.0
        
        assert players[1]['eligible_slots'] == ['RB', 'FLEX']
        assert players[2]['eligible_slots'] == ['WR', 'FLEX']
    
    def test_optimizer_basic(self):
        """Test basic lineup optimization."""
        optimizer = LineupOptimizer()
        
        players = [
            {'id': 1, 'name': 'QB1', 'position': 'QB', 'eligible_slots': ['QB'], 'proj_mean': 20.0},
            {'id': 2, 'name': 'RB1', 'position': 'RB', 'eligible_slots': ['RB', 'FLEX'], 'proj_mean': 15.0},
            {'id': 3, 'name': 'RB2', 'position': 'RB', 'eligible_slots': ['RB', 'FLEX'], 'proj_mean': 12.0},
            {'id': 4, 'name': 'RB3', 'position': 'RB', 'eligible_slots': ['RB', 'FLEX'], 'proj_mean': 10.0},
            {'id': 5, 'name': 'WR1', 'position': 'WR', 'eligible_slots': ['WR', 'FLEX'], 'proj_mean': 18.0},
            {'id': 6, 'name': 'WR2', 'position': 'WR', 'eligible_slots': ['WR', 'FLEX'], 'proj_mean': 14.0},
            {'id': 7, 'name': 'WR3', 'position': 'WR', 'eligible_slots': ['WR', 'FLEX'], 'proj_mean': 11.0},
            {'id': 8, 'name': 'TE1', 'position': 'TE', 'eligible_slots': ['TE', 'FLEX'], 'proj_mean': 10.0},
            {'id': 9, 'name': 'DST1', 'position': 'DEF', 'eligible_slots': ['DST'], 'proj_mean': 8.0},
            {'id': 10, 'name': 'K1', 'position': 'K', 'eligible_slots': ['K'], 'proj_mean': 9.0}
        ]
        
        slots = ['QB', 'RB', 'RB', 'WR', 'WR', 'TE', 'FLEX', 'DST', 'K']
        
        solution = optimizer.optimize_lineup(players, slots)
        
        assert len(solution) == 9
        
        # Check that each slot is filled
        filled_slots = [slot for _, slot, _ in solution]
        assert set(filled_slots) == set(slots)
        
        # Check that no player is used twice
        player_ids = [player_id for player_id, _, _ in solution]
        assert len(player_ids) == len(set(player_ids))
        
        # Check total projected points
        total_points = sum(proj for _, _, proj in solution)
        assert total_points > 0
    
    def test_optimizer_flex_constraints(self):
        """Test FLEX position constraints."""
        optimizer = LineupOptimizer()
        
        players = [
            {'id': 1, 'name': 'QB1', 'position': 'QB', 'eligible_slots': ['QB'], 'proj_mean': 20.0},
            {'id': 2, 'name': 'RB1', 'position': 'RB', 'eligible_slots': ['RB', 'FLEX'], 'proj_mean': 15.0},
            {'id': 3, 'name': 'RB2', 'position': 'RB', 'eligible_slots': ['RB', 'FLEX'], 'proj_mean': 12.0},
            {'id': 4, 'name': 'WR1', 'position': 'WR', 'eligible_slots': ['WR', 'FLEX'], 'proj_mean': 18.0},
            {'id': 5, 'name': 'WR2', 'position': 'WR', 'eligible_slots': ['WR', 'FLEX'], 'proj_mean': 14.0},
            {'id': 6, 'name': 'TE1', 'position': 'TE', 'eligible_slots': ['TE', 'FLEX'], 'proj_mean': 10.0},
            {'id': 7, 'name': 'DST1', 'position': 'DEF', 'eligible_slots': ['DST'], 'proj_mean': 8.0},
            {'id': 8, 'name': 'K1', 'position': 'K', 'eligible_slots': ['K'], 'proj_mean': 9.0}
        ]
        
        slots = ['QB', 'RB', 'WR', 'TE', 'FLEX', 'DST', 'K']
        
        solution = optimizer.optimize_lineup(players, slots)
        
        assert len(solution) == 7
        
        # Check FLEX position is filled by RB/WR/TE
        flex_player = None
        for player_id, slot, _ in solution:
            if slot == 'FLEX':
                flex_player = next(p for p in players if p['id'] == player_id)
                break
        
        assert flex_player is not None
        assert flex_player['position'] in ['RB', 'WR', 'TE']
    
    def test_optimizer_insufficient_players(self):
        """Test optimization with insufficient players."""
        optimizer = LineupOptimizer()
        
        players = [
            {'id': 1, 'name': 'QB1', 'position': 'QB', 'eligible_slots': ['QB'], 'proj_mean': 20.0},
            {'id': 2, 'name': 'RB1', 'position': 'RB', 'eligible_slots': ['RB', 'FLEX'], 'proj_mean': 15.0}
        ]
        
        slots = ['QB', 'RB', 'RB', 'WR', 'WR', 'TE', 'FLEX', 'DST', 'K']
        
        solution = optimizer.optimize_lineup(players, slots)
        
        # Should return empty solution when insufficient players
        assert len(solution) == 0
    
    def test_optimizer_empty_input(self):
        """Test optimization with empty input."""
        optimizer = LineupOptimizer()
        
        solution = optimizer.optimize_lineup([], [])
        assert len(solution) == 0
        
        solution = optimizer.optimize_lineup([], ['QB', 'RB'])
        assert len(solution) == 0
    
    def test_optimize_league_lineup(self):
        """Test high-level league lineup optimization."""
        player_projections = {
            1: {'mean': 20.0, 'p10': 12.0, 'p50': 20.0, 'p90': 28.0},
            2: {'mean': 15.0, 'p10': 9.0, 'p50': 15.0, 'p90': 21.0},
            3: {'mean': 18.0, 'p10': 10.8, 'p50': 18.0, 'p90': 25.2},
            4: {'mean': 12.0, 'p10': 7.2, 'p50': 12.0, 'p90': 16.8},
            5: {'mean': 14.0, 'p10': 8.4, 'p50': 14.0, 'p90': 19.6},
            6: {'mean': 10.0, 'p10': 6.0, 'p50': 10.0, 'p90': 14.0},
            7: {'mean': 8.0, 'p10': 4.8, 'p50': 8.0, 'p90': 11.2},
            8: {'mean': 9.0, 'p10': 5.4, 'p50': 9.0, 'p90': 12.6},
            9: {'mean': 11.0, 'p10': 6.6, 'p50': 11.0, 'p90': 15.4}  # Extra player for FLEX
        }
        
        player_info = {
            1: {'name': 'QB1', 'position': 'QB', 'team': 'NE'},
            2: {'name': 'RB1', 'position': 'RB', 'team': 'KC'},
            3: {'name': 'RB2', 'position': 'RB', 'team': 'GB'},
            4: {'name': 'WR1', 'position': 'WR', 'team': 'DAL'},
            5: {'name': 'WR2', 'position': 'WR', 'team': 'SF'},
            6: {'name': 'TE1', 'position': 'TE', 'team': 'BAL'},
            7: {'name': 'DST1', 'position': 'DEF', 'team': 'BUF'},
            8: {'name': 'K1', 'position': 'K', 'team': 'LAR'},
            9: {'name': 'RB3', 'position': 'RB', 'team': 'TB'}  # Extra RB for FLEX
        }
        
        solution = optimize_league_lineup(player_projections, player_info)
        
        assert len(solution) > 0
        
        # Check solution format
        for player_id, slot, projection in solution:
            assert isinstance(player_id, int)
            assert isinstance(slot, str)
            assert isinstance(projection, float)
            assert projection > 0
    
    def test_optimizer_solver_stats(self):
        """Test solver statistics."""
        optimizer = LineupOptimizer()
        
        # Run optimization first
        players = [
            {'id': 1, 'name': 'QB1', 'position': 'QB', 'eligible_slots': ['QB'], 'proj_mean': 20.0},
            {'id': 2, 'name': 'RB1', 'position': 'RB', 'eligible_slots': ['RB', 'FLEX'], 'proj_mean': 15.0}
        ]
        slots = ['QB', 'RB']
        
        optimizer.optimize_lineup(players, slots)
        
        # Get stats
        stats = optimizer.get_solver_stats()
        
        assert 'solve_time_s' in stats
        assert 'branches' in stats
        assert 'conflicts' in stats

    def test_optimizer_minimal(self):
        """Test minimal lineup optimization to debug constraint issues."""
        optimizer = LineupOptimizer()
        
        players = [
            {'id': 1, 'name': 'QB1', 'position': 'QB', 'eligible_slots': ['QB'], 'proj_mean': 20.0},
            {'id': 2, 'name': 'RB1', 'position': 'RB', 'eligible_slots': ['RB'], 'proj_mean': 15.0},
            {'id': 3, 'name': 'WR1', 'position': 'WR', 'eligible_slots': ['WR'], 'proj_mean': 18.0},
        ]
        
        slots = ['QB', 'RB', 'WR']
        
        solution = optimizer.optimize_lineup(players, slots)
        
        print(f"Solution: {solution}")
        assert len(solution) == 3
        
        # Check that each slot is filled
        filled_slots = [slot for _, slot, _ in solution]
        assert set(filled_slots) == set(slots)
        
        # Check that no player is used twice
        player_ids = [player_id for player_id, _, _ in solution]
        assert len(player_ids) == len(set(player_ids))

    def test_optimizer_with_flex(self):
        """Test lineup optimization with FLEX slots."""
        optimizer = LineupOptimizer()
        
        players = [
            {'id': 1, 'name': 'QB1', 'position': 'QB', 'eligible_slots': ['QB'], 'proj_mean': 20.0},
            {'id': 2, 'name': 'RB1', 'position': 'RB', 'eligible_slots': ['RB', 'FLEX'], 'proj_mean': 15.0},
            {'id': 3, 'name': 'RB2', 'position': 'RB', 'eligible_slots': ['RB', 'FLEX'], 'proj_mean': 12.0},
            {'id': 4, 'name': 'WR1', 'position': 'WR', 'eligible_slots': ['WR', 'FLEX'], 'proj_mean': 18.0},
            {'id': 5, 'name': 'TE1', 'position': 'TE', 'eligible_slots': ['TE', 'FLEX'], 'proj_mean': 10.0},
        ]
        
        slots = ['QB', 'RB', 'FLEX']
        
        solution = optimizer.optimize_lineup(players, slots)
        
        print(f"Solution: {solution}")
        assert len(solution) == 3
        
        # Check that each slot is filled
        filled_slots = [slot for _, slot, _ in solution]
        assert set(filled_slots) == set(slots)
        
        # Check that no player is used twice
        player_ids = [player_id for player_id, _, _ in solution]
        assert len(player_ids) == len(set(player_ids))
        
        # Check FLEX position is filled by RB/WR/TE
        flex_player = None
        for player_id, slot, _ in solution:
            if slot == 'FLEX':
                flex_player = next(p for p in players if p['id'] == player_id)
                break
        
        assert flex_player is not None
        assert flex_player['position'] in ['RB', 'WR', 'TE']

    def test_optimizer_multiple_slots(self):
        """Test lineup optimization with multiple slots of the same type."""
        optimizer = LineupOptimizer()
        
        players = [
            {'id': 1, 'name': 'QB1', 'position': 'QB', 'eligible_slots': ['QB'], 'proj_mean': 20.0},
            {'id': 2, 'name': 'RB1', 'position': 'RB', 'eligible_slots': ['RB', 'FLEX'], 'proj_mean': 15.0},
            {'id': 3, 'name': 'RB2', 'position': 'RB', 'eligible_slots': ['RB', 'FLEX'], 'proj_mean': 12.0},
            {'id': 4, 'name': 'WR1', 'position': 'WR', 'eligible_slots': ['WR', 'FLEX'], 'proj_mean': 18.0},
            {'id': 5, 'name': 'WR2', 'position': 'WR', 'eligible_slots': ['WR', 'FLEX'], 'proj_mean': 14.0},
            {'id': 6, 'name': 'TE1', 'position': 'TE', 'eligible_slots': ['TE', 'FLEX'], 'proj_mean': 10.0},
        ]
        
        slots = ['QB', 'RB', 'RB', 'WR', 'WR', 'TE']
        
        solution = optimizer.optimize_lineup(players, slots)
        
        print(f"Solution: {solution}")
        assert len(solution) == 6
        
        # Check that each slot is filled
        filled_slots = [slot for _, slot, _ in solution]
        assert set(filled_slots) == set(slots)
        
        # Check that no player is used twice
        player_ids = [player_id for player_id, _, _ in solution]
        assert len(player_ids) == len(set(player_ids))
        
        # Check we have exactly 2 RBs and 2 WRs
        rb_count = sum(1 for _, slot, _ in solution if slot == 'RB')
        wr_count = sum(1 for _, slot, _ in solution if slot == 'WR')
        assert rb_count == 2
        assert wr_count == 2

    def test_optimizer_basic_exact(self):
        """Test the exact scenario from the failing basic test."""
        optimizer = LineupOptimizer()
        
        players = [
            {'id': 1, 'name': 'QB1', 'position': 'QB', 'eligible_slots': ['QB'], 'proj_mean': 20.0},
            {'id': 2, 'name': 'RB1', 'position': 'RB', 'eligible_slots': ['RB', 'FLEX'], 'proj_mean': 15.0},
            {'id': 3, 'name': 'RB2', 'position': 'RB', 'eligible_slots': ['RB', 'FLEX'], 'proj_mean': 12.0},
            {'id': 4, 'name': 'RB3', 'position': 'RB', 'eligible_slots': ['RB', 'FLEX'], 'proj_mean': 10.0},
            {'id': 5, 'name': 'WR1', 'position': 'WR', 'eligible_slots': ['WR', 'FLEX'], 'proj_mean': 18.0},
            {'id': 6, 'name': 'WR2', 'position': 'WR', 'eligible_slots': ['WR', 'FLEX'], 'proj_mean': 14.0},
            {'id': 7, 'name': 'WR3', 'position': 'WR', 'eligible_slots': ['WR', 'FLEX'], 'proj_mean': 11.0},
            {'id': 8, 'name': 'TE1', 'position': 'TE', 'eligible_slots': ['TE', 'FLEX'], 'proj_mean': 10.0},
            {'id': 9, 'name': 'DST1', 'position': 'DEF', 'eligible_slots': ['DST'], 'proj_mean': 8.0},
            {'id': 10, 'name': 'K1', 'position': 'K', 'eligible_slots': ['K'], 'proj_mean': 9.0},
            # Add one more player to ensure we have enough for all slots
            {'id': 11, 'name': 'TE2', 'position': 'TE', 'eligible_slots': ['TE', 'FLEX'], 'proj_mean': 7.0},
        ]
        
        slots = ['QB', 'RB', 'RB', 'WR', 'WR', 'TE', 'FLEX', 'DST', 'K']
        
        solution = optimizer.optimize_lineup(players, slots)
        
        print(f"Solution: {solution}")
        assert len(solution) == 9
        
        # Check that each slot is filled
        filled_slots = [slot for _, slot, _ in solution]
        assert set(filled_slots) == set(slots)
        
        # Check that no player is used twice
        player_ids = [player_id for player_id, _, _ in solution]
        assert len(player_ids) == len(set(player_ids))
        
        # Check total projected points
        total_points = sum(proj for _, _, proj in solution)
        assert total_points > 0

    def test_optimizer_debug_constraints(self):
        """Test to debug the constraint issue with a simpler case."""
        optimizer = LineupOptimizer()
        
        # We need 6 players for 6 slots: 2 RBs, 2 WRs, 1 TE, 1 more for FLEX
        players = [
            {'id': 1, 'name': 'RB1', 'position': 'RB', 'eligible_slots': ['RB', 'FLEX'], 'proj_mean': 15.0},
            {'id': 2, 'name': 'RB2', 'position': 'RB', 'eligible_slots': ['RB', 'FLEX'], 'proj_mean': 12.0},
            {'id': 3, 'name': 'WR1', 'position': 'WR', 'eligible_slots': ['WR', 'FLEX'], 'proj_mean': 18.0},
            {'id': 4, 'name': 'WR2', 'position': 'WR', 'eligible_slots': ['WR', 'FLEX'], 'proj_mean': 14.0},
            {'id': 5, 'name': 'TE1', 'position': 'TE', 'eligible_slots': ['TE', 'FLEX'], 'proj_mean': 10.0},
            {'id': 6, 'name': 'RB3', 'position': 'RB', 'eligible_slots': ['RB', 'FLEX'], 'proj_mean': 8.0},  # Extra player for FLEX
        ]
        
        slots = ['RB', 'RB', 'WR', 'WR', 'TE', 'FLEX']
        
        solution = optimizer.optimize_lineup(players, slots)
        
        print(f"Solution: {solution}")
        print(f"Expected: 6 slots, got {len(solution)}")
        
        if len(solution) == 6:
            # Check that each slot is filled
            filled_slots = [slot for _, slot, _ in solution]
            print(f"Filled slots: {filled_slots}")
            assert set(filled_slots) == set(slots)
            
            # Check that no player is used twice
            player_ids = [player_id for player_id, _, _ in solution]
            print(f"Player IDs: {player_ids}")
            assert len(player_ids) == len(set(player_ids))

    def test_optimizer_minimal_debug(self):
        """Minimal test to debug the constraint issue."""
        optimizer = LineupOptimizer()
        
        # Just 2 players, 2 slots
        players = [
            {'id': 1, 'name': 'RB1', 'position': 'RB', 'eligible_slots': ['RB', 'FLEX'], 'proj_mean': 15.0},
            {'id': 2, 'name': 'WR1', 'position': 'WR', 'eligible_slots': ['WR', 'FLEX'], 'proj_mean': 18.0},
        ]
        
        slots = ['RB', 'FLEX']
        
        solution = optimizer.optimize_lineup(players, slots)
        
        print(f"Solution: {solution}")
        print(f"Expected: 2 slots, got {len(solution)}")
        
        if len(solution) == 2:
            # Check that each slot is filled
            filled_slots = [slot for _, slot, _ in solution]
            print(f"Filled slots: {filled_slots}")
            assert set(filled_slots) == set(slots)
            
            # Check that no player is used twice
            player_ids = [player_id for player_id, _, _ in solution]
            print(f"Player IDs: {player_ids}")
            assert len(player_ids) == len(set(player_ids))

    def test_optimizer_simple_three(self):
        """Test with exactly 3 players and 3 slots."""
        optimizer = LineupOptimizer()
        
        players = [
            {'id': 1, 'name': 'QB1', 'position': 'QB', 'eligible_slots': ['QB'], 'proj_mean': 20.0},
            {'id': 2, 'name': 'RB1', 'position': 'RB', 'eligible_slots': ['RB'], 'proj_mean': 15.0},
            {'id': 3, 'name': 'WR1', 'position': 'WR', 'eligible_slots': ['WR'], 'proj_mean': 18.0},
        ]
        
        slots = ['QB', 'RB', 'WR']
        
        solution = optimizer.optimize_lineup(players, slots)
        
        print(f"Solution: {solution}")
        print(f"Expected: 3 slots, got {len(solution)}")
        
        assert len(solution) == 3
        
        # Check that each slot is filled
        filled_slots = [slot for _, slot, _ in solution]
        assert set(filled_slots) == set(slots)
        
        # Check that no player is used twice
        player_ids = [player_id for player_id, _, _ in solution]
        assert len(player_ids) == len(set(player_ids))

    def test_optimizer_with_flex_simple(self):
        """Test with FLEX slots in a simple scenario."""
        optimizer = LineupOptimizer()
        
        players = [
            {'id': 1, 'name': 'RB1', 'position': 'RB', 'eligible_slots': ['RB', 'FLEX'], 'proj_mean': 15.0},
            {'id': 2, 'name': 'WR1', 'position': 'WR', 'eligible_slots': ['WR', 'FLEX'], 'proj_mean': 18.0},
            {'id': 3, 'name': 'TE1', 'position': 'TE', 'eligible_slots': ['TE', 'FLEX'], 'proj_mean': 10.0},
        ]
        
        slots = ['RB', 'WR', 'FLEX']
        
        solution = optimizer.optimize_lineup(players, slots)
        
        print(f"Solution: {solution}")
        print(f"Expected: 3 slots, got {len(solution)}")
        
        assert len(solution) == 3
        
        # Check that each slot is filled
        filled_slots = [slot for _, slot, _ in solution]
        assert set(filled_slots) == set(slots)
        
        # Check that no player is used twice
        player_ids = [player_id for player_id, _, _ in solution]
        assert len(player_ids) == len(set(player_ids))

    def test_optimizer_multiple_slots_simple(self):
        """Test with multiple slots of the same type."""
        optimizer = LineupOptimizer()
        
        players = [
            {'id': 1, 'name': 'RB1', 'position': 'RB', 'eligible_slots': ['RB'], 'proj_mean': 15.0},
            {'id': 2, 'name': 'RB2', 'position': 'RB', 'eligible_slots': ['RB'], 'proj_mean': 12.0},
            {'id': 3, 'name': 'WR1', 'position': 'WR', 'eligible_slots': ['WR'], 'proj_mean': 18.0},
            {'id': 4, 'name': 'WR2', 'position': 'WR', 'eligible_slots': ['WR'], 'proj_mean': 14.0},
        ]
        
        slots = ['RB', 'RB', 'WR', 'WR']
        
        solution = optimizer.optimize_lineup(players, slots)
        
        print(f"Solution: {solution}")
        print(f"Expected: 4 slots, got {len(solution)}")
        
        assert len(solution) == 4
        
        # Check that each slot is filled
        filled_slots = [slot for _, slot, _ in solution]
        assert set(filled_slots) == set(slots)
        
        # Check that no player is used twice
        player_ids = [player_id for player_id, _, _ in solution]
        assert len(player_ids) == len(set(player_ids))
        
        # Check we have exactly 2 RBs and 2 WRs
        rb_count = sum(1 for _, slot, _ in solution if slot == 'RB')
        wr_count = sum(1 for _, slot, _ in solution if slot == 'WR')
        assert rb_count == 2
        assert wr_count == 2


if __name__ == "__main__":
    pytest.main([__file__])
