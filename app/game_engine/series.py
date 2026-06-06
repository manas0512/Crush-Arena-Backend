from uuid import UUID

from app.game_engine.board import Board
from app.game_engine.rng import GameRng
from app.game_engine.state import MatchState, ResolutionStep

MAX_SERIES_ROUNDS = 5
SERIES_WINS_REQUIRED = 3


def handle_round_won(state: MatchState, winner_id: UUID) -> list[ResolutionStep]:
    winner_key = str(winner_id)
    state.round_wins[winner_key] = state.round_wins.get(winner_key, 0) + 1

    steps: list[ResolutionStep] = [
        ResolutionStep(
            type="round_ended",
            payload={
                "winnerId": winner_key,
                "roundNumber": state.round_number,
                "roundWins": dict(state.round_wins),
                "maxRounds": state.max_rounds,
            },
        )
    ]

    series_winner = determine_series_winner(state)
    if series_winner is not None:
        state.status = "finished"
        state.series_winner_id = str(series_winner)
        steps.append(
            ResolutionStep(
                type="match_ended",
                payload={
                    "winnerId": str(series_winner),
                    "roundWins": dict(state.round_wins),
                    "roundNumber": state.round_number,
                    "maxRounds": state.max_rounds,
                },
            )
        )
        return steps

    start_next_round(state, winner_id)
    steps.append(
        ResolutionStep(
            type="round_started",
            payload={
                "roundNumber": state.round_number,
                "roundWins": dict(state.round_wins),
                "activePlayerId": str(state.active_player_id),
                "maxRounds": state.max_rounds,
            },
        )
    )
    return steps


def determine_series_winner(state: MatchState) -> UUID | None:
    player_ids = list(state.players.keys())

    for player_id in player_ids:
        if state.round_wins.get(str(player_id), 0) >= SERIES_WINS_REQUIRED:
            return player_id

    if state.round_number < state.max_rounds:
        return None

    ranked = sorted(
        ((state.round_wins.get(str(player_id), 0), player_id) for player_id in player_ids),
        key=lambda item: item[0],
        reverse=True,
    )
    if ranked[0][0] == ranked[1][0]:
        return ranked[0][1]
    return ranked[0][1]


def start_next_round(state: MatchState, last_round_winner: UUID) -> None:
    state.round_number += 1
    seed = abs(state.rng_seed + state.round_number * 10_000) % 2_000_000_000
    state.board = Board.generate(GameRng(seed)).cells
    state.rng_seed = seed

    for player in state.players.values():
        player.hp = player.max_hp
        player.mana = 0
        player.shield = 0
        player.frozen_turns = 0
        player.combo_multiplier = 1.0

    state.turn_number = 1
    state.active_player_id = last_round_winner
    state.status = "active"
