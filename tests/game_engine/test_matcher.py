from app.game_engine.gems import Gem, GemColor
from app.game_engine.matcher import find_matches


def gem(color: GemColor) -> Gem:
    return Gem(color=color)


def test_find_horizontal_and_vertical_matches() -> None:
    board = [
        [gem(GemColor.RUBY), gem(GemColor.RUBY), gem(GemColor.RUBY), gem(GemColor.SAPPHIRE)],
        [gem(GemColor.EMERALD), gem(GemColor.TOPAZ), gem(GemColor.SAPPHIRE), gem(GemColor.PEARL)],
        [gem(GemColor.EMERALD), gem(GemColor.AMETHYST), gem(GemColor.TOPAZ), gem(GemColor.PEARL)],
        [gem(GemColor.EMERALD), gem(GemColor.PEARL), gem(GemColor.AMETHYST), gem(GemColor.TOPAZ)],
    ]

    matches = find_matches(board)

    assert len(matches) == 2
    assert {match.orientation for match in matches} == {"horizontal", "vertical"}

