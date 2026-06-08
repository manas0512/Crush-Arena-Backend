from collections import deque
from dataclasses import dataclass
from datetime import UTC, datetime
from uuid import UUID


@dataclass(frozen=True)
class QueueEntry:
    user_id: UUID
    queued_at: datetime


class MatchmakingQueue:
    def __init__(self) -> None:
        self._queues: dict[str, deque[QueueEntry]] = {}

    def join(self, user_id: UUID, mode: str = "ranked") -> UUID | None:
        queue = self._queues.setdefault(mode, deque())
        if any(entry.user_id == user_id for entry in queue):
            return None
        if queue:
            opponent_id = queue.popleft().user_id
            if opponent_id == user_id:
                queue.appendleft(QueueEntry(opponent_id, datetime.now(UTC)))
                return None
            return opponent_id
        queue.append(QueueEntry(user_id, datetime.now(UTC)))
        return None

    def cancel(self, user_id: UUID, mode: str | None = None) -> None:
        modes = [mode] if mode else list(self._queues.keys())
        for queue_mode in modes:
            queue = self._queues.get(queue_mode)
            if queue is None:
                continue
            self._queues[queue_mode] = deque(entry for entry in queue if entry.user_id != user_id)

    def queued_at(self, user_id: UUID, mode: str) -> datetime | None:
        queue = self._queues.get(mode)
        if queue is None:
            return None
        for entry in queue:
            if entry.user_id == user_id:
                return entry.queued_at
        return None

    def pop_if_waiting(self, user_id: UUID, mode: str, queued_at: datetime | None = None) -> bool:
        queue = self._queues.get(mode)
        if queue is None:
            return False
        original_size = len(queue)
        self._queues[mode] = deque(
            entry
            for entry in queue
            if entry.user_id != user_id or (queued_at is not None and entry.queued_at != queued_at)
        )
        return len(self._queues[mode]) != original_size


matchmaking_queue = MatchmakingQueue()
