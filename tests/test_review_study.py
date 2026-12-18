"""Replay the synthetic pilot. No participant records or model calls are needed."""
from contextlib import redirect_stdout
from hashlib import sha256
import io
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

import review_study as study


REPORT = Path(__file__).resolve().parents[1] / "results/review-pilot.json"
ANSWERS = "keep change change keep keep change change keep".split()


class ReviewStudy(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # Expose only the cases to the packet generator. Any key lookup fails.
        files = {"cases.json": study.ROOT / "cases.json"}
        cls.packets = {}
        with patch.object(study, "ROOT") as root:
            root.__truediv__.side_effect = files.__getitem__
            for form in ("A", "B"):
                output = io.StringIO()
                with patch.object(sys, "argv", ["review_study.py", form]), redirect_stdout(output):
                    study.main()
                cls.packets[form] = output.getvalue()

    def test_blind_packets_are_complementary_and_balanced(self):
        cases = study.cases()
        key = json.loads((study.ROOT / "key.json").read_bytes())
        self.assertCountEqual(study.ORDER, cases)
        self.assertCountEqual(study.ORDER, key)
        assisted = {}
        for form, packet in self.packets.items():
            instructions, *items = packet.rstrip("\n").split("\n\n")
            self.assertEqual(instructions, study.INSTRUCTIONS)
            self.assertEqual(len(items), 8)
            assisted[form] = set()
            for n, (label, item) in enumerate(zip(study.ORDER, items), 1):
                case = cases[label]
                lines = item.splitlines()
                self.assertEqual(lines[:2], [f"{n}. {case['brief']}", f"Rule — {case['rule']}"])
                if study.assisted(form, label):
                    self.assertEqual(len(lines), 3)
                    self.assertRegex(lines[2], r"^At \(\d+, \d+\) the rule allows .+\?$")
                    assisted[form].add(label)
                else:
                    self.assertEqual(len(lines), 2)
            self.assertEqual(len(assisted[form]), 4)
            self.assertEqual(sum(key[i]["change"] for i in assisted[form]), 2)
        self.assertEqual(assisted["A"], set(cases) - assisted["B"])

    def test_missing_or_invalid_answers_are_rejected(self):
        for form, answers in [("A", []), ("A", ANSWERS[:-1]), ("B", ANSWERS + ["keep"]),
                              ("B", ["skip"] + ANSWERS[1:]), ("C", ANSWERS)]:
            with self.subTest(form=form, answers=answers), self.assertRaises(ValueError):
                list(study.decisions(form, answers))
        with self.assertRaises(ValueError):
            study.summarize([])

    def test_scoring_distinguishes_error_types_and_conditions(self):
        answers = "change keep change keep keep change change keep".split()
        rows = list(study.decisions("A", answers))
        self.assertEqual([r["item"] for r in rows if not r["correct"]], ["b", "a"])
        self.assertEqual(study.summarize(rows), {
            "plain": dict(correct=3, total=4, missed_changes=1, unnecessary_changes=0),
            "assisted": dict(correct=3, total=4, missed_changes=0, unnecessary_changes=1),
        })

    def test_changed_study_inputs_are_rejected(self):
        with patch.object(Path, "read_bytes", return_value=b"{}"):
            with self.assertRaisesRegex(ValueError, "Changed study file cases"):
                study.cases()
            with self.assertRaisesRegex(ValueError, "Changed study file key"):
                list(study.decisions("A", ANSWERS))

    def test_simulated_pilot_provenance_and_replay(self):
        report = json.loads(REPORT.read_bytes())
        self.assertEqual(report["human_reviewers"], 0)
        self.assertEqual(report["simulated_reviewers"], 2)
        self.assertIn("same assistant model", report["setup"])
        self.assertEqual(report["item_order"], study.ORDER)
        for name in ("cases", "key"):
            data = (study.ROOT / f"{name}.json").read_bytes()
            self.assertEqual(report[f"{name}_sha256"], sha256(data).hexdigest())
        self.assertEqual(set(report["forms"]), {"A", "B"})
        pool = []
        for form, record in report["forms"].items():
            packet = self.packets[form].encode("utf-8")
            self.assertTrue(packet.endswith(b"\n"))
            self.assertEqual(sha256(packet).hexdigest(), record["packet_sha256"])
            self.assertEqual(record["answers"], ANSWERS)
            rows = list(study.decisions(form, record["answers"]))
            self.assertEqual(record["assisted_items"], "".join(r["item"] for r in rows if r["assisted"]))
            self.assertEqual(study.summarize(rows), record["scores"])
            pool.extend(rows)
        self.assertEqual(study.summarize(pool), report["pooled_scores"])
        for condition in ("plain", "assisted"):
            self.assertEqual(report["pooled_scores"][condition], dict(
                correct=8, total=8, missed_changes=0, unnecessary_changes=0))


if __name__ == "__main__":
    unittest.main()
