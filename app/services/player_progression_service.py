from uuid import UUID

from sqlmodel import select
from sqlmodel.ext.asyncio.session import AsyncSession

from app.models.ranking import PlayerStats, Ranking

XP_PER_LEVEL = 100
WIN_XP = 100
LOSS_XP = 35
TIER_PROTECTION_MATCHES = 3

MAJOR_TIER_FLOORS = {
    "Pearl": 0,
    "Topaz": 300,
    "Emerald": 600,
    "Sapphire": 900,
    "Amethyst": 1200,
    "Ruby": 1500,
    "Grand Crusher": 1800,
}

SUB_TIER_NAMES = ("I", "II", "III")


def level_for_xp(xp: int) -> int:
    return max(1, xp // XP_PER_LEVEL + 1)


class PlayerProgressionService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def record_match_result(
        self,
        player_ids: list[UUID],
        winner_id: UUID | None,
        *,
        award_ranked_points: bool = True,
    ) -> list[dict]:
        rankings = {player_id: await self._ranking_for_user(player_id) for player_id in player_ids}
        updates = []
        for player_id in player_ids:
            did_win = player_id == winner_id
            ranking = rankings[player_id]
            opponent = next((rankings[other_id] for other_id in player_ids if other_id != player_id), None)
            stats = await self._stats_for_user(player_id)

            before_rating = ranking.rating
            before_rank = rank_for_rating(before_rating)
            rp_delta = calculate_ranked_delta(ranking, opponent, did_win) if award_ranked_points else 0
            after_rating = apply_ranked_delta(ranking, rp_delta) if award_ranked_points else before_rating
            after_rank = rank_for_rating(after_rating)

            ranking.xp += WIN_XP if did_win else LOSS_XP
            ranking.level = level_for_xp(ranking.xp)
            ranking.tier = after_rank["tier"]
            ranking.division = after_rank["division"]
            if award_ranked_points:
                if did_win:
                    ranking.wins += 1
                    ranking.win_streak += 1
                else:
                    ranking.losses += 1
                    ranking.win_streak = 0

            if did_win:
                stats.total_wins += 1
            else:
                stats.total_losses += 1

            stats.total_matches += 1
            self.session.add(ranking)
            self.session.add(stats)
            updates.append(
                {
                    "userId": str(player_id),
                    "didWin": did_win,
                    "rpBefore": before_rating,
                    "rpAfter": after_rating,
                    "rpDelta": after_rating - before_rating,
                    "rankBefore": before_rank,
                    "rankAfter": after_rank,
                    "tierProtectionMatches": ranking.tier_protection_matches,
                }
            )
        return updates

    async def _ranking_for_user(self, user_id: UUID) -> Ranking:
        result = await self.session.exec(select(Ranking).where(Ranking.user_id == user_id))
        ranking = result.first()
        if ranking is None:
            ranking = Ranking(user_id=user_id)
            self.session.add(ranking)
        return ranking

    async def _stats_for_user(self, user_id: UUID) -> PlayerStats:
        result = await self.session.exec(select(PlayerStats).where(PlayerStats.user_id == user_id))
        stats = result.first()
        if stats is None:
            stats = PlayerStats(user_id=user_id)
            self.session.add(stats)
        return stats


def calculate_ranked_delta(ranking: Ranking, opponent: Ranking | None, did_win: bool) -> int:
    current_rank = rank_for_rating(ranking.rating)
    tier = current_rank["tier"]

    if did_win:
        if tier in {"Pearl", "Topaz"}:
            delta = 35
        elif tier in {"Amethyst", "Ruby", "Grand Crusher"}:
            delta = 15
        else:
            delta = 22
        if ranking.win_streak >= 2:
            delta += 5
        if opponent and opponent.rating >= ranking.rating + 250:
            delta += 5
        return min(delta, 40)

    if tier in {"Pearl", "Topaz"}:
        return -5
    if tier in {"Amethyst", "Ruby", "Grand Crusher"}:
        return -20
    return -15


def apply_ranked_delta(ranking: Ranking, delta: int) -> int:
    before_rating = ranking.rating
    before_rank = rank_for_rating(before_rating)
    raw_rating = max(0, before_rating + delta)

    if delta < 0:
        floor = int(before_rank["tierFloor"])
        protected_lower_tier = before_rank["tier"] in {"Pearl", "Topaz"}
        if protected_lower_tier or ranking.tier_protection_matches > 0:
            raw_rating = max(raw_rating, floor)
            if ranking.tier_protection_matches > 0:
                ranking.tier_protection_matches -= 1

    after_rank = rank_for_rating(raw_rating)
    if delta > 0 and after_rank["tier"] != before_rank["tier"]:
        ranking.tier_protection_matches = TIER_PROTECTION_MATCHES

    ranking.rating = raw_rating
    return ranking.rating


def rank_for_rating(rating: int) -> dict:
    if rating >= MAJOR_TIER_FLOORS["Grand Crusher"]:
        return {
            "tier": "Grand Crusher",
            "division": 1,
            "divisionLabel": "",
            "label": "Grand Crusher",
            "tierFloor": MAJOR_TIER_FLOORS["Grand Crusher"],
            "nextTierRp": None,
            "progress": 100,
        }

    tier_name = "Pearl"
    tier_floor = MAJOR_TIER_FLOORS[tier_name]
    for name, floor in MAJOR_TIER_FLOORS.items():
        if name == "Grand Crusher":
            continue
        if rating >= floor:
            tier_name = name
            tier_floor = floor

    rp_into_tier = max(0, rating - tier_floor)
    division_index = min(2, rp_into_tier // 100)
    division_label = SUB_TIER_NAMES[division_index]
    return {
        "tier": tier_name,
        "division": division_index + 1,
        "divisionLabel": division_label,
        "label": f"{tier_name} {division_label}",
        "tierFloor": tier_floor,
        "nextTierRp": tier_floor + (division_index + 1) * 100,
        "progress": min(100, rp_into_tier % 100),
    }
