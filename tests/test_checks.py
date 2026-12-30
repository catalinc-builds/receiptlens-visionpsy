"""Unit tests for the deterministic parts of ReceiptLens (no model needed): python3 -m unittest discover tests"""
import os, sys, unittest
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from receiptlens import agent


class TestParsing(unittest.TestCase):
    def test_numbers(self):
        self.assertEqual(agent.parse_number("17,24"), 17.24)
        self.assertEqual(agent.parse_number("$ 26.31"), 26.31)
        self.assertEqual(agent.parse_number("-2.66"), -2.66)
        self.assertEqual(agent.parse_number("1,234.50"), 1234.50)
        self.assertIsNone(agent.parse_number(None))
        self.assertIsNone(agent.parse_number("null"))

    def test_qty(self):
        self.assertEqual(agent.parse_qty("3"), 3)
        self.assertEqual(agent.parse_qty("2 x"), 2)
        self.assertIsNone(agent.parse_qty("500g"))

    def test_json_in_fence(self):
        f = chr(96) * 3
        self.assertEqual(agent.extract_json(f + "json\n{\"a\": 1}\n" + f), {"a": 1})
        self.assertIsNone(agent.extract_json("no json here"))


class TestAudit(unittest.TestCase):
    def rec(self, **kw):
        base = {"merchant": "X", "date": "2026-01-01", "subtotal": 10.0, "discount": None, "tax": 1.0, "total": 11.0,
                "items": [{"name": "a", "qty": 1, "total": 4.0}, {"name": "b", "qty": 2, "total": 6.0}]}
        base.update(kw)
        return base

    def test_consistent(self):
        self.assertEqual(agent.audit(self.rec()), [])

    def test_wrong_total(self):
        self.assertTrue(agent.audit(self.rec(total=12.0)))

    def test_missing_total(self):
        self.assertIn("total missing", agent.audit(self.rec(total=None)))

    def test_discount(self):
        self.assertEqual(agent.audit(self.rec(discount=2.0, total=9.0)), [])

    def test_prefix_qty_fix(self):
        raw = {"items": [{"name": "3 x Milk", "qty": "1L", "total": "4.35"}], "subtotal": "4.35", "tax": "0", "total": "4.35"}
        rec = agent.normalize(raw)
        self.assertEqual(rec["items"][0]["qty"], 3)
        self.assertEqual(rec["items"][0]["name"], "Milk")
        self.assertTrue(rec["normalizations"])


if __name__ == "__main__":
    unittest.main()
