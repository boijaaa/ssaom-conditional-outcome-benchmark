import collections
import json
import re
import runpy
import sys
import unittest
from pathlib import Path

FOLDER = Path(__file__).resolve().parents[1] / "extensions" / "two-maps"
sys.path.insert(0, str(FOLDER))
import two_maps as run


def load(name):
    return [json.loads(x) for x in (FOLDER / name).read_text(encoding="utf-8").splitlines() if x]


TASKS = load("two_maps_tasks.jsonl")
MODELS = {"qwen3-4b": "qwen3:4b-instruct-2507-q4_K_M", "ministral-3-8b": "ministral-3:8b"}


class TwoMapsTests(unittest.TestCase):
    def test_file_matches_generator(self):
        path = FOLDER / "two_maps_tasks.jsonl"
        before = path.read_bytes()
        try:
            runpy.run_path(str(FOLDER / "build_two_maps.py"), run_name="__main__")
            self.assertEqual(path.read_bytes(), before)
        finally:
            path.write_bytes(before)

    def test_gold_from_the_text_alone(self):
        self.assertEqual(168, len({t["prompt"] for t in TASKS}))
        for t in TASKS:
            x, sign, k = re.search(r"The (\w+) number is always the \w+ number (plus|minus) (\d+)\.", t["prompt"]).groups()
            k = int(k) if sign == "plus" else -int(k)
            values = {int(v) if kind == x else int(v) + k
                      for kind, v in re.findall(r"'s note: .+? with (\w+) number (\d+)\.", t["prompt"])}
            agree = len(values) == 1
            want = ("yes" if agree else "no") if t["form"] == "check" else (min(values) if agree else "none")
            self.assertEqual(t["gold"], want, t["id"])
            self.assertEqual(t["case"] == "clash", not agree)

    def test_reports_come_from_the_stored_answers(self):
        for name, model in MODELS.items():
            with self.subTest(name):
                rows = {r["id"]: r["answer"] for r in load(f"answers/{name}.jsonl")}
                self.assertEqual(set(rows), {t["id"] for t in TASKS})
                self.assertEqual(run.report(TASKS, rows, model), (FOLDER / "reports" / f"{name}.md").read_text(encoding="utf-8"))

    def test_readme_counts(self):
        want = {"qwen3-4b": {"direct": 16, "converted": 3, "other": 5}, "ministral-3-8b": {"direct": 19, "converted": 2, "other": 2, "none": 1}}
        slips = collections.Counter()
        for name, counts in want.items():
            rows = {r["id"]: r["answer"] for r in load(f"answers/{name}.jsonl")}
            clash = [t for t in TASKS if t["case"] == "clash" and t["form"] == "plain"]
            kind = {t["id"]: run.classify(t, rows[t["id"]]) for t in clash}
            self.assertEqual(counts, dict(collections.Counter(kind.values())))
            for t in clash:
                if kind[t["id"]] == "converted":
                    self.assertFalse(t["direct_first"])
                if kind[t["id"]] == "other":
                    k = int(re.search(r"(?:plus|minus) (\d+)\.", t["prompt"]).group(1))
                    k = k if " plus " in t["prompt"] else -k
                    raw, n = t["converted"] - k, int(run.read_value(rows[t["id"]])[1])
                    slips["direct converted" if abs(n - t["direct"]) == abs(k) else "wrong way" if n == raw - k
                          else "copied" if n == raw else "?"] += 1
        self.assertEqual({"direct converted": 5, "wrong way": 1, "copied": 1}, dict(slips))


if __name__ == "__main__":
    unittest.main()
