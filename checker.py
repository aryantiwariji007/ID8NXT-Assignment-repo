"""Check which claims in an AI answer are supported by a reference document.

Usage:
    python checker.py REFERENCE.txt ANSWER.txt
    python checker.py --demo
"""

import json
import re
import sys
from dataclasses import dataclass
from pathlib import Path

SUPPORTED = "SUPPORTED"
PARTIAL = "PARTIAL"
UNSUPPORTED = "UNSUPPORTED"
CONTRADICTED = "CONTRADICTED"

# Score = share of a claim's meaningful words found in one reference sentence.
# SUPPORTED needs all of them: one wrong word ("used" for "unused") can reverse
# a long claim while barely moving the score.
PARTIAL_AT = 0.4
# Overlap needed before a mismatched "not" is called a contradiction.
NEGATION_AT = 0.8

CASES_DIR = Path(__file__).parent / "cases"

# Words that carry little meaning. Deliberately NOT here: not, only, always,
# never, every, all, if, unless. Those change what a claim means.
FILLER = set(
    "a an the this that these those is are was were be been am do does did "
    "i we you he she it they our your their its my us them customer "
    "can could will would may might shall should have has had "
    "of to in on at by for from with within and or as so then there "
    "go get take "
    "please yes hi hello".split()
)

NEGATIONS = {"not", "no", "never", "cannot", "without"}

NUMBER_WORDS = {
    word: str(value)
    for value, word in enumerate(
        "zero one two three four five six seven eight nine ten eleven twelve "
        "thirteen fourteen fifteen sixteen seventeen eighteen nineteen".split()
    )
}
NUMBER_WORDS.update(
    twenty="20", thirty="30", forty="40", fifty="50",
    sixty="60", seventy="70", eighty="80", ninety="90",
)


@dataclass
class Result:
    claim: str
    verdict: str
    score: float
    evidence: str  # closest reference sentence, or "" if nothing matched
    reason: str


def split_claims(text):
    """Split on line breaks, semicolons and sentence ends ("$4.99" stays whole)."""
    parts = re.split(r"\n+|;|(?<=[.!?])\s+", text)
    return [p.strip() for p in parts if re.search(r"\w", p)]


def stem(word):
    """Trim simple endings so refund, refunds and refunded compare equal."""
    for ending in ("ing", "ed", "es", "s"):
        if word.endswith(ending) and len(word) - len(ending) >= 3:
            if not word.endswith("ss"):
                word = word[: -len(ending)]
            break
    return word.rstrip("e") if len(word) > 3 else word


def tokenize(text):
    """Lowercase tokens, with number words as digits and "$5.00" as "$5"."""
    text = text.lower().replace("\u2019", "'")
    text = re.sub(r"can't|cannot", "can not", text)
    text = re.sub(r"won't", "will not", text)
    text = re.sub(r"n't\b", " not", text)
    text = re.sub(r"(?<=\d),(?=\d{3})", "", text)
    tokens = re.findall(r"\$?\d+(?:\.\d+)?%?|[a-z]+", text)
    tokens = [NUMBER_WORDS.get(t, t) for t in tokens]
    return [re.sub(r"\.0+(?=%|$)", "", t) for t in tokens]


def is_number(token):
    return any(c.isdigit() for c in token)


def content_words(tokens):
    """Map each meaningful word's stem to the word as written."""
    return {
        (t if is_number(t) else stem(t)): t
        for t in tokens
        if t not in FILLER and stem(t) not in FILLER and t not in NEGATIONS
    }


def numbers_by_unit(tokens):
    """Map each unit to its numbers: "within 30 days" -> {"day": {"30"}}."""
    units = {}
    for i, token in enumerate(tokens):
        if not is_number(token):
            continue
        if token.startswith("$"):
            unit = "$"
        elif token.endswith("%"):
            unit = "%"
        else:
            # The next word that isn't a number, so "3 to 5 days" gives both.
            rest = (t for t in tokens[i + 1:] if not is_number(t) and t != "to")
            unit = stem(next(rest, ""))
        units.setdefault(unit, set()).add(token)
    return units


def is_negated(tokens):
    return any(t in NEGATIONS for t in tokens)


def check_claim(claim, reference_sentences):
    claim_tokens = tokenize(claim)
    claim_words = content_words(claim_tokens)
    if not claim_words:
        return Result(claim, UNSUPPORTED, 0.0, "", "no checkable content")

    # Find the reference sentence covering the largest share of the claim.
    evidence, score = "", 0.0
    for sentence in reference_sentences:
        overlap = claim_words.keys() & content_words(tokenize(sentence)).keys()
        if len(overlap) / len(claim_words) > score:
            evidence, score = sentence, len(overlap) / len(claim_words)

    evidence_tokens = tokenize(evidence)
    evidence_words = content_words(evidence_tokens)
    missing = [word for key, word in claim_words.items() if key not in evidence_words]
    not_found = "not in the reference sentence: " + ", ".join(missing)

    if score < PARTIAL_AT:
        return Result(claim, UNSUPPORTED, score, evidence, not_found)

    # Guardrails: high word overlap can still hide a wrong number or a "not".
    evidence_numbers = numbers_by_unit(evidence_tokens)
    for unit, values in numbers_by_unit(claim_tokens).items():
        known = evidence_numbers.get(unit)
        if known and not values <= known:
            reason = (f"number differs: claim has {', '.join(sorted(values))}, "
                      f"reference has {', '.join(sorted(known))}")
            return Result(claim, CONTRADICTED, score, evidence, reason)

    if score >= NEGATION_AT and is_negated(claim_tokens) != is_negated(evidence_tokens):
        return Result(claim, CONTRADICTED, score, evidence,
                      "only one of the claim and the reference is negated")

    if missing:
        return Result(claim, PARTIAL, score, evidence, not_found)

    return Result(claim, SUPPORTED, score, evidence, "matches the reference")


def check(reference, answer):
    """Return one Result per claim in the answer."""
    sentences = split_claims(reference)
    return [check_claim(claim, sentences) for claim in split_claims(answer)]


def print_results(results):
    for r in results:
        print(f"[{r.verdict}] {r.claim}")
        print(f"    closest: {r.evidence or '(nothing)'}")
        print(f"    why:     {r.reason} (score {r.score:.2f})")


def load_cases():
    reference = (CASES_DIR / "policy.txt").read_text(encoding="utf-8")
    cases = json.loads((CASES_DIR / "cases.json").read_text(encoding="utf-8"))
    return reference, cases


def main(args):
    if args == ["--demo"]:
        reference, cases = load_cases()
        for case in cases:
            print(f"\n=== {case['name']}")
            print_results(check(reference, case["answer"]))
        return 0

    if len(args) != 2:
        print(__doc__.strip(), file=sys.stderr)
        return 2
    try:
        reference, answer = (Path(a).read_text(encoding="utf-8-sig") for a in args)
    except (OSError, UnicodeDecodeError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 2
    results = check(reference, answer)
    if not results:
        print("error: the answer contains no claims", file=sys.stderr)
        return 2
    print_results(results)
    return 0 if all(r.verdict == SUPPORTED for r in results) else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
