from datetime import datetime
from uuid import UUID

from app.game_engine.bot import BOT_USER_ID
from app.matchmaking.queue import matchmaking_queue
from app.matchmaking.room import Room
from app.matchmaking.room_manager import room_manager

MATCHMAKING_MODES = {"ranked", "unranked"}
AUTO_BOT_MATCHMAKING_ENABLED = True
AUTO_BOT_MATCHMAKING_WAIT_SECONDS = 60


class MatchmakingService:
    def join_random_queue(self, user_id: UUID, mode: str = "ranked") -> Room | None:
        if mode not in MATCHMAKING_MODES:
            raise ValueError("Unsupported matchmaking mode")
        matchmaking_queue.cancel(user_id, mode)
        opponent_id = matchmaking_queue.join(user_id, mode)
        if opponent_id is None:
            return None
        return room_manager.create_room(
            opponent_id,
            user_id,
            mode=mode,
            series_enabled=mode == "ranked",
            max_rounds=5 if mode == "ranked" else 1,
        )

    def start_bot_match(self, user_id: UUID, level: int) -> Room:
        room = room_manager.create_room(user_id, BOT_USER_ID, mode="campaign", series_enabled=False, max_rounds=1)
        room.level = level
        # Adjust bot HP based on level
        bot_player = room.state.players[BOT_USER_ID]
        bot_hp = 50 + (level - 1) * 25
        bot_player.hp = bot_hp
        bot_player.max_hp = bot_hp
        return room

    def start_matchmaking_bot_match(self, user_id: UUID, mode: str) -> Room:
        if mode not in MATCHMAKING_MODES:
            raise ValueError("Unsupported matchmaking mode")
        return room_manager.create_room(
            user_id,
            BOT_USER_ID,
            mode=mode,
            series_enabled=mode == "ranked",
            max_rounds=5 if mode == "ranked" else 1,
        )

    def cancel(self, user_id: UUID, mode: str | None = None) -> None:
        if mode is not None and mode not in MATCHMAKING_MODES:
            raise ValueError("Unsupported matchmaking mode")
        matchmaking_queue.cancel(user_id, mode)

    def queued_at(self, user_id: UUID, mode: str) -> datetime | None:
        if mode not in MATCHMAKING_MODES:
            raise ValueError("Unsupported matchmaking mode")
        return matchmaking_queue.queued_at(user_id, mode)

    def pop_waiting_user(self, user_id: UUID, mode: str, queued_at: datetime | None = None) -> bool:
        if mode not in MATCHMAKING_MODES:
            raise ValueError("Unsupported matchmaking mode")
        return matchmaking_queue.pop_if_waiting(user_id, mode, queued_at)


matchmaking_service = MatchmakingService()
