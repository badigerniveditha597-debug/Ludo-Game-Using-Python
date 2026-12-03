"""Time-based animation helpers.  Everything advances with dt (seconds), so
nothing ever blocks the main loop and the game never freezes."""
import math
import random

import pygame

from .ui import get_font


class ParticleSystem:
    """Sparks and confetti."""

    def __init__(self):
        self.items = []

    def burst(self, x, y, color, n=30, speed=240, life=0.9, gravity=320):
        for _ in range(n):
            a = random.uniform(0, math.tau)
            s = random.uniform(0.3, 1.0) * speed
            self.items.append(dict(x=x, y=y, vx=math.cos(a) * s, vy=math.sin(a) * s,
                                   life=life * random.uniform(0.6, 1.0), max=life,
                                   color=color, size=random.uniform(3, 7), g=gravity, kind="dot"))

    def confetti(self, x, y, colors):
        self.items.append(dict(x=x, y=y, vx=random.uniform(-60, 60), vy=random.uniform(40, 160),
                               life=random.uniform(3.0, 5.0), max=5.0, color=random.choice(colors),
                               size=random.uniform(6, 11), g=60, kind="rect",
                               phase=random.uniform(0, 6.28)))

    def update(self, dt):
        for p in self.items:
            p["vy"] += p["g"] * dt
            p["x"] += p["vx"] * dt
            p["y"] += p["vy"] * dt
            p["life"] -= dt
        self.items = [p for p in self.items if p["life"] > 0]

    def draw(self, surface):
        for p in self.items:
            if p["kind"] == "dot":
                r = max(1, int(p["size"] * min(1.0, p["life"] / p["max"] * 1.6)))
                pygame.draw.circle(surface, p["color"], (int(p["x"]), int(p["y"])), r)
            else:
                w = max(2, int(abs(math.sin(p["phase"] + p["life"] * 6)) * p["size"]))
                pygame.draw.rect(surface, p["color"], (int(p["x"]), int(p["y"]), w, int(p["size"] * 0.7)))


class FloatText:
    """Rising, fading label such as 'CAPTURED!'."""

    def __init__(self, text, x, y, color, size=30, life=1.2):
        self.text, self.x, self.y, self.color, self.size, self.life = text, x, y, color, size, life
        self.age = 0.0

    @property
    def done(self):
        return self.age >= self.life

    def update(self, dt):
        self.age += dt
        self.y -= 38 * dt

    def draw(self, surface):
        f = get_font(self.size)
        alpha = 255 if self.age < self.life * 0.6 else int(255 * (1 - (self.age - self.life * 0.6) / (self.life * 0.4)))
        alpha = max(0, min(255, alpha))
        main = f.render(self.text, True, self.color)
        edge = f.render(self.text, True, (20, 20, 30))
        for img in (main, edge):
            img.set_alpha(alpha)
        rect = main.get_rect(center=(int(self.x), int(self.y)))
        for dx, dy in ((-2, 0), (2, 0), (0, -2), (0, 2)):
            surface.blit(edge, rect.move(dx, dy))
        surface.blit(main, rect)


class TokenMove:
    """Hops a token square by square along a list of cell-unit points."""

    def __init__(self, points, step_time=0.15, first_time=None):
        self.points = points
        self.i = 0
        self.t = 0.0
        self.step_time = step_time
        self.first_time = first_time or step_time
        self.done = len(points) < 2

    def _dur(self, i):
        return self.first_time if i == 0 else self.step_time

    def update(self, dt):
        """Advance; returns the number of squares landed on this frame."""
        landed = 0
        if self.done:
            return 0
        self.t += dt
        while not self.done and self.t >= self._dur(self.i):
            self.t -= self._dur(self.i)
            self.i += 1
            landed += 1
            if self.i >= len(self.points) - 1:
                self.done = True
        return landed

    def position(self):
        """(x, y, lift) in cell units."""
        if self.done:
            x, y = self.points[-1]
            return x, y, 0.0
        (ax, ay), (bx, by) = self.points[self.i], self.points[self.i + 1]
        u = min(1.0, self.t / self._dur(self.i))
        e = u * u * (3 - 2 * u)                       # smoothstep
        return ax + (bx - ax) * e, ay + (by - ay) * e, math.sin(math.pi * u) * 0.5


class FlyBack:
    """A captured token flying in an arc back to its yard."""

    def __init__(self, start, end, duration=0.8):
        self.start, self.end, self.dur = start, end, duration
        self.t = 0.0
        self.done = False

    def update(self, dt):
        self.t += dt
        if self.t >= self.dur:
            self.done = True

    def position(self):
        """(x, y, lift, scale)"""
        u = min(1.0, self.t / self.dur)
        e = 1 - (1 - u) ** 2
        x = self.start[0] + (self.end[0] - self.start[0]) * e
        y = self.start[1] + (self.end[1] - self.start[1]) * e
        return x, y, math.sin(math.pi * u) * 2.2, 1.0 + 0.5 * math.sin(math.pi * u)


class DiceAnim:
    """Tumbling dice: shows random faces that slow down and settle on `final`."""

    def __init__(self):
        self.active = False
        self.face = 1
        self.final = 1
        self.t = 0.0
        self.dur = 0.9
        self._next = 0.0
        self.ticked = False         # becomes True each time the face changes (for sound)

    def start(self, final, duration=0.9):
        self.active, self.final, self.t, self.dur, self._next = True, final, 0.0, duration, 0.0

    def update(self, dt):
        """Returns True on the frame the roll finishes."""
        self.ticked = False
        if not self.active:
            return False
        self.t += dt
        self._next -= dt
        if self._next <= 0:
            self.face = random.choice([f for f in range(1, 7) if f != self.face])
            self._next = 0.05 + 0.12 * (self.t / self.dur) ** 2
            self.ticked = True
        if self.t >= self.dur:
            self.active = False
            self.face = self.final
            return True
        return False

    def transform(self):
        """(angle, scale, dx, dy) for drawing."""
        if not self.active:
            return 0.0, 1.0, 0, 0
        u = self.t / self.dur
        angle = self.t * 840 * (1 - u)
        scale = 1.0 + 0.3 * math.sin(math.pi * u)
        dx = math.sin(self.t * 40) * 6 * (1 - u)
        dy = -abs(math.sin(self.t * 11)) * 14 * (1 - u)
        return angle, scale, dx, dy
