from enum import StrEnum
from pydantic import BaseModel


class GemColor(StrEnum):
    RUBY = "ruby"
    SAPPHIRE = "sapphire"
    EMERALD = "emerald"
    TOPAZ = "topaz"
    AMETHYST = "amethyst"
    PEARL = "pearl"


class SpecialType(StrEnum):
    NONE = "none"
    BOMB = "bomb"
    LIGHTNING = "lightning"
    CHAIN = "chain"


class Gem(BaseModel):
    color: GemColor
    special: SpecialType = SpecialType.NONE

