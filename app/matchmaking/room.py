from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

from app.game_engine.board import Board
from app.game_engine.battle import resolve_swap
from app.game_engine.rng import GameRng
from app.game_engine.state import Cell, MatchState, PlayerBattleState, ResolutionStep

TURN_SECONDS = 60


@dataclass
class Room:
    player_one_id: UUID
    player_two_id: UUID
    match_id: UUID = field(default_factory=uuid4)
    spectators: set[UUID] = field(default_factory=set)
    level: int | None = None
    mode: str = "ranked"
    series_enabled: bool = True
    max_rounds: int = 5
    rewards_recorded: bool = False
    ranked_results: list[dict] | None = None
    player_profiles: dict[str, dict] = field(default_factory=dict)

    def __post_init__(self) -> None:
        self.created_at = datetime.now(UTC)
        seed = abs(hash(str(self.match_id))) % 2_000_000_000
        board = Board.generate(GameRng(seed))
        self.state = MatchState(
            match_id=self.match_id,
            board=board.cells,
            players={
                self.player_one_id: PlayerBattleState(user_id=self.player_one_id),
                self.player_two_id: PlayerBattleState(user_id=self.player_two_id),
            },
            active_player_id=self.player_one_id,
            rng_seed=seed,
            series_enabled=self.series_enabled,
            max_rounds=self.max_rounds,
            round_number=1,
            round_wins={
                str(self.player_one_id): 0,
                str(self.player_two_id): 0,
            },
        )
        self.turn_started_at = self.created_at
        self.turn_deadline = self.turn_started_at + timedelta(seconds=TURN_SECONDS)

    @property
    def participant_ids(self) -> list[UUID]:
        return [self.player_one_id, self.player_two_id, *self.spectators]

    def snapshot(self) -> dict:
        return {
            "state": self.state.model_dump(mode="json"),
            "mode": self.mode,
            "rankedResults": self.ranked_results,
            "playerProfiles": self.player_profiles,
            "turnStartedAt": self.turn_started_at.isoformat(),
            "turnDeadline": self.turn_deadline.isoformat(),
        }

    def resolve_swap(self, player_id: UUID, first: Cell, second: Cell) -> list[ResolutionStep]:
        if self.is_turn_expired():
            raise ValueError("Turn timer expired")
        self.state, steps = resolve_swap(self.state, player_id, first, second)
        self.turn_started_at = datetime.now(UTC)
        self.turn_deadline = self.turn_started_at + timedelta(seconds=TURN_SECONDS)
        return steps

    def is_turn_expired(self) -> bool:
        return self.state.status == "active" and datetime.now(UTC) > self.turn_deadline

    def expire_turn(self) -> list[ResolutionStep]:
        expired_player_id = self.state.active_player_id
        next_player_id = next(user_id for user_id in self.state.players if user_id != expired_player_id)
        self.state.active_player_id = next_player_id
        self.state.turn_number += 1
        self.state.state_version += 1
        self.turn_started_at = datetime.now(UTC)
        self.turn_deadline = self.turn_started_at + timedelta(seconds=TURN_SECONDS)
        return [
            ResolutionStep(type="turn_expired", payload={"expiredPlayerId": str(expired_player_id)}),
            ResolutionStep(type="turn_changed", payload={"activePlayerId": str(next_player_id)}),
        ]
