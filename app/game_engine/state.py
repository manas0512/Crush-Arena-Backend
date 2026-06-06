from uuid import UUID

from pydantic import BaseModel, Field

from app.game_engine.gems import Gem


class Cell(BaseModel):
    row: int
    col: int


class MatchGroup(BaseModel):
    cells: list[Cell]
    color: str
    orientation: str


class PlayerBattleState(BaseModel):
    user_id: UUID
    hp: int = 100
    max_hp: int = 100
    mana: int = 0
    shield: int = 0
    frozen_turns: int = 0
    combo_multiplier: float = 1.0
    disconnected: bool = False


class ResolutionStep(BaseModel):
    type: str
    payload: dict = Field(default_factory=dict)


class MatchState(BaseModel):
    match_id: UUID
    board: list[list[Gem]]
    players: dict[UUID, PlayerBattleState]
    active_player_id: UUID
    turn_number: int = 1
    state_version: int = 1
    rng_seed: int
    status: str = "active"
    series_enabled: bool = False
    max_rounds: int = 5
    round_number: int = 1
    round_wins: dict[str, int] = Field(default_factory=dict)
    series_winner_id: str | None = None

