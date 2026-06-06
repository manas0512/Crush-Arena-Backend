from datetime import UTC, datetime
from uuid import UUID

from app.matchmaking.room_manager import room_manager


class TurnManager:
    def remaining_seconds(self, match_id: UUID) -> int:
        room = room_manager.get_room(match_id)
        if room is None:
            return 0
        return max(0, int((room.turn_deadline - datetime.now(UTC)).total_seconds()))


turn_manager = TurnManager()

