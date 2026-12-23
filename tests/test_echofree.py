import contextlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path

FOLDER = Path(__file__).resolve().parents[1] / "extensions" / "echo-free"
sys.path.insert(0, str(FOLDER))
import build_echofree_tasks as build
import check_echofree as check
import ssaom_echofree as run

FLIP = {"A": "B", "B": "A"}


class EchoFreeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tasks = check.new_tasks()

    def answers(self, choose):
        return {t["id"]: {"id": t["id"], "text": json.dumps(choose(t)), "done_reason": "stop"} for t in self.tasks}

    def test_file_matches_generator(self):
        self.assertEqual(self.tasks, build.build())

    def test_gold_pairs_and_balance(self):
        self.assertEqual(len(check.check(self.tasks)), 96)

    def test_check_catches_a_wrong_gold(self):
        broken = json.loads(json.dumps(self.tasks))
        broken[0]["gold"]["outcome"] = FLIP[broken[0]["gold"]["outcome"]]
        with self.assertRaises(AssertionError):
            check.check(broken)

    def test_outcome_shortcuts_get_exactly_half(self):
        scores = [check.shortcuts(t["prompt"], t["gold"]) for t in self.tasks]
        for name in scores[0]:
            total = sum(s[name] for s in scores)
            if name.startswith("cause"):
                self.assertTrue(.45 <= total / 192 <= .55, name)
            else:
                self.assertEqual(total, 96, name)

    def test_original_100_can_be_echoed(self):
        name = "outcome：今回の文と同じ文をルールから探す"
        old = check.old_tasks()
        self.assertEqual(sum(check.shortcuts(t["prompt"], t["gold_answers"])[name] for t in old), len(old))

    def test_pairs_separate_the_kinds_of_error(self):
        always_exception = lambda t: {**t["gold"], "outcome": t["gold"]["outcome"] if t["applies"] == "exception" else FLIP[t["gold"]["outcome"]]}
        cases = {"right": (lambda t: t["gold"], 2, 2, {2: 48}),
                 "drops not": (lambda t: check.solve(t["prompt"], ignore_not=True), 2, 0, {0: 48}),
                 "ignores the value": (always_exception, 1, 1, {})}
        for name, (choose, plain, negated, moved) in cases.items():
            with self.subTest(name):
                rows = run.grade(self.tasks, self.answers(choose))
                got = run.pairs(rows)
                self.assertEqual((set(got["plain"].values()), set(got["not"].values())), ({plain}, {negated}))
                self.assertEqual(dict(run.after_plain(rows)), moved)

    def test_unreadable_answers_count_as_wrong(self):
        answers = self.answers(lambda t: t["gold"])
        answers[self.tasks[0]["id"]]["text"] = "I think A."
        answers[self.tasks[1]["id"]]["done_reason"] = "length"
        text = run.report(self.tasks, answers, "test")
        self.assertIn("読めない回答 2", text)
        self.assertIn("結果 190/192", text)

    def test_report_waits_for_all_answers(self):
        answers = self.answers(lambda t: t["gold"])
        del answers[self.tasks[0]["id"]]
        self.assertIn("まだ全部終わっていない", run.report(self.tasks, answers, "test"))

    def test_reports_come_from_the_stored_answers(self):
        for name, model in (("qwen3-4b", "qwen3:4b-instruct-2507-q4_K_M"), ("ministral-3-8b", "ministral-3:8b")):
            with self.subTest(name):
                answers = {r["id"]: r for r in check.load(FOLDER / "answers" / f"{name}.jsonl")}
                stored = (FOLDER / "reports" / f"{name}.md").read_text(encoding="utf-8")
                self.assertEqual(run.report(self.tasks, answers, model) + "\n", stored)

    def test_default_100_invariant_errors_are_all_in_the_contradictory_prompts(self):
        self.assertEqual(check.rerun("ministral-3-8b"), {True: (20, 46), False: (54, 54)})
        self.assertEqual(check.rerun("qwen3-4b"), {True: (4, 46), False: (54, 54)})

    def test_parse(self):
        good = '{"invariant": "A", "cause": "B", "outcome": "A"}'
        self.assertEqual(run.parse(f"```json\n{good}\n```"), json.loads(good))
        for bad in ("", "A, B, A", '{"invariant": "A"}', '{"invariant": "A", "cause": "B", "outcome": "C"}', f"Sure! {good}"):
            self.assertIsNone(run.parse(bad), bad)

    def test_interrupted_run_resumes(self):
        asked = []

        def fake_api(port, path, data=None):
            if path == "/api/tags":
                return {"models": [{"name": "test:1", "digest": "d"}]}
            if len(asked) == stop:
                raise OSError("stopped")
            asked.append(data["prompt"])
            return {"response": json.dumps(gold[data["prompt"]]), "done_reason": "stop"}

        gold = {t["prompt"]: t["gold"] for t in self.tasks}
        original, argv = run.api, sys.argv
        quiet = io.StringIO()
        with tempfile.TemporaryDirectory() as folder, contextlib.redirect_stdout(quiet), contextlib.redirect_stderr(quiet):
            run.api, sys.argv = fake_api, ["x", "--model", "test:1", "--out", folder]
            try:
                stop = 5
                with self.assertRaises(SystemExit):
                    run.main()
                with (Path(folder) / "answers.jsonl").open("a", encoding="utf-8") as fh:
                    fh.write('{"id": "half-writ')
                stop = None
                run.main()
            finally:
                run.api, sys.argv = original, argv
            report = (Path(folder) / "report.md").read_text(encoding="utf-8")
        self.assertEqual(len(asked), 192)
        self.assertEqual(len(set(asked)), 192)
        self.assertIn("結果 192/192", report)


if __name__ == "__main__":
    unittest.main()
