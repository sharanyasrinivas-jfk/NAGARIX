import unittest
from backend.app.domain.core import WEIGHTS, State, priority, transition


class CoreTests(unittest.TestCase):
    def test_score_range_and_explanation(self):
        score, parts = priority(dict.fromkeys(WEIGHTS, 1.0))
        self.assertEqual(score, 100)
        self.assertEqual(sum(parts.values()), 100)

    def test_rejects_bad_input(self):
        for bad in ({}, dict.fromkeys(WEIGHTS, 2.0)):
            with self.assertRaises(ValueError):
                priority(bad)

    def test_only_supervisor_assigns(self):
        with self.assertRaises(PermissionError):
            transition(State.TRIAGED, State.ASSIGNED, "system")
        self.assertEqual(transition(State.TRIAGED, State.ASSIGNED, "supervisor"), State.ASSIGNED)

    def test_cannot_skip_to_verified(self):
        with self.assertRaises(PermissionError):
            transition(State.ASSIGNED, State.VERIFIED, "supervisor")
