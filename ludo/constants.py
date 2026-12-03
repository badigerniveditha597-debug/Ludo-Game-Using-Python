"""Shared constants: window size, board geometry and the colour palette.

This module has no pygame dependency so the game logic can import it freely.
"""

WIN_W, WIN_H = 1000, 720
FPS = 60

CELL = 44                      # pixel size of one board square
BOARD_X, BOARD_Y = 30, 30      # top-left corner of the board on screen
BOARD_PX = CELL * 15           # board is 15 x 15 squares
PANEL_X, PANEL_W = 720, 250    # right-hand information panel

# Player order is clockwise around the board: Red, Green, Yellow, Blue.
COLOR_NAMES = ("Red", "Green", "Yellow", "Blue")
MAIN = ((214, 48, 49), (39, 174, 96), (247, 194, 32), (41, 121, 230))
LIGHT = ((255, 150, 150), (150, 232, 178), (255, 236, 150), (155, 198, 255))
DARK = ((130, 22, 24), (18, 98, 52), (170, 120, 0), (18, 66, 148))

WHITE = (255, 255, 255)
BLACK = (20, 20, 30)
BG_TOP = (28, 30, 70)
BG_BOTTOM = (92, 44, 122)
GOLD = (255, 205, 60)
