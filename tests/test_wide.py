"""Exercise the wide corpus, real-call protocol and independent outcome key."""
from importlib.util import find_spec
import unittest
from unittest.mock import patch

from discovery.symbolic import evaluate_pair, load
import run_wide as wide


def case(name):
    return load(wide.HERE / "cases" / f"{name}.json")


class Wide(unittest.TestCase):
    def test_replay_without_z3_or_rust(self):
        with patch.object(wide, "analyze") as solve, patch.object(wide, "compile_and_check") as rust:
            result = wide.run(replay=True)
            solve.assert_not_called()
            rust.assert_not_called()
        rows = result["cases"]
        self.assertEqual(len(rows), 8)
        self.assertEqual(result["calls"], 10042)
        self.assertEqual({k for k, v in rows.items() if v["status"] == "fail"},
                         {"pages", "deadline", "range"})
        self.assertEqual(rows["pages"]["seeded"], {"rows": 512, "differences": 0})
        self.assertEqual(rows["pages"]["boundary"]["differences"], 4095)

    def test_page_threshold_and_maximum(self):
        pages = case("pages")
        aligned = 2**64 - 4096
        count = 2**52 - 1
        self.assertEqual(evaluate_pair(pages, {"size": aligned}), (count, count))
        for size in (aligned + 1, 2**64 - 1):
            self.assertEqual(evaluate_pair(pages, {"size": size}), (count + 1, count))

    def test_composite_policies(self):
        maximum = 2**32 - 1
        self.assertEqual(evaluate_pair(case("allocation"), {"payload": maximum, "header": 1}),
                         (maximum, maximum))
        self.assertEqual(evaluate_pair(case("quota"), {"used": 1029, "free": 4, "cap": 2}), (1, 2))
        self.assertEqual(evaluate_pair(case("quota"), {"used": 1029, "free": 4, "cap": 1}), (1, 1))
        self.assertEqual(evaluate_pair(case("range"), {"start": 2, "end": 3, "cap": 1}), (0, 1))
        with self.assertRaises(ValueError):
            evaluate_pair(case("range"), {"start": 2, "end": 1, "cap": 1})

    def test_accepts_alternative_valid_witness_and_rejects_corruption(self):
        key = load(wide.HERE / "key.json")["mean"]
        row = load(wide.HERE / "observations.json")["cases"]["mean"]
        witness = dict(inputs={"x": 42, "y": 43}, before=42, after=43)
        row["queries"]["difference"]["witness"] = witness
        calls = []
        wide.witnesses(case("mean"), key, row, calls)
        self.assertIn((b"mean 42 43\n", b"42 43\n"), calls)
        witness["before"] = 43
        with self.assertRaisesRegex(ValueError, "Invalid witness"):
            wide.witnesses(case("mean"), key, row, [])

    def test_unknown_or_missing_query_is_never_an_expected_failure(self):
        key = load(wide.HERE / "key.json")["pages"]
        row = load(wide.HERE / "observations.json")["cases"]["pages"]
        row["queries"]["difference"] = {"status": "unknown"}
        with self.assertRaisesRegex(ValueError, "unknown"):
            wide.witnesses(case("pages"), key, row, [])
        row["queries"].pop("difference")
        with self.assertRaisesRegex(ValueError, "changed queries"):
            wide.witnesses(case("pages"), key, row, [])

    def test_rust_must_return_every_pair_in_order(self):
        calls = [(b"mean 0 1\n", b"0 1\n"), (b"mean 0 2\n", b"1 1\n")]
        wide.compare_outputs(calls, b"0 1\n1 1\n")
        for invalid in (b"0 1\n", b"1 1\n0 1\n", b"0 0\n1 1\n", b"0 1\n1 1\n!"):
            with self.assertRaises(ValueError):
                wide.compare_outputs(calls, invalid)

    def test_changed_source_fails_before_cargo(self):
        def altered(path):
            result = load(path)
            if path.name == "observations.json":
                result["files_sha256"]["src/main.rs"] = "wrong"
            return result

        with patch.object(wide, "load", side_effect=altered), patch.object(wide, "compile_and_check") as rust:
            with self.assertRaisesRegex(ValueError, "Changed Rust source"):
                wide.run(live=True)
            rust.assert_not_called()

    @unittest.skipUnless(find_spec("z3"), "requires z3-solver")
    def test_all_fresh_queries_and_witnesses_reach_live_adapter(self):
        with patch.object(wide, "compile_and_check", return_value=["test"]) as rust:
            result = wide.run(live=True)
        sources, calls = rust.call_args.args
        self.assertTrue(set(wide.CRATE) <= sources.keys())
        self.assertEqual(len(calls), 10042)
        queries = [q for row in result["cases"].values() for q in row["queries"].values()]
        self.assertEqual(len(queries), 48)
        self.assertEqual(sum(q["status"] == "sat" for q in queries), 22)
        for name, row in result["cases"].items():
            for query in row["queries"].values():
                if query["status"] == "sat":
                    w = query["witness"]
                    values = [w["inputs"][key] for key in case(name)["inputs"]]
                    self.assertIn((wide.encode(name, values), f"{w['before']} {w['after']}\n".encode()),
                                  calls)


if __name__ == "__main__":
    unittest.main()
