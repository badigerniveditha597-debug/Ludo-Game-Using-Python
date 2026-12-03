"""Small UI toolkit: fonts, text, panels, buttons and segmented selectors."""
import pygame

from .constants import WHITE

_fonts = {}


def get_font(size, bold=True):
    key = (size, bold)
    if key not in _fonts:
        _fonts[key] = pygame.font.SysFont("segoeui,helveticaneue,arial,dejavusans", size, bold=bold)
    return _fonts[key]


def lerp_color(a, b, t):
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))


def lighten(c, t=0.25):
    return lerp_color(c, WHITE, t)


def darken(c, t=0.3):
    return lerp_color(c, (0, 0, 0), t)


def draw_text(surface, text, size, color, pos, anchor="center", bold=True, shadow=None):
    f = get_font(size, bold)
    img = f.render(str(text), True, color)
    rect = img.get_rect()
    setattr(rect, anchor, pos)
    if shadow:
        surface.blit(f.render(str(text), True, shadow), rect.move(2, 2))
    surface.blit(img, rect)
    return rect


def wrap_text(text, size, max_w, bold=False):
    f = get_font(size, bold)
    lines = []
    for para in text.split("\n"):
        line = ""
        for word in para.split():
            test = (line + " " + word).strip()
            if f.size(test)[0] <= max_w:
                line = test
            else:
                lines.append(line)
                line = word
        lines.append(line)
    return lines


def draw_panel(surface, rect, color=(20, 20, 50), alpha=180, radius=18, border=None):
    rect = pygame.Rect(rect)
    shadow = pygame.Surface((rect.w + 12, rect.h + 12), pygame.SRCALPHA)
    pygame.draw.rect(shadow, (0, 0, 0, 70), shadow.get_rect(), border_radius=radius + 4)
    surface.blit(shadow, (rect.x - 2, rect.y + 2))
    panel = pygame.Surface(rect.size, pygame.SRCALPHA)
    pygame.draw.rect(panel, (*color, alpha), panel.get_rect(), border_radius=radius)
    if border:
        pygame.draw.rect(panel, (*border, 255), panel.get_rect(), 2, border_radius=radius)
    surface.blit(panel, rect.topleft)


class Button:
    """A colourful animated push button; callback fires on mouse release inside."""

    def __init__(self, rect, text, color=(60, 140, 240), callback=None, size=22, enabled=True):
        self.rect = pygame.Rect(rect)
        self.text = text
        self.color = color
        self.callback = callback
        self.size = size
        self.enabled = enabled
        self.hover = 0.0
        self.pressed = False

    def is_hover(self, pos):
        return self.enabled and self.rect.collidepoint(pos)

    def update(self, dt, mouse_pos):
        target = 1.0 if self.is_hover(mouse_pos) else 0.0
        self.hover += (target - self.hover) * min(1.0, dt * 14)

    def handle(self, event):
        """Returns True if the event was consumed."""
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1 and self.is_hover(event.pos):
            self.pressed = True
            return True
        if event.type == pygame.MOUSEBUTTONUP and event.button == 1 and self.pressed:
            self.pressed = False
            if self.is_hover(event.pos) and self.callback:
                self.callback()
            return True
        return False

    def draw(self, surface):
        grow = int(self.hover * 4)
        r = self.rect.inflate(grow, grow)
        if self.pressed:
            r = self.rect.inflate(-4, -4)
        base = self.color if self.enabled else (110, 110, 125)
        col = lighten(base, 0.18 * self.hover)
        pygame.draw.rect(surface, (0, 0, 0, 90), r.move(0, 5), border_radius=14)
        pygame.draw.rect(surface, darken(base, 0.35), r.move(0, 4), border_radius=14)
        pygame.draw.rect(surface, col, r, border_radius=14)
        shine = pygame.Rect(r.x + 5, r.y + 4, r.w - 10, r.h // 2 - 4)
        pygame.draw.rect(surface, lighten(col, 0.28), shine, border_radius=10)
        pygame.draw.rect(surface, col, shine.inflate(0, -shine.h // 2).move(0, shine.h // 3), border_radius=10)
        draw_text(surface, self.text, self.size, WHITE if self.enabled else (200, 200, 210),
                  r.center, shadow=darken(base, 0.5))


class Selector:
    """Segmented control: a row of options, one selected."""

    def __init__(self, rect, options, selected=0, color=(255, 205, 60), on_change=None):
        self.rect = pygame.Rect(rect)
        self.options = options
        self.selected = selected
        self.color = color
        self.enabled = True
        self.on_change = on_change
        self.hover_idx = None

    def _seg(self, i):
        w = self.rect.w / len(self.options)
        return pygame.Rect(self.rect.x + int(i * w), self.rect.y, int(w), self.rect.h)

    def update(self, dt, mouse_pos):
        self.hover_idx = None
        if self.enabled:
            for i in range(len(self.options)):
                if self._seg(i).collidepoint(mouse_pos):
                    self.hover_idx = i

    def handle(self, event):
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1 and self.enabled:
            for i in range(len(self.options)):
                if self._seg(i).collidepoint(event.pos):
                    if i != self.selected:
                        self.selected = i
                        if self.on_change:
                            self.on_change(i)
                    return True
        return False

    def draw(self, surface):
        dim = not self.enabled
        pygame.draw.rect(surface, (15, 15, 40) if not dim else (40, 40, 60), self.rect, border_radius=12)
        for i, label in enumerate(self.options):
            seg = self._seg(i).inflate(-6, -6)
            if i == self.selected:
                col = self.color if not dim else (120, 120, 130)
                pygame.draw.rect(surface, col, seg, border_radius=9)
                txt = (40, 25, 0) if not dim else (70, 70, 80)
            else:
                if i == self.hover_idx:
                    pygame.draw.rect(surface, (70, 70, 120), seg, border_radius=9)
                txt = (225, 225, 245) if not dim else (110, 110, 130)
            draw_text(surface, label, 19, txt, seg.center)
