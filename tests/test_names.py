"""
Name decoding regression tests (no save needed).

    python -m unittest tests.test_names

Raw forms below are real first_name values from a 1.21 save (867 start).
"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from ck3.names import decode_name


class DecodeName(unittest.TestCase):
    CASES = {
        # existing behaviour
        "LorcA_n": "Lorcán",
        "O_lafr": "Ólafr",
        "CU__Uladh": "Cú Uladh",
        "KiliC_": "Kiliç",
        "Daheng_5927_4EA8": "Daheng大亨",
        "Mpu_Daksa": "Mpu Daksa",
        "Tai_Timur": "Tai Timur",
        # thorn: word-initial T_
        "T_orfinnr": "Þorfinnr",
        "T_yri": "Þyri",
        "T_orsteinn": "Þorsteinn",
        # eth: medial/final T_
        "SigurT_r": "Sigurðr",
        "GuT_mundr": "Guðmundr",
        "AuT_r": "Auðr",
        "GyT_a": "Gyða",
        "SigfriT_": "Sigfrið",
        "GerT_r": "Gerðr",
        "HrO_T_geirr": "Hróðgeirr",
        "GuT_rO_T_r": "Guðróðr",
        "FrO_T_i": "Fróði",
        # eth: D_
        "HafrI_D_r": "Hafríðr",
        "RO_gnfrI_D_r": "Rógnfríðr",
        "HO_rD_r": "Hórðr",
        "MA_lmfrI_D_r": "Málmfríðr",
        # all-caps keys keep underscore-as-separator
        "EAST_FRANCIA": "EAST FRANCIA",
        # unaffected plain names
        "Sigurdr": "Sigurdr",
        "Haraldr": "Haraldr",
    }

    def test_cases(self):
        for raw, want in self.CASES.items():
            with self.subTest(raw=raw):
                self.assertEqual(decode_name(raw), want)


if __name__ == "__main__":
    unittest.main()
