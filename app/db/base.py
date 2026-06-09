from sqlmodel import SQLModel

# Import models so SQLModel metadata is populated for migrations/create_all workflows.
from app.models.cosmetic import Cosmetic  # noqa: F401
from app.models.friend import Friend  # noqa: F401
from app.models.inventory import InventoryItem  # noqa: F401
from app.models.match import Match, MatchHistory  # noqa: F401
from app.models.ranking import PlayerStats, Ranking  # noqa: F401
from app.models.reward import Reward, UserDailyReward  # noqa: F401
from app.models.user import PasswordResetToken, RefreshToken, User  # noqa: F401

metadata = SQLModel.metadata
