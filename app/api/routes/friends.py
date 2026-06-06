from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel
from sqlmodel.ext.asyncio.session import AsyncSession

from app.auth.dependencies import get_current_user
from app.db.session import get_session
from app.matchmaking.friend_rooms import friend_room_service
from app.models.user import User
from app.repositories.friend_repository import FriendRepository
from app.repositories.user_repository import UserRepository
from app.services.match_history_service import MatchHistoryService
from app.utils.player_uid import build_player_uid
from app.websocket.manager import connection_manager

router = APIRouter()


class PlayerCard(BaseModel):
    id: str
    uid: str
    username: str
    online: bool
    avatar_url: str | None = None


class FriendRequestDecision(BaseModel):
    request_id: UUID
    accept: bool


class FriendRequestPayload(BaseModel):
    target: str


class FriendRoomRequest(BaseModel):
    room_id: str


class FriendRoomApproveRequest(BaseModel):
    room_id: str
    requester_id: UUID


class FriendRoomResponse(BaseModel):
    room_id: str
    host_id: str
    joined_count: int = 0
    can_start: bool = False
    match_id: str | None = None
    snapshot: dict | None = None


class FriendsResponse(BaseModel):
    friends: list[PlayerCard]
    incoming_requests: list[dict]
    outgoing_requests: list[dict]


def _to_player_card(user: User) -> PlayerCard:
    return PlayerCard(
        id=str(user.id),
        uid=build_player_uid(user.id),
        username=user.username,
        online=connection_manager.is_online(user.id),
        avatar_url=user.avatar_url,
    )


def _to_room_response(pending, room=None) -> FriendRoomResponse:
    return FriendRoomResponse(
        room_id=pending.room_id,
        host_id=str(pending.host_id),
        joined_count=len(pending.joined_user_ids),
        can_start=len(pending.joined_user_ids) >= 2,
        match_id=str(room.match_id) if room else None,
        snapshot=room.snapshot() if room else None,
    )


@router.get("/search", response_model=list[PlayerCard])
async def search_players(
    q: str = Query(min_length=1, max_length=64),
    session: Annotated[AsyncSession, Depends(get_session)] = ...,
    current_user: Annotated[User, Depends(get_current_user)] = ...,
) -> list[PlayerCard]:
    users = await UserRepository(session).search_username_or_uid(q, limit=20)
    return [_to_player_card(user) for user in users if user.id != current_user.id]


@router.get("", response_model=FriendsResponse)
async def list_friends(
    session: Annotated[AsyncSession, Depends(get_session)],
    current_user: Annotated[User, Depends(get_current_user)],
) -> FriendsResponse:
    user_repo = UserRepository(session)
    friend_repo = FriendRepository(session)
    relationships = await friend_repo.list_by_user(current_user.id)
    users = await user_repo.get_by_ids(
        [
            rel.requester_id if rel.requester_id != current_user.id else rel.addressee_id
            for rel in relationships
        ]
    )
    user_by_id = {user.id: user for user in users}

    friends: list[PlayerCard] = []
    incoming_requests: list[dict] = []
    outgoing_requests: list[dict] = []
    for rel in relationships:
        other_id = rel.requester_id if rel.requester_id != current_user.id else rel.addressee_id
        other = user_by_id.get(other_id)
        if other is None:
            continue
        if rel.status == "accepted":
            friends.append(_to_player_card(other))
        elif rel.status == "pending" and rel.addressee_id == current_user.id:
            incoming_requests.append(
                {
                    "request_id": str(rel.id),
                    "from": _to_player_card(other).model_dump(),
                }
            )
        elif rel.status == "pending" and rel.requester_id == current_user.id:
            outgoing_requests.append(
                {
                    "request_id": str(rel.id),
                    "to": _to_player_card(other).model_dump(),
                }
            )

    return FriendsResponse(
        friends=friends,
        incoming_requests=incoming_requests,
        outgoing_requests=outgoing_requests,
    )


@router.post("/request")
async def send_friend_request(
    payload: FriendRequestPayload,
    session: Annotated[AsyncSession, Depends(get_session)],
    current_user: Annotated[User, Depends(get_current_user)],
) -> dict:
    user_repo = UserRepository(session)
    friend_repo = FriendRepository(session)
    target = await user_repo.resolve_by_username_or_uid(payload.target)
    if target is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Player not found")
    if target.id == current_user.id:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Cannot add yourself")

    existing = await friend_repo.find_relationship(current_user.id, target.id)
    if existing is not None:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=f"Friend request already {existing.status}")

    await friend_repo.add(current_user.id, target.id)
    await session.commit()
    return {"status": "request_sent"}


@router.post("/respond")
async def respond_friend_request(
    payload: FriendRequestDecision,
    session: Annotated[AsyncSession, Depends(get_session)],
    current_user: Annotated[User, Depends(get_current_user)],
) -> dict:
    friend_repo = FriendRepository(session)
    request = await friend_repo.get_by_id(payload.request_id)
    if request is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Request not found")
    if request.addressee_id != current_user.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not your friend request")
    request.status = "accepted" if payload.accept else "declined"
    session.add(request)
    await session.commit()
    return {"status": request.status}


@router.post("/rooms/create", response_model=FriendRoomResponse)
async def create_friend_room(current_user: Annotated[User, Depends(get_current_user)]) -> FriendRoomResponse:
    pending = friend_room_service.create_pending_room(current_user.id)
    return _to_room_response(pending)


@router.get("/rooms/{room_id}", response_model=FriendRoomResponse)
async def get_friend_room_status(
    room_id: str,
    current_user: Annotated[User, Depends(get_current_user)],
) -> FriendRoomResponse:
    pending = friend_room_service.get_pending_room(room_id)
    if pending is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Room not found")
    if current_user.id not in pending.joined_user_ids and current_user.id != pending.host_id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="You are not a member of this room")
    room = friend_room_service.get_active_room(room_id)
    return _to_room_response(pending, room)


@router.post("/rooms/request")
async def request_join_friend_room(
    payload: FriendRoomRequest,
    current_user: Annotated[User, Depends(get_current_user)],
) -> dict:
    try:
        pending = friend_room_service.request_join(payload.room_id, current_user.id)
    except ValueError as exc:
        status_code = status.HTTP_404_NOT_FOUND if str(exc) == "Room not found" else status.HTTP_400_BAD_REQUEST
        raise HTTPException(status_code=status_code, detail=str(exc)) from exc
    return {"status": "requested", "room_id": pending.room_id}


@router.get("/rooms/{room_id}/requests")
async def list_room_join_requests(
    room_id: str,
    session: Annotated[AsyncSession, Depends(get_session)],
    current_user: Annotated[User, Depends(get_current_user)],
) -> list[PlayerCard]:
    pending = friend_room_service.get_pending_room(room_id)
    if pending is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Room not found")
    if pending.host_id != current_user.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Only host can view requests")
    users = await UserRepository(session).get_by_ids(list(pending.join_requests))
    return [_to_player_card(user) for user in users]


@router.post("/rooms/approve", response_model=FriendRoomResponse)
async def approve_room_join(
    payload: FriendRoomApproveRequest,
    current_user: Annotated[User, Depends(get_current_user)],
) -> FriendRoomResponse:
    try:
        pending = friend_room_service.approve_request(payload.room_id, current_user.id, payload.requester_id)
    except ValueError as exc:
        status_code = status.HTTP_404_NOT_FOUND if str(exc) == "Room not found" else status.HTTP_400_BAD_REQUEST
        raise HTTPException(status_code=status_code, detail=str(exc)) from exc
    return _to_room_response(pending)


@router.post("/rooms/join", response_model=FriendRoomResponse)
async def join_room_direct(
    payload: FriendRoomRequest,
    current_user: Annotated[User, Depends(get_current_user)],
) -> FriendRoomResponse:
    try:
        pending, room = friend_room_service.join_direct(payload.room_id, current_user.id)
    except ValueError as exc:
        status_code = status.HTTP_404_NOT_FOUND if str(exc) == "Room not found" else status.HTTP_400_BAD_REQUEST
        raise HTTPException(status_code=status_code, detail=str(exc)) from exc
    return _to_room_response(pending, room)


@router.post("/rooms/start", response_model=FriendRoomResponse)
async def start_friend_room_battle(
    payload: FriendRoomRequest,
    session: Annotated[AsyncSession, Depends(get_session)],
    current_user: Annotated[User, Depends(get_current_user)],
) -> FriendRoomResponse:
    try:
        room = friend_room_service.start_match(payload.room_id, current_user.id)
    except ValueError as exc:
        status_code = status.HTTP_404_NOT_FOUND if str(exc) == "Room not found" else status.HTTP_400_BAD_REQUEST
        raise HTTPException(status_code=status_code, detail=str(exc)) from exc
    pending = friend_room_service.get_pending_room(payload.room_id)
    if pending is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Room not found")
    await MatchHistoryService(session).record_started(room, mode="friend_room", room_code=pending.room_id)
    await session.commit()
    return _to_room_response(pending, room)

