from codeclash.arenas.arena import CodeArena
from codeclash.arenas.marketclash.marketclash import MarketClashArena

ARENAS = [MarketClashArena]


def get_arena(config: dict, **kwargs) -> CodeArena:
    game = {x.name: x for x in ARENAS}.get(config["game"]["name"])
    if game is None:
        raise ValueError(f"Unknown game: {config['game']['name']}")
    return game(config, **kwargs)
