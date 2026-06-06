from uuid import UUID

from app.matchmaking.room_manager import room_manager


def reconnect_snapshot(user_id: UUID, match_id: UUID) -> dict | None:
    room = room_manager.get_room(match_id)
    if room is None or user_id not in room.participant_ids:
        return None
    return room.snapshot()

