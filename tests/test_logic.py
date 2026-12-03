"""Unit tests for the Ludo rules engine.  Run:  python -m unittest discover -v tests"""
import os, random, sys, unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from ludo import board
from ludo.ai import choose_token, LEVELS
from ludo.board import (TRACK, START_IDX, SAFE_IDX, HOME_LANES, YARD, FINISHED,
                        abs_index, token_center)
from ludo.game import Game, Player, IllegalMove


def adjacent(a, b):
    return abs(a[0] - b[0]) + abs(a[1] - b[1]) == 1


# On a real Ludo board the path turns each of the four cross corners with a
# diagonal step, e.g. (5,6) -> (6,5).  These are the only diagonal steps.
CORNER_STEPS = {((5, 6), (6, 5)), ((8, 5), (9, 6)), ((9, 8), (8, 9)), ((6, 9), (5, 8))}


def track_step_ok(a, b):
    return adjacent(a, b) or (a, b) in CORNER_STEPS


def new_game(n=4):
    cols = {2: [0, 2], 3: [0, 1, 2], 4: [0, 1, 2, 3]}[n]
    return Game([Player(c) for c in cols], random.Random(1))


class TestBoard(unittest.TestCase):
    def test_52_unique_squares_inside_cross(self):
        self.assertEqual(len(TRACK), 52)
        self.assertEqual(len(set(TRACK)), 52)
        for c, r in TRACK:
            self.assertTrue(0 <= c < 15 and 0 <= r < 15)
            in_cross = (6 <= c <= 8) or (6 <= r <= 8)
            in_centre = 6 < c < 8 and 6 < r < 8
            self.assertTrue(in_cross and not in_centre, (c, r))

    def test_track_is_a_closed_loop(self):
        for i in range(52):
            self.assertTrue(track_step_ok(TRACK[i], TRACK[(i + 1) % 52]), i)

    def test_start_and_star_squares(self):
        self.assertEqual([TRACK[i] for i in START_IDX], [(1, 6), (8, 1), (13, 8), (6, 13)])
        self.assertEqual([TRACK[i] for i in board.STAR_IDX], [(6, 2), (12, 6), (8, 12), (2, 8)])
        self.assertEqual(len(SAFE_IDX), 8)

    def test_home_lanes_connect_track_to_centre(self):
        centre_neighbours = [(6, 7), (7, 6), (8, 7), (7, 8)]
        for ci in range(4):
            last_shared = TRACK[abs_index(ci, 50)]
            lane = HOME_LANES[ci]
            self.assertEqual(len(lane), 5)
            self.assertTrue(adjacent(last_shared, lane[0]), ci)
            for a, b in zip(lane, lane[1:]):
                self.assertTrue(adjacent(a, b))
            self.assertTrue(adjacent(lane[-1], centre_neighbours[ci]))
            for cell in lane:
                self.assertNotIn(cell, TRACK)

    def test_each_colour_walks_51_shared_squares_then_lane(self):
        for ci in range(4):
            cells = [token_center(ci, p, 0) for p in range(0, 56)]
            self.assertEqual(len(set(cells)), 56)
            for p in range(55):
                a = (int(cells[p][0]), int(cells[p][1]))
                b = (int(cells[p + 1][0]), int(cells[p + 1][1]))
                self.assertTrue(track_step_ok(a, b), (ci, p, a, b))
            shared = {abs_index(ci, p) for p in range(51)}
            self.assertEqual(len(shared), 51)
            # the one shared square a token never visits is the one just behind its start
            missing = set(range(52)) - shared
            self.assertEqual(missing, {(START_IDX[ci] - 1) % 52})

    def test_yard_and_finish_slots_distinct(self):
        for ci in range(4):
            self.assertEqual(len({token_center(ci, YARD, t) for t in range(4)}), 4)
            self.assertEqual(len({token_center(ci, FINISHED, t) for t in range(4)}), 4)


class TestRules(unittest.TestCase):
    def test_six_required_to_leave_yard(self):
        g = new_game()
        for r in (1, 2, 3, 4, 5):
            self.assertEqual(g.legal_moves(0, r), [])
        self.assertEqual(g.legal_moves(0, 6), [0, 1, 2, 3])
        self.assertEqual(g.roll(3), "no_move")
        self.assertEqual(g.roll(6), "choose")
        res = g.plan_move(0, 2, 6)
        self.assertEqual((res.from_p, res.to_p, res.path), (YARD, 0, [0]))
        g.commit_move(res)
        self.assertEqual(g.tokens[0], [YARD, YARD, 0, YARD])
        self.assertEqual(g.turn, 0, "six gives an extra turn")

    def test_all_four_players_enter_on_their_own_start(self):
        g = new_game()
        for ci in range(4):
            self.assertEqual(g.turn, ci)
            g.roll(6)
            g.commit_move(g.plan_move(ci, 0, 6))
            self.assertEqual(TRACK[abs_index(ci, g.tokens[ci][0])], TRACK[START_IDX[ci]])
            g.roll(2)                       # no other move than the entered token
            g.commit_move(g.plan_move(ci, 0, 2))
            self.assertEqual(g.turn, (ci + 1) % 4)

    def test_normal_move_passes_turn(self):
        g = new_game(); g.tokens[0][0] = 5
        g.roll(4); g.commit_move(g.plan_move(0, 0, 4))
        self.assertEqual(g.tokens[0][0], 9); self.assertEqual(g.turn, 1)

    def test_capture_sends_opponent_home_and_grants_extra_turn(self):
        g = new_game()
        g.tokens[0][0] = 4                      # red abs 4
        g.tokens[1][0] = 52 - 13 + 6            # green p=45 -> abs (13+45)%52 = 6
        self.assertEqual(abs_index(1, g.tokens[1][0]), 6)
        g.roll(2)
        res = g.plan_move(0, 0, 2)
        self.assertEqual(len(res.captured), 1)
        self.assertTrue(res.extra_turn)
        g.commit_move(res)
        self.assertEqual(g.tokens[1][0], YARD)
        self.assertEqual(g.tokens[0][0], 6)
        self.assertEqual(g.turn, 0)

    def test_safe_squares_protect(self):
        for safe in sorted(SAFE_IDX):
            g = new_game()
            g.tokens[0][0] = (safe - 3) % 52 if safe >= 3 else None
            if g.tokens[0][0] is None:
                continue
            # make sure red's p corresponds to abs (safe-3): red start is abs 0 so p == abs
            g.tokens[2][0] = (safe - 26) % 52      # yellow token standing on the safe square
            self.assertEqual(abs_index(2, g.tokens[2][0]), safe)
            g.roll(3)
            res = g.plan_move(0, 0, 3)
            self.assertEqual(res.captured, [], f"safe square {safe}")
            g.commit_move(res)
            self.assertEqual(g.tokens[2][0], (safe - 26) % 52)   # still there

    def test_cannot_capture_own_tokens_and_they_stack(self):
        g = new_game(); g.tokens[0][0] = 4; g.tokens[0][1] = 6
        g.roll(2); res = g.plan_move(0, 0, 2)
        self.assertEqual(res.captured, [])

    def test_multi_capture_on_stack(self):
        g = new_game(); g.tokens[0][0] = 4
        g.tokens[1][0] = g.tokens[1][1] = 45     # two green tokens on abs 6
        g.roll(2); res = g.plan_move(0, 0, 2); g.commit_move(res)
        self.assertEqual(g.tokens[1][:2], [YARD, YARD])

    def test_home_lane_movement_and_exact_finish(self):
        for ci in range(4):
            g = new_game()
            while g.current.color != ci:
                g.pass_turn()
            g.tokens[ci][0] = 48
            g.roll(4)                               # 48 -> 52 : lane square 2
            res = g.plan_move(ci, 0, 4)
            self.assertEqual(res.to_p, 52)
            self.assertEqual(res.captured, [])
            g.commit_move(res)
            g.pass_turn() if g.current.color == ci else None
            while g.current.color != ci:
                g.pass_turn()
            self.assertEqual(g.legal_moves(ci, 5), [], "overshoot is illegal")
            self.assertEqual(g.legal_moves(ci, 4), [0])
            self.assertEqual(g.roll(5), "no_move")
            g.pass_turn()
            while g.current.color != ci:
                g.pass_turn()
            g.roll(4)
            res = g.plan_move(ci, 0, 4)
            self.assertTrue(res.reached_home and res.extra_turn)
            g.commit_move(res)
            self.assertEqual(g.tokens[ci][0], FINISHED)
            self.assertEqual(g.legal_moves(ci, 1), [], "finished token never moves")

    def test_lane_squares_are_private(self):
        g = new_game(); g.tokens[0][0] = 3; g.tokens[1][0] = 52 - 13 + 3  # irrelevant track spot
        g.tokens[0][1] = 53
        self.assertIsNone(abs_index(0, 53))
        g.tokens[2][0] = 51
        g.roll(1); res = g.plan_move(0, 0, 1)
        self.assertEqual(res.captured, [])

    def test_winning_condition(self):
        g = new_game()
        g.tokens[0] = [FINISHED, FINISHED, FINISHED, 55]
        self.assertEqual(g.roll(1), "choose")
        g.commit_move(g.plan_move(0, 3, 1))
        self.assertEqual(g.winner, 0)
        with self.assertRaises(IllegalMove):
            g.roll()

    def test_triple_six_forfeits(self):
        g = new_game()
        g.roll(6); g.commit_move(g.plan_move(0, 0, 6))
        g.roll(6); g.commit_move(g.plan_move(0, 0, 6))
        self.assertEqual(g.roll(6), "triple_six")
        g.pass_turn()
        self.assertEqual(g.turn, 1)

    def test_illegal_move_rejected(self):
        g = new_game()
        with self.assertRaises(IllegalMove):
            g.plan_move(0, 0, 3)

    def test_two_and_three_player_games(self):
        for n in (2, 3):
            g = new_game(n)
            for _ in range(n):
                g.pass_turn()
            self.assertEqual(g.turn, 0)


class TestAI(unittest.TestCase):
    def setUp(self):
        self.g = new_game()

    def setup_roll(self, roll):
        self.g.roll(roll)

    def test_prefers_capture(self):
        g = self.g
        g.tokens[0][0] = 4; g.tokens[0][1] = 20
        g.tokens[1][0] = 45                       # abs 6
        self.setup_roll(2)
        for lvl in ("medium", "hard"):
            self.assertEqual(choose_token(g, lvl, random.Random(3)), 0)

    def test_prefers_finishing_and_safe(self):
        g = self.g
        g.tokens[0][0] = 54; g.tokens[0][1] = 10
        self.setup_roll(2)
        self.assertEqual(choose_token(g, "hard"), 0)          # finish
        g = new_game(); g.tokens[0][0] = 16; g.tokens[0][1] = 25
        g.tokens[1][0] = 14                                   # green on abs 27: can hit abs 30 (token1's target)
        g.roll(5)                                             # token0 -> abs 21 (star, safe)
        self.assertEqual(choose_token(g, "hard"), 0)

    def test_hard_avoids_risk(self):
        g = new_game()
        g.tokens[0][0] = 17; g.tokens[0][1] = 30
        g.tokens[1][0] = 12            # green abs 25 ; threatens abs 26..31
        g.roll(3)                      # token1 -> p33 (abs 33, unthreatened); token0 -> 20
        # abs of token0 target is 20: threatened? green abs 25 is ahead of 20 -> no threat.
        # token1 currently at abs 30 (threatened). Moving it to 33 is safe -> hard moves it.
        self.assertEqual(choose_token(g, "hard"), 1)

    def test_enters_yard_token_on_six(self):
        g = self.g
        g.tokens[0][0] = 10
        self.setup_roll(6)
        self.assertEqual(choose_token(g, "hard"), 1)

    def test_always_valid_choice(self):
        rng = random.Random(7)
        for lvl in LEVELS:
            for _ in range(300):
                g = new_game()
                for c in range(4):
                    g.tokens[c] = [rng.choice([-1, -1, 0, 7, 20, 40, 50, 52, 55, 56]) for _ in range(4)]
                if g.roll(rng.randint(1, 6)) == "choose":
                    self.assertIn(choose_token(g, lvl, rng), g.movable)


def play_full_game(levels, seed, max_turns=20000):
    rng = random.Random(seed)
    players = [Player(i, True, levels[i]) for i in range(len(levels))]
    g = Game(players, rng)
    turns = 0
    while g.winner is None and turns < max_turns:
        turns += 1
        st = g.roll()
        if st == "choose":
            t = choose_token(g, g.current.level, rng)
            res = g.plan_move(g.current.color, t, g.dice)
            g.commit_move(res)
            # invariants
            for c, toks in g.tokens.items():
                for p in toks:
                    assert -1 <= p <= 56
        else:
            g.pass_turn()
    return g, turns


class TestFullGames(unittest.TestCase):
    def test_complete_games_all_levels(self):
        wins = {0: 0, 1: 0, 2: 0, 3: 0}
        for seed in range(150):
            g, turns = play_full_game(["easy", "medium", "hard", "hard"], seed)
            self.assertIsNotNone(g.winner, f"seed {seed} did not finish")
            self.assertEqual(g.finished_count(g.winner), 4)
            wins[g.winner] += 1
        print("\n  wins easy/medium/hard/hard over 150 games:", wins)

    def test_every_colour_can_win(self):
        seen = set()
        for seed in range(80):
            g, _ = play_full_game(["medium"] * 4, seed)
            seen.add(g.winner)
        self.assertEqual(seen, {0, 1, 2, 3})


if __name__ == "__main__":
    unittest.main(verbosity=2)
