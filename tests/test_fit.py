import unittest
try:
    import numpy
except ImportError:
    numpy=None
from ssaom.fit import fit,synthetic

@unittest.skipIf(numpy is None,"optional NumPy dependency unavailable")
class Fit(unittest.TestCase):
    def test_recovery(self):
        data,truth=synthetic()
        result=fit(data)
        self.assertTrue(result["converged"])
        for key in ("novel_x_coherent","yours","summary","self_excite"):
            self.assertGreater(result["coefficients"][key],0)
        for k,b in truth.items(): self.assertLess(abs(result["coefficients"][k]-b),.35)
    def test_rank_deficient(self):
        with self.assertRaisesRegex(ValueError,"not identifiable"):
            fit([{"novel":0,"coherent":0,"yours":0,"summary":0,"text":"neutral brilliant neutral"}])
