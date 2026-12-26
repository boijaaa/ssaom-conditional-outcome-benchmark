import json
import re
import runpy
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / "extensions"
FOLDER = ROOT / "on-paper"
sys.path.insert(0, str(FOLDER))
import on_paper as run


def load(path):
    return [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines() if x]


TASKS = load(FOLDER / "on_paper_tasks.jsonl")
MODELS = {"qwen3-4b": "qwen3:4b-instruct-2507-q4_K_M", "ministral-3-8b": "ministral-3:8b"}


def stored(name):
    return {r["id"]: r["answer"] for r in load(FOLDER / "answers" / f"{name}.jsonl")}


class OnPaperTests(unittest.TestCase):
    def test_file_matches_generator(self):
        path = FOLDER / "on_paper_tasks.jsonl"
        before = path.read_bytes()
        try:
            runpy.run_path(str(FOLDER / "build_on_paper.py"), run_name="__main__")
            self.assertEqual(path.read_bytes(), before)
        finally:
            path.write_bytes(before)

    def test_questions_come_from_one_way_round_2(self):
        source = {r["id"]: r for r in load(ROOT / "one-way" / "one_way_v2_tasks.jsonl")}
        form = {"double": "unmet/4", "double_met": "met/4", "plain": "unmet/1"}
        self.assertEqual(288, len({t["prompt"] for t in TASKS}))
        for t in TASKS:
            old = source[f'{t["theme"]}/single/{form[t["case"]]}']
            self.assertEqual((old["gold"], old["roles"]), (t["gold"], t["roles"]))
            if t["way"] == "base":
                self.assertEqual(old["prompt"], t["prompt"])

    def test_reports_come_from_the_stored_answers(self):
        for name, model in MODELS.items():
            with self.subTest(name):
                rows = stored(name)
                self.assertEqual(set(rows), {t["id"] for t in TASKS})
                self.assertEqual(run.report(TASKS, rows, model), (FOLDER / "reports" / f"{name}.md").read_text(encoding="utf-8"))

    def test_rewording_counts_in_readme(self):
        plain = {n: {i: re.sub(r"[*_`\"]", "", a).lower() for i, a in stored(n).items()} for n in MODELS}
        for name, count in (("qwen3-4b", 1), ("ministral-3-8b", 14)):
            self.assertEqual(count, sum("only if" in a for i, a in plain[name].items() if i.endswith("/double/write")))
        for t in TASKS:
            if t["way"] == "write":
                rule = re.search(r"Rule: (if .+?)\.", t["prompt"]).group(1).lower()
                for name in MODELS:
                    self.assertIn(rule, plain[name][t["id"]])


if __name__ == "__main__":
    unittest.main()
