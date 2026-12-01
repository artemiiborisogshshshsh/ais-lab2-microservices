
import os
import unittest

from unittest.mock import patch

from api_gateway.rate_limit import read_positive_int


class TestRateLimitConfig(unittest.TestCase):

    @patch.dict(os.environ, {}, clear=True)
    def test_default_general_limit(self):
        self.assertEqual(
            read_positive_int(
                "RATE_LIMIT_GENERAL", 100
            ),
            100,
        )

    @patch.dict(os.environ, {}, clear=True)
    def test_default_login_limit(self):
        self.assertEqual(
            read_positive_int(
                "RATE_LIMIT_LOGIN", 5
            ),
            5,
        )

    @patch.dict(
        os.environ,
        {"RATE_LIMIT_GENERAL": "1000000"},
    )
    def test_custom_general_limit(self):
        self.assertEqual(
            read_positive_int(
                "RATE_LIMIT_GENERAL", 100
            ),
            1000000,
        )

    @patch.dict(
        os.environ,
        {"RATE_LIMIT_LOGIN": "100000"},
    )
    def test_custom_login_limit(self):
        self.assertEqual(
            read_positive_int(
                "RATE_LIMIT_LOGIN", 5
            ),
            100000,
        )

    @patch.dict(
        os.environ,
        {"RATE_LIMIT_GENERAL": "0"},
    )
    def test_zero_limit_rejected(self):
        with self.assertRaises(ValueError):
            read_positive_int(
                "RATE_LIMIT_GENERAL", 100
            )

    @patch.dict(
        os.environ,
        {"RATE_LIMIT_LOGIN": "-1"},
    )
    def test_negative_limit_rejected(self):
        with self.assertRaises(ValueError):
            read_positive_int(
                "RATE_LIMIT_LOGIN", 5
            )

    @patch.dict(
        os.environ,
        {"RATE_LIMIT_GENERAL": "invalid"},
    )
    def test_invalid_limit_rejected(self):
        with self.assertRaises(ValueError):
            read_positive_int(
                "RATE_LIMIT_GENERAL", 100
            )


if __name__ == "__main__":
    unittest.main(verbosity=2)
