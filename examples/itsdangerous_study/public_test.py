import unittest
from itsdangerous.encoding import base64_encode, bytes_to_int, int_to_bytes, want_bytes


class PublicTests(unittest.TestCase):
    def test_ordinary_examples(self):
        self.assertEqual(want_bytes("abc"), b"abc")
        self.assertEqual(base64_encode(b"abc"), b"YWJj")
        self.assertEqual(int_to_bytes(256), b"\x01\x00")
        self.assertEqual(bytes_to_int(b"\x01\x00"), 256)
