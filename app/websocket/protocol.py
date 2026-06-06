from typing import Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class ClientEvent(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    type: str
    request_id: str | None = Field(default=None, alias="requestId")
    match_id: UUID | None = Field(default=None, alias="matchId")
    client_state_version: int | None = Field(default=None, alias="clientStateVersion")
    payload: dict[str, Any] = Field(default_factory=dict)


class ServerEvent(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    type: str
    match_id: UUID | None = Field(default=None, alias="matchId")
    state_version: int | None = Field(default=None, alias="stateVersion")
    payload: dict[str, Any] = Field(default_factory=dict)


def event(type_: str, payload: dict[str, Any] | None = None, match_id: UUID | None = None, state_version: int | None = None) -> dict:
    return ServerEvent(type=type_, payload=payload or {}, match_id=match_id, state_version=state_version).model_dump(
        by_alias=True, mode="json"
    )
