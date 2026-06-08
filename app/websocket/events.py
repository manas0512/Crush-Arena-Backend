from enum import StrEnum


class EventType(StrEnum):
    MATCHMAKING_JOIN = "matchmaking.join"
    MATCHMAKING_BOT = "matchmaking.bot"
    MATCHMAKING_CANCEL = "matchmaking.cancel"
    MATCHMAKING_FOUND = "matchmaking.found"
    MATCH_SNAPSHOT = "match.snapshot"
    MATCH_SWAP_REQUESTED = "match.swap.requested"
    MATCH_TURN_RESOLVED = "match.turn.resolved"
    MATCH_TURN_TIMEOUT = "match.turn.timeout"
    MATCH_RECONNECT = "match.reconnect"
    MATCH_LEAVE = "match.leave"
    MATCH_PLAYER_LEFT = "match.player.left"
    NETWORK_PING = "network.ping"
    NETWORK_PONG = "network.pong"
    ERROR_VALIDATION = "error.validation"
    ERROR_AUTH = "error.auth"
    ERROR_ROOM = "error.room"
