from uuid import UUID

from app.matchmaking.queue import matchmaking_queue
from app.matchmaking.room import Room
from app.matchmaking.room_manager import room_manager

MATCHMAKING_MODES = {"ranked", "unranked"}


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
        from app.game_engine.bot import BOT_USER_ID
        room = room_manager.create_room(user_id, BOT_USER_ID, mode="campaign", series_enabled=False, max_rounds=1)
        room.level = level
        # Adjust bot HP based on level
        bot_player = room.state.players[BOT_USER_ID]
        bot_hp = 50 + (level - 1) * 25
        bot_player.hp = bot_hp
        bot_player.max_hp = bot_hp
        return room

    def cancel(self, user_id: UUID, mode: str | None = None) -> None:
        if mode is not None and mode not in MATCHMAKING_MODES:
            raise ValueError("Unsupported matchmaking mode")
        matchmaking_queue.cancel(user_id, mode)


matchmaking_service = MatchmakingService()
