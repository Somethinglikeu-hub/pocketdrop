"""Tests for the PIN helpers. They need nothing outside the standard library."""

import importlib.util
import unittest
from pathlib import Path

# Load the file directly: importing the package would import Flask.
_path = Path(__file__).resolve().parent.parent / "pocketdrop" / "auth.py"
_spec = importlib.util.spec_from_file_location("pocketdrop_auth", _path)
auth = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(auth)


class CheckPinTests(unittest.TestCase):
    def test_match_and_mismatch(self):
        self.assertTrue(auth.check_pin("1234", "1234"))
        self.assertFalse(auth.check_pin("1235", "1234"))
        self.assertFalse(auth.check_pin("", "1234"))

    def test_non_ascii_input_is_rejected_without_an_error(self):
        self.assertFalse(auth.check_pin("şifre", "1234"))
        self.assertFalse(auth.check_pin("\ud800", "1234"))

    def test_missing_configured_pin_never_matches(self):
        self.assertFalse(auth.check_pin("None", None))
        self.assertFalse(auth.check_pin("", ""))


class GeneratePinTests(unittest.TestCase):
    def test_six_digits_and_not_constant(self):
        pins = {auth.generate_pin() for _ in range(50)}
        self.assertTrue(all(len(pin) == 6 and pin.isdigit() for pin in pins))
        self.assertGreater(len(pins), 1)


class AttemptLimiterTests(unittest.TestCase):
    def setUp(self):
        self.now = 1000.0
        self.limiter = auth.AttemptLimiter(max_failures=3, block_seconds=60, clock=lambda: self.now)

    def wrong(self, address, times):
        for _ in range(times):
            self.limiter.record_failure(address)

    def test_blocks_only_after_the_limit(self):
        self.wrong("a", 2)
        self.assertEqual(self.limiter.retry_after("a"), 0)
        self.wrong("a", 1)
        self.assertEqual(self.limiter.retry_after("a"), 60)

    def test_other_addresses_are_not_blocked(self):
        self.wrong("a", 3)
        self.assertEqual(self.limiter.retry_after("b"), 0)

    def test_block_ends(self):
        self.wrong("a", 3)
        self.now += 59.5
        self.assertEqual(self.limiter.retry_after("a"), 1)
        self.now += 0.5
        self.assertEqual(self.limiter.retry_after("a"), 0)

    def test_success_clears_the_count(self):
        self.wrong("a", 2)
        self.limiter.reset("a")
        self.wrong("a", 2)
        self.assertEqual(self.limiter.retry_after("a"), 0)


if __name__ == "__main__":
    unittest.main()
