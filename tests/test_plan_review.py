import sqlite3
import unittest

from kai_demo import candidates, MATERIALS, PLAN
from Agents.plan_review import PlanReviewAgent


class ReviewTest(unittest.TestCase):
    def setUp(self):
        db = sqlite3.connect(":memory:")
        self.addCleanup(db.close)
        self.agent = PlanReviewAgent(db)
        self.agent.submit(PLAN, 1, candidates(), MATERIALS)

    def test_choice(self):
        selection = self.agent.current(PLAN)[2]["selection"]
        self.assertEqual(selection["selected_candidate"], "Compact")
        self.assertEqual(selection["vetoed_candidates"], ["Overlap"])

    def test_all_invalid(self):
        with self.assertRaises(RuntimeError):
            self.agent.submit(PLAN, 2, candidates()[2:], MATERIALS)

    def test_reject(self):
        self.agent.act(PLAN, 1, "Kai", "REJECTED", "Revise")
        with self.assertRaises(ValueError):
            self.agent.act(PLAN, 1, "Kai", "APPROVED")
        self.assertEqual(self.agent.current(PLAN)[1], "REJECTED")

    def test_impact(self):
        self.agent.act(PLAN, 1, "Kai", "APPROVED")
        impact = self.agent.act(PLAN, 1, "Kai", "DISABLE", "W02")
        self.assertEqual(impact["command"]["affected_product_ids"], MATERIALS[3:])
        self.assertEqual(impact["preserve"], ["W01"])
        self.assertEqual(self.agent.current(PLAN)[1], "SUPERSEDED")

    def test_stale(self):
        self.agent.submit(PLAN, 2, candidates(), MATERIALS)
        with self.assertRaises(ValueError):
            self.agent.act(PLAN, 1, "Kai", "APPROVED")

    def test_unknown(self):
        with self.assertRaises(ValueError):
            self.agent.act(PLAN, 1, "Kai", "DISABLE", "W99")
        self.assertEqual(self.agent.current(PLAN)[1], "PENDING")
