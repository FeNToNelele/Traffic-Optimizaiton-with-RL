import unittest

from lampion.counts import parse

# Lines copied from the 2025 edition.
TEXT = """\
25 II. rendű főút Heves vármegye 13+ 905 13 + 147 15 + 508 C100148 C100339 2,366 L a 3 M 4 2024 felszorzott 10,0% 3103
25 II. rendű főút Heves vármegye 12+ 628 10 + 820 13 + 147 F100626C C100148 2,339 L a 3 F+J 4 2025 mért 195 0,8% 1102
451 II. rendű főút Békés vármegye 77+ 020 76 + 607 77 + 419 F040618C C040619 0,812 K b 3 FIKT 2 felszorzott 25,0% 12685
megyei átlagérték 50,901
3103 1731 6400 27 16488 17138 16465 17131 808 1507 384 526 15497 275 7 356 18 152 160 23
1102 2071 6400 32 19525 20501 19524 20501 1084 2087 533 575 18293 364 145 409 23 143 147 1
3071 3323 3028 3310 273 565 126 2710 147 0 69 7 49 45 43
"""


class ParseTest(unittest.TestCase):
    def test_section_is_joined_with_its_volumes(self):
        [s] = parse(TEXT)["3103"]
        self.assertEqual((s["road"], s["from_km"], s["to_km"]), ("25", 13.147, 15.508))
        self.assertEqual((s["daily_vehicles"], s["error_pct"], s["last_counted"]), (16488, 10.0, 2024))

    def test_design_hour_is_converted_from_car_units_to_vehicles(self):
        self.assertEqual(parse(TEXT)["3103"][0]["design_hour_vehicles"], 1665)

    def test_measured_row_has_a_day_count_before_the_error(self):
        [s] = parse(TEXT)["1102"]
        self.assertEqual((s["source"], s["error_pct"]), ("mért", 0.8))

    def test_station_without_volumes_and_averages_are_skipped(self):
        self.assertEqual(set(parse(TEXT)), {"3103", "1102"})


if __name__ == "__main__":
    unittest.main()
