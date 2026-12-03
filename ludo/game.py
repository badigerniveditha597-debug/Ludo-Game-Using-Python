"""Pure Ludo rules engine (no pygame). Fully unit-testable.

Typical turn:
    status = game.roll()                  # 'choose' | 'no_move' | 'triple_six'
    if status == 'choose':
        result = game.plan_move(color, token, game.dice)   # nothing changes yet
        ...animate result.path...
        game.commit_move(result)          # applies move, captures, turn change
    else:
        game.pass_turn()

House rules implemented
  * a 6 is needed to leave the yard; token lands on its start square
  * exact roll needed to reach the centre
  * capture = landing alone/with others on a NON-safe shared square holding
    opponent tokens (all of them are sent home)
  * safe squares: the 4 coloured start squares + 4 star squares
  * extra turn for: rolling a 6, making a capture, bringing a token home
  * three consecutive 6s forfeit the turn
  * first player to bring all 4 tokens home wins
"""
from __future__ import annotations

import random
from dataclasses import dataclass
from typing import List, Optional

from .board import (YARD, FINISHED, LAST_TRACK, TRACK_LEN, START_IDX, SAFE_IDX, abs_index)
from .constants import COLOR_NAMES


class IllegalMove(Exception):
    """Raised when a move that is not allowed is requested."""


@dataclass
class Player:
    color: int                 # 0 Red, 1 Green, 2 Yellow, 3 Blue
    is_ai: bool = False
    level: str = "medium"      # 'easy' | 'medium' | 'hard'

    @property
    def name(self) -> str:
        return COLOR_NAMES[self.color]


@dataclass
class Capture:
    color: int
    token: int
    from_p: int


@dataclass
class MoveResult:
    color: int
    token: int
    roll: int
    from_p: int
    to_p: int
    path: List[int]            # progress value of every square stepped on
    captured: List[Capture]
    reached_home: bool
    extra_turn: bool


class Game:
    def __init__(self, players: List[Player], rng: Optional[random.Random] = None):
        if not 2 <= len(players) <= 4:
            raise ValueError("Ludo needs 2 to 4 players")
        if len({p.color for p in players}) != len(players):
            raise ValueError("Duplicate colours")
        self.players = players
        self.rng = rng or random.Random()
        self.tokens = {p.color: [YARD] * 4 for p in players}
        self.turn = 0
        self.dice: Optional[int] = None
        self.movable: List[int] = []
        self.sixes = 0                      # consecutive sixes rolled this turn chain
        self.winner: Optional[int] = None   # colour index of the winner

    # ------------------------------------------------------------------ queries
    @property
    def current(self) -> Player:
        return self.players[self.turn]

    def finished_count(self, color: int) -> int:
        return sum(1 for p in self.tokens[color] if p == FINISHED)

    def tokens_at(self, abs_idx: int):
        """All (color, token) pairs standing on shared-track square abs_idx."""
        out = []
        for pl in self.players:
            for t, p in enumerate(self.tokens[pl.color]):
                if abs_index(pl.color, p) == abs_idx:
                    out.append((pl.color, t))
        return out

    def legal_moves(self, color: int, roll: int) -> List[int]:
        moves = []
        for t, p in enumerate(self.tokens[color]):
            if p == YARD:
                if roll == 6:
                    moves.append(t)
            elif p != FINISHED and p + roll <= FINISHED:
                moves.append(t)
        return moves

    # ----------------------------------------------------------------- the turn
    def roll(self, value: Optional[int] = None) -> str:
        """Roll the dice for the current player (value can be forced for tests)."""
        if self.winner is not None:
            raise IllegalMove("Game is over")
        value = self.rng.randint(1, 6) if value is None else value
        if not 1 <= value <= 6:
            raise ValueError("dice must be 1..6")
        self.dice = value
        self.sixes = self.sixes + 1 if value == 6 else 0
        if self.sixes == 3:                 # three sixes in a row: turn is lost
            self.sixes = 0
            self.movable = []
            return "triple_six"
        self.movable = self.legal_moves(self.current.color, value)
        return "choose" if self.movable else "no_move"

    def plan_move(self, color: int, token: int, roll: int) -> MoveResult:
        """Work out (without changing anything) what moving this token does."""
        if token not in self.legal_moves(color, roll):
            raise IllegalMove(f"token {token} of colour {color} cannot move {roll}")
        p = self.tokens[color][token]
        if p == YARD:
            new_p, path = 0, [0]
        else:
            new_p, path = p + roll, list(range(p + 1, p + roll + 1))

        captured: List[Capture] = []
        a = abs_index(color, new_p)
        if a is not None and a not in SAFE_IDX:
            for oc, ot in self.tokens_at(a):
                if oc != color:
                    captured.append(Capture(oc, ot, self.tokens[oc][ot]))

        reached = new_p == FINISHED
        extra = roll == 6 or bool(captured) or reached
        return MoveResult(color, token, roll, p, new_p, path, captured, reached, extra)

    def commit_move(self, res: MoveResult) -> None:
        """Apply a planned move, then give an extra turn or pass the turn."""
        self.tokens[res.color][res.token] = res.to_p
        for c in res.captured:
            self.tokens[c.color][c.token] = YARD
        self.movable = []
        if self.finished_count(res.color) == 4:
            self.winner = res.color
            return
        if not res.extra_turn:
            self.pass_turn()

    def pass_turn(self) -> None:
        self.sixes = 0
        self.movable = []
        self.turn = (self.turn + 1) % len(self.players)
