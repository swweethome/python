import unittest
from text_utils import is_palindrome


class TestPalindrome(unittest.TestCase):

    def test_simple_palindrome(self):
        self.assertTrue(is_palindrome("казак"))

    def test_phrase_with_punctuation(self):
        self.assertTrue(is_palindrome("Я иду с мечем, судия!"))

    def test_not_palindrome(self):
        self.assertFalse(is_palindrome("Программирование"))

    def test_empty_string(self):
        self.assertTrue(is_palindrome(""))

    def test_mixed_case(self):
        self.assertTrue(is_palindrome("LeVeL"))


if __name__ == "__main__":
    unittest.main()