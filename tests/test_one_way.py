import json
import sys
import unittest
from pathlib import Path

FOLDER = Path(__file__).resolve().parents[1] / "extensions" / "one-way"
sys.path.insert(0, str(FOLDER))
import build_one_way_tasks as build
import check_one_way as check
import one_way as v1
import one_way_v2 as v2
import one_way_v3 as v3


def answers(tasks, choose):
    return {t["id"]: json.dumps({"outcome": {r: k for k, r in t["roles"].items()}[choose(t)]}) for t in tasks}


class OneWayTests(unittest.TestCase):
    def test_files_match_generator(self):
        for name, make in build.ROUNDS.items():
            with self.subTest(name):
                self.assertEqual((FOLDER / name).read_text(encoding="utf-8"), build.text(make))

    def test_gold(self):
        for name, size in check.FILES.items():
            with self.subTest(name):
                self.assertEqual(check.check(check.load(name)), size)

    def test_check_catches_a_wrong_gold(self):
        tasks = check.load("one_way_v3_tasks.jsonl")
        tasks[0]["gold"] = "B" if tasks[0]["gold"] == "A" else "A"
        with self.assertRaises(AssertionError):
            check.check(tasks)

    def test_rounds_share_no_theme(self):
        themes = [{t["theme"] for t in check.load(n)} for n in check.FILES]
        self.assertEqual(len(set.union(*themes)), sum(map(len, themes)))

    def test_verdicts_separate_the_kinds_of_error(self):
        two = check.load("one_way_v2_tasks.jsonl")
        for forms, words in (((4,), "同じ not がある"), ((4, 6), "両方が否定だと崩れる"),
                             ((4, 5, 6), "否定の数"), ((), "再現したと言えない")):
            with self.subTest(forms):
                got = answers(two, lambda t: "happens" if t["applies"] == "met" or t["form"] in forms else "stays")
                self.assertIn(words, v2.report(two, got, "test"))
        three = check.load("one_way_v3_tasks.jsonl")
        for kinds, words in ((("opposite",), "反対語だけで崩れた。"), (("opposite", "sibling"), "同じ種類の言葉"),
                             (("opposite", "sibling", "unrelated"), "中身が違っても"), ((), "再現したと言えない")):
            with self.subTest(kinds):
                def choose(t):
                    fires = t["roles"][t["gold"]] == "fires"
                    return "fires" if fires or (t["rule"] == t["fact"] == "not" and t["relation"] in kinds) else "other"
                self.assertIn(words, v3.report(three, answers(three, choose), "test"))

    def test_reports_come_from_the_stored_answers(self):
        rounds = {"v1": (v1, "one_way_tasks.jsonl"), "v2": (v2, "one_way_v2_tasks.jsonl"),
                  "v3": (v3, "one_way_v3_tasks.jsonl")}
        for number, (module, file) in rounds.items():
            tasks = check.load(file)
            for name, model in (("qwen3-4b", "qwen3:4b-instruct-2507-q4_K_M"), ("ministral-3-8b", "ministral-3:8b")):
                with self.subTest(f"{number} {name}"):
                    rows = check.load(f"answers/{number}-{name}.jsonl")
                    self.assertEqual(sorted(r["id"] for r in rows), sorted(t["id"] for t in tasks))
                    self.assertEqual(module.report(tasks, {r["id"]: r["answer"] for r in rows}, model),
                                     (FOLDER / "reports" / f"{number}-{name}.md").read_text(encoding="utf-8"))

    def test_counts_by_option_position(self):
        """README の、3回目を選択肢の位置ごとに分けた表"""
        tasks = check.load("one_way_v3_tasks.jsonl")
        table = {"qwen3-4b": {"opposite": (5, 13, 10), "sibling": (14, 16, 16), "unrelated": (1, 3, 15)},
                 "ministral-3-8b": {"opposite": (12, 13, 7), "sibling": (16, 16, 13), "unrelated": (13, 10, 9)}}
        for name, rows in table.items():
            got = {r["id"]: v3.read_letter(r["answer"]) for r in check.load(f"answers/v3-{name}.jsonl")}
            for relation, counts in rows.items():
                with self.subTest(f"{name} {relation}"):
                    asked = [t for t in tasks if t["rule"] == t["fact"] == "not" and t["relation"] == relation]
                    self.assertEqual(counts, tuple(sum(got[t["id"]] == k and t["roles"][k] == "fires" for t in asked)
                                                   for k in "ABC"))

    def test_round2_counts_by_option_position(self):
        """README の、2回目を選択肢の位置ごとに分けた表と、ほかの形は 0 か 1 という説明"""
        tasks = [t for t in check.load("one_way_v2_tasks.jsonl") if t["block"] == "single" and t["applies"] == "unmet"]
        table = {"qwen3-4b": {4: (6, 5, 8), 6: (6, 6, 8), 7: (0, 0, 0)}, "ministral-3-8b": {4: (8, 5, 6), 6: (7, 5, 5), 7: (2, 2, 0)}}
        for name, rows in table.items():
            got = {r["id"]: v2.read_letter(r["answer"]) for r in check.load(f"answers/v2-{name}.jsonl")}
            for form in v2.NAMES:
                with self.subTest(f"{name} {form}"):
                    counts = tuple(sum(t["form"] == form and got[t["id"]] == k and t["roles"][k] == "happens"
                                       for t in tasks) for k in "ABC")
                    if form in rows:
                        self.assertEqual(counts, rows[form])
                    else:
                        self.assertLessEqual(max(counts), 1)

    def test_round2_rerun_counts(self):
        """README の、2回目をもう一度解かせたときの数"""
        tasks = check.load("one_way_v2_tasks.jsonl")
        for name, changed in (("qwen3-4b", 10), ("ministral-3-8b", 4)):
            with self.subTest(name):
                first, again = ({r["id"]: r["answer"] for r in check.load(f"answers/{kind}-{name}.jsonl")}
                                for kind in ("v2", "v2-rerun"))
                self.assertEqual(set(first), set(again))
                self.assertEqual(changed, sum(v2.read_letter(first[i]) != v2.read_letter(again[i]) for i in first))
                self.assertEqual([19, 18], [v2.Result(tasks, a).count("single", "unmet", 4, "happens") for a in (first, again)])


if __name__ == "__main__":
    unittest.main()
