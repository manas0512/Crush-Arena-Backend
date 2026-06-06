from collections import deque
from uuid import UUID


class MatchmakingQueue:
    def __init__(self) -> None:
        self._queues: dict[str, deque[UUID]] = {}

    def join(self, user_id: UUID, mode: str = "ranked") -> UUID | None:
        queue = self._queues.setdefault(mode, deque())
        if user_id in queue:
            return None
        if queue:
            opponent_id = queue.popleft()
            if opponent_id == user_id:
                queue.appendleft(opponent_id)
                return None
            return opponent_id
        queue.append(user_id)
        return None

    def cancel(self, user_id: UUID, mode: str | None = None) -> None:
        modes = [mode] if mode else list(self._queues.keys())
        for queue_mode in modes:
            queue = self._queues.get(queue_mode)
            if queue is None:
                continue
            self._queues[queue_mode] = deque(candidate for candidate in queue if candidate != user_id)


matchmaking_queue = MatchmakingQueue()
