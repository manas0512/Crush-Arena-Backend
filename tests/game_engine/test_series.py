from uuid import uuid4

from app.game_engine.board import Board
from app.game_engine.rng import GameRng
from app.game_engine.series import MAX_SERIES_ROUNDS, determine_series_winner, handle_round_won
from app.game_engine.state import MatchState, PlayerBattleState


def _make_state(*, round_number: int = 1, round_wins: dict[str, int] | None = None) -> MatchState:
    player_one = uuid4()
    player_two = uuid4()
    wins = round_wins or {str(player_one): 0, str(player_two): 0}
    board = Board.generate(GameRng(99)).cells
    return MatchState(
        match_id=uuid4(),
        board=board,
        players={
            player_one: PlayerBattleState(user_id=player_one, hp=0, max_hp=100),
            player_two: PlayerBattleState(user_id=player_two, hp=100, max_hp=100),
        },
        active_player_id=player_one,
        rng_seed=12345,
        series_enabled=True,
        max_rounds=MAX_SERIES_ROUNDS,
        round_number=round_number,
        round_wins=wins,
    )


def test_series_ends_at_three_round_wins():
    state = _make_state()
    player_one = next(iter(state.players.keys()))
    state.round_wins[str(player_one)] = 2

    steps = handle_round_won(state, player_one)

    assert state.status == "finished"
    assert state.series_winner_id == str(player_one)
    assert state.round_wins[str(player_one)] == 3
    assert steps[0].type == "round_ended"
    assert steps[-1].type == "match_ended"


def test_series_starts_next_round_before_three_wins():
    state = _make_state()
    player_one = next(iter(state.players.keys()))

    steps = handle_round_won(state, player_one)

    assert state.status == "active"
    assert state.series_winner_id is None
    assert state.round_number == 2
    assert state.round_wins[str(player_one)] == 1
    assert all(player.hp == 100 for player in state.players.values())
    assert steps[0].type == "round_ended"
    assert steps[-1].type == "round_started"


def test_determine_series_winner_after_max_rounds():
    state = _make_state(round_number=MAX_SERIES_ROUNDS)
    player_one, player_two = list(state.players.keys())
    state.round_wins = {str(player_one): 2, str(player_two): 1}

    winner = determine_series_winner(state)

    assert winner == player_one
