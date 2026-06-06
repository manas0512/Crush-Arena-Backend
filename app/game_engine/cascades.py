from app.game_engine.gems import Gem
from app.game_engine.matcher import find_matches
from app.game_engine.rng import GameRng
from app.game_engine.state import Cell, ResolutionStep


def resolve_cascades(board: list[list[Gem]], rng: GameRng) -> tuple[list[list[Gem]], list[ResolutionStep], int]:
    steps: list[ResolutionStep] = []
    combo_depth = 0

    while True:
        matches = find_matches(board)
        if not matches:
            return board, steps, combo_depth

        combo_depth += 1
        removed = _unique_cells(matches)
        steps.append(
            ResolutionStep(
                type="matches_found",
                payload={"comboDepth": combo_depth, "matches": [match.model_dump() for match in matches]},
            )
        )

        for cell in removed:
            board[cell.row][cell.col] = None  # type: ignore[assignment]
        steps.append(ResolutionStep(type="gems_removed", payload={"cells": [cell.model_dump() for cell in removed]}))

        spawned = _collapse_and_spawn(board, rng)
        steps.append(ResolutionStep(type="gems_spawned", payload={"gems": spawned}))


def _unique_cells(matches) -> list[Cell]:
    seen: set[tuple[int, int]] = set()
    cells: list[Cell] = []
    for match in matches:
        for cell in match.cells:
            key = (cell.row, cell.col)
            if key not in seen:
                seen.add(key)
                cells.append(cell)
    return cells


def _collapse_and_spawn(board: list[list[Gem | None]], rng: GameRng) -> list[dict]:
    size = len(board)
    spawned: list[dict] = []
    for col in range(size):
        remaining = [board[row][col] for row in range(size) if board[row][col] is not None]
        missing = size - len(remaining)
        new_gems = [Gem(color=rng.color()) for _ in range(missing)]
        column = new_gems + remaining
        for row, gem in enumerate(column):
            board[row][col] = gem
            if row < missing:
                spawned.append({"row": row, "col": col, "gem": gem.model_dump()})
    return spawned

