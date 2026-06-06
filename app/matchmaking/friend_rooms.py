from dataclasses import dataclass
from uuid import UUID, uuid4

from app.matchmaking.room import Room
from app.matchmaking.room_manager import room_manager


@dataclass
class PendingFriendRoom:
    room_id: str
    host_id: UUID
    join_requests: set[UUID]
    joined_user_ids: set[UUID]
    active_match_id: UUID | None = None


class FriendRoomService:
    def __init__(self) -> None:
        self.pending_rooms: dict[str, PendingFriendRoom] = {}

    def create_pending_room(self, host_id: UUID) -> PendingFriendRoom:
        room_id = uuid4().hex[:8].upper()
        pending = PendingFriendRoom(room_id=room_id, host_id=host_id, join_requests=set(), joined_user_ids={host_id})
        self.pending_rooms[room_id] = pending
        return pending

    def get_pending_room(self, room_id: str) -> PendingFriendRoom | None:
        return self.pending_rooms.get(room_id.upper())

    def get_active_room(self, room_id: str) -> Room | None:
        pending = self.get_pending_room(room_id)
        if pending is None or pending.active_match_id is None:
            return None
        return room_manager.get_room(pending.active_match_id)

    def request_join(self, room_id: str, user_id: UUID) -> PendingFriendRoom:
        pending = self.get_pending_room(room_id)
        if pending is None:
            raise ValueError("Room not found")
        if pending.host_id == user_id:
            raise ValueError("Host cannot request to join own room")
        pending.join_requests.add(user_id)
        return pending

    def approve_request(self, room_id: str, host_id: UUID, requester_id: UUID) -> PendingFriendRoom:
        pending = self.get_pending_room(room_id)
        if pending is None:
            raise ValueError("Room not found")
        if pending.host_id != host_id:
            raise ValueError("Only room host can approve requests")
        if requester_id not in pending.join_requests:
            raise ValueError("Join request not found")
        pending.join_requests.discard(requester_id)
        pending.joined_user_ids.add(requester_id)
        return pending

    def join_direct(self, room_id: str, user_id: UUID) -> tuple[PendingFriendRoom, Room | None]:
        pending = self.get_pending_room(room_id)
        if pending is None:
            raise ValueError("Room not found")
        pending.joined_user_ids.add(user_id)
        pending.join_requests.discard(user_id)

        if pending.active_match_id is None:
            return pending, None

        existing_room = room_manager.get_room(pending.active_match_id)
        if existing_room is None:
            raise ValueError("Room not found")
        room_manager.add_spectator(pending.active_match_id, user_id)
        return pending, existing_room

    def start_match(self, room_id: str, host_id: UUID) -> Room:
        pending = self.get_pending_room(room_id)
        if pending is None:
            raise ValueError("Room not found")
        if pending.host_id != host_id:
            raise ValueError("Only room host can start battle")
        if pending.active_match_id is not None:
            room = room_manager.get_room(pending.active_match_id)
            if room is None:
                raise ValueError("Room not found")
            return room

        opponents = [user_id for user_id in pending.joined_user_ids if user_id != host_id]
        if not opponents:
            raise ValueError("At least one other player must join before starting battle")

        first_opponent = opponents[0]
        room = room_manager.create_room(host_id, first_opponent, mode="friend_room")
        pending.active_match_id = room.match_id

        for spectator_id in opponents[1:]:
            room_manager.add_spectator(room.match_id, spectator_id)
        return room


friend_room_service = FriendRoomService()

