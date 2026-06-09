from datetime import UTC, date, datetime, timedelta
from uuid import UUID

from fastapi import HTTPException, status
from sqlmodel import select
from sqlmodel.ext.asyncio.session import AsyncSession

from app.models.reward import UserDailyReward


DAILY_REWARDS = [
    {
        "day": 1,
        "title": "Crystal Coins",
        "detail": "+250 coins",
        "rewardType": "coins",
        "amount": 250,
        "icon": "coins",
        "tone": "from-yellow-300 to-orange-500",
    },
    {
        "day": 2,
        "title": "Mana Spark",
        "detail": "+350 coins",
        "rewardType": "coins",
        "amount": 350,
        "icon": "zap",
        "tone": "from-sky-300 to-cyan-500",
    },
    {
        "day": 3,
        "title": "Sugar Crown",
        "detail": "+500 coins",
        "rewardType": "coins",
        "amount": 500,
        "icon": "crown",
        "tone": "from-pink-400 to-purple-600",
    },
]


class DailyRewardService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def status_for_user(self, user_id: UUID) -> dict:
        record = await self._record_for_user(user_id)
        return self._status(record)

    async def claim_for_user(self, user_id: UUID) -> dict:
        record = await self._record_for_user(user_id)
        status_payload = self._status(record)
        if not status_payload["claimable"]:
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Daily reward already claimed today")

        reward = next(item for item in DAILY_REWARDS if item["day"] == status_payload["claimableDay"])
        record.streak_day = int(status_payload["claimableDay"])
        record.last_claimed_date = self._today()
        self.session.add(record)
        await self.session.commit()

        next_status = self._status(record)
        next_status["claimedReward"] = reward
        return next_status

    async def _record_for_user(self, user_id: UUID) -> UserDailyReward:
        result = await self.session.exec(select(UserDailyReward).where(UserDailyReward.user_id == user_id))
        record = result.first()
        if record is None:
            record = UserDailyReward(user_id=user_id)
            self.session.add(record)
            await self.session.commit()
        return record

    def _status(self, record: UserDailyReward) -> dict:
        today = self._today()
        yesterday = today - timedelta(days=1)
        claimed_today = record.last_claimed_date == today
        kept_streak = record.last_claimed_date in {today, yesterday}
        streak_day = record.streak_day if kept_streak else 0
        next_day = streak_day % len(DAILY_REWARDS) + 1
        claimable_day = record.streak_day if claimed_today else next_day

        rewards = []
        for reward in DAILY_REWARDS:
            day = int(reward["day"])
            if claimed_today and day == record.streak_day:
                state = "claimed"
            elif not claimed_today and day == claimable_day:
                state = "claimable"
            else:
                state = "locked"
            rewards.append({**reward, "state": state})

        return {
            "rewards": rewards,
            "claimable": not claimed_today,
            "claimableDay": claimable_day,
            "currentStreakDay": record.streak_day if kept_streak else 0,
            "lastClaimedDate": record.last_claimed_date.isoformat() if record.last_claimed_date else None,
            "serverDate": today.isoformat(),
        }

    def _today(self) -> date:
        return datetime.now(UTC).date()
