"""Application shell: window, main loop, screen switching and fade transition."""
import sys

import pygame

from .constants import FPS, WIN_H, WIN_W
from .renderer import Ambient, make_background
from .screens import MenuScreen
from .sound import SoundManager


class App:
    def __init__(self):
        pygame.mixer.pre_init(22050, -16, 1, 512)
        pygame.init()
        try:
            self.window = pygame.display.set_mode((WIN_W, WIN_H), pygame.SCALED | pygame.RESIZABLE)
        except pygame.error:
            self.window = pygame.display.set_mode((WIN_W, WIN_H))
        pygame.display.set_caption("Ludo - Classic Board Game")
        self.clock = pygame.time.Clock()
        self.sound = SoundManager()
        self.bg = make_background()
        self.ambient = Ambient()
        self.settings = {"mode": 0, "ai_count": 2, "level": 1}   # remembered between games
        self.running = True
        self.hand = False
        self._hand_on = False
        self.fade = 0.0           # 0..1 black overlay used for transitions
        self.fade_dir = 0
        self.next_screen = None
        self.screen = MenuScreen(self)
        self.veil = pygame.Surface((WIN_W, WIN_H))
        self.veil.fill((0, 0, 0))

    # ---------------------------------------------------------------- control
    def goto(self, screen):
        """Fade out, switch to `screen`, fade back in."""
        if self.next_screen is None:
            self.next_screen = screen
            self.fade_dir = 1

    def quit(self):
        self.running = False

    # --------------------------------------------------------------- main loop
    def run(self):
        while self.running:
            dt = min(self.clock.tick(FPS) / 1000.0, 0.05)      # clamp so lag never skips animations
            for e in pygame.event.get():
                if e.type == pygame.QUIT:
                    self.running = False
                elif self.fade_dir == 0:
                    self.screen.handle_event(e)
            self.hand = False
            self.screen.update(dt)
            self._update_fade(dt)
            self._set_cursor()
            self.screen.draw(self.window)
            if self.fade > 0:
                self.veil.set_alpha(int(255 * self.fade))
                self.window.blit(self.veil, (0, 0))
            pygame.display.flip()
        pygame.quit()
        sys.exit()

    def _update_fade(self, dt):
        if self.fade_dir == 1:
            self.fade = min(1.0, self.fade + dt * 6)
            if self.fade >= 1.0:
                self.screen, self.next_screen = self.next_screen, None
                self.fade_dir = -1
        elif self.fade_dir == -1:
            self.fade = max(0.0, self.fade - dt * 6)
            if self.fade <= 0.0:
                self.fade_dir = 0

    def _set_cursor(self):
        if self.hand != self._hand_on:
            self._hand_on = self.hand
            try:
                pygame.mouse.set_cursor(pygame.SYSTEM_CURSOR_HAND if self.hand else pygame.SYSTEM_CURSOR_ARROW)
            except Exception:
                pass
