import random
from dataclasses import dataclass

from app.game_engine.gems import GemColor


@dataclass
class GameRng:
    seed: int

    def __post_init__(self) -> None:
        self._random = random.Random(self.seed)

    def color(self) -> GemColor:
        return self._random.choice(list(GemColor))

    def randint(self, start: int, end: int) -> int:
        return self._random.randint(start, end)

