"""Headless GUI test: drives the real screens with synthetic events.
Run:  python tests/gui_smoke.py        (needs no display or sound card)"""
import os, sys, random
os.environ["SDL_VIDEODRIVER"] = "dummy"
os.environ["SDL_AUDIODRIVER"] = "dummy"
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import pygame
from ludo.app import App
from ludo.screens import MenuScreen, GameScreen, RulesScreen
from ludo.constants import *

OUT = sys.argv[1] if len(sys.argv) > 1 else None
app = App()
dt = 1 / 30


def click(pos):
    for typ in (pygame.MOUSEBUTTONDOWN, pygame.MOUSEBUTTONUP):
        app.screen.handle_event(pygame.event.Event(typ, pos=pos, button=1))


def key(k):
    app.screen.handle_event(pygame.event.Event(pygame.KEYDOWN, key=k, unicode="", mod=0))


def step(n=1, draw=True):
    for _ in range(n):
        app.hand = False
        app.screen.update(dt)
        app._update_fade(dt)
        if draw:
            app.screen.draw(app.window)


def settle_fade():
    step(12)


def shot(name):
    if OUT:
        pygame.image.save(app.window, f"{OUT}/{name}.png")


# ---------------------------------------------------------------- menu
step(5); shot("menu")
assert isinstance(app.screen, MenuScreen)
click((340, 560)); settle_fade()                        # Rules
assert isinstance(app.screen, RulesScreen); step(3); shot("rules")
key(pygame.K_ESCAPE); settle_fade()
assert isinstance(app.screen, MenuScreen)
snd = app.sound.enabled
m = app.screen; click(m.sound_btn.rect.center); assert app.sound.enabled != snd   # sound toggle
click(m.sound_btn.rect.center); assert app.sound.enabled == snd
click(m.mode.rect.center); click((m.mode.rect.x + 350, m.mode.rect.centery))     # Human vs AI
assert m.mode.selected == 1 and m.level.enabled
click((m.level.rect.x + 370, m.level.rect.centery)); assert m.level.selected == 2
click(m.play_btn.rect.center); settle_fade()
g = app.screen
assert isinstance(g, GameScreen) and app.settings["level"] == 2
assert [p.is_ai for p in g.game.players] == [False, True, True]
step(2); shot("menu_to_game")

# ------------------------------------------------- human turn, invalid input
assert g.phase == "roll" and not g.cur.is_ai
click((100, 100))                                       # board click while it must roll: ignored/harmless
assert g.phase == "roll"
g.game.rng = random.Random(0)
rolled_log = []
# force a no-move roll first (dice 1..5 with all tokens in yard)
g.start_roll(); g.pending_value = 3; g.dice_anim.final = 3
step(60); assert g.phase == "nomove", g.phase; shot("nomove")
step(50); assert g.cur.color == 1 and g.cur.is_ai       # passed to the green AI
# let AI turns play out until it's human's turn again
guard = 0
while not (g.phase == "roll" and not g.cur.is_ai) and guard < 4000:
    step(1, draw=(guard % 7 == 0)); guard += 1
assert guard < 4000

# human rolls a 6 via SPACE with all four tokens in yard: tokens equivalent -> auto-pick
g.game.tokens[0] = [-1, -1, -1, -1]
g.start_roll(); g.pending_value = 6; g.dice_anim.final = 6
step(60, draw=False)
shot("dice_after_roll")
step(60)
assert g.game.tokens[0].count(0) == 1, g.game.tokens[0]  # one token entered on start square
# extra turn for the 6 -> still human's turn; set up a multi-choice position
guard = 0
while g.phase != "roll" and guard < 500: step(1, draw=False); guard += 1
assert g.cur.color == 0
g.game.tokens[0] = [0, 10, -1, 20]
g.game.tokens[1] = [22, -1, -1, -1]    # green token on abs 35? (13+22=35)
g.game.sixes = 0
g.start_roll(); g.pending_value = 4; g.dice_anim.final = 4
step(60, draw=False); step(3)
assert g.phase == "choose" and g.game.movable == [0, 1, 3], (g.phase, g.game.movable)
shot("choose_tokens")
# invalid clicks: token that cannot move (yard token) and opponent token
yard_it = [it for it in g.hit_items if it["color"] == 0 and it["tok"] == 2][0]
click((int(yard_it["x"]), int(yard_it["y"]))); assert g.phase == "choose"; assert "can't move" in g.message
opp = [it for it in g.hit_items if it["color"] == 1][0]
click((int(opp["x"]), int(opp["y"]))); assert g.phase == "choose" and "not your tokens" in g.message
key(pygame.K_3); assert g.phase == "choose"             # key 3 = token index 2 (not movable)
# click the movable token #2 (index 1: p=10)
it = [it for it in g.hit_items if it["color"] == 0 and it["tok"] == 1][0]
click((int(it["x"]), int(it["y"])))
assert g.phase == "moving", g.phase
step(8); shot("moving_mid")
step(60, draw=False)
assert g.game.tokens[0][1] == 14, g.game.tokens[0]

# ----------------------------------------------------- capture animation
guard = 0
while g.phase != "roll" and guard < 4000: step(1, draw=False); guard += 1
if g.cur.color != 0:
    while not (g.phase == "roll" and g.cur.color == 0) and guard < 8000: step(1, draw=False); guard += 1
g.game.tokens[0] = [29, -1, -1, -1]
g.game.tokens[1] = [-1, -1, -1, -1]; g.game.tokens[2] = [7, -1, -1, -1]   # yellow on abs 33 (normal square)
g.game.tokens[3] = [-1, -1, -1, -1]
g.start_roll(); g.pending_value = 4; g.dice_anim.final = 4
guard = 0
while g.phase not in ("moving",) and guard < 300: step(1, draw=False); guard += 1   # single legal move is auto-played
assert g.phase == "moving", g.phase
n = 0
while g.phase == "moving": step(1, draw=False)
step(6); shot("capture")
assert g.game.tokens[2][0] == -1 and g.game.tokens[0][0] == 33 and len(g.flights) == 1
assert g.cur.color == 0, "extra turn after capture"
step(80, draw=False); assert not g.flights

# ------------------------------------------- restart + confirm dialogs
click(g.btn_restart.rect.center); assert g.confirm
step(2); shot("confirm")
click(g.confirm["no"].rect.center); assert g.confirm is None
click(g.btn_restart.rect.center); click(g.confirm["yes"].rect.center)
assert g.game.tokens[0] == [-1] * 4 and g.phase == "roll"

# ---------------------------------- full AI-vs-AI games through the UI loop
def play_ai(settings_mode, ai_count, seed):
    app.settings.update(mode=settings_mode, ai_count=ai_count, level=2)
    gs = GameScreen(app); app.screen = gs
    for p in gs.game.players: p.is_ai, p.level = True, random.choice(["easy", "medium", "hard"])
    gs.game.rng = random.Random(seed)
    frames = 0
    while gs.phase != "win" and frames < 200000:
        step(1, draw=(frames % 40 == 0)); frames += 1
    assert gs.phase == "win", f"stuck in {gs.phase}"
    return gs, frames

gs, frames = play_ai(0, 3, 4)
step(50); shot("win")
print("4-player AI game finished after", frames, "frames; winner", COLOR_NAMES[gs.game.winner])
click(gs.win_buttons[0].rect.center)                    # Play Again
assert gs.phase == "roll" and gs.game.winner is None
for mode, cnt, seed in ((1, 1, 11), (1, 2, 12), (1, 3, 13)):
    gs, frames = play_ai(mode, cnt, seed)
    print(f"mode={mode} opponents={cnt}: finished in {frames} frames, winner {COLOR_NAMES[gs.game.winner]}")
click(gs.win_buttons[1].rect.center); settle_fade()
assert isinstance(app.screen, MenuScreen)
print("GUI SMOKE TEST PASSED")
