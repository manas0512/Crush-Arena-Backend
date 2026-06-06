import pytest
from unittest.mock import AsyncMock, patch, MagicMock
from uuid import uuid4

from app.matchmaking.room import Room
from app.websocket.router import _broadcast_resolution
from app.game_engine.bot import BOT_USER_ID

@pytest.mark.asyncio
async def test_campaign_progression_saves_to_db_on_human_victory() -> None:
    player_one_id = uuid4()  # Human player
    player_two_id = BOT_USER_ID
    
    # Create room for level 1
    room = Room(player_one_id=player_one_id, player_two_id=player_two_id, level=1)
    
    # Set human player to won, bot to lost (0 HP), status to finished
    room.state.status = "finished"
    room.state.players[player_one_id].hp = 50
    room.state.players[player_two_id].hp = 0

    # We mock connection_manager.broadcast_users
    mock_broadcast = AsyncMock()
    
    # We mock AsyncSession and engine
    mock_session = AsyncMock()
    mock_session.__aenter__.return_value = mock_session
    mock_session.add = MagicMock()
    mock_session.get.return_value = None  # No existing progress
    
    mock_session_class = MagicMock(return_value=mock_session)

    with patch("app.websocket.router.connection_manager.broadcast_users", mock_broadcast), \
         patch("sqlmodel.ext.asyncio.session.AsyncSession", mock_session_class), \
         patch("app.db.session.engine", MagicMock()):
        
        await _broadcast_resolution(room, [], None)
        
        # Verify get was called with CampaignProgress and human user id
        from app.models.user import CampaignProgress
        mock_session.get.assert_called_once_with(CampaignProgress, player_one_id)
        
        # Verify session.add was called
        assert mock_session.add.call_count == 2  # Once for initial setup, once for update
        added_progress = mock_session.add.call_args_list[0][0][0]
        assert isinstance(added_progress, CampaignProgress)
        assert added_progress.user_id == player_one_id
        assert added_progress.highest_level_unlocked == 2
        
        # Verify commit was called
        mock_session.commit.assert_called_once()


@pytest.mark.asyncio
async def test_campaign_progression_does_not_downgrade_level() -> None:
    player_one_id = uuid4()  # Human player
    player_two_id = BOT_USER_ID
    
    # Create room for level 1
    room = Room(player_one_id=player_one_id, player_two_id=player_two_id, level=1)
    
    # Set human player to won, bot to lost (0 HP), status to finished
    room.state.status = "finished"
    room.state.players[player_one_id].hp = 50
    room.state.players[player_two_id].hp = 0

    # We mock connection_manager.broadcast_users
    mock_broadcast = AsyncMock()
    
    # We mock AsyncSession and engine
    mock_session = AsyncMock()
    mock_session.__aenter__.return_value = mock_session
    mock_session.add = MagicMock()
    from app.models.user import CampaignProgress
    existing_progress = CampaignProgress(user_id=player_one_id, highest_level_unlocked=3, stars_earned=0)
    mock_session.get.return_value = existing_progress
    
    mock_session_class = MagicMock(return_value=mock_session)

    with patch("app.websocket.router.connection_manager.broadcast_users", mock_broadcast), \
         patch("sqlmodel.ext.asyncio.session.AsyncSession", mock_session_class), \
         patch("app.db.session.engine", MagicMock()):
        
        await _broadcast_resolution(room, [], None)
        
        # Verify get was called with CampaignProgress and human user id
        mock_session.get.assert_called_once_with(CampaignProgress, player_one_id)
        
        # Verify session.add was NOT called since next_level (2) <= highest_level_unlocked (3)
        mock_session.add.assert_not_called()
        
        # Verify commit was called to finalize transaction/state
        mock_session.commit.assert_called_once()
