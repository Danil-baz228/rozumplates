import unittest

from bot.utils import ValidationError, expand_pack_patterns, normalize_number


class UtilsTest(unittest.TestCase):
    def test_normalize_number(self):
        self.assertEqual(normalize_number("7"), "0007")
        self.assertEqual(normalize_number("007"), "0007")
        self.assertEqual(normalize_number("6006"), "6006")

    def test_expand_repeated_digit_patterns(self):
        self.assertEqual(
            expand_pack_patterns("1001-9009"),
            ["1001", "2002", "3003", "4004", "5005", "6006", "7007", "8008", "9009"],
        )
        self.assertEqual(
            expand_pack_patterns("0110-0990"),
            ["0110", "0220", "0330", "0440", "0550", "0660", "0770", "0880", "0990"],
        )

    def test_expand_single_position_patterns(self):
        self.assertEqual(
            expand_pack_patterns("0100-0900"),
            ["0100", "0200", "0300", "0400", "0500", "0600", "0700", "0800", "0900"],
        )
        self.assertEqual(
            expand_pack_patterns("0010-0090"),
            ["0010", "0020", "0030", "0040", "0050", "0060", "0070", "0080", "0090"],
        )

    def test_rejects_wide_numeric_ranges(self):
        with self.assertRaises(ValidationError):
            expand_pack_patterns("4099-5199")


if __name__ == "__main__":
    unittest.main()
