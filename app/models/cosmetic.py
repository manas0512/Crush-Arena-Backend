from sqlmodel import Field

from app.models.common import TimestampMixin, UUIDMixin


class Cosmetic(UUIDMixin, TimestampMixin, table=True):
    __tablename__ = "cosmetics"

    key: str = Field(index=True, unique=True)
    name: str
    type: str = Field(index=True)
    rarity: str = Field(index=True)
    price_soft: int = Field(default=0)
    price_premium: int = Field(default=0)
    asset_path: str
    is_active: bool = Field(default=True)

