import random
from uuid import UUID

from app.game_engine.board import Board
from app.game_engine.state import Cell, MatchState
from app.game_engine.validation import validate_swap

BOT_USER_ID = UUID(int=0)

def calculate_bot_move(state: MatchState) -> tuple[Cell, Cell] | None:
    """Finds a valid move for the bot."""
    if state.status != "active" or state.active_player_id != BOT_USER_ID:
        return None

    board = Board(state.board)
    valid_moves = []

    # Find all valid moves
    for row in range(8):
        for col in range(8):
            for dr, dc in [(0, 1), (1, 0)]:
                r2, c2 = row + dr, col + dc
                if r2 < 8 and c2 < 8:
                    first = Cell(row=row, col=col)
                    second = Cell(row=r2, col=c2)
                    try:
                        validate_swap(board, first, second)
                        valid_moves.append((first, second))
                    except ValueError:
                        pass

    if not valid_moves:
        return None

    # For level 1, just pick random. For higher levels we could score them.
    # We will just pick randomly for now as it's the simplest MVP AI.
    return random.choice(valid_moves)
