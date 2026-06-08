import logging
import asyncio
from datetime import UTC, datetime
from uuid import UUID

from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from pydantic import ValidationError

from app.auth.jwt import decode_token
from app.game_engine.bot import BOT_USER_ID, calculate_bot_move
from app.game_engine.state import Cell
from app.matchmaking.room_manager import room_manager
from app.matchmaking.service import (
    AUTO_BOT_MATCHMAKING_ENABLED,
    AUTO_BOT_MATCHMAKING_WAIT_SECONDS,
    matchmaking_service,
)
from app.websocket.events import EventType
from app.websocket.manager import connection_manager
from app.websocket.protocol import ClientEvent, event

router = APIRouter()
logger = logging.getLogger("uvicorn.error")
ROUND_TRANSITION_SECONDS = 10.0

MATCHMAKING_BOT_NAMES = (
    "AstraNova",
    "CrystalRider",
    "ManaVex",
    "PearlKnight",
    "RuneSpark",
    "SkyBlazer",
    "GemFury",
    "NovaPulse",
    "PrismAce",
    "LunaStrike",
    "ArcaneMax",
    "FrostByte",
)


@router.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket) -> None:
    token = websocket.query_params.get("token")
    if not token:
        await websocket.accept()
        await websocket.send_json(event(EventType.ERROR_AUTH, {"message": "Missing token"}))
        await websocket.close()
        return

    try:
        user_id = decode_token(token)
    except ValueError:
        await websocket.accept()
        await websocket.send_json(event(EventType.ERROR_AUTH, {"message": "Invalid token"}))
        await websocket.close()
        return

    await connection_manager.connect(user_id, websocket)
    try:
        while True:
            raw = await websocket.receive_json()
            logger.info("ws event received user_id=%s raw=%s", user_id, raw)
            try:
                message = ClientEvent.model_validate(raw)
                await _handle_event(user_id, message)
            except (ValidationError, ValueError, KeyError) as exc:
                logger.exception("ws event failed user_id=%s raw=%s", user_id, raw)
                await connection_manager.send_user(user_id, event(EventType.ERROR_VALIDATION, {"message": str(exc)}))
    except WebSocketDisconnect:
        connection_manager.disconnect(user_id, websocket)
        if not connection_manager.is_online(user_id):
            matchmaking_service.cancel(user_id)
            await _notify_player_left(user_id)


async def _handle_event(user_id: UUID, message: ClientEvent) -> None:
    if message.type == EventType.NETWORK_PING:
        await connection_manager.send_user(
            user_id,
            event(
                EventType.NETWORK_PONG,
                {
                    "clientSentAt": message.payload.get("clientSentAt"),
                    "serverSentAt": datetime.now(UTC).isoformat(),
                },
            ),
        )
        return

    if message.type == EventType.MATCHMAKING_JOIN:
        mode = _matchmaking_mode_from_payload(message.payload)
        room = matchmaking_service.join_random_queue(user_id, mode)
        if room is None:
            logger.info("matchmaking queued user_id=%s mode=%s", user_id, mode)
            await connection_manager.send_user(user_id, event("matchmaking.queued", {"mode": mode}))
            if AUTO_BOT_MATCHMAKING_ENABLED:
                queued_at = matchmaking_service.queued_at(user_id, mode)
                asyncio.create_task(_start_matchmaking_bot_after_wait(user_id, mode, queued_at))
            return
        logger.info("matchmaking found match_id=%s mode=%s players=%s", room.match_id, mode, room.participant_ids)
        await _record_match_started(room, mode=mode)
        await connection_manager.broadcast_users(
            room.participant_ids,
            event(EventType.MATCHMAKING_FOUND, {"matchId": str(room.match_id), "mode": mode}),
        )
        await connection_manager.broadcast_users(
            room.participant_ids,
            event(EventType.MATCH_SNAPSHOT, room.snapshot(), room.match_id, room.state.state_version),
        )
        return

    if message.type == EventType.MATCHMAKING_BOT:
        level = message.payload.get("level", 1)
        room = matchmaking_service.start_bot_match(user_id, level)
        logger.info("bot match started match_id=%s level=%s", room.match_id, level)
        await connection_manager.broadcast_users(
            room.participant_ids,
            event(EventType.MATCHMAKING_FOUND, {"matchId": str(room.match_id)}),
        )
        await connection_manager.broadcast_users(
            room.participant_ids,
            event(EventType.MATCH_SNAPSHOT, room.snapshot(), room.match_id, room.state.state_version),
        )
        return

    if message.type == EventType.MATCHMAKING_CANCEL:
        mode = message.payload.get("mode")
        matchmaking_service.cancel(user_id, mode if isinstance(mode, str) else None)
        await connection_manager.send_user(user_id, event("matchmaking.cancelled"))
        return

    if message.type == EventType.MATCH_SWAP_REQUESTED:
        if message.match_id is None:
            raise ValueError("Missing matchId")
        room = room_manager.get_room(message.match_id)
        if room is None:
            await connection_manager.send_user(user_id, event(EventType.ERROR_ROOM, {"message": "Room not found"}))
            return
        if room.state.status != "active":
            await _send_final_snapshot(user_id, room)
            return
        if room.is_turn_expired():
            await _broadcast_resolution(room, room.expire_turn(), message.request_id)
            return
        first = Cell.model_validate(message.payload["from"])
        second = Cell.model_validate(message.payload["to"])
        steps = room.resolve_swap(user_id, first, second)
        await _broadcast_resolution(room, steps, message.request_id)
        return

    if message.type == EventType.MATCH_TURN_TIMEOUT:
        if message.match_id is None:
            raise ValueError("Missing matchId")
        room = room_manager.get_room(message.match_id)
        if room is None or user_id not in room.participant_ids:
            await connection_manager.send_user(user_id, event(EventType.ERROR_ROOM, {"message": "Room not found"}))
            return
        if room.state.status != "active":
            await _send_final_snapshot(user_id, room)
            return
        if room.is_turn_expired():
            await _broadcast_resolution(room, room.expire_turn(), message.request_id)
        else:
            await connection_manager.send_user(
                user_id,
                event(EventType.MATCH_SNAPSHOT, room.snapshot(), room.match_id, room.state.state_version),
            )
        return

    if message.type == EventType.MATCH_RECONNECT:
        if message.match_id is None:
            raise ValueError("Missing matchId")
        room = room_manager.get_room(message.match_id)
        if room is None or user_id not in room.participant_ids:
            await connection_manager.send_user(user_id, event(EventType.ERROR_ROOM, {"message": "Room not found"}))
            return
        await connection_manager.send_user(
            user_id,
            event(EventType.MATCH_SNAPSHOT, room.snapshot(), room.match_id, room.state.state_version),
        )
        return

    if message.type == EventType.MATCH_LEAVE:
        await _notify_player_left(user_id, message.match_id)
        await connection_manager.send_user(user_id, event(EventType.MATCH_PLAYER_LEFT, {"playerId": str(user_id)}))
        return

    raise ValueError(f"Unsupported event type: {message.type}")


def _matchmaking_mode_from_payload(payload: dict) -> str:
    mode = payload.get("mode", "ranked")
    if not isinstance(mode, str):
        raise ValueError("Unsupported matchmaking mode")
    if mode not in {"ranked", "unranked"}:
        raise ValueError("Unsupported matchmaking mode")
    return mode


async def _notify_player_left(user_id: UUID, match_id: UUID | None = None) -> None:
    room = room_manager.leave_room(user_id, match_id)
    if room is None:
        return
    if room.mode in {"ranked", "friend_room"} and room.state.status == "active":
        await _record_match_cancelled(room, user_id)
    remaining_participants = [participant_id for participant_id in room.participant_ids if participant_id != user_id]
    await connection_manager.broadcast_users(
        remaining_participants,
        event(
            EventType.MATCH_PLAYER_LEFT,
            {"playerId": str(user_id), "message": "Opponent left"},
            room.match_id,
            room.state.state_version,
        ),
    )


async def _record_match_cancelled(room, cancelled_by: UUID) -> None:
    if BOT_USER_ID in {room.player_one_id, room.player_two_id}:
        return

    from app.db.session import engine
    from sqlmodel.ext.asyncio.session import AsyncSession
    from app.services.match_history_service import MatchHistoryService

    try:
        async with AsyncSession(engine) as session:
            await MatchHistoryService(session).record_cancelled(room, cancelled_by)
            await session.commit()
    except Exception:
        logger.exception("failed to record match cancellation match_id=%s", room.match_id)


async def _send_final_snapshot(user_id: UUID, room) -> None:
    await connection_manager.send_user(
        user_id,
        event(EventType.MATCH_SNAPSHOT, room.snapshot(), room.match_id, room.state.state_version),
    )


async def _broadcast_resolution(room, steps, request_id: str | None) -> None:
    ranked_results = None
    if room.state.status == "finished" and not room.rewards_recorded:
        try:
            ranked_results = await _record_player_progression(room, steps)
        except Exception:
            logger.exception("failed to record player progression match_id=%s", room.match_id)
        room.ranked_results = ranked_results
        room.rewards_recorded = True

    await connection_manager.broadcast_users(
        room.participant_ids,
        event(
            EventType.MATCH_TURN_RESOLVED,
            {
                "acceptedActionId": request_id,
                "resolution": [step.model_dump(mode="json") for step in steps],
                "snapshot": room.snapshot(),
                "rankedResults": ranked_results,
            },
            room.match_id,
            room.state.state_version,
        ),
    )

    if room.state.status == "finished" and room.level is not None:
        from app.db.session import engine
        from sqlmodel.ext.asyncio.session import AsyncSession
        from app.models.user import CampaignProgress

        # Identify human player and whether they won
        human_player_id = room.player_one_id if room.player_two_id == BOT_USER_ID else room.player_two_id
        human_player = room.state.players.get(human_player_id)
        if human_player and human_player.hp > 0:
            logger.info("Human won campaign level %s! Updating campaign progress.", room.level)
            async with AsyncSession(engine) as session:
                progress = await session.get(CampaignProgress, human_player_id)
                if not progress:
                    progress = CampaignProgress(
                        user_id=human_player_id,
                        highest_level_unlocked=1,
                        stars_earned=0
                    )
                    session.add(progress)
                
                next_level = room.level + 1
                if next_level > progress.highest_level_unlocked:
                    progress.highest_level_unlocked = next_level
                    session.add(progress)
                    await session.commit()
                    logger.info("Updated campaign progress for user %s to level %s", human_player_id, next_level)
                else:
                    await session.commit()

    if room.state.status == "active" and room.state.active_player_id == BOT_USER_ID:
        bot_delay = ROUND_TRANSITION_SECONDS if _has_round_transition(steps) else 2.0
        asyncio.create_task(_execute_bot_turn(room, delay_seconds=bot_delay))


async def _start_matchmaking_bot_after_wait(user_id: UUID, mode: str, queued_at: datetime | None) -> None:
    await asyncio.sleep(AUTO_BOT_MATCHMAKING_WAIT_SECONDS)
    try:
        if not connection_manager.is_online(user_id):
            matchmaking_service.cancel(user_id, mode)
            return
        if not matchmaking_service.pop_waiting_user(user_id, mode, queued_at):
            return

        room = matchmaking_service.start_matchmaking_bot_match(user_id, mode)
        await _attach_timeout_bot_profiles(room, user_id)
        logger.info("matchmaking timeout bot match started match_id=%s mode=%s user_id=%s", room.match_id, mode, user_id)
        await connection_manager.send_user(
            user_id,
            event(EventType.MATCHMAKING_FOUND, {"matchId": str(room.match_id), "mode": mode, "botMatch": True}),
        )
        await connection_manager.send_user(
            user_id,
            event(EventType.MATCH_SNAPSHOT, room.snapshot(), room.match_id, room.state.state_version),
        )
    except Exception:
        logger.exception("failed to start matchmaking timeout bot user_id=%s mode=%s", user_id, mode)


async def _attach_timeout_bot_profiles(room, user_id: UUID) -> None:
    from app.db.session import engine
    from sqlmodel.ext.asyncio.session import AsyncSession
    from app.repositories.ranking_repository import RankingRepository
    from app.repositories.user_repository import UserRepository
    from app.services.player_progression_service import rank_for_rating
    from app.utils.player_uid import build_player_uid

    async with AsyncSession(engine) as session:
        user = await UserRepository(session).get_by_id(user_id)
        ranking = await RankingRepository(session).get_by_user_id(user_id)
        room.player_profiles = {}
        if user:
            room.player_profiles[str(user.id)] = {
                "id": str(user.id),
                "uid": build_player_uid(user.id),
                "username": user.username,
                "avatarUrl": user.avatar_url,
                "level": ranking.level if ranking else 1,
                "xp": ranking.xp if ranking else 0,
                "rating": ranking.rating if ranking else 0,
                "rankLabel": str(rank_for_rating(ranking.rating if ranking else 0)["label"]),
            }

    room.player_profiles[str(BOT_USER_ID)] = {
        "id": str(BOT_USER_ID),
        "uid": f"BOT-{str(room.match_id)[:8].upper()}",
        "username": _matchmaking_bot_name(room.match_id),
        "avatarUrl": None,
        "level": 1,
        "xp": 0,
        "rating": 0,
        "rankLabel": "Pearl I",
    }


def _matchmaking_bot_name(match_id: UUID) -> str:
    index = match_id.int % len(MATCHMAKING_BOT_NAMES)
    suffix = str(match_id).split("-")[0][:3].upper()
    return f"{MATCHMAKING_BOT_NAMES[index]}{suffix}"


async def _record_player_progression(room, steps) -> list[dict] | None:
    from app.db.session import engine
    from sqlmodel.ext.asyncio.session import AsyncSession
    from app.services.match_history_service import MatchHistoryService
    from app.services.player_progression_service import PlayerProgressionService

    human_player_ids = [player_id for player_id in room.state.players if player_id != BOT_USER_ID]
    if not human_player_ids:
        return None

    winner_id = _winner_id_from_steps(steps) or _winner_id_from_room(room)
    if winner_id is None:
        return None

    should_award_ranked_points = room.mode == "ranked" and len(human_player_ids) >= 1
    async with AsyncSession(engine) as session:
        progression_results = await PlayerProgressionService(session).record_match_result(
            human_player_ids,
            winner_id,
            award_ranked_points=should_award_ranked_points,
        )
        ranked_results = progression_results if should_award_ranked_points else None
        await session.commit()

    try:
        async with AsyncSession(engine) as session:
            await MatchHistoryService(session).record_finished(room, winner_id)
            await session.commit()
    except Exception:
        logger.exception("failed to record match history match_id=%s", room.match_id)

    return ranked_results


async def _record_match_started(room, *, mode: str, room_code: str | None = None) -> None:
    from app.db.session import engine
    from sqlmodel.ext.asyncio.session import AsyncSession
    from app.services.match_history_service import MatchHistoryService
    from app.repositories.ranking_repository import RankingRepository
    from app.repositories.user_repository import UserRepository
    from app.services.player_progression_service import rank_for_rating
    from app.utils.player_uid import build_player_uid

    async with AsyncSession(engine) as session:
        await MatchHistoryService(session).record_started(room, mode=mode, room_code=room_code)
        human_player_ids = [player_id for player_id in [room.player_one_id, room.player_two_id] if player_id != BOT_USER_ID]
        users = await UserRepository(session).get_by_ids(human_player_ids)
        rankings = {user_id: await RankingRepository(session).get_by_user_id(user_id) for user_id in human_player_ids}
        room.player_profiles = {
            str(user.id): {
                "id": str(user.id),
                "uid": build_player_uid(user.id),
                "username": user.username,
                "avatarUrl": user.avatar_url,
                "level": rankings[user.id].level if rankings.get(user.id) else 1,
                "xp": rankings[user.id].xp if rankings.get(user.id) else 0,
                "rating": rankings[user.id].rating if rankings.get(user.id) else 0,
                "rankLabel": str(rank_for_rating(rankings[user.id].rating if rankings.get(user.id) else 0)["label"]),
            }
            for user in users
        }
        await session.commit()


def _winner_id_from_steps(steps) -> UUID | None:
    for step in reversed(steps):
        if step.type != "match_ended":
            continue
        winner_id = step.payload.get("winnerId")
        if winner_id:
            return UUID(str(winner_id))
    return None


def _winner_id_from_room(room) -> UUID | None:
    if room.state.status != "finished":
        return None
    if room.state.series_winner_id:
        return UUID(str(room.state.series_winner_id))
    for player_id, player in room.state.players.items():
        if player.hp > 0:
            return UUID(str(player_id))
    return None

def _has_round_transition(steps) -> bool:
    has_round_end = any(step.type == "round_ended" for step in steps)
    has_match_end = any(step.type == "match_ended" for step in steps)
    return has_round_end and not has_match_end


async def _execute_bot_turn(room, delay_seconds: float = 2.0) -> None:
    await asyncio.sleep(delay_seconds)
    if room.state.status != "active" or room.state.active_player_id != BOT_USER_ID:
        return
        
    move = calculate_bot_move(room.state)
    if not move:
        steps = room.expire_turn()
        await _broadcast_resolution(room, steps, "bot_timeout")
        return
        
    first, second = move
    try:
        steps = room.resolve_swap(BOT_USER_ID, first, second)
        await _broadcast_resolution(room, steps, "bot_move")
    except Exception as exc:
        logger.error("Bot failed to make a move: %s", exc)
        steps = room.expire_turn()
        await _broadcast_resolution(room, steps, "bot_error")
