"""Pengujian model 8-Puzzle: validasi input, inversi, tetangga, dan verifikasi jalur."""

from __future__ import annotations

import unittest

from domain.fifo_queue import FIFOQueue
from domain.puzzle import (
    GOAL_STATE,
    MOVE_ORDER,
    count_inversions,
    generate_neighbors,
    is_solvable,
    manhattan_distance,
    parse_state_text,
    scramble_from_goal,
    validate_state,
    verify_solution,
)


class TestPuzzleModel(unittest.TestCase):
    """Menguji aturan dasar model 8-Puzzle 3x3."""

    def test_valid_goal_state(self) -> None:
        res = validate_state(GOAL_STATE)
        self.assertTrue(res.is_valid)
        self.assertEqual(res.state, GOAL_STATE)
        self.assertIsNone(res.error_message)

    def test_invalid_inputs_programmatic(self) -> None:
        invalid_samples = [
            (1, 2, 3, 4, 5, 6, 7, 8),  # kurang elemen
            (1, 2, 3, 4, 5, 6, 7, 8, 0, 9),  # lebih elemen
            (1, 2, 3, 4, 5, 6, 7, 7, 0),  # duplikat
            (1, 2, 3, 4, 5, 6, 7, 9, 0),  # di luar rentang
            (-1, 2, 3, 4, 5, 6, 7, 8, 0),  # negatif
            (1.0, 2, 3, 4, 5, 6, 7, 8, 0),  # pecahan/float
            ("1", 2, 3, 4, 5, 6, 7, 8, 0),  # string
            (True, 2, 3, 4, 5, 6, 7, 8, 0),  # boolean True
            (1, 2, 3, 4, 5, 6, 7, 8, False),  # boolean False
            [],  # kosong
            "123456780",  # bukan tuple/list
            None,
        ]
        for sample in invalid_samples:
            with self.subTest(sample=sample):
                res = validate_state(sample)
                self.assertFalse(res.is_valid)
                self.assertIsNone(res.state)
                self.assertTrue(bool(res.error_message))

    def test_parse_state_text_valid_and_invalid(self) -> None:
        ok_space = parse_state_text("1 2 3 4 5 6 0 7 8")
        self.assertTrue(ok_space.is_valid)
        self.assertEqual(ok_space.state, (1, 2, 3, 4, 5, 6, 0, 7, 8))

        ok_comma = parse_state_text("1,2,3,\n4,5,6,\n0,7,8")
        self.assertTrue(ok_comma.is_valid)
        self.assertEqual(ok_comma.state, (1, 2, 3, 4, 5, 6, 0, 7, 8))

        ok_compact = parse_state_text("123456078")
        self.assertTrue(ok_compact.is_valid)
        self.assertEqual(ok_compact.state, (1, 2, 3, 4, 5, 6, 0, 7, 8))

        ok_underscore = parse_state_text("1 2 3 4 5 6 _ 7 8")
        self.assertTrue(ok_underscore.is_valid)
        self.assertEqual(ok_underscore.state, (1, 2, 3, 4, 5, 6, 0, 7, 8))

        scrambled = scramble_from_goal(steps=12, seed=20261223)
        self.assertTrue(validate_state(scrambled).is_valid)
        self.assertTrue(is_solvable(scrambled))

        for bad_text in [
            "",
            "   ",
            "1 2 3 4 5 6 7 8",
            "1 2 3 4 5 6 7 8 0 1",
            "1 2 3 4 5 6 7 7 0",
            "1 2 3 4 5 6 7 9 0",
            "1 2 3 4.5 5 6 7 8 0",
            "1 2 3 a 5 6 7 8 0",
            "True 2 3 4 5 6 7 8 0",
        ]:
            with self.subTest(bad_text=bad_text):
                res = parse_state_text(bad_text)
                self.assertFalse(res.is_valid)

    def test_inversions_and_solvability(self) -> None:
        self.assertEqual(count_inversions(GOAL_STATE), 0)
        self.assertTrue(is_solvable(GOAL_STATE))

        unsolvable = (1, 2, 3, 4, 5, 6, 8, 7, 0)
        self.assertEqual(count_inversions(unsolvable), 1)
        self.assertFalse(is_solvable(unsolvable))

        two_step = (1, 2, 3, 4, 5, 6, 0, 7, 8)
        self.assertEqual(count_inversions(two_step), 0)
        self.assertTrue(is_solvable(two_step))

    def test_neighbor_counts_corner_edge_center(self) -> None:
        # Sudut (index 0, 2, 6, 8) -> 2 tetangga
        corner_states = [
            ((0, 1, 2, 3, 4, 5, 6, 7, 8), ["DOWN", "RIGHT"]),
            ((1, 2, 0, 3, 4, 5, 6, 7, 8), ["DOWN", "LEFT"]),
            ((1, 2, 3, 4, 5, 6, 0, 7, 8), ["UP", "RIGHT"]),
            ((1, 2, 3, 4, 5, 6, 7, 8, 0), ["UP", "LEFT"]),
        ]
        for st, expected_moves in corner_states:
            nbrs = generate_neighbors(st)
            self.assertEqual(len(nbrs), 2)
            self.assertEqual([m for m, _ in nbrs], expected_moves)

        # Tepi bukan sudut (index 1, 3, 5, 7) -> 3 tetangga
        edge_states = [
            ((1, 0, 2, 3, 4, 5, 6, 7, 8), ["DOWN", "LEFT", "RIGHT"]),
            ((1, 2, 3, 0, 4, 5, 6, 7, 8), ["UP", "DOWN", "RIGHT"]),
            ((1, 2, 3, 4, 5, 0, 6, 7, 8), ["UP", "DOWN", "LEFT"]),
            ((1, 2, 3, 4, 5, 6, 7, 0, 8), ["UP", "LEFT", "RIGHT"]),
        ]
        for st, expected_moves in edge_states:
            nbrs = generate_neighbors(st)
            self.assertEqual(len(nbrs), 3)
            self.assertEqual([m for m, _ in nbrs], expected_moves)

        # Tengah (index 4) -> 4 tetangga dalam urutan wajib UP, DOWN, LEFT, RIGHT
        center = (1, 2, 3, 5, 0, 6, 4, 7, 8)
        nbrs = generate_neighbors(center)
        self.assertEqual(len(nbrs), 4)
        self.assertEqual(tuple(m for m, _ in nbrs), MOVE_ORDER)

    def test_no_row_wraparound_and_immutability(self) -> None:
        # Blank pada kolom kanan baris 0 (index 2) tidak boleh bergerak RIGHT ke index 3
        right_edge = (1, 2, 0, 3, 4, 5, 6, 7, 8)
        snapshot = tuple(right_edge)
        nbrs = generate_neighbors(right_edge)
        moves = [m for m, _ in nbrs]
        self.assertNotIn("RIGHT", moves)
        self.assertEqual(right_edge, snapshot)

        # Blank pada kolom kiri baris 1 (index 3) tidak boleh bergerak LEFT ke index 2
        left_edge = (1, 2, 3, 0, 4, 5, 6, 7, 8)
        nbrs_left = generate_neighbors(left_edge)
        self.assertNotIn("LEFT", [m for m, _ in nbrs_left])

    def test_manhattan_and_verify_solution(self) -> None:
        four_step = (1, 2, 3, 5, 0, 6, 4, 7, 8)
        self.assertEqual(manhattan_distance(four_step), 4)

        eight_step = (2, 3, 6, 1, 5, 8, 4, 7, 0)
        self.assertEqual(manhattan_distance(eight_step), 8)

        path = (
            (1, 2, 3, 4, 5, 6, 0, 7, 8),
            (1, 2, 3, 4, 5, 6, 7, 0, 8),
            (1, 2, 3, 4, 5, 6, 7, 8, 0),
        )
        ok, _ = verify_solution(path[0], GOAL_STATE, path, ("RIGHT", "RIGHT"))
        self.assertTrue(ok)

        bad_ok, _ = verify_solution(path[0], GOAL_STATE, path, ("LEFT", "RIGHT"))
        self.assertFalse(bad_ok)

    def test_custom_fifo_queue_operations_and_order(self) -> None:
        q: FIFOQueue[int] = FIFOQueue()
        self.assertFalse(bool(q))
        self.assertEqual(len(q), 0)
        with self.assertRaises(IndexError):
            q.popleft()
        with self.assertRaises(IndexError):
            q.peek()

        for val in range(1, 501):
            q.append(val)
        self.assertEqual(len(q), 500)
        self.assertEqual(q.peek(), 1)
        self.assertEqual(list(q)[:5], [1, 2, 3, 4, 5])

        popped = [q.popleft() for _ in range(500)]
        self.assertEqual(popped, list(range(1, 501)))
        self.assertEqual(len(q), 0)
        self.assertFalse(bool(q))

        q.append(99)
        q.clear()
        self.assertEqual(len(q), 0)


if __name__ == "__main__":
    unittest.main()
