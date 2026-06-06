from uuid import UUID


def build_player_uid(user_id: UUID) -> str:
    return f"CA-{str(user_id).replace('-', '')[:8].upper()}"

