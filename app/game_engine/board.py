from copy import deepcopy

from app.game_engine.gems import Gem
from app.game_engine.rng import GameRng
from app.game_engine.state import Cell

BOARD_SIZE = 8


class Board:
    def __init__(self, cells: list[list[Gem]]) -> None:
        if len(cells) != BOARD_SIZE or any(len(row) != BOARD_SIZE for row in cells):
            raise ValueError("Board must be 8x8")
        self.cells = cells

    @classmethod
    def generate(cls, rng: GameRng) -> "Board":
        for _ in range(200):
            cells: list[list[Gem]] = []
            for row in range(BOARD_SIZE):
                board_row: list[Gem] = []
                for col in range(BOARD_SIZE):
                    board_row.append(_safe_random_gem(cells, board_row, row, col, rng))
                cells.append(board_row)

            board = cls(cells)
            if board.has_legal_move():
                return board
        raise RuntimeError("Failed to generate playable board")

    def clone(self) -> "Board":
        return Board(deepcopy(self.cells))

    def in_bounds(self, cell: Cell) -> bool:
        return 0 <= cell.row < BOARD_SIZE and 0 <= cell.col < BOARD_SIZE

    def are_adjacent(self, first: Cell, second: Cell) -> bool:
        return abs(first.row - second.row) + abs(first.col - second.col) == 1

    def swap(self, first: Cell, second: Cell) -> None:
        self.cells[first.row][first.col], self.cells[second.row][second.col] = (
            self.cells[second.row][second.col],
            self.cells[first.row][first.col],
        )

    def has_legal_move(self) -> bool:
        from app.game_engine.matcher import find_matches

        for row in range(BOARD_SIZE):
            for col in range(BOARD_SIZE):
                first = Cell(row=row, col=col)
                for second in (Cell(row=row + 1, col=col), Cell(row=row, col=col + 1)):
                    if not self.in_bounds(second):
                        continue
                    candidate = self.clone()
                    candidate.swap(first, second)
                    if find_matches(candidate.cells):
                        return True
        return False


def _safe_random_gem(cells: list[list[Gem]], current_row: list[Gem], row: int, col: int, rng: GameRng) -> Gem:
    for _ in range(30):
        gem = Gem(color=rng.color())
        horizontal = col >= 2 and current_row[col - 1].color == gem.color and current_row[col - 2].color == gem.color
        vertical = row >= 2 and cells[row - 1][col].color == gem.color and cells[row - 2][col].color == gem.color
        if not horizontal and not vertical:
            return gem
    return Gem(color=rng.color())

