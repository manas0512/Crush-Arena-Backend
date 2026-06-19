from datetime import UTC, datetime
from uuid import UUID

from sqlmodel import or_, select
from sqlmodel.ext.asyncio.session import AsyncSession

from app.game_engine.bot import BOT_USER_ID
from app.matchmaking.room import Room
from app.models.match import Match, MatchHistory
from app.models.ranking import PlayerStats
from app.models.user import User


class MatchHistoryService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def record_started(self, room: Room, *, mode: str = "ranked", room_code: str | None = None) -> None:
        existing = await self.session.get(Match, room.match_id)
        if existing is not None:
            return

        self.session.add(
            Match(
                id=room.match_id,
                player_one_id=room.player_one_id,
                player_two_id=room.player_two_id,
                status="active",
                mode=mode,
                room_code=room_code,
                started_at=room.created_at.replace(tzinfo=None),
            )
        )

    async def record_finished(self, room: Room, winner_id: UUID) -> None:
        has_bot_opponent = BOT_USER_ID in {room.player_one_id, room.player_two_id}
        bot_human_id = room.player_one_id if room.player_two_id == BOT_USER_ID else room.player_two_id
        match = await self.session.get(Match, room.match_id)
        if match is None:
            match = Match(
                id=room.match_id,
                player_one_id=bot_human_id if has_bot_opponent else room.player_one_id,
                player_two_id=None if has_bot_opponent else room.player_two_id,
                status="active",
                mode=room.mode,
                started_at=room.created_at.replace(tzinfo=None),
            )
            self.session.add(match)

        match.status = "finished"
        match.winner_id = None if winner_id == BOT_USER_ID else winner_id
        match.ended_at = datetime.now(UTC).replace(tzinfo=None)
        match.final_state_json = room.snapshot() if has_bot_opponent else room.state.model_dump(mode="json")
        self.session.add(match)

        human_player_ids = [player_id for player_id in [room.player_one_id, room.player_two_id] if player_id != BOT_USER_ID]
        for player_id in human_player_ids:
            opponent_id = room.player_two_id if player_id == room.player_one_id else room.player_one_id
            if opponent_id == BOT_USER_ID:
                continue
            existing_history = await self._get_history(room.match_id, player_id)
            if existing_history is not None:
                continue
            opponent = room.state.players[opponent_id]
            self.session.add(
                MatchHistory(
                    match_id=room.match_id,
                    user_id=player_id,
                    opponent_id=opponent_id,
                    result="win" if player_id == winner_id else "loss",
                    damage_dealt=max(0, opponent.max_hp - opponent.hp),
                    turns_taken=max(0, room.state.turn_number),
                )
            )

    async def record_cancelled(self, room: Room, cancelled_by: UUID | None = None) -> None:
        match = await self.session.get(Match, room.match_id)
        if match is None:
            match = Match(
                id=room.match_id,
                player_one_id=room.player_one_id,
                player_two_id=room.player_two_id,
                status="active",
                mode=room.mode,
                started_at=room.created_at.replace(tzinfo=None),
            )
            self.session.add(match)

        if match.status == "finished":
            return

        match.status = "cancelled"
        match.ended_at = datetime.now(UTC).replace(tzinfo=None)
        match.final_state_json = room.state.model_dump(mode="json")
        self.session.add(match)

        human_player_ids = [player_id for player_id in [room.player_one_id, room.player_two_id] if player_id != BOT_USER_ID]
        for player_id in human_player_ids:
            opponent_id = room.player_two_id if player_id == room.player_one_id else room.player_one_id
            if opponent_id == BOT_USER_ID:
                continue
            existing_history = await self._get_history(room.match_id, player_id)
            if existing_history is not None:
                continue
            self.session.add(
                MatchHistory(
                    match_id=room.match_id,
                    user_id=player_id,
                    opponent_id=opponent_id,
                    result="cancelled",
                    turns_taken=max(0, room.state.turn_number),
                )
            )

    async def recent_for_user(self, user_id: UUID, *, limit: int = 10) -> list[dict]:
        result = await self.session.exec(
            select(Match)
            .where(
                or_(
                    Match.player_one_id == user_id,
                    Match.player_two_id == user_id,
                ),
                Match.mode.in_(["ranked", "unranked", "friend_room"]),
            )
            .order_by(Match.started_at.desc())
            .limit(limit)
        )
        matches = list(result.all())
        repaired = False
        for match in matches:
            repaired = self._repair_finished_match(match) or repaired
        if repaired:
            await self.session.commit()

        opponent_ids = [
            match.player_two_id if match.player_one_id == user_id else match.player_one_id
            for match in matches
            if (match.player_two_id if match.player_one_id == user_id else match.player_one_id) is not None
        ]
        users_by_id = await self._users_by_id(opponent_ids)

        history_by_match_id = {
            row.match_id: row
            for row in await self._history_for_matches(user_id, [match.id for match in matches])
        }

        items: list[dict] = []
        for match in matches:
            opponent_id = match.player_two_id if match.player_one_id == user_id else match.player_one_id
            opponent = users_by_id.get(opponent_id) if opponent_id else None
            bot_profile = self._bot_profile_from_match(match)
            history = history_by_match_id.get(match.id)
            result_label = self._result_label(match, history, user_id)
            items.append(
                {
                    "match_id": str(match.id),
                    "mode": match.mode,
                    "room_code": match.room_code,
                    "status": match.status,
                    "result": result_label,
                    "winner_id": str(match.winner_id) if match.winner_id else None,
                    "opponent": {
                        "id": str(opponent.id),
                        "username": opponent.username,
                    }
                    if opponent
                    else {
                        "id": str(BOT_USER_ID),
                        "username": bot_profile.get("username", "Opponent"),
                    }
                    if bot_profile
                    else None,
                    "started_at": match.started_at.isoformat() if match.started_at else None,
                    "ended_at": match.ended_at.isoformat() if match.ended_at else None,
                    "turns_taken": history.turns_taken if history else self._turns_from_match(match),
                    "damage_dealt": history.damage_dealt if history else self._damage_from_match(match, user_id),
                }
            )
        return items

    async def stats_for_user(self, user_id: UUID) -> dict:
        stats_result = await self.session.exec(select(PlayerStats).where(PlayerStats.user_id == user_id))
        stats = stats_result.first()
        if stats is not None:
            return {
                "wins": stats.total_wins,
                "losses": stats.total_losses,
                "matches": stats.total_matches,
            }

        history_result = await self.session.exec(select(MatchHistory).where(MatchHistory.user_id == user_id))
        history = list(history_result.all())
        wins = sum(1 for row in history if row.result == "win")
        losses = sum(1 for row in history if row.result == "loss")
        return {
            "wins": wins,
            "losses": losses,
            "matches": wins + losses,
        }

    async def _get_history(self, match_id: UUID, user_id: UUID) -> MatchHistory | None:
        result = await self.session.exec(
            select(MatchHistory).where(MatchHistory.match_id == match_id, MatchHistory.user_id == user_id)
        )
        return result.first()

    async def _history_for_matches(self, user_id: UUID, match_ids: list[UUID]) -> list[MatchHistory]:
        if not match_ids:
            return []
        result = await self.session.exec(
            select(MatchHistory).where(MatchHistory.user_id == user_id, MatchHistory.match_id.in_(match_ids))
        )
        return list(result.all())

    async def _users_by_id(self, user_ids: list[UUID]) -> dict[UUID, User]:
        if not user_ids:
            return {}
        result = await self.session.exec(select(User).where(User.id.in_(user_ids)))
        return {user.id: user for user in result.all()}

    def _repair_finished_match(self, match: Match) -> bool:
        if match.status in {"finished", "cancelled"}:
            return False
        if match.winner_id is not None:
            match.status = "finished"
            match.ended_at = match.ended_at or datetime.now(UTC).replace(tzinfo=None)
            self.session.add(match)
            return True

        from app.matchmaking.room_manager import room_manager

        room = room_manager.get_room(match.id)
        if room is None or room.state.status != "finished":
            return False

        winner_id = UUID(str(room.state.series_winner_id)) if room.state.series_winner_id else None
        if winner_id is None:
            for player_id, player in room.state.players.items():
                if player.hp > 0:
                    winner_id = UUID(str(player_id))
                    break
        if winner_id is None:
            return False

        match.status = "finished"
        match.winner_id = winner_id
        match.ended_at = datetime.now(UTC).replace(tzinfo=None)
        match.final_state_json = room.state.model_dump(mode="json")
        self.session.add(match)
        return True

    def _result_label(self, match: Match, history: MatchHistory | None, user_id: UUID) -> str:
        if history is not None:
            return history.result
        if self._bot_profile_from_match(match):
            if match.winner_id == user_id:
                return "win"
            if match.status == "finished":
                return "loss"
        if match.status == "cancelled":
            return "cancelled"
        if match.winner_id == user_id:
            return "win"
        if match.winner_id:
            return "loss"
        if match.status == "active":
            return "cancelled"
        return "pending"

    def _bot_profile_from_match(self, match: Match) -> dict | None:
        data = match.final_state_json
        if not isinstance(data, dict):
            return None
        profiles = data.get("playerProfiles")
        if not isinstance(profiles, dict):
            return None
        profile = profiles.get(str(BOT_USER_ID))
        return profile if isinstance(profile, dict) else None

    def _state_from_match(self, match: Match) -> dict | None:
        data = match.final_state_json
        if not isinstance(data, dict):
            return None
        state = data.get("state")
        if isinstance(state, dict):
            return state
        return data

    def _turns_from_match(self, match: Match) -> int:
        state = self._state_from_match(match)
        if not state:
            return 0
        turn_number = state.get("turn_number")
        return int(turn_number) if isinstance(turn_number, int) else 0

    def _damage_from_match(self, match: Match, user_id: UUID) -> int:
        state = self._state_from_match(match)
        if not state:
            return 0
        players = state.get("players")
        if not isinstance(players, dict):
            return 0
        bot_state = players.get(str(BOT_USER_ID))
        if isinstance(bot_state, dict):
            max_hp = int(bot_state.get("max_hp", 100))
            hp = int(bot_state.get("hp", max_hp))
            return max(0, max_hp - hp)
        return 0
