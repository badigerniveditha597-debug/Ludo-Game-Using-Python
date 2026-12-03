"""Board geometry (pure data, no pygame).

Coordinates are (column, row) on a 15x15 grid, (0,0) = top-left.

Progress model for one token (an integer called ``p``):
    -1        sitting in its home yard
    0..50     on the shared 52-square track (p=0 is the token's own start square,
              p=50 is the last shared square before its home lane)
    51..55    the five squares of its private home lane
    56        finished (centre of the board)
A token therefore needs exactly 56 steps from its start square to finish.
"""

YARD = -1
LAST_TRACK = 50
LANE_START = 51
LANE_LEN = 5
FINISHED = 56
TRACK_LEN = 52


def _build_track():
    """The 52 shared squares, clockwise, beginning at Red's start square."""
    t = []
    t += [(c, 6) for c in range(1, 6)]            # 0-4   left arm, top row ->
    t += [(6, r) for r in range(5, -1, -1)]      # 5-10  top arm, left column up
    t += [(7, 0), (8, 0)]                        # 11-12 top of top arm
    t += [(8, r) for r in range(1, 6)]           # 13-17 top arm, right column down
    t += [(c, 6) for c in range(9, 15)]          # 18-23 right arm, top row ->
    t += [(14, 7), (14, 8)]                      # 24-25 end of right arm
    t += [(c, 8) for c in range(13, 8, -1)]      # 26-30 right arm, bottom row <-
    t += [(8, r) for r in range(9, 15)]          # 31-36 bottom arm, right column down
    t += [(7, 14), (6, 14)]                      # 37-38 bottom of bottom arm
    t += [(6, r) for r in range(13, 8, -1)]      # 39-43 bottom arm, left column up
    t += [(c, 8) for c in range(5, -1, -1)]      # 44-49 left arm, bottom row <-
    t += [(0, 7), (0, 6)]                        # 50-51 end of left arm
    return t


TRACK = tuple(_build_track())

START_IDX = (0, 13, 26, 39)        # Red, Green, Yellow, Blue start squares
STAR_IDX = (8, 21, 34, 47)         # extra safe "star" squares
SAFE_IDX = frozenset(START_IDX + STAR_IDX)

HOME_ORIGIN = ((0, 0), (9, 0), (9, 9), (0, 9))   # top-left cell of each 6x6 yard
YARD_SLOTS = tuple(
    ((ox + 2, oy + 2), (ox + 4, oy + 2), (ox + 2, oy + 4), (ox + 4, oy + 4))
    for ox, oy in HOME_ORIGIN
)

HOME_LANES = (
    tuple((c, 7) for c in range(1, 6)),
    tuple((7, r) for r in range(1, 6)),
    tuple((c, 7) for c in range(13, 8, -1)),
    tuple((7, r) for r in range(13, 8, -1)),
)

# (base_x, base_y, dir_x, dir_y): where finished tokens sit in the centre triangle
_FINISH_BASE = ((6.55, 7.5, 0, 1), (7.5, 6.55, 1, 0), (8.45, 7.5, 0, 1), (7.5, 8.45, 1, 0))
_FINISH_OFFSETS = (-0.55, -0.18, 0.18, 0.55)


def abs_index(color, p):
    """Index (0..51) into TRACK for progress p, or None if not on the shared track."""
    if 0 <= p <= LAST_TRACK:
        return (START_IDX[color] + p) % TRACK_LEN
    return None


def token_center(color, p, token):
    """Centre of a token in (float) cell units."""
    if p == YARD:
        return YARD_SLOTS[color][token]
    if p <= LAST_TRACK:
        x, y = TRACK[(START_IDX[color] + p) % TRACK_LEN]
        return (x + 0.5, y + 0.5)
    if p < FINISHED:
        x, y = HOME_LANES[color][p - LANE_START]
        return (x + 0.5, y + 0.5)
    bx, by, dx, dy = _FINISH_BASE[color]
    o = _FINISH_OFFSETS[token]
    return (bx + dx * o, by + dy * o)
