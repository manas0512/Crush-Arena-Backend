from app.game_engine.gems import Gem
from app.game_engine.state import Cell, MatchGroup


def find_matches(board: list[list[Gem]]) -> list[MatchGroup]:
    return _horizontal_matches(board) + _vertical_matches(board)


def _horizontal_matches(board: list[list[Gem]]) -> list[MatchGroup]:
    groups: list[MatchGroup] = []
    for row, gems in enumerate(board):
        start = 0
        for col in range(1, len(gems) + 1):
            if col < len(gems) and gems[col].color == gems[start].color:
                continue
            if col - start >= 3:
                groups.append(
                    MatchGroup(
                        cells=[Cell(row=row, col=index) for index in range(start, col)],
                        color=gems[start].color.value,
                        orientation="horizontal",
                    )
                )
            start = col
    return groups


def _vertical_matches(board: list[list[Gem]]) -> list[MatchGroup]:
    groups: list[MatchGroup] = []
    size = len(board)
    for col in range(size):
        start = 0
        for row in range(1, size + 1):
            if row < size and board[row][col].color == board[start][col].color:
                continue
            if row - start >= 3:
                groups.append(
                    MatchGroup(
                        cells=[Cell(row=index, col=col) for index in range(start, row)],
                        color=board[start][col].color.value,
                        orientation="vertical",
                    )
                )
            start = row
    return groups

