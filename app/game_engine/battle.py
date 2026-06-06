from uuid import UUID

from app.game_engine.board import Board
from app.game_engine.cascades import resolve_cascades
from app.game_engine.rng import GameRng
from app.game_engine.series import handle_round_won
from app.game_engine.state import Cell, MatchState, ResolutionStep
from app.game_engine.validation import validate_swap


BASE_DAMAGE_PER_GEM = 2
MANA_PER_GEM = 3


def resolve_swap(state: MatchState, player_id: UUID, first: Cell, second: Cell) -> tuple[MatchState, list[ResolutionStep]]:
    if state.status != "active":
        raise ValueError("Match is not active")
    if player_id != state.active_player_id:
        raise ValueError("It is not this player's turn")

    board = Board(state.board)
    validate_swap(board, first, second)
    board.swap(first, second)

    rng = GameRng(state.rng_seed + state.turn_number + state.state_version)
    resolved_board, cascade_steps, combo_depth = resolve_cascades(board.cells, rng)

    attacker = state.players[player_id]
    defender_id = next(user_id for user_id in state.players if user_id != player_id)
    defender = state.players[defender_id]

    crushed = _count_crushed(cascade_steps)
    multiplier = 1 + max(combo_depth - 1, 0) * 0.35
    damage = int(crushed * BASE_DAMAGE_PER_GEM * multiplier)
    blocked = min(defender.shield, damage)
    defender.shield -= blocked
    defender.hp = max(0, defender.hp - (damage - blocked))
    attacker.mana = min(100, attacker.mana + crushed * MANA_PER_GEM)
    attacker.combo_multiplier = multiplier

    steps: list[ResolutionStep] = [
        ResolutionStep(type="swap", payload={"from": first.model_dump(), "to": second.model_dump()}),
        *cascade_steps,
        ResolutionStep(type="damage_applied", payload={"damage": damage, "blocked": blocked, "defenderId": str(defender_id)}),
        ResolutionStep(type="mana_changed", payload={"playerId": str(player_id), "mana": attacker.mana}),
    ]

    if defender.hp <= 0:
        if state.series_enabled:
            steps.extend(handle_round_won(state, player_id))
        else:
            state.status = "finished"
            steps.append(ResolutionStep(type="match_ended", payload={"winnerId": str(player_id)}))
    else:
        state.active_player_id = defender_id
        state.turn_number += 1
        steps.append(ResolutionStep(type="turn_changed", payload={"activePlayerId": str(defender_id)}))

    state.board = resolved_board
    state.state_version += 1
    return state, steps


def _count_crushed(steps: list[ResolutionStep]) -> int:
    return sum(len(step.payload.get("cells", [])) for step in steps if step.type == "gems_removed")
