"""The three screens: main menu, rules, and the game itself."""
import math
import random

import pygame

from . import board, renderer
from .ai import choose_token
from .animations import DiceAnim, FlyBack, FloatText, ParticleSystem, TokenMove
from .constants import *
from .game import Game, IllegalMove, Player
from .ui import Button, Selector, draw_panel, draw_text, get_font, lerp_color, lighten, wrap_text, darken

LEVEL_NAMES = ("easy", "medium", "hard")


def build_players(settings):
    """settings: mode 0 = 4 local humans, 1 = Human (Red) vs AI."""
    if settings["mode"] == 0:
        return [Player(c) for c in range(4)]
    n = settings["ai_count"]                       # 1..3 computer opponents
    colors = {1: [0, 2], 2: [0, 1, 2], 3: [0, 1, 2, 3]}[n]
    level = LEVEL_NAMES[settings["level"]]
    return [Player(c, is_ai=(c != 0), level=level) for c in colors]


class Screen:
    def handle_event(self, e): ...
    def update(self, dt): ...
    def draw(self, surface): ...


# ====================================================================== MENU
class MenuScreen(Screen):
    def __init__(self, app):
        self.app = app
        st = app.settings
        self.t = 0.0
        self.mode = Selector((290, 276, 420, 42), ["4 Players (Local)", "Human vs AI"], st["mode"])
        self.ai_count = Selector((290, 352, 420, 38), ["1 Opponent", "2 Opponents", "3 Opponents"], st["ai_count"] - 1)
        self.level = Selector((290, 428, 420, 38), ["Easy", "Medium", "Hard"], st["level"])
        self.play_btn = Button((270, 486, 460, 60), "PLAY GAME", (46, 170, 90), self.play, 30)
        self.rules_btn = Button((270, 560, 145, 46), "Rules", (60, 130, 230), lambda: app.goto(RulesScreen(app)))
        self.sound_btn = Button((427, 560, 146, 46), "", (150, 90, 210), self.toggle_sound)
        self.exit_btn = Button((585, 560, 145, 46), "Exit", (200, 60, 60), app.quit)
        self.widgets = [self.mode, self.ai_count, self.level, self.play_btn, self.rules_btn, self.sound_btn, self.exit_btn]
        self.refresh()

    def refresh(self):
        self.ai_count.enabled = self.level.enabled = self.mode.selected == 1
        self.sound_btn.text = "Sound: ON" if self.app.sound.enabled else "Sound: OFF"

    def toggle_sound(self):
        self.app.sound.toggle()
        self.refresh()

    def play(self):
        st = self.app.settings
        st.update(mode=self.mode.selected, ai_count=self.ai_count.selected + 1, level=self.level.selected)
        self.app.sound.play("click")
        self.app.goto(GameScreen(self.app))

    def handle_event(self, e):
        for w in self.widgets:
            if w.handle(e):
                if isinstance(w, Selector):
                    self.app.sound.play("click")
                self.refresh()
                break

    def update(self, dt):
        self.t += dt
        mp = pygame.mouse.get_pos()
        for w in self.widgets:
            w.update(dt, mp)
            if isinstance(w, Button) and w.is_hover(mp):
                self.app.hand = True
            if isinstance(w, Selector) and w.hover_idx is not None:
                self.app.hand = True

    def draw(self, surface):
        surface.blit(self.app.bg, (0, 0))
        self.app.ambient.draw(surface, self.t)
        # animated title: each letter its own colour, bobbing
        x = WIN_W // 2 - 4 * 52
        for i, ch in enumerate("LUDO"):
            y = 92 + math.sin(self.t * 3 + i * 0.9) * 8
            draw_text(surface, ch, 118, MAIN[i], (x + i * 104 + 52, y), shadow=(10, 10, 30))
        draw_text(surface, "The classic family board game", 22, (230, 225, 255), (WIN_W // 2, 170), bold=False)
        # bouncing tokens
        for i in range(4):
            tx = WIN_W // 2 + (i - 1.5) * 70
            lift = abs(math.sin(self.t * 3 + i * 0.8)) * 14
            renderer.draw_token(surface, i, tx, 214, 17, lift=lift, t=self.t)
        draw_panel(surface, (240, 242, 520, 388), (20, 20, 55), 215, 22, border=(120, 110, 200))
        draw_text(surface, "GAME MODE", 17, GOLD, (WIN_W // 2, 262))
        draw_text(surface, "COMPUTER OPPONENTS", 17, GOLD if self.ai_count.enabled else (120, 120, 140), (WIN_W // 2, 338))
        draw_text(surface, "DIFFICULTY", 17, GOLD if self.level.enabled else (120, 120, 140), (WIN_W // 2, 414))
        for w in self.widgets:
            w.draw(surface)
        hint = "Local: 4 humans share one computer."
        if self.mode.selected == 1:
            hint = "You play Red against the computer."
        draw_text(surface, hint, 17, (210, 205, 240), (WIN_W // 2, 668), bold=False)


# ===================================================================== RULES
RULES = [
    ("Goal", "Be the first player to bring all four of your tokens home to the centre of the board."),
    ("Starting", "Roll a 6 to move a token out of its yard onto your coloured start square. Without a 6 you cannot leave the yard."),
    ("Moving", "Tokens travel clockwise round the 52-square track. After one lap each token turns into its own coloured home lane."),
    ("Finishing", "You must roll the exact number needed to land on the centre. A roll that is too high cannot be used by that token."),
    ("Capturing", "Landing on a square holding opponent tokens sends them back to their yard (unless the square is safe)."),
    ("Safe squares", "The coloured start squares and the star squares are safe: tokens there cannot be captured, and several colours may share them."),
    ("Extra turns", "You roll again after a 6, after a capture, and after bringing a token home. Three 6s in a row lose your turn."),
    ("Choosing", "If several tokens can move, the glowing ones are your choices - click one (or press 1-4). If only one move exists it is played for you."),
    ("Controls", "Click the dice or press SPACE to roll.  ESC = menu,  M = sound on/off."),
    ("Vs. computer", "Easy plays randomly. Medium likes captures and safe squares. Hard also weighs risk, hunts your tokens and rushes tokens home."),
]


class RulesScreen(Screen):
    def __init__(self, app):
        self.app = app
        self.t = 0.0
        self.back = Button((WIN_W // 2 - 100, 640, 200, 52), "Back", (60, 130, 230), lambda: app.goto(MenuScreen(app)), 26)

    def handle_event(self, e):
        self.back.handle(e)
        if e.type == pygame.KEYDOWN and e.key in (pygame.K_ESCAPE, pygame.K_RETURN):
            self.app.goto(MenuScreen(self.app))

    def update(self, dt):
        self.t += dt
        self.back.update(dt, pygame.mouse.get_pos())
        if self.back.is_hover(pygame.mouse.get_pos()):
            self.app.hand = True

    def draw(self, surface):
        surface.blit(self.app.bg, (0, 0))
        self.app.ambient.draw(surface, self.t)
        draw_panel(surface, (60, 30, 880, 590), (20, 20, 55), 205, 22, border=(120, 110, 200))
        draw_text(surface, "HOW TO PLAY", 40, GOLD, (WIN_W // 2, 68), shadow=(10, 10, 30))
        y = 112
        for i, (head, body) in enumerate(RULES):
            pygame.draw.circle(surface, MAIN[i % 4], (92, y + 12), 9)
            draw_text(surface, head, 20, lighten(MAIN[i % 4], 0.35), (112, y), "topleft")
            for line in wrap_text(body, 18, 660):
                draw_text(surface, line, 18, (235, 232, 250), (252, y), "topleft", bold=False)
                y += 22
            y += 12
        self.back.draw(surface)


# ====================================================================== GAME
class GameScreen(Screen):
    HOP = 0.13

    def __init__(self, app):
        self.app = app
        self.sound = app.sound
        self.t = 0.0
        self.pending_cursor = False
        px = PANEL_X
        self.roll_btn = Button((px + 30, 312, 190, 48), "ROLL DICE", (230, 120, 30), self.human_roll, 24)
        self.btn_restart = Button((px, 598, 120, 42), "Restart", (60, 130, 230), lambda: self.ask("Restart the game?", self.new_game), 20)
        self.btn_menu = Button((px + 130, 598, 120, 42), "Menu", (150, 90, 210), lambda: self.ask("Quit to the main menu?", self.to_menu), 20)
        self.btn_sound = Button((px, 648, 120, 42), "", (46, 170, 90), self.toggle_sound, 20)
        self.btn_exit = Button((px + 130, 648, 120, 42), "Exit", (200, 60, 60), lambda: self.ask("Exit the game?", self.app.quit), 20)
        self.panel_buttons = [self.roll_btn, self.btn_restart, self.btn_menu, self.btn_sound, self.btn_exit]
        self.board_surf = renderer.make_board_surface()
        self.new_game()

    # ------------------------------------------------------------ setup/flow
    def new_game(self):
        self.game = Game(build_players(self.app.settings))
        self.dice_anim = DiceAnim()
        self.dice_value = None
        self.dice_color = 0
        self.override = {}            # (color, token) -> (x, y, lift, scale) cell units
        self.movers = None            # TokenMove in progress
        self.flights = {}             # (color, token) -> FlyBack
        self.pending = None           # planned MoveResult being animated
        self.particles = ParticleSystem()
        self.floaters = []
        self.confirm = None
        self.hit_items = []
        self.hover = None
        self.ai_pick = None
        self.auto_pick = None
        self.shake = 0.0
        self.win_buttons = []
        self.confetti_timer = 0.0
        self.begin_turn()

    def to_menu(self):
        self.app.goto(MenuScreen(self.app))

    def toggle_sound(self):
        self.app.sound.toggle()

    def ask(self, text, action):
        self.sound.play("click")
        self.confirm = dict(text=text, action=action,
                            yes=Button((WIN_W // 2 - 150, 395, 130, 48), "Yes", (200, 60, 60), lambda: self._confirm(True), 22),
                            no=Button((WIN_W // 2 + 20, 395, 130, 48), "No", (46, 170, 90), lambda: self._confirm(False), 22))

    def _confirm(self, yes):
        c, self.confirm = self.confirm, None
        if yes:
            c["action"]()

    @property
    def cur(self):
        return self.game.current

    def begin_turn(self):
        self.phase = "roll"
        self.wait = random.uniform(0.7, 1.1)          # AI "thinking" time
        self.ai_pick = self.auto_pick = None
        self.say(f"{self.cur.name}: roll the dice!" if not self.cur.is_ai else f"{self.cur.name} (computer) is thinking...")

    def say(self, text):
        self.message = text

    # ---------------------------------------------------------------- rolling
    def can_human_roll(self):
        return self.phase == "roll" and not self.cur.is_ai and self.confirm is None

    def human_roll(self):
        if self.can_human_roll():
            self.start_roll()
        else:
            self.sound.play("error")

    def start_roll(self):
        self.pending_value = self.game.rng.randint(1, 6)
        self.dice_color = self.cur.color
        self.dice_anim.start(self.pending_value)
        self.dice_value = None
        self.phase = "rolling"
        self.sound.play("roll")
        self.say(f"{self.cur.name} is rolling...")

    def finish_roll(self):
        v = self.pending_value
        status = self.game.roll(v)
        self.dice_value = v
        name = self.cur.name
        if status == "triple_six":
            self.say(f"{name} rolled a third 6 in a row - turn lost!")
            self.floaters.append(FloatText("3 SIXES!", *self.dice_pos(), (255, 120, 120), 34))
            self.sound.play("error")
            self.phase, self.wait = "nomove", 1.5
        elif status == "no_move":
            self.say(f"{name} rolled {v} - no move possible.")
            self.phase, self.wait = "nomove", 1.1
        else:
            moves = self.game.movable
            self.phase = "choose"
            if len(moves) == 1 or all(self.game.tokens[self.cur.color][t] == board.YARD for t in moves):
                self.auto_pick, self.wait = moves[0], 0.45        # only one distinct choice
                self.say(f"{name} rolled {v}.")
            elif self.cur.is_ai:
                self.ai_pick = choose_token(self.game, self.cur.level)
                self.wait = 0.8
                self.say(f"{name} rolled {v}.")
            else:
                self.say(f"{name} rolled {v} - choose a glowing token!")

    # ----------------------------------------------------------------- moving
    def start_move(self, tok):
        color, roll = self.cur.color, self.game.dice
        try:
            res = self.game.plan_move(color, tok, roll)
        except IllegalMove:
            self.sound.play("error")
            return
        pts = [board.token_center(color, res.from_p, tok)] + [board.token_center(color, p, tok) for p in res.path]
        first = 0.4 if res.from_p == board.YARD else self.HOP
        self.movers = TokenMove(pts, self.HOP, first)
        self.pending = res
        self.phase = "moving"
        self.ai_pick = self.auto_pick = None
        self.override[(color, tok)] = (*pts[0], 0.0, 1.0)
        if res.from_p == board.YARD:
            self.sound.play("enter")

    def end_move(self):
        res = self.pending
        color, tok = res.color, res.token
        g = self.game
        # capture effects (use the squares the victims are standing on *now*)
        for cap in res.captured:
            start = board.token_center(cap.color, cap.from_p, cap.token)
            end = board.token_center(cap.color, board.YARD, cap.token)
            self.flights[(cap.color, cap.token)] = FlyBack(start, end)
            self.override[(cap.color, cap.token)] = (*start, 0.0, 1.0)
            sx, sy = self.to_px(*start)
            self.particles.burst(sx, sy, MAIN[cap.color], 34, 280)
            self.particles.burst(sx, sy, (255, 255, 255), 14, 200)
            self.floaters.append(FloatText("CAPTURED!", sx, sy - 22, (255, 230, 90), 30))
        g.commit_move(res)
        self.override.pop((color, tok), None)
        self.movers = None
        if res.captured:
            self.sound.play("capture")
        if res.reached_home:
            cx, cy = self.to_px(*board.token_center(color, board.FINISHED, tok))
            self.particles.burst(cx, cy, MAIN[color], 40, 300)
            self.particles.burst(cx, cy, GOLD, 30, 260)
            self.floaters.append(FloatText("HOME!", cx, cy - 20, GOLD, 32))
            self.sound.play("home")
        name = g.players[[p.color for p in g.players].index(color)].name
        if g.winner is not None:
            self.phase, self.wait = "settle", 0.9
            return
        extra = []
        if res.captured:
            extra.append("captured a token")
        if res.reached_home:
            extra.append("got a token home")
        if res.roll == 6:
            extra.append("rolled a 6")
        if res.extra_turn:
            self.say(f"{name} {' and '.join(extra)} - roll again!")
        self.phase, self.wait = "settle", 0.75 if res.captured else 0.35

    # ------------------------------------------------------------------ input
    def to_px(self, x, y):
        return BOARD_X + x * CELL, BOARD_Y + y * CELL

    def dice_pos(self):
        return (PANEL_X + PANEL_W // 2, 236)

    def handle_event(self, e):
        if self.confirm:
            dlg = self.confirm                      # callbacks may clear self.confirm
            if not dlg["yes"].handle(e):
                dlg["no"].handle(e)
            if e.type == pygame.KEYDOWN and e.key == pygame.K_ESCAPE:
                self.confirm = None
            return
        if self.phase == "win":
            for b in self.win_buttons:
                b.handle(e)
            return
        for b in self.panel_buttons:
            if b.handle(e):
                return
        if e.type == pygame.KEYDOWN:
            if e.key in (pygame.K_SPACE, pygame.K_RETURN):
                self.human_roll()
            elif e.key == pygame.K_ESCAPE:
                self.ask("Quit to the main menu?", self.to_menu)
            elif e.key == pygame.K_m:
                self.toggle_sound()
            elif e.key in (pygame.K_1, pygame.K_2, pygame.K_3, pygame.K_4):
                self.try_select(e.key - pygame.K_1)
        elif e.type == pygame.MOUSEBUTTONDOWN and e.button == 1:
            self.on_click(e.pos)

    def human_choosing(self):
        return self.phase == "choose" and not self.cur.is_ai and self.auto_pick is None

    def try_select(self, tok):
        if not self.human_choosing():
            return
        if tok in self.game.movable:
            self.start_move(tok)
        else:
            self.invalid(f"Token {tok + 1} can't move {self.game.dice}.")

    def invalid(self, msg):
        self.sound.play("error")
        self.say(msg)
        self.shake = 0.3

    def on_click(self, pos):
        dx, dy = self.dice_pos()
        if abs(pos[0] - dx) < 52 and abs(pos[1] - dy) < 52:          # clicked the dice
            if self.can_human_roll():
                self.start_roll()
            elif self.phase == "roll" and self.cur.is_ai:
                self.invalid("Wait - it's the computer's turn.")
            return
        hit = self.token_at(pos, own_only=False)
        if hit is None:
            return
        color, tok = hit
        if self.human_choosing():
            if color == self.cur.color and tok in self.game.movable:
                self.start_move(tok)
            elif color == self.cur.color:
                self.invalid(f"That token can't move {self.game.dice}.")
            else:
                self.invalid(f"Those are not your tokens - it's {self.cur.name}'s turn.")
        elif self.can_human_roll():
            self.say("Roll the dice first!")
            self.sound.play("error")

    def token_at(self, pos, own_only=True):
        """Topmost drawn token under the mouse (hit_items is in draw order)."""
        for it in reversed(self.hit_items):
            if own_only and it["color"] != self.cur.color:
                continue
            if (pos[0] - it["x"]) ** 2 + (pos[1] - it["y"]) ** 2 <= (it["r"] * 1.25) ** 2:
                return it["color"], it["tok"]
        return None

    # ----------------------------------------------------------------- update
    def update(self, dt):
        self.t += dt
        mp = pygame.mouse.get_pos()
        self.particles.update(dt)
        for f in self.floaters:
            f.update(dt)
        self.floaters = [f for f in self.floaters if not f.done]
        for key, fl in list(self.flights.items()):
            fl.update(dt)
            if fl.done:
                del self.flights[key]
                self.override.pop(key, None)
            else:
                self.override[key] = fl.position()
        self.shake = max(0.0, self.shake - dt)
        self.btn_sound.text = "Sound: ON" if self.sound.enabled else "Sound: OFF"
        self.roll_btn.enabled = self.can_human_roll()
        buttons = self.panel_buttons + ([self.confirm["yes"], self.confirm["no"]] if self.confirm else []) + self.win_buttons
        for b in buttons:
            b.update(dt, mp)
            if b.is_hover(mp):
                self.app.hand = True
        if self.confirm:
            return

        ph = self.phase
        if ph == "roll":
            if self.cur.is_ai:
                self.wait -= dt
                if self.wait <= 0:
                    self.start_roll()
        elif ph == "rolling":
            finished = self.dice_anim.update(dt)
            if self.dice_anim.ticked:
                self.sound.play("hop")
            if finished:
                self.finish_roll()
        elif ph == "choose":
            if self.auto_pick is not None or self.cur.is_ai:
                self.wait -= dt
                if self.wait <= 0:
                    self.start_move(self.auto_pick if self.auto_pick is not None else self.ai_pick)
        elif ph == "nomove":
            self.wait -= dt
            if self.wait <= 0:
                self.game.pass_turn()
                self.begin_turn()
        elif ph == "moving":
            landed = self.movers.update(dt)
            if landed and self.pending.from_p != board.YARD:
                self.sound.play("hop")
            x, y, lift = self.movers.position()
            self.override[(self.pending.color, self.pending.token)] = (x, y, lift, 1.0)
            if self.movers.done:
                self.end_move()
        elif ph == "settle":
            self.wait -= dt
            if self.wait <= 0 and not self.flights:
                if self.game.winner is not None:
                    self.start_win()
                else:
                    self.begin_turn()
        elif ph == "win":
            self.confetti_timer -= dt
            while self.confetti_timer <= 0:
                self.confetti_timer += 0.025
                self.particles.confetti(random.uniform(0, WIN_W), -10, list(MAIN) + [WHITE, GOLD])
            if random.random() < dt * 2.2:
                self.particles.burst(random.uniform(150, 850), random.uniform(80, 330),
                                     random.choice(MAIN + (GOLD,)), 40, 260)

        # hover feedback while choosing
        self.hover = None
        if self.human_choosing():
            hit = self.token_at(mp)
            if hit and hit[1] in self.game.movable:
                self.hover = hit[1]
                self.app.hand = True
        if self.can_human_roll():
            dx, dy = self.dice_pos()
            if abs(mp[0] - dx) < 52 and abs(mp[1] - dy) < 52:
                self.app.hand = True

    def start_win(self):
        self.phase = "win"
        self.sound.play("win")
        w = self.game.winner
        self.say(f"{self.game.players[[p.color for p in self.game.players].index(w)].name} wins!")
        self.win_buttons = [
            Button((WIN_W // 2 - 220, 440, 200, 54), "Play Again", (46, 170, 90), self.new_game, 24),
            Button((WIN_W // 2 + 20, 440, 200, 54), "Main Menu", (150, 90, 210), self.to_menu, 24),
        ]

    # ------------------------------------------------------------------- draw
    def gather_tokens(self):
        """Work out where/how big each token is drawn (stacks are spread out)."""
        g = self.game
        items, groups = [], {}
        for pl in g.players:
            c = pl.color
            for t, p in enumerate(g.tokens[c]):
                if (c, t) in self.override:
                    continue
                x, y = board.token_center(c, p, t)
                if 0 <= p < board.FINISHED:
                    groups.setdefault((round(x, 3), round(y, 3)), []).append((c, t, x, y))
                else:
                    items.append(dict(color=c, tok=t, x=x, y=y, r=0.42 if p == board.YARD else 0.2, lift=0, scale=1.0))
        for lst in groups.values():
            n = len(lst)
            cols = math.ceil(math.sqrt(n))
            rows = math.ceil(n / cols)
            sp = 0.5 if cols == 2 else (0.3 if cols == 3 else 0.24)
            r = 0.38 if n == 1 else (0.26 if cols == 2 else (0.2 if cols == 3 else 0.16))
            for k, (c, t, x, y) in enumerate(lst):
                ox = (k % cols - (cols - 1) / 2) * sp if n > 1 else 0
                oy = (k // cols - (rows - 1) / 2) * sp if n > 1 else 0
                items.append(dict(color=c, tok=t, x=x + ox, y=y + oy, r=r, lift=0, scale=1.0))
        items.sort(key=lambda it: it["y"])
        top = []
        for (c, t), (x, y, lift, scale) in self.override.items():
            top.append(dict(color=c, tok=t, x=x, y=y, r=0.4, lift=lift, scale=scale))
        return items + top

    def draw(self, surface):
        g = self.game
        surface.blit(self.app.bg, (0, 0))
        self.app.ambient.draw(surface, self.t)
        # board with frame
        ox = int(math.sin(self.t * 70) * 4 * self.shake / 0.3) if self.shake else 0
        fr = pygame.Rect(BOARD_X - 10 + ox, BOARD_Y - 10, BOARD_PX + 20, BOARD_PX + 20)
        pygame.draw.rect(surface, (0, 0, 0), fr.move(5, 7), border_radius=18)
        pygame.draw.rect(surface, (45, 32, 70), fr, border_radius=18)
        surface.blit(self.board_surf, (BOARD_X + ox, BOARD_Y))

        # glow around the active player's yard
        if g.winner is None and self.phase != "win":
            ci = self.cur.color
            hx, hy = board.HOME_ORIGIN[ci]
            pulse = 0.5 + 0.5 * math.sin(self.t * 5)
            col = lerp_color(MAIN[ci], WHITE, 0.4 + 0.5 * pulse)
            pygame.draw.rect(surface, col, (BOARD_X + hx * CELL + ox, BOARD_Y + hy * CELL, 6 * CELL, 6 * CELL),
                             4 + int(3 * pulse))

        # tokens
        movable = set(g.movable) if self.phase in ("choose",) else set()
        picked = self.ai_pick if self.cur.is_ai else None
        self.hit_items = []
        for it in self.gather_tokens():
            px, py = self.to_px(it["x"], it["y"])
            px += ox
            r = it["r"] * CELL
            is_cur = it["color"] == self.cur.color
            sel, label, lift = False, None, it["lift"] * CELL
            if self.phase == "choose" and is_cur and (it["color"], it["tok"]) not in self.override:
                if self.cur.is_ai:
                    sel = it["tok"] == (self.ai_pick if self.ai_pick is not None else self.auto_pick)
                elif it["tok"] in movable and self.auto_pick is None:
                    sel = True
                    label = it["tok"] + 1
                    lift += 4 + 3 * math.sin(self.t * 8 + it["tok"])
                elif it["tok"] in movable:
                    sel = True
            draw_token(surface, it, px, py, r, lift, sel, label)
            if (it["color"], it["tok"]) not in self.override:
                self.hit_items.append(dict(color=it["color"], tok=it["tok"], x=px, y=py - lift, r=r))

        # destination preview while hovering a movable token
        if self.hover is not None:
            try:
                res = g.plan_move(self.cur.color, self.hover, g.dice)
                dx, dy = self.to_px(*board.token_center(self.cur.color, res.to_p, self.hover))
                rad = int(CELL * (0.42 + 0.06 * math.sin(self.t * 9)))
                pygame.draw.circle(surface, WHITE, (int(dx + ox), int(dy)), rad, 3)
                pygame.draw.circle(surface, MAIN[self.cur.color], (int(dx + ox), int(dy)), rad - 3, 3)
            except IllegalMove:
                pass

        self.particles.draw(surface)
        for f in self.floaters:
            f.draw(surface)
        self.draw_panel(surface)

        if self.phase == "win":
            self.draw_win(surface)
        if self.confirm:
            self.draw_confirm(surface)

    def draw_panel(self, surface):
        g = self.game
        draw_panel(surface, (PANEL_X - 10, 20, PANEL_W + 20, 680), (18, 18, 48), 190, 20)
        cx = PANEL_X + PANEL_W // 2
        draw_text(surface, "LUDO", 30, GOLD, (cx, 46), shadow=(10, 10, 30))
        # turn banner
        ci = self.cur.color if g.winner is None else g.winner
        pulse = 0.5 + 0.5 * math.sin(self.t * 4)
        banner = pygame.Rect(PANEL_X, 78, PANEL_W, 66)
        pygame.draw.rect(surface, darken(MAIN[ci], 0.4), banner.move(0, 4), border_radius=14)
        pygame.draw.rect(surface, MAIN[ci], banner, border_radius=14)
        pygame.draw.rect(surface, lerp_color(MAIN[ci], WHITE, 0.4 + 0.5 * pulse), banner, 3, border_radius=14)
        renderer.draw_token(surface, ci, banner.x + 34, banner.centery + 4, 17, t=self.t)
        who = "Computer" if self.cur.is_ai else "Human"
        if self.cur.is_ai:
            who += f" ({self.cur.level.title()})"
        draw_text(surface, f"{self.cur.name.upper()}'S TURN" if g.winner is None else f"{self.cur.name.upper()} WINS", 22, WHITE,
                  (banner.x + 62, banner.y + 20), "midleft", shadow=darken(MAIN[ci], 0.6))
        draw_text(surface, who, 16, (255, 255, 255), (banner.x + 62, banner.y + 46), "midleft", bold=False)

        # dice
        dpos = self.dice_pos()
        if self.dice_anim.active:
            ang, sc, ddx, ddy = self.dice_anim.transform()
            renderer.draw_die(surface, dpos, 84, self.dice_anim.face, self.dice_color, ang, sc, ddx, ddy)
        else:
            bob = 4 * math.sin(self.t * 5) if self.can_human_roll() else 0
            renderer.draw_die(surface, dpos, 84, self.dice_value, self.dice_color if self.dice_value else self.cur.color,
                              0, 1.0, 0, bob)
        self.roll_btn.draw(surface)

        # message box
        msg = pygame.Rect(PANEL_X, 372, PANEL_W, 62)
        pygame.draw.rect(surface, (40, 40, 85), msg, border_radius=12)
        lines = wrap_text(self.message, 18, PANEL_W - 20, bold=True)[:3]
        y0 = msg.centery - (len(lines) - 1) * 11
        for i, ln in enumerate(lines):
            draw_text(surface, ln, 18, (240, 238, 255), (msg.centerx, y0 + i * 22))

        # players list
        y = 442
        draw_text(surface, "PLAYERS", 14, (170, 165, 220), (PANEL_X + 4, y), "topleft")
        y += 20
        for pl in g.players:
            row = pygame.Rect(PANEL_X, y, PANEL_W, 28)
            active = pl.color == self.cur.color and g.winner is None
            pygame.draw.rect(surface, (60, 60, 115) if active else (32, 32, 70), row, border_radius=10)
            if active:
                pygame.draw.rect(surface, MAIN[pl.color], row, 2, border_radius=10)
            pygame.draw.circle(surface, MAIN[pl.color], (row.x + 18, row.centery), 9)
            pygame.draw.circle(surface, WHITE, (row.x + 18, row.centery), 9, 2)
            draw_text(surface, f"{pl.name}{' (AI)' if pl.is_ai else ''}", 16, WHITE, (row.x + 36, row.centery), "midleft")
            fin = g.finished_count(pl.color)
            for k in range(4):
                c = (row.right - 86 + k * 20, row.centery)
                pygame.draw.circle(surface, MAIN[pl.color] if k < fin else (20, 20, 45), c, 7)
                pygame.draw.circle(surface, LIGHT[pl.color], c, 7, 2)
            y += 31
        for b in (self.btn_restart, self.btn_menu, self.btn_sound, self.btn_exit):
            b.draw(surface)

    def draw_win(self, surface):
        dim = pygame.Surface((WIN_W, WIN_H), pygame.SRCALPHA)
        dim.fill((0, 0, 20, 150))
        surface.blit(dim, (0, 0))
        ci = self.game.winner
        box = pygame.Rect(WIN_W // 2 - 270, 200, 540, 330)
        draw_panel(surface, box, (25, 25, 60), 252, 26, border=MAIN[ci])
        # rotating rays behind the trophy token
        cx, cy = WIN_W // 2, 300
        for k in range(12):
            a = self.t * 0.8 + k * math.tau / 12
            pts = [(cx, cy), (cx + math.cos(a) * 90, cy + math.sin(a) * 90),
                   (cx + math.cos(a + 0.18) * 90, cy + math.sin(a + 0.18) * 90)]
            pygame.draw.polygon(surface, lerp_color(MAIN[ci], (40, 30, 80), 0.3), pts)
        bounce = abs(math.sin(self.t * 4)) * 14
        renderer.draw_token(surface, ci, cx, cy + 10, 34, lift=bounce, t=self.t)
        draw_text(surface, "WINNER!", 62, GOLD, (cx, 372), shadow=(10, 10, 30))
        draw_text(surface, f"{COLOR_NAMES[ci]} brought all four tokens home!", 24, WHITE, (cx, 420), bold=False)
        for b in self.win_buttons:
            b.draw(surface)
        self.particles.draw(surface)

    def draw_confirm(self, surface):
        dim = pygame.Surface((WIN_W, WIN_H), pygame.SRCALPHA)
        dim.fill((0, 0, 20, 170))
        surface.blit(dim, (0, 0))
        draw_panel(surface, (WIN_W // 2 - 220, 290, 440, 190), (25, 25, 60), 245, 22, border=(120, 110, 200))
        draw_text(surface, self.confirm["text"], 28, WHITE, (WIN_W // 2, 345))
        self.confirm["yes"].draw(surface)
        self.confirm["no"].draw(surface)


def draw_token(surface, it, px, py, r, lift, sel, label):
    renderer.draw_token(surface, it["color"], px, py, r, lift=lift, selected=sel, t=pygame.time.get_ticks() / 1000.0,
                        label=label, scale=it["scale"])
