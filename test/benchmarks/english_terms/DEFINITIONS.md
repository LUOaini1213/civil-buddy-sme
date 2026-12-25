# English tender terms: the 13 definitions and the scoring rules

Fixed on 2026-12-25, before any rule for these terms was written and before anything was scored. The reader
(`packing_assistant/tools/english_terms.py`), the answer keys and the scorer (`score.py`) all follow this file. A later
change to it is a new commit with the reason in the message; a score made under older rules stays under them.

## 1 What the reader must give

For one English tender document (PDF with a text layer, or DOCX) and each of the 13 terms:

- one or more **values**, each with the **exact words** of the document that state it and the **page**; or
- **not found**.

*Page* is the page of the file (the first page of the PDF is 1), not the number printed on it. A DOCX has pages only if
Word stored them in the file; when it did not, the reader gives the paragraph number and pages are not scored.

A value is shown only if the exact words stand on the stated page and the value stands in the exact words, compared
without spaces, letter case and font ligatures. When a document states a term more than once with different values,
all of them are listed. The reader does not choose between them and does not say which one is in force.

"Not applicable", "nil", "no tender deposit is required" and the like are **values** (the document speaks about the term
and says there is none). *Not found* means that the reader found nothing about the term.

A blank to be filled in, a reference to somewhere else ("at the rate stated in the Appendix") and a clause that uses the
word without giving the thing are **not** values.

## 2 The 13 terms

| id | Term | The value is | It is not |
| --- | --- | --- | --- |
| `closing` | Closing date and time | The date, and the time when one is stated, by which the tender must be in | The last day for questions, the date of the briefing, of the notice, or of an award |
| `submission` | Place or way of submission | Where or how the tender is handed in: the tender box or office and its address, the name or address of the web portal, or the e-mail address | An address for questions or notices; how many copies |
| `period` | Contract period or completion time | How long the contract runs, or the time for completion, or the date by which the work must be complete. Options to extend belong to it but are not required | The defects liability or warranty period; the length of a meeting, a test or a single maintenance visit |
| `validity` | Tender validity | How long the tender stays open for acceptance: a number of days or months, or a date | The validity of a guarantee, a licence or an insurance policy |
| `tender_deposit` | Tender deposit | The deposit, bid security, bid bond or earnest money handed in **with the tender**: amount or percentage; or that none is asked | The security after award; the fee for the documents |
| `performance_security` | Performance bond or security deposit | The security the winner gives **after award** (performance bond, banker's guarantee, security deposit): amount or percentage | The tender deposit; retention money |
| `liquidated_damages` | Liquidated damages | The rate or sum the contractor pays for being late: amount or percentage, and the time it counts for (per day, per week). A cap belongs to it but is not required | Fixed charges for other faults (a lost key, smoking); a clause that only says damages are payable |
| `defects_liability` | Defects liability period | The time after completion in which the contractor puts right defects at his own cost, whatever the document calls it (defects liability, maintenance, defects correction, defects notification, rectification period). Only when the document has no such period: the warranty period | A paid maintenance contract; the time allowed to repair one defect |
| `insurance` | Insurance | Which insurances the contractor must have (public liability, work injury compensation, contractor's all risks, professional indemnity, or the risks in words), and the smallest sums when stated | An indemnity clause; the insurance of a bidder's staff in general terms such as "all statutory insurances" when kinds are named elsewhere |
| `payment` | Payment terms | When or how the owner pays: the number of days and what they count from, and the stages or shares when stated | Late interest; tax; the price schedule |
| `award_criteria` | Award criteria | What the tenders are compared on: each criterion with its weight; without weights, the criteria or the stated basis (lowest price, best value) | Conditions for taking part (licence, attendance), unless the document gives nothing else |
| `briefing` | Site briefing | The date, time and place of the briefing, site visit, site showround or pre-bid meeting; or that there is none | The date by which one must register for it |
| `conditions` | Governing conditions of contract | The name of the conditions that govern the contract: a published standard form with its edition, or the owner's own "Conditions of Contract" when the document says that they apply | The law of the contract; the conditions of tendering |

## 3 The answer key

A person writes the key from the document, before the reader is run on it, and does not look at the reader's output.
One JSON file:

```json
{"set": "a name", "files": [{"id": "F1", "file": "tender.pdf", "sha256": "...", "owner": "...", "link": "...",
  "terms": {
    "closing":        {"required": [{"has": ["9 March 2027", "3pm"], "pages": [2, 4]}]},
    "liquidated_damages": {"required": [{"has": ["10%", "per week"], "pages": [3]}, {"has": ["$640", "per day"], "pages": [31]}],
                           "optional": [{"has": ["8%", "per week"], "pages": [31]}]},
    "tender_deposit": {"absent": true}
  }}]}
```

- `required`: every different value the document states for the term, each once, with **all** pages it stands on.
- `optional`: true values that nobody must report (a cap, an option to extend, the warranty beside a defects period).
- `absent`: the document does not speak about the term, or only uses the word without giving the thing.
- `has`: the pieces the shown value must hold. A piece may give alternatives with `|` ("tender box|5 Fern Road").
  Dates, times, percentages, amounts of money and lengths of time are compared as such ("2pm" = "14:00" = "2.00 p.m.",
  "1 year" = "12 months", "thirty (30) days" = "30 days"); everything else as words, without case, spaces and punctuation.
- The **first piece is the main one**: the date of a closing time or a briefing, the rate of the damages, the number of days of the payment. A shown
  value without the main piece of any value in the key is "not in the key", whatever other pieces it shares.
- For `closing` give date and time. For `insurance` one value with the kinds as pieces. For `award_criteria` one value with the
  name and the weight of each criterion as pieces. For `submission`, `briefing`, `conditions` the few words nobody could leave out.

All 13 terms are in the key for each file. The key is fixed before the run. If the run shows that the key was wrong, the
score stays as it is and the mistake is written next to it.

## 4 The grades

One grade for each term of each file:

| Grade | When |
| --- | --- |
| **right** | Every required value is shown with all its pieces and a right page, and nothing is shown that is not in the key |
| **partly right** | At least one piece of a required value is shown right, but something is missing (a value, a piece, the right page) or a value that is not in the key stands beside it; or only an optional value is shown |
| **wrong** | Something is shown and no piece of it is right - or something is shown for a term that is absent |
| **right "not found"** | The term is absent and the reader says not found |
| **wrong "not found"** | The document states the term and the reader says not found |

*Shown right* means in the **value**, not only in the exact words around it. For `award_criteria` and `insurance` the pieces may be
spread over several shown values.

The numbers to quote are the five counts, over all terms of all files. "Correct" is right + right "not found". No single
percentage is quoted without the count of wrong ones next to it.

## 5 Which set says what

| Set | What it is for |
| --- | --- |
| Build files (3 real tenders of one owner, one template) | Development. The rules are made while looking at them. Not a result |
| Made-up tenders, group A | Development, other wordings. Not a result |
| Made-up tenders, group B | Written before the rules and scored once with the rules frozen; after that first score they are development too. They have the same author as the rules, so they say less than a real file does |
| Final files (3 real tenders, sealed) | The result. **Scored once, at one named commit**, by `score.py --final` |

The final run:

1. The named commit is checked out and the working tree is clean; the reader runs with its default settings.
2. The files are the sealed ones (their sha256 are checked).
3. The scorer writes down that the run has begun **before** it reads the first file, and refuses a second run on the same files,
   whether the first one ended or not.
4. The headline is the reader's default setting. When a local model is there, the other setting (with or without the model) is scored
   in the same run and reported second. It never replaces the headline.
5. Nothing is changed afterwards to improve that number. What is fixed later is development and is called so.

## 6 Notes added after the final run (2026-12-25)

- Section 3 says that a person writes the key. For the final run an **AI agent** wrote it, before the run. The project owner checked it after the run (25 December 2026) and changed nothing. The definitions and the grades above are as they were.
- The three final files are in `known_files.json` now. A score on them is development from here on.
- The reader also gives `places` (the words of each page) and, for a term not found, `look` (pages where words of that kind stand). Neither is scored.
