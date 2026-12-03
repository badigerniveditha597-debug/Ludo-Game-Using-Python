<img width="1251" height="938" alt="Screenshot 2026-12-03 150009" src="https://github.com/user-attachments/assets/a6b21f5c-aa28-49f7-9375-d7c122e9db55" />


<img width="1253" height="937" alt="Screenshot 2026-12-03 150042" src="https://github.com/user-attachments/assets/d1fe5c2d-952f-4d35-8224-cd1905302b6d" />











# Ludo – a complete traditional Ludo game (Python + Pygame)

Four-player local multiplayer **or** Human-vs-AI (Easy / Medium / Hard), animated dice and
tokens, capture and victory effects, procedurally generated sound (no audio files needed).

## Folder structure
```
ludo_game/
├── main.py                 # entry point  ->  python main.py
├── requirements.txt        # pygame only
├── README.md
├── ludo/
│   ├── __init__.py
│   ├── constants.py        # window size, colours, layout numbers
│   ├── board.py            # board geometry: 52-square track, lanes, yards, safe squares
│   ├── game.py             # pure rules engine (no pygame): dice, moves, captures, wins
│   ├── ai.py               # computer opponent (Easy / Medium / Hard)
│   ├── animations.py       # particles, floating text, token hop, fly-back, dice tumble
│   ├── renderer.py         # draws board, tokens, dice (cached, anti-aliased)
│   ├── ui.py               # fonts, buttons, segmented selectors, panels
│   ├── sound.py            # generated sound effects, on/off switch
│   ├── screens.py          # Menu, Rules and Game screens (state machine)
│   └── app.py              # window, main loop, screen fade transitions
└── tests/
    ├── test_logic.py       # 26 unit tests of board + rules + AI + full games
    └── gui_smoke.py        # headless GUI test with synthetic mouse/keyboard events
```

## Install & run in VS Code
1. Install **Python 3.9+** (https://www.python.org) and **VS Code** with the *Python* extension.
2. Open the `ludo_game` folder in VS Code (*File → Open Folder…*), then open a terminal
   (*Terminal → New Terminal*).
3. Create a virtual environment and install Pygame:

   **Windows (PowerShell)**
   ```
   python -m venv .venv
   .venv\Scripts\Activate.ps1
   pip install -r requirements.txt
   ```
   **macOS / Linux**
   ```
   python3 -m venv .venv
   source .venv/bin/activate
   pip install -r requirements.txt
   ```
   (If PowerShell blocks activation: `Set-ExecutionPolicy -Scope Process Bypass`.)
4. In VS Code press `Ctrl+Shift+P` → **Python: Select Interpreter** → choose the `.venv` one.
5. Run:  `python main.py`   (or open `main.py` and press ▶ *Run Python File*).

Run the tests:
```
python -m unittest discover -v tests     # rules engine
python tests/gui_smoke.py                # GUI, headless (no window needed)
```

## How to play
* **Roll:** click the dice / *ROLL DICE* button or press **SPACE**.
* **Move:** glowing, bobbing tokens are your choices – click one or press **1-4**.
  Hover a token to preview where it will land. If only one legal move exists it is played automatically.
* **ESC** menu · **M** sound on/off · Restart / Menu / Exit buttons ask for confirmation.

### Rules implemented
| Rule | Behaviour |
|---|---|
| Leaving the yard | Only with a **6**; token lands on its own coloured start square |
| Track | 52 shared squares, clockwise; each token walks 51 of them, then its own 5-square home lane, then the centre (56 steps total) |
| Exact finish | Roll must be exactly what is needed; otherwise that token cannot move |
| Capture | Landing on a **non-safe** square with opponent tokens sends all of them home |
| Safe squares | 4 coloured start squares + 4 star squares – no capture, colours may share |
| Extra turn | After a 6, after a capture, after bringing a token home |
| Three 6s | Three sixes in a row forfeit the turn |
| Win | First player to bring all four tokens to the centre |

### AI
* **Easy** – random legal token.
* **Medium** – scores moves: capture > finish > leave yard > safe square > progress, penalises exposed squares, small randomness.
* **Hard** – expected-value evaluation: values captures by the victim's progress, weighs the probability (1-6 dice faces) of being hit at the destination, escapes danger, stalks opponent tokens, rushes tokens near home.
  (In 400-game simulations Hard wins ≈ 33% against three Medium bots, Medium beats Easy ≈ 75%.)

## Customising
Colours / sizes: `ludo/constants.py`. Rules: `ludo/game.py`. AI weights: `ludo/ai.py`.
