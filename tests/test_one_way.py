import json
import sys
import unittest
from pathlib import Path

FOLDER = Path(__file__).resolve().parents[1] / "extensions" / "one-way"
sys.path.insert(0, str(FOLDER))
import build_one_way_tasks as build
import check_one_way as check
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


if __name__ == "__main__":
    unittest.main()
