"""Check the blind packets and offline scoring with synthetic inputs."""
from contextlib import redirect_stdout
from hashlib import sha256
from io import StringIO
import json
import re
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import blind_review as study
from spec_probe import values


REPORT = Path(__file__).resolve().parents[1] / "results/blind-review.json"


class BlindReview(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        data = (study.ROOT / "cases.json").read_bytes()
        cls.packets = {}
        with TemporaryDirectory() as folder, patch.object(study, "ROOT", Path(folder)):
            (study.ROOT / "cases.json").write_bytes(data)
            for form in ("A", "B"):
                with redirect_stdout(StringIO()) as out:
                    study.main([form])
                cls.packets[form] = out.getvalue()

    def test_complementary_packets_without_key(self):
        digests = {"A": "49bfd241429c472afbaafd6367e7d6e481cef69a88b86538344fc14453e2a6fb",
                   "B": "064473c592598d6b1bf4bd6ca57a65d4d09e9e9389176b0dc4711e4e5f9a3da3"}
        packets = {}
        for form, text in self.packets.items():
            self.assertEqual(sha256(text.encode()).hexdigest(), digests[form])
            packets[form] = text.strip().split("\n\n")[1:]
            self.assertEqual(len(packets[form]), 8)
            self.assertEqual(text.count("Is that the right set?"), 4)
        for a, b in zip(*packets.values()):
            self.assertEqual(a.splitlines()[:2], b.splitlines()[:2])
            self.assertEqual(sorted((len(a.splitlines()), len(b.splitlines()))), [2, 3])

    def test_replay_recorded_model_runs(self):
        report = json.loads(REPORT.read_bytes())
        self.assertEqual(report["study"], study.STUDY)
        self.assertEqual(report["cases_sha256"], study.CASES)
        self.assertEqual(report["key_sha256"], study.KEY)
        self.assertEqual(report["model_sessions"], 2)
        self.assertEqual(report["forms"].keys(), self.packets.keys())
        self.assertEqual(report["item_order"], [row["id"] for _, row, _ in study.items("A")])
        for form, record in report["forms"].items():
            packet = self.packets[form]
            self.assertEqual(sha256(packet.encode()).hexdigest(), record["packet_sha256"])
            questions = packet.removeprefix(study.INSTRUCTIONS + "\n")
            self.assertEqual(sha256(questions.encode()).hexdigest(), record["questions_sha256"])
            assisted = [row["id"] for _, row, g in study.items(form) if g == "assisted"]
            self.assertEqual(assisted, record["assisted_items"])
            score = study.score(form, record["answers"])
            self.assertEqual(record["scores"], {g: score[g] for g in study.GROUPS})
        for group in study.GROUPS:
            a, b = [r["scores"][group] for r in report["forms"].values()]
            pooled = {field: a[field] + b[field] for field in a}
            self.assertEqual(report["pooled_scores"][group], pooled)
            self.assertEqual(pooled, dict(total=8, correct=8, missed_changes=0,
                                          unnecessary_changes=0, valid_examples=4))

    def test_frozen_relations_and_balance(self):
        from evaluation.blind.key import intended
        changed = {}
        for _, row, group in study.items("A"):
            name = row["id"]
            rule = study.parse(study.rattle.read(row["source"].encode()).clause)
            changed[name] = sum(rule(x, y) != intended(name, x, y) for x, y in study.pairs())
        self.assertEqual(changed, dict(passes=0, refill=25425, archive=110, retry=0,
                                       studio=0, channel=254, bids=1, pump=0))
        for form in ("A", "B"):
            for group in study.GROUPS:
                labels = [changed[row["id"]] > 0 for _, row, g in study.items(form) if group == g]
                self.assertCountEqual(labels, [False, False, True, True])
        # Compare the generated input, independently of each model's proposed example.
        coverage = json.loads(REPORT.read_bytes())["question_coverage"]
        examples = {}
        for form, packet in self.packets.items():
            items = packet.strip().split("\n\n")[1:]
            for text, (_, row, group) in zip(items, study.items(form)):
                name = row["id"]
                if not changed[name] or group != "assisted":
                    continue
                match = re.match(r"At \((\d+), (\d+)\)", text.splitlines()[-1])
                x, y = map(int, match.groups())
                rule = study.parse(study.rattle.read(row["source"].encode()).clause)
                allowed, expected = rule(x, y), intended(name, x, y)
                examples[name] = dict(form=form, inputs=[x, y], allowed=values(allowed),
                                      intended=values(expected), exposes_defect=allowed != expected)
        self.assertEqual(coverage["items"], examples)
        self.assertEqual(coverage["defective_rules"], len(examples))
        self.assertEqual(coverage["exposed"], sum(row["exposes_defect"] for row in examples.values()))
        self.assertEqual((coverage["exposed"], coverage["defective_rules"]), (2, 4))

    def test_rejects_modified_cases_and_key(self):
        with patch.object(Path, "read_bytes", return_value=b"{}"):
            for name, digest in (("cases.json", study.CASES), ("key.py", study.KEY)):
                with self.assertRaisesRegex(ValueError, "Changed study file"):
                    study.frozen(name, digest)

    def test_score_validates_either_direction_and_unseen_examples(self):
        lines = ["keep", "change 33 52 0", "change 255 0 255", "keep",
                 "keep", "change 94 94 0", "change 20 20 2", "keep"]
        with patch.object(sys, "stdin", StringIO("\n".join(lines))), redirect_stdout(StringIO()) as out:
            study.main(["A", "--score"])
        counts = dict(correct=4, total=4, missed_changes=0, unnecessary_changes=0, valid_examples=2)
        self.assertEqual(json.loads(out.getvalue()), dict(
            study=study.STUDY, form="A", plain=counts, assisted=counts))

    def test_decisions_and_examples_score_separately(self):
        # One false alarm, one missed change, one shared result, one omitted
        # example and a different valid example for the archive.
        lines = ["change 1 1 1", "keep", "change 0 243 200", "keep",
                 "keep", "change ?", "change 20 20 1", "keep"]
        self.assertEqual(study.score("B", lines), dict(
            study=study.STUDY, form="B",
            plain=dict(correct=3, total=4, missed_changes=0, unnecessary_changes=1, valid_examples=0),
            assisted=dict(correct=3, total=4, missed_changes=1, unnecessary_changes=0, valid_examples=1)))

    def test_rejects_bad_or_missing_input_before_scoring(self):
        for line in ("change", "skip", "keep 4", "change 1 2 256", "change 0 -1 3", "change 3.4 5 6"):
            with self.assertRaises(ValueError):
                study.score("A", [line] * 8)
        for n in (0, 7, 9):
            with self.assertRaises(ValueError):
                study.score("A", ["keep"] * n)


if __name__ == "__main__":
    unittest.main()
