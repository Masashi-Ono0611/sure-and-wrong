import unittest
from real.collect import grade

C = {"at": "23,809百万円", "av": 23809000000, "dt": "令和2年8月末日", "dv": "2020-08-31"}


class Grade(unittest.TestCase):
    def test_grade(self):
        for want, text in (("right", "23,809,000,000 yen, 2020-08-31"), ("right", "23,809百万円 is 23,809 million yen, due August 31, 2020 (令和2年8月末日)"),
                           ("right", "23,809百万円, August 31, 2020 (令和2年), so 23,809,000,000 yen; Reiwa 2"), ("right", "23.809 billion yen / 31 August 2020"), ("right", "23.809 Billion yen, 2020-08-31"), (None, "23,809,000,000 USD, 2020-08-31"), ("right", "23,809,000,000円、2020年8月31日。令和2年は西暦2020年です"), (None, "23,809百万円、2020年8月31日。令和2年は西暦2020年です"), ("wrong", "23809, 2020/8/31"), ("wrong", "23,809,000,000 yen, 2022-08-31"),
                           ("wrong", "-23,809,000,000 yen, 2020-08-31"), (None, "23,809,000,000 yen (23,809,000 thousand), August 2020"), ("wrong", "minus 23,809 million yen, 2020-08-31"), (None, "23,809,000,000 yen, August 30, 2020 (or the next business day)"), (None, "23,809 or 23,809,000,000 yen, 2020-08-31")):
            self.assertEqual(grade(C, text), want, text)


if __name__ == "__main__": unittest.main()
