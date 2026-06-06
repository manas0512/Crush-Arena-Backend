from uuid import uuid4

from app.matchmaking.queue import MatchmakingQueue
from app.matchmaking.service import MatchmakingService


def test_ranked_and_unranked_queues_do_not_mix() -> None:
    queue = MatchmakingQueue()
    ranked_player = uuid4()
    unranked_player = uuid4()

    assert queue.join(ranked_player, "ranked") is None
    assert queue.join(unranked_player, "unranked") is None

    next_ranked_player = uuid4()
    next_unranked_player = uuid4()

    assert queue.join(next_ranked_player, "ranked") == ranked_player
    assert queue.join(next_unranked_player, "unranked") == unranked_player


def test_unranked_matchmaking_creates_one_round_room() -> None:
    service = MatchmakingService()
    player_one = uuid4()
    player_two = uuid4()

    assert service.join_random_queue(player_one, "unranked") is None
    room = service.join_random_queue(player_two, "unranked")

    assert room is not None
    assert room.mode == "unranked"
    assert room.series_enabled is False
    assert room.state.series_enabled is False
    assert room.state.max_rounds == 1
