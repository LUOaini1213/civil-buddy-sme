# English tender terms

> **Added to this repository on 25 December 2026, after the NUS-ISS hackathon submission (release [v0.7.0](https://github.com/LUOaini1213/civil-buddy-sme/tree/v0.7.0),
> 26 September 2026) and after the prize (notified on 2 November 2026). It is not part of what was judged.**
>
> The reader, its tests and this benchmark were made in the development repository [civil-buddy](https://github.com/LUOaini1213/civil-buddy) and copied from its commit
> [fc5fdac](https://github.com/LUOaini1213/civil-buddy/commit/fc5fdac). **Every commit id on this page and in `final_run.json` belongs to that repository, not to this one**, and the
> final test was run there. The reader, the scorer and the test files are the same byte for byte. The PDF code they stand on differs a little between the two
> repositories; on the 33 made-up PDFs, the 2 made-up Word files, the 3 build files and the 3 files of the final test the reader gave the same answers in both (rules only,
> compared on 25 December 2026).

`packing_assistant/tools/english_terms.py` looks up 13 terms in an English tender (PDF with a text layer, or .docx): each value with
the exact words and the page, or "not found" with the pages where words of that kind stand. A value that stands on several pages is shown with the words of each.

```bash
civil terms tender.pdf                 # the table; --json for everything, --model off|on|NAME for the local model
civil exec "解析招标 tender.pdf"        # the same table stands first in the draft of an English tender (rules only, no model)
```

What the terms mean and what counts as right was fixed before anything was built: [DEFINITIONS.md](DEFINITIONS.md).

## What was measured

All numbers are counts of terms (files x 13). "Wrong" is a value that should not be there or misses the main point; "missed" is a wrong
"not found".

**First scores.** The rules stood at the commit, then the group was scored for the first time. After that it is development.

The five commit ids in the table belong to the working history, which is not published. The state of the final test is published as commit [6628ded](https://github.com/LUOaini1213/civil-buddy/commit/6628ded) of civil-buddy; `final_run.json` names it by its working id 4ce603e, and both have the same files.

| Group | What it is | Rules at | right | partly | wrong | right "not found" | missed | terms |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| B, 6 files | made up and worded by the author of the rules | 3c89b44 | 65 | 2 | 1 | 9 | 1 | 78 |
| C, 6 files | facts given, worded by local models | a44c0a8 | 56 | 2 | 0 | 11 | 9 | 78 |
| D, 6 files | the same, with general conditions behind | c4f9568 | 56 | 0 | 1 | 13 | 8 | 78 |
| E, 6 files | the same, as letters, schedules, long legal sentences | 91a6ab3 | 46 | 1 | 3 | 11 | 17 | 78 |
| F, 6 files | the same, other owners and trades | 112b769 | 46 | 5 | 1 | 15 | 11 | 78 |

These are the rules alone. Group B says little: one person wrote the tenders and the rules. In C to F the wording is not the author's, and at
first sight 45 of the 261 terms they state were missed and five were wrong. Each time the faults were then fixed by class, and the next group
still found new ones. **A tender in a style the rules have not met will lose some terms again.** C to F are also short, clean and not real.

**After the fixes** groups A to E are at their full score, F misses two terms, and the three real build files have 36 right and 3 right "not
found". That is development, not a result; `floors.json` holds the made-up groups so that a later change cannot lose them unseen.

The build files are one owner's and one template: Singapore Chinese Cultural Centre, EST/2026/001 to 003, 47, 38 and 55 pages, published at
<https://singaporeccc.org.sg/tenders-quotations/>. Their text and their answer key are not in this repository; `known_files.json` has their
sha256. The general tender reading of this project found 0 of 13 fields in the first real English tender it met
(docs/civil-buddy/real-tender.md). That was another file and another list of fields: the two numbers cannot be put side by side.

## The result: three sealed real tenders, scored once

Run on 2026-12-25 at commit [6628ded](https://github.com/LUOaini1213/civil-buddy/commit/6628ded) of civil-buddy by `score.py --final`; the record is [final_run.json](final_run.json). This is the only independent score of this
tool. The reader was changed afterwards (see below): the numbers here are those of 6628ded, not of the present version.

- **Three files, chosen by hand**, after a word search for six of the terms (closing date, contract period, security, damages, insurance, award criteria) had hits for at least five
  in each. Not a random sample. The owners are a museum and two charities, not the owner of the build files. They are **not from GeBIZ**.
- **The answer key was written by an AI agent** that read the 142 pages. It had not run the reader or read its code; the key was finished after the
  reader was fixed and before the run. Another AI agent built the reader, a third ran the test; agents of one kind
  may share blind spots. After the run, the project owner checked all 39 answers against pictures of the pages and accepted them. Three other AI agents then read the files again without seeing the key: no answer differed, five differed in small points. The scores stay as they were.
- The key writer knew how the scorer compares words, and wrote the pieces of the key so that the scorer can read them.

The scorer ran unchanged; a small script around it kept a copy of the reader's answers outside the repository, and the second table is made from that copy.

| Default setting (rules, then gemma3:4b) | pages | right | partly | wrong | right "not found" | missed | terms | seconds |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| KSL-2025-004, [KidStart Singapore](https://kidstart.sg/wp-content/uploads/2025/07/ITT-for-Office-Lease-Consultancy-Services-23-Jul-2025.pdf) | 34 | 6 | 3 | 0 | 4 | 0 | 13 | 16.1 |
| SHF-2018-001, [Singapore Heart Foundation](https://www.myheart.org.sg/wp-content/uploads/2022/01/Tender-specs-for-SHF-ITT-2018-001-Final.pdf) | 24 | 4 | 4 | 0 | 3 | 2 | 13 | 36.9 |
| SAM-2026-0005, [Singapore Art Museum](https://www.singaporeartmuseum.sg/about) | 84 | 8 | 1 | 0 | 2 | 2 | 13 | 29.9 |
| **All** | 142 | **18** | **8** | **0** | **9** | **4** | 39 | 82.9 |
| Second, for comparison: rules only | 142 | 17 | 8 | 0 | 9 | 5 | 39 | 5.9 |

- **Correct** (right + right "not found"): 27 of 39, 69%, with 0 wrong; exact 95% interval (Clopper-Pearson) 52% to 83%. Rules only: 26 of 39, 67%, 50% to 81%.
- Of the 30 terms the documents state, 18 are fully right (60%, interval 41% to 77%), 8 partly, 4 missed.
- 0 wrong of 39 still allows a true rate of up to 9%. The intervals take the 39 terms as independent. They are not: they come from three files, all from
  Singapore, and two of the files share part of their contract wording (23% of the 12-word runs of SHF stand in one of the other two files). The real uncertainty is larger.
- The files are new to the rules: less than 1% of their 12-word runs stand in the build files.
- The model was asked 14 questions and added one right term (SHF, conditions) and no wrong one, for 77 seconds more. For the missed closing date it offered
  the deadline for questions; the check refused it. The model was already loaded when the run began.

Every term that is not right, looked up in the PDF afterwards. The key was right in all twelve:

| File | Term | Grade | What was lost | Page |
| --- | --- | --- | --- | --- |
| SAM | closing | missed | date and time at the end of a long sentence, behind the subject line for the e-mail | 5 |
| SAM | briefing | missed | place, date and time in a short list, one to a line | 5 |
| SAM | payment | partly | a second clause that counts the days from something else, so the difference between the two was not pointed out | 65 |
| SHF | award criteria | missed | a list of criteria without weights | 10 |
| SHF | defects liability | missed | the warranty period, the only such period in the file | 16 |
| SHF | submission | partly | the address; only the label of its table row is shown as the value | 2 |
| SHF | period | partly | the number of days, in the sentence after the completion date | 8 |
| SHF | payment | partly | the shares of all four stages | 11 |
| SHF | briefing | partly | the place | 3, 10 |
| KSL | briefing | partly | time and place, on the lines below the date | 2 |
| KSL | payment | partly | the general rule (days from the invoice); only the final payment is shown | 21 |
| KSL | submission | partly | nothing; a piece of the subject line for the e-mail is shown as a fourth value | 11 |

What the grades do not show:

- SHF submission is "partly right" by the rules, because the tender box is an optional value of the key. For a person that value is of no use.
- KSL submission: the three addresses are right, but the exact words beside them are the sentence about registering for the briefing, on the same page.
- SHF payment carries a side note about monthly payments that comes from a sentence about something else (page 4).
- Three of the nine right "not found" rest on the definition that a bare word is not a value: insurance and performance guarantee in SHF (page 6), insurance in SAM
  (pages 70, 78, 81). Someone who wants to see such words would count them as missed.

### A second look at the test

After the run another AI agent read the pages behind all 39 answers and the keys. It found no error in the key. It did find that some grades are kinder than a reader would be:

- **Were the words really there?** Yes. All 33 values shown had their exact words on a page that was named, checked again with two other PDF libraries (PDFium, MuPDF).
  But the reader showed one set of words for all pages of a value: of 43 page references, 10 led to a page that says the same in other words.
- **KSL submission**: the words beside the three right addresses were not those about handing in the tender (above). The scorer does not look at the words.
- **SHF and SAM validity** are graded right, but the reader called them "2 different values" that must be clarified. The second value was only how long the owner may ask to extend.
- **SAM period** is graded right, but the value began with a piece of a bracket, and an option to extend was shown as a second period.
- With those three terms as partly right, 24 of 39 are correct. If also the three bare words above count as missed, 21 of 39.

**So:** no term was graded wrong, but about one stated term in seven was missed, once the closing date itself, and about one in four was not complete or had something
beside it that does not belong there. Look at the page before using a value, and look for yourself where it says "not found".

## After the test

The faults were fixed by class, with tests in invented words: a subject line in quotation marks in the middle of a sentence; an address in the row beside its name; date, time and place
of the briefing one to a line; criteria in a list without weights; payment stages one to a clause; a part of the period and an option taken for the period; an extension on
request taken for a second validity; a figure cut from its unit; a date without spaces. Each page now has its own words, notes give their page, and "not found" names the pages to look at.

**The three files are known now, so a later score on them is no longer independent.** The present version gets 30 right and 9 right "not found" of 39 on them, and 36 and 3
of 39 on the build files. That says only that these faults are gone. In every group so far new wordings lost some terms at first sight, and the next tender will probably do the same. A new claim needs new files that
nobody has looked at, better chosen by a rule than by hand, and a key checked by a person.

## The local model

The rules come first. Terms they do not find are put to a small model on this computer (Ollama, 127.0.0.1 only; no other host can be set).
It sees a few passages of the document and names a value; the program shows it only if the words stand on the page, the value stands in the words and
both are of the term's kind. The rule for the default was written down before measuring on D (working commit 437fc91): at least three right values for every wrong one,
and at most one wrong value for every three files.

| First scores | rules alone: right / partly / wrong / missed | with gemma3:4b |
| --- | --- | --- |
| C | 56 / 2 / 0 / 9 | 63 / 2 / 0 / 2 |
| D | 56 / 0 / 1 / 8 | 60 / 0 / 1 / 4 |
| E | 46 / 1 / 3 / 17 | 52 / 1 / 4 / 10 |
| F | 46 / 5 / 1 / 11 | 51 / 5 / 2 / 6 |

22 right values more and 2 wrong ones more in 24 files: it is **on by default**. qwen3.5:4b added 4 right and 1 wrong on C and 4 right on D and took longer;
llama3.2:3b added 2 on C. gemma3:4b had worded two files each of C, D, E and F itself.

- **Alone it is not enough.** Asked for all 39 terms of the three build files, with the rules switched off, gemma3:4b said "found" 39 times. The check kept 25: 8
  terms right, 17 partly right, none wrong; 11 were missed.
- **Time on this laptop** (GTX 1650 4 GB, other work running): the rules take 2 to 8 seconds for a file of 38 to 55 pages, nearly all of it reading the
  PDF. The model adds about 5 seconds for each term it is asked about when it can use the graphics card, 10 to 30 seconds on the processor alone. The build files took 7 to
  17 seconds in the default setting.
- **Without it the rules still work** and the result says so ("rules only: the local model gemma3:4b did not answer, so nothing was asked of it").
- The bid posts and their drafts never ask it.

## Files

| | |
| --- | --- |
| `DEFINITIONS.md` | the 13 terms, the answer key, the grades, the rules of the final run |
| `score.py` | scores a key; `--final` scores sealed files once and refuses a second time |
| `known_files.json` | the development files, now with the three of the final run: only these are scored without `--final` |
| `made_up/` | sources, built files and keys of groups A to F; `build.py` builds them (reportlab, python-docx) |
| `floors.json` | what `scripts/test_english_terms.py` holds the reader to |

`python scripts/test_english_terms.py` needs no model and no network and takes 10 to 20 seconds; it is the `english-terms` check of
`npm run check`, with no new package and no new job in CI. `python scripts/mutate_english_terms.py` plants 77 bugs in the reader and the scorer, one at a time, and
runs the tests against each; all are noticed. It is not part of CI.

## What it cannot do

- It reads the text layer. A scan has none and is refused, not guessed at.
- It lists what the document says. It does not say which of two values is in force, and it does not read an addendum against the tender.
- "Not found" is this tool's finding, not the document's: look for yourself.
- A value can be true and still not the whole answer: a rate without its cap, one stage of several payments, a delivery date of one part.
- Tables drawn without lines are read by the order of their cells; text set in columns by blanks and rotated pages may come out in the wrong order.
- A .docx has page numbers only where Word stored them; else the number of the paragraph is given.
