"""Computer opponent with three difficulty levels."""
import random

from .board import YARD, FINISHED, LAST_TRACK, LANE_START, START_IDX, SAFE_IDX, TRACK_LEN, abs_index

LEVELS = ("easy", "medium", "hard")


def threat_count(game, color, abs_idx):
    """How many different dice values (1-6) let an opponent land on abs_idx."""
    dists = set()
    for pl in game.players:
        oc = pl.color
        if oc == color:
            continue
        for pr in game.tokens[oc]:
            if 0 <= pr <= LAST_TRACK:
                d = (abs_idx - (START_IDX[oc] + pr)) % TRACK_LEN
                if 1 <= d <= 6 and pr + d <= LAST_TRACK:
                    dists.add(d)
    return len(dists)


def _exposed(game, color, p):
    """Risk (0..6) of a token standing at progress p right now."""
    a = abs_index(color, p)
    if a is None or a in SAFE_IDX:
        return 0
    return threat_count(game, color, a)


def _hunting_bonus(game, color, a):
    """Opponent tokens 1-6 squares ahead of square `a` on non-safe squares (we could hit them)."""
    prey = 0
    for pl in game.players:
        if pl.color == color:
            continue
        for pr in game.tokens[pl.color]:
            b = abs_index(pl.color, pr)
            if b is not None and b not in SAFE_IDX and 1 <= (b - a) % TRACK_LEN <= 6:
                prey += 1
    return prey


def _hard_score(game, color, res):
    """Expected-value style evaluation used by the Hard AI."""
    s = 0.0
    s += sum(c.from_p + 25 for c in res.captured)           # hurting rivals (they also need a 6 again)
    if res.reached_home:
        s += 60
    elif res.to_p >= LANE_START > res.from_p:
        s += 30
    if res.from_p == YARD:
        s += 35
    s += res.to_p * 0.5                                      # favour tokens nearer the finish
    dest = abs_index(color, res.to_p)
    if dest is not None and dest not in SAFE_IDX:
        risk = threat_count(game, color, dest) / 6.0
        s -= risk * (res.to_p + 25)                          # expected loss if hit
        if not res.reached_home:
            s += 4 * _hunting_bonus(game, color, dest)       # stalk opponents
    if res.from_p != YARD:
        s += (_exposed(game, color, res.from_p) / 6.0) * (res.from_p + 25)   # escaping danger
    return s


def score_move(game, color, token, roll, level, rng=random):
    """Heuristic value of moving `token` (higher is better)."""
    res = game.plan_move(color, token, roll)
    if level == "hard":
        return _hard_score(game, color, res)
    s = 0.0
    s += 120 * len(res.captured) + sum(c.from_p for c in res.captured)   # capture
    if res.reached_home:
        s += 90
    elif res.to_p >= LANE_START > res.from_p:
        s += 40
    if res.from_p == YARD:
        s += 45
    dest = abs_index(color, res.to_p)
    safe_dest = dest is None or dest in SAFE_IDX
    if safe_dest and res.from_p != YARD:
        s += 20                                                          # safe square
    s += res.to_p * 0.4                                                  # near finish
    if not safe_dest:
        s -= 25 * threat_count(game, color, dest)                        # risky square
    s += rng.uniform(0, 30)                                              # unpredictability
    return s


def choose_token(game, level, rng=random):
    """Pick one of game.movable for the current player."""
    moves = game.movable
    if len(moves) == 1 or level == "easy":
        return rng.choice(moves)
    color, roll = game.current.color, game.dice
    return max(moves, key=lambda t: score_move(game, color, t, roll, level, rng))
