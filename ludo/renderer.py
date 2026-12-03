"""All drawing of the board, tokens and dice (static pieces are cached)."""
import math
import random

import pygame

from . import board
from .constants import *
from .ui import get_font, lerp_color, lighten

# --------------------------------------------------------------- background
def make_background():
    surf = pygame.Surface((WIN_W, WIN_H))
    for y in range(WIN_H):
        surf.fill(lerp_color(BG_TOP, BG_BOTTOM, y / WIN_H), (0, y, WIN_W, 1))
    return surf


class Ambient:
    """Slowly drifting translucent bubbles behind everything."""

    def __init__(self, n=14):
        rnd = random.Random(5)
        self.bubbles = []
        for _ in range(n):
            r = rnd.randint(25, 80)
            col = MAIN[rnd.randint(0, 3)]
            s = pygame.Surface((r * 2, r * 2), pygame.SRCALPHA)
            pygame.draw.circle(s, (*col, 38), (r, r), r)
            self.bubbles.append([rnd.uniform(0, WIN_W), rnd.uniform(0, WIN_H), rnd.uniform(8, 26), rnd.uniform(0, 6), s, r])

    def draw(self, surface, t):
        for b in self.bubbles:
            x = (b[0] + math.sin(t * 0.2 + b[3]) * 40) % (WIN_W + 160) - 80
            y = (b[1] - t * b[2]) % (WIN_H + 160) - 80
            surface.blit(b[4], (x - b[5], y - b[5]))


# -------------------------------------------------------------------- board
def star_points(cx, cy, r_out, r_in, n=5):
    pts = []
    for i in range(n * 2):
        a = -math.pi / 2 + i * math.pi / n
        r = r_out if i % 2 == 0 else r_in
        pts.append((cx + math.cos(a) * r, cy + math.sin(a) * r))
    return pts


def make_board_surface():
    """Draw the complete static Ludo board once."""
    s = pygame.Surface((BOARD_PX, BOARD_PX))
    s.fill((252, 250, 242))

    # four coloured yards with a white inner plate and four token circles
    for ci, (ox, oy) in enumerate(board.HOME_ORIGIN):
        pygame.draw.rect(s, MAIN[ci], (ox * CELL, oy * CELL, 6 * CELL, 6 * CELL))
        inner = pygame.Rect((ox + 1) * CELL, (oy + 1) * CELL, 4 * CELL, 4 * CELL)
        pygame.draw.rect(s, (255, 255, 255), inner, border_radius=int(CELL * 0.7))
        pygame.draw.rect(s, DARK[ci], inner, 4, border_radius=int(CELL * 0.7))
        for sx, sy in board.YARD_SLOTS[ci]:
            c = (int(sx * CELL), int(sy * CELL))
            pygame.draw.circle(s, LIGHT[ci], c, int(CELL * 0.64))
            pygame.draw.circle(s, DARK[ci], c, int(CELL * 0.64), 3)

    edge = (70, 70, 90)

    def cell_rect(c, r):
        return pygame.Rect(c * CELL, r * CELL, CELL, CELL)

    # the 52 shared squares
    start_of = {idx: ci for ci, idx in enumerate(board.START_IDX)}
    for i, (c, r) in enumerate(board.TRACK):
        rect = cell_rect(c, r)
        fill = MAIN[start_of[i]] if i in start_of else (255, 255, 255)
        pygame.draw.rect(s, fill, rect)
        pygame.draw.rect(s, edge, rect, 1)
        if i in board.SAFE_IDX:                                   # safe squares get a star
            col = WHITE if i in start_of else (120, 120, 140)
            pygame.draw.polygon(s, col, star_points(rect.centerx, rect.centery, CELL * 0.36, CELL * 0.16))
            if i in start_of:
                pygame.draw.polygon(s, DARK[start_of[i]], star_points(rect.centerx, rect.centery, CELL * 0.36, CELL * 0.16), 2)

    # four coloured home lanes
    for ci, lane in enumerate(board.HOME_LANES):
        for c, r in lane:
            rect = cell_rect(c, r)
            pygame.draw.rect(s, MAIN[ci], rect)
            pygame.draw.rect(s, edge, rect, 1)
    for ci, lane in enumerate(board.HOME_LANES):
        for k in range(4):
            (c1, r1), (c2, r2) = lane[k], lane[k + 1]
            cx, cy = (c1 + 0.5) * CELL, (r1 + 0.5) * CELL
            dx, dy = c2 - c1, r2 - r1
            px, py = -dy, dx
            tip = (cx + dx * CELL * 0.22, cy + dy * CELL * 0.22)
            b1 = (cx - dx * CELL * 0.12 + px * CELL * 0.18, cy - dy * CELL * 0.12 + py * CELL * 0.18)
            b2 = (cx - dx * CELL * 0.12 - px * CELL * 0.18, cy - dy * CELL * 0.12 - py * CELL * 0.18)
            pygame.draw.polygon(s, lighten(MAIN[ci], 0.55), (tip, b1, b2))

    # centre: four coloured triangles meeting in the middle
    x0, y0, x1, y1 = 6 * CELL, 6 * CELL, 9 * CELL, 9 * CELL
    mid = (int(7.5 * CELL), int(7.5 * CELL))
    tris = (
        (MAIN[0], [(x0, y0), (x0, y1), mid]),
        (MAIN[1], [(x0, y0), (x1, y0), mid]),
        (MAIN[2], [(x1, y0), (x1, y1), mid]),
        (MAIN[3], [(x0, y1), (x1, y1), mid]),
    )
    for col, pts in tris:
        pygame.draw.polygon(s, col, pts)
        pygame.draw.polygon(s, WHITE, pts, 2)
    pygame.draw.rect(s, edge, (x0, y0, 3 * CELL, 3 * CELL), 2)
    return s


# ------------------------------------------------------------------- tokens
_token_cache = {}
_shadow_cache = {}


def token_surface(ci, r):
    """Anti-aliased token (drawn 4x larger and smoothly scaled down)."""
    key = (ci, r)
    if key in _token_cache:
        return _token_cache[key]
    SS = 4
    W = int(2 * r + 8)
    big = pygame.Surface((W * SS, W * SS), pygame.SRCALPHA)
    c, R = W * SS // 2, r * SS
    pygame.draw.circle(big, (25, 25, 40), (c, c), R)
    pygame.draw.circle(big, WHITE, (c, c), int(R * 0.94))
    pygame.draw.circle(big, DARK[ci], (c, c), int(R * 0.88))
    pygame.draw.circle(big, MAIN[ci], (c, c), int(R * 0.76))
    pygame.draw.circle(big, LIGHT[ci], (c, c), int(R * 0.5))
    pygame.draw.circle(big, MAIN[ci], (c, c), int(R * 0.3))
    pygame.draw.circle(big, WHITE, (c - int(R * 0.3), c - int(R * 0.32)), int(R * 0.14))
    small = pygame.transform.smoothscale(big, (W, W))
    _token_cache[key] = small
    return small


def _shadow(r):
    if r not in _shadow_cache:
        s = pygame.Surface((int(r * 2.4), int(r * 1.2)), pygame.SRCALPHA)
        pygame.draw.ellipse(s, (0, 0, 0, 90), s.get_rect())
        _shadow_cache[r] = s
    return _shadow_cache[r]


def draw_token(surface, ci, x, y, r, lift=0, selected=False, t=0.0, label=None, scale=1.0, ghost=False):
    """Draw one token with its centre at pixel (x, y); `lift` raises it off the board."""
    r = max(4, int(r * scale))
    sh = _shadow(r)
    sh_scale = max(0.5, 1 - lift / 90)
    if sh_scale != 1:
        sh = pygame.transform.smoothscale(sh, (int(sh.get_width() * sh_scale), int(sh.get_height() * sh_scale)))
    surface.blit(sh, sh.get_rect(center=(x, y + r * 0.55)))
    if selected:
        pulse = 0.5 + 0.5 * math.sin(t * 7)
        glow = int(r * (1.35 + 0.25 * pulse))
        g = pygame.Surface((glow * 2 + 4, glow * 2 + 4), pygame.SRCALPHA)
        pygame.draw.circle(g, (255, 255, 255, int(70 + 80 * pulse)), (glow + 2, glow + 2), glow)
        surface.blit(g, g.get_rect(center=(x, y - lift)))
        pygame.draw.circle(surface, WHITE, (int(x), int(y - lift)), glow, 3)
    img = token_surface(ci, r)
    if ghost:
        img = img.copy()
        img.set_alpha(110)
    surface.blit(img, img.get_rect(center=(x, y - lift - r * 0.1)))
    if label is not None:
        f = get_font(max(12, int(r * 0.95)))
        txt = f.render(str(label), True, WHITE)
        surface.blit(txt, txt.get_rect(center=(x, y - lift - r * 0.1)))


# --------------------------------------------------------------------- dice
_die_cache = {}
_PIPS = {1: [(1, 1)], 2: [(0, 0), (2, 2)], 3: [(0, 0), (1, 1), (2, 2)],
         4: [(0, 0), (2, 0), (0, 2), (2, 2)], 5: [(0, 0), (2, 0), (1, 1), (0, 2), (2, 2)],
         6: [(0, 0), (2, 0), (0, 1), (2, 1), (0, 2), (2, 2)]}


def die_surface(value, size, ci):
    key = (value, size, ci)
    if key in _die_cache:
        return _die_cache[key]
    SS = 3
    S = size * SS
    big = pygame.Surface((S, S), pygame.SRCALPHA)
    rad = S // 5
    pygame.draw.rect(big, MAIN[ci], (0, 0, S, S), border_radius=rad)
    pygame.draw.rect(big, (255, 255, 255), (S // 24, S // 24, S - S // 12, S - S // 12), border_radius=rad - S // 24)
    pygame.draw.rect(big, (235, 235, 245), (S // 24, S // 2, S - S // 12, S // 2 - S // 24),
                     border_bottom_left_radius=rad - S // 24, border_bottom_right_radius=rad - S // 24)
    if value is None:
        f = get_font(int(size * 0.7) * SS)
        txt = f.render("?", True, DARK[ci])
        big.blit(txt, txt.get_rect(center=(S // 2, S // 2)))
    else:
        for cx, cy in _PIPS[value]:
            p = (int(S * (0.27 + 0.23 * cx)), int(S * (0.27 + 0.23 * cy)))
            col = (200, 30, 40) if value == 1 else (30, 30, 50)
            pygame.draw.circle(big, col, p, int(S * 0.085))
    surf = pygame.transform.smoothscale(big, (size, size))
    _die_cache[key] = surf
    return surf


def draw_die(surface, center, size, value, ci, angle=0.0, scale=1.0, dx=0, dy=0):
    cx, cy = center[0] + dx, center[1] + dy
    sh = pygame.Surface((int(size * 1.1), int(size * 0.3)), pygame.SRCALPHA)
    pygame.draw.ellipse(sh, (0, 0, 0, 80), sh.get_rect())
    surface.blit(sh, sh.get_rect(center=(center[0], center[1] + size * 0.62)))
    img = die_surface(value, size, ci)
    if angle or scale != 1.0:
        img = pygame.transform.rotozoom(img, angle, scale)
    surface.blit(img, img.get_rect(center=(cx, cy)))
