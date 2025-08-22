# domain/optimizer.py
from __future__ import annotations

from typing import Dict, List, Any, Optional, Tuple, Iterable
from ortools.sat.python import cp_model

try:
    # Use your existing logger if available
    from core.logging import logger
except Exception:  # pragma: no cover
    import logging
    logging.basicConfig(level=logging.INFO)
    logger = logging.getLogger("optimizer")

# Eligibility sets
FLEX_POSITIONS = {"RB", "WR", "TE"}
SFLEX_POSITIONS = {"QB", "RB", "WR", "TE"}  # Superflex (a.k.a. SFLEX)

# Useful aliases seen in some datasets
DST_ALIASES = {"DST", "D/ST", "DEF", "DEFENSE"}


def normalize_position(pos: str) -> str:
    """Normalize position strings to canonical labels used in slots."""
    if not pos:
        return "UNK"
    p = pos.upper()
    if p in DST_ALIASES:
        return "DST"
    return p


class LineupOptimizer:
    """
    Optimizer for fantasy football lineups using OR-Tools CP-SAT.

    Inputs:
        players: list of dicts:
           {
             'id': int,
             'name': str,
             'position': 'QB'|'RB'|'WR'|'TE'|'DST'|'K',
             'team': str | None,
             'eligible_slots': List[str],   # e.g., ['RB','FLEX']
             'proj_mean': float,            # primary weight
             # Optional extras:
             'proj_p90': float,             # used for tie-break if enabled
             'proj_sd': float,              # used for risk aversion if enabled
           }
        slots: list of slot labels like:
           ['QB','RB','RB','WR','WR','TE','FLEX','DST','K']
    """

    def __init__(self):
        self.model: Optional[cp_model.CpModel] = None
        self.solver: Optional[cp_model.CpSolver] = None
        self.last_status = None

    def optimize_lineup(
        self,
        players: List[Dict[str, Any]],
        slots: List[str],
        max_players_per_slot: Optional[Dict[str, int]] = None,
        risk_lambda: float = 0.0,
        tie_break_by_p90: bool = False,
        time_limit_s: float = 5.0,
        workers: Optional[int] = None,
        random_seed: int = 42,
        lock_ids: Optional[Iterable[int]] = None,
        exclude_ids: Optional[Iterable[int]] = None,
        max_from_team: Optional[int] = None,
    ) -> List[Tuple[int, str, float]]:
        """
        Build and solve the CP-SAT model and return a list of (player_id, slot, proj_mean)
        for the chosen starters. Returns [] on infeasible or failure.
        """
        try:
            if not players or not slots:
                logger.warning("No players or slots provided for optimization")
                return []

            lock_ids = set(lock_ids or [])
            exclude_ids = set(exclude_ids or [])

            # Required count per slot label (supports duplicates e.g., 2x RB)
            slot_counts: Dict[str, int] = {}
            for slot in slots:
                slot_counts[slot] = slot_counts.get(slot, 0) + 1

            logger.info(
                "Starting optimization with %d players and %d slots",
                len(players),
                len(slots),
            )
            logger.info("Slot requirements: %s", slot_counts)

            # Quick feasibility: count eligible players per slot label
            available_players_per_slot: Dict[str, int] = {}
            for slot in set(slots):
                eligible_count = sum(
                    1
                    for p in players
                    if (slot in p.get("eligible_slots", []))
                    and (p["id"] not in exclude_ids)
                )
                available_players_per_slot[slot] = eligible_count
            logger.info("Available players per slot: %s", available_players_per_slot)

            for slot, need in slot_counts.items():
                have = available_players_per_slot.get(slot, 0)
                if have < need:
                    logger.error(
                        "Insufficient players for slot %s: need %d, have %d",
                        slot, need, have
                    )
                    return []

            # Build model
            self.model = cp_model.CpModel()
            self.solver = cp_model.CpSolver()

            # Decision variables: x[(i, j)] = 1 if player i is assigned to slot index j
            x: Dict[Tuple[int, int], cp_model.IntVar] = {}
            for i, p in enumerate(players):
                if p["id"] in exclude_ids:
                    continue
                elig = set(p.get("eligible_slots", []))
                for j, slot in enumerate(slots):
                    if slot in elig:
                        x[(i, j)] = self.model.NewBoolVar(f"x_{i}_{j}")

            # Each slot exactly one player
            for j, slot in enumerate(slots):
                elig_players = [i for i, _p in enumerate(players) if (i, j) in x]
                if not elig_players:
                    logger.error("No eligible players for slot %s", slot)
                    return []
                self.model.Add(sum(x[(i, j)] for i in elig_players) == 1)

            # Each player at most one slot
            for i, _p in enumerate(players):
                elig_slots = [j for j, _slot in enumerate(slots) if (i, j) in x]
                if elig_slots:
                    self.model.Add(sum(x[(i, j)] for j in elig_slots) <= 1)

            # Locks: force specific players to appear somewhere
            for i, p in enumerate(players):
                if p["id"] in lock_ids:
                    elig_slots = [j for j in range(len(slots)) if (i, j) in x]
                    if not elig_slots:
                        logger.error("Locked player %s has no eligible slots", p.get("name"))
                        return []
                    self.model.Add(sum(x[(i, j)] for j in elig_slots) == 1)

            # Safety: constrain FLEX / SUPERFLEX (if present in slot labels)
            for j, slot in enumerate(slots):
                if slot == "FLEX":
                    for i, p in enumerate(players):
                        if (i, j) in x and normalize_position(p.get("position")) not in FLEX_POSITIONS:
                            self.model.Add(x[(i, j)] == 0)
                if slot in ("SFLEX", "SUPERFLEX"):
                    for i, p in enumerate(players):
                        if (i, j) in x and normalize_position(p.get("position")) not in SFLEX_POSITIONS:
                            self.model.Add(x[(i, j)] == 0)

            # Optional: at-most constraints by slot label (rarely needed)
            if max_players_per_slot:
                for label, cap in max_players_per_slot.items():
                    indices = [(i, j) for (i, j) in x.keys() if slots[j] == label]
                    if indices:
                        self.model.Add(sum(x[idx] for idx in indices) <= cap)

            # Optional: cap number of players from the same NFL team (stacking limit)
            if max_from_team is not None and max_from_team > 0:
                # Build map team -> decision vars
                team_to_vars: Dict[str, List[cp_model.IntVar]] = {}
                for (i, j), var in x.items():
                    team = players[i].get("team")
                    if team:
                        team_to_vars.setdefault(team, []).append(var)
                for team, vars_for_team in team_to_vars.items():
                    self.model.Add(sum(vars_for_team) <= max_from_team)

            # Objective: maximize total projected value with optional risk aversion and p90 tie-break
            # Primary weight: proj_mean
            # Risk-adjusted: mean - risk_lambda * sd (if sd available)
            # Tie-break: add tiny weight of p90 so equals on mean prefer higher ceiling
            SCALE_PRIMARY = 10000  # big scale so small tie-break doesn't affect primary
            SCALE_TIE = 1          # tiny secondary weight

            objective_terms = []
            for i, p in enumerate(players):
                if all((i, j) not in x for j in range(len(slots))):
                    continue

                mean = float(p.get("proj_mean", 0.0))
                sd = float(p.get("proj_sd", 0.0)) if risk_lambda > 0 else 0.0
                p90 = float(p.get("proj_p90", 0.0)) if tie_break_by_p90 else 0.0

                value = (mean - risk_lambda * sd)
                primary = int(round(max(0.0, value) * SCALE_PRIMARY))
                tie = int(round(max(0.0, p90) * SCALE_TIE)) if tie_break_by_p90 else 0

                weight = primary + tie  # integer weight for each (player,slot) assignment

                if weight <= 0:
                    # Still allow zero-weight vars to satisfy locks if any; they won't help objective
                    pass

                for j in range(len(slots)):
                    if (i, j) in x:
                        if weight:
                            objective_terms.append(weight * x[(i, j)])

            if not objective_terms:
                logger.error("No valid assignments possible (empty objective).")
                return []

            # Directly maximize the linear sum (avoid bounded IntVar caps)
            self.model.Maximize(sum(objective_terms))

            # Solver params
            self.solver.parameters.max_time_in_seconds = float(time_limit_s)
            if workers and workers > 0:
                self.solver.parameters.num_search_workers = int(workers)
            self.solver.parameters.random_seed = int(random_seed)

            logger.info("Model created, attempting to solve...")
            status = self.solver.Solve(self.model)
            self.last_status = status
            logger.info("Solver status: %s", self.solver.StatusName(status))

            if status in (cp_model.OPTIMAL, cp_model.FEASIBLE):
                solution: List[Tuple[int, str, float]] = []
                for i, p in enumerate(players):
                    for j, slot in enumerate(slots):
                        if (i, j) in x and self.solver.Value(x[(i, j)]) == 1:
                            solution.append((p["id"], slot, float(p.get("proj_mean", 0.0))))

                total_points = sum(proj for _, _, proj in solution)
                logger.info(
                    "Optimization successful: %d starters, %.2f total pts",
                    len(solution),
                    total_points,
                )
                return solution

            if status == cp_model.INFEASIBLE:
                logger.error("Model is infeasible - constraints cannot be satisfied")
                self._debug_infeasibility(players, slots, available_players_per_slot, slot_counts)
            else:
                logger.error("Optimization failed (status: %s)", self.solver.StatusName(status))
            return []

        except Exception as e:
            logger.exception("Error in lineup optimization: %s", e)
            return []

    def _debug_infeasibility(
        self,
        players: List[Dict[str, Any]],
        slots: List[str],
        available_players_per_slot: Dict[str, int],
        slot_counts: Dict[str, int],
    ) -> None:
        """Debug helper to identify infeasibility issues."""
        logger.error("=== INFEASIBILITY DEBUG ===")
        logger.error("Total players: %d", len(players))
        logger.error("Total slots: %d", len(slots))
        logger.error("Slot counts: %s", slot_counts)
        logger.error("Available players per slot: %s", available_players_per_slot)

        if len(players) < len(slots):
            logger.error("Not enough players overall: %d < %d", len(players), len(slots))

        for slot, required in slot_counts.items():
            available = available_players_per_slot.get(slot, 0)
            if available < required:
                logger.error("Slot %s: need %d, have %d", slot, required, available)
                eligible_players = [p for p in players if slot in p.get("eligible_slots", [])]
                logger.error("Eligible players for %s: %s", slot, [p.get("name") for p in eligible_players])
        logger.error("=== END DEBUG ===")

    def get_solver_stats(self) -> Dict[str, Any]:
        """Get solver statistics."""
        if self.solver:
            return {
                "solve_time_s": self.solver.WallTime(),
                "branches": self.solver.NumBranches(),
                "conflicts": self.solver.NumConflicts(),
                "status": self.solver.StatusName(self.last_status) if self.last_status else "UNKNOWN",
            }
        return {}


# ---------- Helper functions to build inputs ----------

def create_players_list(
    player_projections: Dict[int, Dict[str, float]],
    player_info: Dict[int, Dict[str, Any]],
    league_has_superflex: bool = False,
) -> List[Dict[str, Any]]:
    """
    Build optimizer 'players' list from projections and player info.

    player_projections: player_id -> {'mean': float, optional 'p90','sd'}
    player_info:       player_id -> {'name','position','team', ...}

    Returns a list of dicts ready for LineupOptimizer.optimize_lineup.
    """
    players: List[Dict[str, Any]] = []

    for player_id, proj in player_projections.items():
        info = player_info.get(player_id)
        if not info:
            continue

        pos = normalize_position(info.get("position", "UNK"))

        # Build default eligible slots from position
        eligible_slots: List[str] = []
        if pos == "QB":
            eligible_slots = ["QB"]
        elif pos == "RB":
            eligible_slots = ["RB", "FLEX"]
        elif pos == "WR":
            eligible_slots = ["WR", "FLEX"]
        elif pos == "TE":
            eligible_slots = ["TE", "FLEX"]
        elif pos == "K":
            eligible_slots = ["K"]
        elif pos == "DST":
            eligible_slots = ["DST"]

        # Superflex leagues allow QB in SFLEX slot
        if league_has_superflex and pos in SFLEX_POSITIONS:
            eligible_slots.append("SFLEX")

        players.append(
            {
                "id": player_id,
                "name": info.get("name", f"Player {player_id}"),
                "position": pos,
                "team": info.get("team"),
                "eligible_slots": eligible_slots,
                "proj_mean": float(proj.get("mean", 0.0)),
                # Optional extras for advanced objective:
                "proj_p90": float(proj.get("p90", proj.get("proj_p90", 0.0))),
                "proj_sd": float(proj.get("sd", proj.get("proj_sd", 0.0))),
            }
        )

    return players


def get_default_slots(superflex: bool = False) -> List[str]:
    """Get default roster slots for standard fantasy football (optionally superflex)."""
    base = ["QB", "RB", "RB", "WR", "WR", "TE", "FLEX", "DST", "K"]
    if superflex:
        # Common superflex lineups replace a WR or add an extra slot; adjust as needed
        return ["QB", "RB", "RB", "WR", "WR", "TE", "FLEX", "SFLEX", "DST", "K"]
    return base


def optimize_league_lineup(
    player_projections: Dict[int, Dict[str, float]],
    player_info: Dict[int, Dict[str, Any]],
    slots: Optional[List[str]] = None,
    *,
    league_has_superflex: bool = False,
    time_limit_s: float = 5.0,
    workers: Optional[int] = None,
    risk_lambda: float = 0.0,
    tie_break_by_p90: bool = False,
    lock_ids: Optional[Iterable[int]] = None,
    exclude_ids: Optional[Iterable[int]] = None,
    max_from_team: Optional[int] = None,
) -> List[Tuple[int, str, float]]:
    """
    Convenience wrapper: build players list and run optimizer.

    Returns a list of (player_id, slot, proj_mean) for chosen starters.
    """
    if not slots:
        slots = get_default_slots(superflex=league_has_superflex)

    players = create_players_list(
        player_projections=player_projections,
        player_info=player_info,
        league_has_superflex=league_has_superflex,
    )
    if not players:
        logger.warning("No valid players found for optimization")
        return []

    optimizer = LineupOptimizer()
    return optimizer.optimize_lineup(
        players=players,
        slots=slots,
        time_limit_s=time_limit_s,
        workers=workers,
        risk_lambda=risk_lambda,
        tie_break_by_p90=tie_break_by_p90,
        lock_ids=lock_ids,
        exclude_ids=exclude_ids,
        max_from_team=max_from_team,
    )
