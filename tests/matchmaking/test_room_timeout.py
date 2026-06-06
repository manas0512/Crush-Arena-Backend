from datetime import UTC, datetime, timedelta
from uuid import uuid4

from app.matchmaking.room import Room


def test_expired_turn_advances_to_next_player() -> None:
    player_one_id = uuid4()
    player_two_id = uuid4()
    room = Room(player_one_id=player_one_id, player_two_id=player_two_id)
    room.turn_deadline = datetime.now(UTC) - timedelta(seconds=1)

    steps = room.expire_turn()

    assert room.state.active_player_id == player_two_id
    assert room.state.turn_number == 2
    assert room.state.state_version == 2
    assert steps[0].type == "turn_expired"
    assert steps[0].payload["expiredPlayerId"] == str(player_one_id)
