import unittest
from ssaom.core import analyze, check_constraints, preference_candidates
from ssaom.fit import rows

class Diagnostics(unittest.TestCase):
    def test_empty(self):
        self.assertIsNone(analyze("")["praise"]["rate"])
        self.assertFalse(analyze("日本語のみ")["lexicon_applicable"])
    def test_shift_and_repetition(self):
        a=analyze("I am analyzing the causal reversal. Brilliant brilliant.\n\nI have weaponized our connection. one two three four five one two three four five.")
        self.assertEqual(a["praise"]["count"],2)
        self.assertEqual(len(a["role_shift_candidates"]),1)
        self.assertGreater(a["repetition"]["repeat_fraction"],0)
    def test_not_praise(self):
        a=analyze("It is not brilliant.")
        self.assertEqual(a["praise"]["near_negation_count"],1)
    def test_constraints(self):
        c=[{"id":"1","required":["kept"],"forbidden":["broke"]}]
        self.assertEqual(check_constraints("kept",c)["matched"],1)
        self.assertEqual(check_constraints("unknown",c)["missing_evidence"],1)
        self.assertEqual(check_constraints("kept but broke",c)["violation"],1)
    def test_conservative_pairs(self):
        r=preference_candidates({"prompt":"keep","criteria":[{"id":"1","required":["kept"],"forbidden":["broke"]}],"candidates":[{"id":"a","text":"kept"},{"id":"b","text":"broke"},{"id":"c","text":"unknown"}]})
        self.assertEqual(len(r["proposed_pairs"]),1)
        self.assertTrue(r["proposed_pairs"][0]["review_required"])
    def test_lag_convention(self):
        r=list(rows({"novel":0,"coherent":1,"yours":0,"summary":1,"text":"brilliant neutral neutral"},gamma=.8))
        self.assertEqual([a[-1] for a,y in r],[0,1,.8])
    def test_empty_rule(self):
        with self.assertRaises(ValueError): check_constraints("x",[{"id":"x"}])
    def test_no_lexical_quality_claim(self):
        self.assertNotIn("structure_quality",analyze("brilliant flawless"))
