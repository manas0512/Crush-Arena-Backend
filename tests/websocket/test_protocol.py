from uuid import uuid4

from app.websocket.protocol import ClientEvent, event


def test_server_event_serializes_protocol_aliases() -> None:
    match_id = uuid4()

    message = event("match.snapshot", {"ok": True}, match_id, 7)

    assert message["matchId"] == str(match_id)
    assert message["stateVersion"] == 7


def test_client_event_accepts_python_field_names() -> None:
    match_id = uuid4()

    message = ClientEvent.model_validate(
        {
            "type": "match.reconnect",
            "match_id": str(match_id),
            "client_state_version": 3,
        }
    )

    assert message.match_id == match_id
    assert message.client_state_version == 3
