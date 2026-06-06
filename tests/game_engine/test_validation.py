import pytest

from app.game_engine.board import Board
from app.game_engine.gems import Gem, GemColor
from app.game_engine.state import Cell
from app.game_engine.validation import InvalidMove, validate_swap


def gem(color: GemColor) -> Gem:
    return Gem(color=color)


def test_validate_swap_rejects_non_adjacent_cells() -> None:
    board = Board([[gem(GemColor.RUBY) for _ in range(8)] for _ in range(8)])

    with pytest.raises(InvalidMove):
        validate_swap(board, Cell(row=0, col=0), Cell(row=2, col=0))

