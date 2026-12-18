import unittest

from checker import check, load_cases, split_claims


def verdicts(reference, answer):
    return [r.verdict for r in check(reference, answer)]


class BundledCases(unittest.TestCase):
    def test_every_case_gets_its_expected_verdicts(self):
        reference, cases = load_cases()
        for case in cases:
            with self.subTest(case["name"]):
                self.assertEqual(verdicts(reference, case["answer"]), case["expected"])


class EdgeCases(unittest.TestCase):
    def test_empty_answer_has_no_claims(self):
        self.assertEqual(check("Some policy.", ""), [])

    def test_empty_reference_supports_nothing(self):
        self.assertEqual(verdicts("", "Refunds take 5 days."), ["UNSUPPORTED"])

    def test_decimal_does_not_split_a_sentence(self):
        self.assertEqual(split_claims("It costs $4.99 today. Pay now."),
                         ["It costs $4.99 today.", "Pay now."])

    def test_number_words_match_digits(self):
        self.assertEqual(verdicts("Returns close after 30 days.",
                                  "Returns close after thirty days."), ["SUPPORTED"])

    def test_number_absent_from_reference_is_never_supported(self):
        reference = "Standard shipping is tracked and insured for domestic orders."
        answer = "Standard shipping is tracked and insured for domestic orders over $50."
        self.assertEqual(verdicts(reference, answer), ["PARTIAL"])

    def test_contraction_counts_as_negation(self):
        self.assertEqual(verdicts("Gift cards are refundable.",
                                  "Gift cards aren't refundable."), ["CONTRADICTED"])


if __name__ == "__main__":
    unittest.main()
