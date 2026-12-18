# Grounded or not

Give it a reference document and an AI answer. It says which claims in the answer the document supports, and why.

Needs Python 3.10 or later. Nothing to install.

```
python checker.py --demo                           # run the bundled cases
python checker.py cases/policy.txt my_answer.txt   # check your own answer
python -m unittest -v                              # run the tests
```

Example output:

```
[CONTRADICTED] You can return unused items within 60 days of delivery.
    closest: Customers can return unused items within 30 days of delivery for a full refund.
    why:     number differs: claim has 60, reference has 30 (score 0.83)
```

| Verdict | Meaning |
|---|---|
| `SUPPORTED` | Every meaningful word of the claim is in one reference sentence |
| `PARTIAL` | Some of it is there; the rest is listed |
| `CONTRADICTED` | Close match, but a number differs or only one side says "not" |
| `UNSUPPORTED` | Little or nothing matches |

Exit code: 0 if every claim is supported, 1 if any is flagged, 2 for bad input.

## How it works

1. Split the answer into claims, at sentence ends and semicolons.
2. Simplify the words: lowercase, "thirty" to "30", "refunds" to "refund", filler dropped.
3. Find the reference sentence that contains the largest share of the claim's words.
4. Check numbers and negation separately, because "60 days" and "30 days" look almost the same by word overlap.

I treated wrongly saying "supported" as the worst mistake, so when in doubt the checker flags the claim.

The cases are in `cases/cases.json`, each with the verdict expected for every claim.

## How I checked it

- I wrote the cases and expected verdicts before the checker.
- I then tried 15 answers that were not in the cases. The first version accepted "customers can return **used** items" because it only needed 80% of the words to match. `SUPPORTED` now needs all of them, and that answer is a test case. With the same change, "go", "get" and "take" became filler words, so that "refunds go to" still matches "refunds are issued to".
- I switched off each of the three main rules in turn and confirmed that the tests fail.

## Where it gets it wrong

Wrongly supported (the serious kind):

- **Dropped conditions.** "Customers pay for return shipping." passes, though the policy adds "unless the item arrived damaged".
- **Word order.** "Support is available from Friday to Monday." passes, though the policy says Monday to Friday.

Wrongly flagged:

- **Real paraphrases.** "You have a month to send back anything you haven't used." is `UNSUPPORTED`.
- **Small rewordings.** "Gift cards are non-refundable." is only `PARTIAL`.
- **Claims that combine two policy sentences** are `PARTIAL`, because each claim is compared with one sentence.
- **Numbers inside a range.** "Takes 4 business days" is `CONTRADICTED` by "3 to 5 business days".

It also does not report required facts that the answer left out.

## One thing I'd change

Replace word overlap with a model that judges meaning (an entailment model or an LLM judge), and keep the number and negation checks as a backstop. I would first build a larger labelled set of answers, so I could measure whether it really reduces wrongly supported claims.

## Tools

Built with Claude Code, not Codex as the brief suggested: Codex was not installed on the machine I used.
