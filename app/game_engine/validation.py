from app.game_engine.board import Board
from app.game_engine.matcher import find_matches
from app.game_engine.state import Cell


class InvalidMove(ValueError):
    pass


def validate_swap(board: Board, first: Cell, second: Cell) -> None:
    if not board.in_bounds(first) or not board.in_bounds(second):
        raise InvalidMove("Swap cells are outside the board")
    if not board.are_adjacent(first, second):
        raise InvalidMove("Swap cells must be adjacent")

    candidate = board.clone()
    candidate.swap(first, second)
    if not find_matches(candidate.cells):
        raise InvalidMove("Swap does not create a match")

