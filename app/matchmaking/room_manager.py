from uuid import UUID

from app.matchmaking.room import Room


class RoomManager:
    def __init__(self) -> None:
        self.rooms: dict[UUID, Room] = {}
        self.user_room: dict[UUID, UUID] = {}

    def create_room(
        self,
        player_one_id: UUID,
        player_two_id: UUID,
        *,
        mode: str = "ranked",
        series_enabled: bool = True,
        max_rounds: int = 5,
    ) -> Room:
        room = Room(
            player_one_id=player_one_id,
            player_two_id=player_two_id,
            mode=mode,
            series_enabled=series_enabled,
            max_rounds=max_rounds,
        )
        self.rooms[room.match_id] = room
        self.user_room[player_one_id] = room.match_id
        self.user_room[player_two_id] = room.match_id
        return room

    def add_spectator(self, match_id: UUID, user_id: UUID) -> Room:
        room = self.rooms.get(match_id)
        if room is None:
            raise ValueError("Match not found")
        if user_id not in room.spectators and user_id not in (room.player_one_id, room.player_two_id):
            room.spectators.add(user_id)
            self.user_room[user_id] = match_id
        return room

    def get_room(self, match_id: UUID) -> Room | None:
        return self.rooms.get(match_id)

    def get_user_room(self, user_id: UUID) -> Room | None:
        match_id = self.user_room.get(user_id)
        return self.rooms.get(match_id) if match_id else None

    def leave_room(self, user_id: UUID, match_id: UUID | None = None) -> Room | None:
        room_id = match_id or self.user_room.get(user_id)
        if room_id is None:
            return None
        room = self.rooms.get(room_id)
        if room is None:
            self.user_room.pop(user_id, None)
            return None

        for participant_id in [room.player_one_id, room.player_two_id, *room.spectators]:
            self.user_room.pop(participant_id, None)
        self.rooms.pop(room_id, None)
        return room


room_manager = RoomManager()
