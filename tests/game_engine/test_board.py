from app.game_engine.board import BOARD_SIZE, Board
from app.game_engine.matcher import find_matches
from app.game_engine.rng import GameRng


def test_generate_board_is_8x8_without_initial_matches() -> None:
    board = Board.generate(GameRng(42))

    assert len(board.cells) == BOARD_SIZE
    assert all(len(row) == BOARD_SIZE for row in board.cells)
    assert find_matches(board.cells) == []


def test_generate_board_has_legal_move() -> None:
    board = Board.generate(GameRng(99))

    assert board.has_legal_move()

