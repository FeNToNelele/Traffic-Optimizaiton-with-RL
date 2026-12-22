import unittest

from lampion.day_levels import parse


def table(rows):
    lines = ["Havi átlagos napi forgalom 2025", "   2501      3+ 611    Eger      6384     Heves Vármegyei Igazgatóság   F+J"]
    for i, n in enumerate(rows):
        lines.append(f"  {('Átlagos', 'Vasárnap', 'Hétköznap')[i % 3]}   {n + 30}  {n + 400}  {n}  {n + 380}  105  6645")
        lines.append("      133     23")  # the PDF puts the small columns on lines of their own
    return "\n".join(lines)


JANUARY, OTHER, YEAR = [6900, 4400, 7600], [8300, 6300, 9100], [8183, 6142, 8975]


class DayLevelsTest(unittest.TestCase):
    def test_levels_are_relative_to_the_average_weekday(self):
        levels = parse(table(JANUARY + OTHER * 11 + YEAR))["6384"]
        self.assertAlmostEqual(levels["weekday"][0], 7600 / 8975)
        self.assertAlmostEqual(levels["sunday"][11], 6300 / 8975)
        self.assertEqual(len(levels["weekday"]), 12)

    def test_table_with_a_missing_row_is_left_out(self):
        self.assertEqual(parse(table((JANUARY + OTHER * 11 + YEAR)[1:])), {})

    def test_mixed_up_rows_are_left_out(self):
        self.assertEqual(parse(table(JANUARY[::-1] + OTHER * 11 + YEAR)), {})


if __name__ == "__main__":
    unittest.main()
