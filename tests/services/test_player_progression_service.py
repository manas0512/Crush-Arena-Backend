from uuid import uuid4

import pytest

from app.models.ranking import PlayerStats, Ranking
from app.services.player_progression_service import LOSS_XP, WIN_XP, PlayerProgressionService, level_for_xp, rank_for_rating


def test_level_for_xp_starts_at_one() -> None:
    assert level_for_xp(0) == 1
    assert level_for_xp(99) == 1


def test_level_for_xp_advances_every_hundred_xp() -> None:
    assert level_for_xp(100) == 2
    assert level_for_xp(WIN_XP + LOSS_XP) == 2
    assert level_for_xp(250) == 3


def test_rank_for_rating_starts_at_zero_and_advances_forward() -> None:
    assert rank_for_rating(0)["label"] == "Pearl I"
    assert rank_for_rating(99)["label"] == "Pearl I"
    assert rank_for_rating(100)["label"] == "Pearl II"
    assert rank_for_rating(200)["label"] == "Pearl III"
    assert rank_for_rating(300)["label"] == "Topaz I"
    assert rank_for_rating(1800)["label"] == "Grand Crusher"


@pytest.mark.asyncio
async def test_unranked_match_awards_xp_without_ranked_points_or_streak(monkeypatch: pytest.MonkeyPatch) -> None:
    winner_id = uuid4()
    loser_id = uuid4()
    rankings = {
        winner_id: Ranking(user_id=winner_id, rating=0, win_streak=2),
        loser_id: Ranking(user_id=loser_id, rating=100, win_streak=1),
    }
    stats = {
        winner_id: PlayerStats(user_id=winner_id),
        loser_id: PlayerStats(user_id=loser_id),
    }
    added = []
    service = PlayerProgressionService(session=type("Session", (), {"add": added.append})())

    async def ranking_for_user(user_id):
        return rankings[user_id]

    async def stats_for_user(user_id):
        return stats[user_id]

    monkeypatch.setattr(service, "_ranking_for_user", ranking_for_user)
    monkeypatch.setattr(service, "_stats_for_user", stats_for_user)

    results = await service.record_match_result([winner_id, loser_id], winner_id, award_ranked_points=False)

    assert rankings[winner_id].xp == WIN_XP
    assert rankings[winner_id].level == 2
    assert rankings[winner_id].rating == 0
    assert rankings[winner_id].win_streak == 2
    assert rankings[winner_id].wins == 0
    assert rankings[loser_id].xp == LOSS_XP
    assert rankings[loser_id].rating == 100
    assert rankings[loser_id].win_streak == 1
    assert rankings[loser_id].losses == 0
    assert stats[winner_id].total_wins == 1
    assert stats[loser_id].total_losses == 1
    assert all(result["rpDelta"] == 0 for result in results)
