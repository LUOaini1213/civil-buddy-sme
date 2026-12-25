#!/usr/bin/env python3
"""The 13 terms of an English tender: the gate, the rules, the local model's proposals, the scorer, the made-up tenders.

    python scripts/test_english_terms.py

No model, no network, a few seconds. scripts/mutate_english_terms.py plants bugs in the reader and the scorer and runs this file
against each of them: a bug this file does not notice is a hole in it. ENGLISH_TERMS_SOURCE / ENGLISH_TERMS_SCORER name the planted copy.
"""
from __future__ import annotations

import contextlib
import hashlib
import importlib.util
import io
import json
import os
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ["PYTHON_DOTENV_DISABLED"] = "1"
BENCH = ROOT / "test" / "benchmarks" / "english_terms"


def load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


READER = Path(os.environ.get("ENGLISH_TERMS_SOURCE") or ROOT / "packing_assistant" / "tools" / "english_terms.py")
import packing_assistant.tools  # noqa: E402

et = load("packing_assistant.tools.english_terms", READER)
packing_assistant.tools.english_terms = et
sc = load("english_terms_score", Path(os.environ.get("ENGLISH_TERMS_SCORER") or BENCH / "score.py"))


def pages(*texts: str) -> str:
    return "\n".join(f"〔第{n}页〕\n\n" + "\n\n".join(line for line in text.strip().splitlines()) + "\n" for n, text in enumerate(texts, 1))


def terms(*texts: str, **kw):
    return et.read_text(pages(*texts), "off" if "ask" not in kw else "on", kw.get("ask"))["terms"]


def shown(result, term):
    return [v["value"] for v in result[term]["values"]]


class Gate(unittest.TestCase):
    """Nothing is shown unless the words stand on the page and the value stands in the words."""

    def doc(self):
        return et.Document(et._blocks(pages("The first page says little.", "Damages are S$300 per day.", "The third page.")),
                           {1: et._fold("The first page says little."), 2: et._fold("Damages are S$300 per day."), 3: et._fold("The third page.")},
                           {1: et._fold("The first page says little."), 2: et._fold("Damages are S$300 per day."), 3: et._fold("The third page.")}, "page", 3)

    def test_true_statement_passes_with_its_page(self):
        found = et.Found(["S$300 per day"], [("Damages are S$300 per day.", 2, 2)])
        self.assertTrue(et.stands(found, self.doc()))
        self.assertEqual([2], found.pages)

    def test_spaces_case_and_ligatures_do_not_count(self):
        self.assertTrue(et.stands(et.Found(["s$300 PER day"], [("Damages are S$300  per day.", 2, 2)]), self.doc()))
        self.assertEqual(et._fold("submiƩed DescripƟon"), et._fold("Submitted description"))

    def test_words_that_are_not_on_the_page(self):
        self.assertFalse(et.stands(et.Found(["S$300 per day"], [("Damages are S$300 per day.", 3, 3)]), self.doc()))
        self.assertFalse(et.stands(et.Found(["S$900 per day"], [("Damages are S$900 per day.", 2, 2)]), self.doc()))

    def test_a_true_value_in_invented_words(self):
        self.assertFalse(et.stands(et.Found(["S$300 per day"], [("The Owner pays S$300 per day.", 2, 2)]), self.doc()))

    def test_value_that_is_not_in_the_words(self):
        self.assertFalse(et.stands(et.Found(["S$500 per day"], [("Damages are S$300 per day.", 2, 2)]), self.doc()))
        self.assertFalse(et.stands(et.Found(["S$300 per day", "10%"], [("Damages are S$300 per day.", 2, 2)]), self.doc()))

    def test_empty_values_and_words(self):
        self.assertFalse(et.stands(et.Found([], [("Damages are S$300 per day.", 2, 2)]), self.doc()))
        self.assertFalse(et.stands(et.Found([" "], [("Damages are S$300 per day.", 2, 2)]), self.doc()))
        self.assertFalse(et.stands(et.Found(["S$300"], []), self.doc()))

    def test_the_merge_asks_the_gate(self):
        true, false = et.Found(["S$300 per day"], [("Damages are S$300 per day.", 2, 2)], "a"), et.Found(["S$900 per day"], [("Damages are S$900 per day.", 2, 2)], "b")
        self.assertEqual(["S$300 per day"], [v["value"] for v in et._merge([false, true], self.doc())])

    def test_words_over_a_page_break_give_the_page_of_the_value(self):
        doc = et.Document([], {4: et._fold("The bond is"), 5: et._fold("10% of the price.")}, {4: et._fold("The bond is"), 5: et._fold("10% of the price.")}, "page", 5)
        found = et.Found(["10%"], [("The bond is 10% of the price.", 4, 4)])
        self.assertTrue(et.stands(found, doc))
        self.assertEqual([5], found.pages)


class Rules(unittest.TestCase):
    def test_closing_is_not_the_day_for_questions(self):
        got = terms("1. Tenders close on 3 March 2026 at 12.00 noon.", "2. Queries about the tender may be submitted in writing before 24 February 2026, 12.00 noon.",
                    "3. The tender briefing is on 10 February 2026 at 3 pm. Register for the tender briefing by 6 February 2026, 5 pm.")
        self.assertEqual(["3 March 2026 at 12.00 noon"], shown(got, "closing"))
        self.assertEqual([1], got["closing"]["values"][0]["pages"])
        self.assertEqual(["10 February 2026 at 3 pm"], shown(got, "briefing"))

    def test_two_closing_times_are_a_conflict_not_a_choice(self):
        got = terms("The closing date for tenders is 3 March 2026, 4 pm.", "Tenders must be submitted not later than 10 March 2026, 4 pm.")
        self.assertEqual(["3 March 2026, 4 pm", "10 March 2026, 4 pm"], shown(got, "closing"))
        self.assertIn("does not choose", got["closing"]["note"])

    def test_the_same_value_twice_is_one_value_on_two_pages(self):
        got = terms("The closing date for tenders is 3 March 2026, 4 pm.", "Something else.", "Tenders close on 3 Mar 2026 at 1600 hrs.")
        self.assertEqual([[1, 3]], [v["pages"] for v in got["closing"]["values"]])
        self.assertEqual("", got["closing"]["note"])
        got = terms("The defects liability period is one (1) year.", "A defects liability period of 12 months applies.")
        self.assertEqual([[1, 2]], [v["pages"] for v in got["defects_liability"]["values"]])

    def test_closing_time_in_the_next_row(self):
        got = terms("| Closing date | 3 March 2026 |\n| Closing time | 12 noon |")
        self.assertEqual(["3 March 2026; 12 noon"], shown(got, "closing"))

    def test_american_and_numeric_dates(self):
        self.assertEqual((2026, 6, 22), et.moments("Offers due 06/22/2026, 4:00 PM")[0].key[0])
        self.assertEqual((2026, 5, 8), et.moments("08/05/2026 at 17:00")[0].key[0])
        self.assertEqual(((2026, 3, 12), (14, 0)), et.moments("until 2:00 PM local time on Thursday, March 12, 2026")[0].key)

    def test_references_and_blanks_are_not_values(self):
        got = terms("20.1 The Contractor shall pay liquidated damages at the rate stated in the Invitation to Tender.",
                    "19.1 A security deposit of S$ ______ is placed with the Owner.", "8.1 Liquidated damages: S$______ per day.",
                    "The Owner is not bound to accept the lowest or any tender.", "The insurance shall be to the satisfaction of the Owner.")
        for term in ("liquidated_damages", "performance_security", "award_criteria", "insurance"):
            self.assertEqual("not found", got[term]["state"], term)

    def test_several_rates_are_all_listed(self):
        got = terms("8. Liquidated damages will be charged at 10% of the award per week of delay.",
                    "7. LIQUIDATED DAMAGES\n| 1 | Late delivery | $640 per day |\n| 2 | Loss of a key | $100 per key |\n| 3 | Failure to complete | 5% per week |")
        self.assertEqual(["10% of the award per week", "$640 per day", "5% per week"], shown(got, "liquidated_damages"))
        self.assertIn("some for the same length of time", got["liquidated_damages"]["note"])

    def test_a_cap_is_a_note_not_a_rate(self):
        got = terms("Liquidated damages are 0.1% of the price per day, up to a maximum of 10% of the price per day of award.")
        self.assertEqual(["0.1% of the price per day"], shown(got, "liquidated_damages"))
        self.assertIn("cap: 10%", got["liquidated_damages"]["values"][0]["notes"][0])

    def test_a_day_belongs_to_one_rate(self):
        self.assertEqual(["S$5,000/day"], shown(terms("Damages for delay: S$5,000/day LDs, 12-month DLP, 5% retention."), "liquidated_damages"))

    def test_tender_deposit_and_security_deposit_are_kept_apart(self):
        got = terms("A tender deposit of S$2,000 comes with the tender. The winner lodges a security deposit of 5% of the contract sum.")
        self.assertEqual(["S$2,000"], shown(got, "tender_deposit"))
        self.assertEqual(["5% of the contract sum"], shown(got, "performance_security"))
        got = terms("Bidders hand in a tender deposit of S$2,000 with the bid, and the winner a performance bond of 5% of the contract sum.")
        self.assertEqual((["S$2,000"], ["5% of the contract sum"]), (shown(got, "tender_deposit"), shown(got, "performance_security")))

    def test_none_required_is_a_value(self):
        got = terms("3.4 No tender deposit is required.\n3.5 Site visit: not applicable.\n3.6 A performance bond is not required for this contract.")
        self.assertEqual(["No tender deposit is required."], [v["words"].split(" ", 1)[1] for v in got["tender_deposit"]["values"]])
        self.assertEqual("found", got["performance_security"]["state"])
        self.assertEqual("found", got["briefing"]["state"])

    def test_a_bid_without_deposit_says_nothing_of_the_winner(self):
        got = terms("The University does not require any bid bond or security deposit as part of the bidding process.")
        self.assertEqual(("found", "not found"), (got["tender_deposit"]["state"], got["performance_security"]["state"]))

    def test_period_is_not_a_warranty_nor_an_extension(self):
        got = terms("9. The contract period is two (2) years. The Owner may extend it by a further one (1) year.",
                    "10. The warranty period is five (5) years.", "11. The bidder has at least three (3) years of experience.")
        self.assertEqual(["two (2) years"], shown(got, "period"))
        self.assertEqual(["five (5) years"], shown(got, "defects_liability"))
        got = terms("The contract period is two (2) years from the date of award, with a contract period option of a further twelve (12) months.")
        self.assertEqual(["two (2) years"], shown(got, "period"))
        self.assertIn("option to extend", got["period"]["values"][0]["notes"][0])

    def test_warranty_beside_a_defects_period_is_a_note(self):
        got = terms("The defects liability period is twelve (12) months from completion.", "The system carries a warranty period of three (3) years.")
        self.assertEqual(["twelve (12) months"], shown(got, "defects_liability"))
        self.assertIn("three (3) years (page 2)", got["defects_liability"]["values"][0]["notes"][0])

    def test_a_licence_or_a_guarantee_is_no_tender_validity(self):
        got = terms("The banker's guarantee shall be valid for 18 months.", "The contractor's licence must be valid for 12 months.", "Tenders shall remain valid for ninety (90) days.")
        self.assertEqual(["ninety (90) days"], shown(got, "validity"))

    def test_owner_pays_not_the_contractor(self):
        got = terms("The Contractor shall pay his workers within 7 days.", "Payment shall be made within thirty (30) days of receipt of a tax invoice.")
        self.assertEqual(["thirty (30) days of receipt of a tax invoice"], shown(got, "payment"))

    def test_criteria_in_a_table_in_lines_in_a_sentence(self):
        self.assertEqual(["Price; 60%; Track record; 40%"], shown(terms("Tenders are evaluated as follows:\n| Criterion | Weight |\n| Price | 60% |\n| Track record | 40% |"), "award_criteria"))
        self.assertEqual(["Price; 60%; Track record; 40%"], shown(terms("EVALUATION CRITERIA\n(a) Price: 60%\n(b) Track record: 40%"), "award_criteria"))
        self.assertEqual(["Price; 60%; Quality; 40%"], shown(terms("Tenders are scored: Price 60%, Quality 40%."), "award_criteria"))

    def test_conditions(self):
        self.assertEqual(["Conditions of Contract"], shown(terms("7.5 The Contract shall be governed by the Conditions of Contract."), "conditions"))
        self.assertEqual("not found", terms("28.1 This Contract is governed by the laws of Singapore.")["conditions"]["state"])
        self.assertEqual("not found", terms("The Contractor has read the Conditions of Contract carefully.")["conditions"]["state"])

    def test_a_table_drawn_without_lines(self):
        got = terms("PARTICULARS\nDefects Liability Period\n1.1(j)\n12 calendar months\nLiquidated Damages\n16.1\nS$400 per day\nTender validity\n90 days\nPerformance bond\nNot required",
                    "8.2 Tenders are compared by the price-quality method:\nItem\nAttribute\nPoints\n1\nTendered price\n60\n2\nTrack record\n40")
        self.assertEqual((["12 calendar months"], ["S$400 per day"], ["90 days"]), tuple(shown(got, t) for t in ("defects_liability", "liquidated_damages", "validity")))
        self.assertEqual("found", got["performance_security"]["state"])
        self.assertEqual(["Tendered price; 60; Track record; 40"], shown(got, "award_criteria"))

        got = terms("The technical part carries 30 marks and the fee 70 marks.\nMaintenance Period\n56\n12 months\nTime for payment\n79\n21 days")
        self.assertEqual((["12 months"], ["21 days"]), (shown(got, "defects_liability"), shown(got, "payment")))        # 56 and 79 are clause numbers
        got = terms("Closing Date: Friday, 12 February 2027\nClosing Time: 1600 hours\nThe Contract shall commence on 1 April 2027 and expire on 31 March 2029.")
        self.assertEqual((["12 February 2027; 1600 hours"], ["1 April 2027 and expire on 31 March 2029"]), (shown(got, "closing"), shown(got, "period")))

    def test_money_in_words(self):
        got = terms("Liquidated damages are two hundred Singapore dollars (S$200) for each day of delay.", "The Contractor shall pay the Owner five hundred dollars for every week of delay.")
        self.assertEqual(["two hundred Singapore dollars (S$200) for each day", "five hundred dollars for every week"], shown(got, "liquidated_damages"))
        self.assertEqual([("$", 200.0), ("$", 2e6), ("$", 1500.0)], [et._amount_key(t) for t in ("two hundred Singapore dollars (S$200)", "two million dollars", "one thousand five hundred ringgit")])

    def test_address_on_the_lines_below(self):
        got = terms("Tenders shall be delivered by hand to the following address:\nThe Fern Institute\n12 Fern Road #02-01\nSingapore 100000\n3.1 Late tenders are not opened.")
        self.assertEqual(["The Fern Institute; 12 Fern Road #02-01; Singapore 100000"], shown(got, "submission"))

    def test_address_for_questions_is_not_the_way_in(self):
        self.assertEqual("not found", terms("Questions about the tender may be sent to help@owner.example before the closing date.")["submission"]["state"])

    def test_a_sentence_broken_at_a_number(self):
        got = terms("5. A compulsory briefing for all prospective tenderers of this tender is scheduled for 20 August\n2026 at 2.00 pm in Seminar Room 3.",
                    "7. The Owner will pay each invoice that has been found to be in order within a period of\n30 days of receipt.")
        self.assertEqual(["20 August 2026 at 2.00 pm in Seminar Room 3"], shown(got, "briefing"))
        self.assertEqual(["30 days of receipt"], shown(got, "payment"))
        self.assertEqual(["20 August 2026 at 2.00 pm"], shown(terms("The tender briefing is on 20 August\n2026 at 2.00 pm."), "briefing"))

    def test_other_wordings(self):
        for term, text, value in (
                ("liquidated_damages", "Any delay in the works entitles the Owner to claim damages at a rate of USD 7,500 per day, up to 10% of the price.", "USD 7,500 per day"),
                ("defects_liability", "The Supplier warrants that the software is free from defects for a period of twelve (12) months from acceptance.", "twelve (12) months"),
                ("period", "The Contract term shall commence on the date of award and shall continue for a period of three (3) years.", "three (3) years"),
                ("conditions", "The Hospital's Standard Conditions for Services shall apply in full to this contract.", "Standard Conditions for Services"),
                ("award_criteria", "The contract is awarded to the tenderer with the highest total score.", "highest total score"),
                ("closing", "Closing Date & Time: 5 May 26, 4pm", "5 May 26, 4pm"),
                ("period", "Contract Period: 1 April 2027 to 31 March 2030", "1 April 2027 to 31 March 2030"),
                ("liquidated_damages", "A deduction of S$200 is applied as liquidated damages when a guard comes late.", "S$200"),
                ("liquidated_damages", "Damages of £45 per home per day are charged if a kitchen is not completed on time.", "£45 per home per day"),
                ("period", "The appointment will last 18 months from the letter of award.", "18 months"),
                ("period", "The services shall commence on 1 January 2027 and continue for a period of three years.", "three years"),
                ("conditions", "The form of contract to be used is the Public Works Department Form 203A (Rev. 1/2010).", "Public Works Department Form 203A (Rev. 1/2010)"),
                ("conditions", "The Board's Standard Conditions of Contract for Consultancy Services, 2021 edition, apply in full to this engagement.", "Standard Conditions of Contract for Consultancy Services"),
                ("tender_deposit", "Bidders submit a deposit of $1,000 by cheque alongside their official offer.", "$1,000"),
                ("defects_liability", "The defects liability period shall extend for eighteen months.", "eighteen months"),
                ("period", "The rental period shall commence on 28 April 2027 and conclude on 2 May 2027.", "28 April 2027 and conclude on 2 May 2027"),
                ("period", "The Contractor shall complete the entire repair at the motor pool not later than one hundred twenty (120) days after the notice to proceed.", "one hundred twenty (120) days"),
                ("payment", "All invoices shall be settled by the Trust within thirty (30) days of receipt.", "thirty (30) days of receipt"),
                ("award_criteria", "Quotes are scored: 40% will be allocated to price, 40% to design, and 20% to experience.", "price; 40%; design; 40%; experience; 20%"),
                ("closing", "Tenders must be closed at 2:00 pm local time on 23 March 2027.", "2:00 pm local time on 23 March 2027"),
                ("closing", "Quotations are to be sent in by close of business on 22 June 2026.", "close of business on 22 June 2026"),
                ("period", "The Contractor keeps the lifts running throughout the contract period of 24 months.", "24 months"),
                ("period", "This Licence shall be for a period of three (3) years.", "three (3) years"),
                ("performance_security", "The Operator shall pay a security deposit equivalent to three (3) months’ licence fee to the School.", "three (3) months’ licence fee"),
                ("award_criteria", "Tenders are scored. Price will account for 50% of the overall assessment, with comfort and design contributing 30%. Finally, the delivery programme will be assessed at 20%.",
                 "Price; 50%; comfort and design; 30%; delivery programme will be assessed; 20%"),
                ("award_criteria", "The award is based on 60% for quality and 40% for price.", "quality; 60%; price; 40%"),
                ("briefing", "You may visit both offices on 10 June 2026 at 9:30 am.", "10 June 2026 at 9:30 am"),
                ("submission", "Tenders must be submitted through the VendorPanel portal only.", "the VendorPanel portal only"),
                ("submission", "Tenders shall be uploaded to the Council's e-tendering portal at https://t.example.", "the Council's e-tendering portal at https://t.example")):
            with self.subTest(text=text):
                self.assertEqual([value], shown(terms(text), term))

    def test_broken_words_are_joined_only_when_the_document_knows_the_word(self):
        mend = et._mender(["the instal lation of the system", "installation is done", "installation again", "in to the box", "into it", "into them"])
        self.assertEqual("the installation of the system", mend("the instal lation of the system"))
        self.assertEqual("in to the box", mend("in to the box"))


class Traps(unittest.TestCase):
    """Sentences with a date, a length of time or a rate that is NOT the term. Each must leave the term "not found"."""

    CASES = {
        "closing": ("The earlier tender closed on 3 January 2026 at 4 pm.", "Tender documents are available for download until 3 March 2026, 4 pm.", "Tenders will be opened on 3 March 2026 at 4.05 pm.",
                    "Samples must be submitted by 3 March 2026.", "The tender briefing for all tenderers is on 3 March 2026 at 4 pm.", "Clarifications on the tender must be received by 3 March 2026.",
                    "Tender drawings dated 3 March 2026 form part of the documents.", "The works of this tender are to be completed by 3 March 2026."),
        "submission": ("Tender documents may be collected at the Estate Office, 3 Fern Road.", "Invoices are submitted through the supplier portal.", "Register at https://owner.example to receive tender notices.",
                       "We are pleased to submit our tender for the moving of an office containing 80 desks.", "| Tender box | It is opened at 4 pm on 3 March 2026 |"),
        "period": ("During the contract period the Contractor shall attend to calls within 7 days.", "The supplier has completed similar projects within the last five (5) years.",
                   "The Contractor shall complete the rectification within 14 days.", "The Defects Liability Period shall commence on completion and shall continue for a period of 24 months.", "The warranty period is 24 months.", "The performance test runs for 30 days.", "During the contract period calls for help are answered within 7 days.", "In case of a delay to the Completion Date, the Supplier shall give notice of it within seven (7) days.",
                   "The Defects Liability Period commences on the Completion Date and concludes 104 weeks thereafter.", "Offers must be delivered not later than 1:00 PM on June 9, 2026.",
                   "The Contractor shall hand over all documents within thirty days of the Completion Date.",
                   "The total mobilisation period is 14 days."),
        "validity": ("Prices are to remain firm for the whole contract period of 24 months.", "The insurance policy shall be valid for 12 months.",
                     "Each tender is accompanied by a banker's guarantee valid for 18 months.",
                     "Tender Validity\nThe winner of the tender must sign the letter of award within 14 days."),
        "tender_deposit": ("The tender deposit of an unsuccessful tenderer is returned within 30 days.", "The document fee is S$50.00."),
        "performance_security": ("The performance bond is returned three months after completion.", "The performance bond is released within 30 days."),
        "liquidated_damages": ("The Contractor pays liquidated damages of $50 per day for each worker absent.", "The administrative charge for late collection of a key is stated elsewhere.", "Liquidated damages are payable for every day of delay.",
                               "Liquidated damages of $100 apply to a lost key."),
        "defects_liability": ("During the Defects Liability Period the Contractor shall attend to a defect within 3 days.", "Defects found in the test are put right within 14 days."),
        "insurance": ("The Contractor shall indemnify the Owner against claims by third parties.", "Copies of the insurance policies are handed in within 10 days."),
        "payment": ("The Contractor shall submit his invoice within 7 days of completion.", "Payment terms: the Contractor shall submit his invoice within 7 days of completion.",
                    "8. PAYMENT\n8.1 The Contractor shall provide his bank details for the payment within 10 days of the award.", "The Contractor shall pay his sub-contractors within 14 days.", "Late payment bears interest after 30 days."),
        "award_criteria": ("The Owner does not bind itself to accept the lowest price.", "The lowest price will not necessarily be accepted.",
                           "PAYMENT\n| Milestone after award | Share |\n| On delivery | 60% |\n| On acceptance | 40% |"),
        "briefing": ("Register for the site visit before 3 March 2026.", "The site briefing for new workers is held each morning."),
        "conditions": ("This Contract is governed by the laws of England.", "The Conditions of Tendering govern the submission of tenders."),
    }

    def test_traps(self):
        for term, texts in self.CASES.items():
            for text in texts:
                with self.subTest(term=term, text=text):
                    self.assertEqual([], shown(terms(text), term))


class AfterTheFinalRun(unittest.TestCase):
    """The faults the three sealed files showed (README of the benchmark), by class, in invented words."""

    def test_the_closing_date_behind_a_subject_line(self):
        got = terms("Tenders shall be sent by e-mail to bids@fern.example, with the subject title:\n\"FERN/ITT/7 - Tender for repainting works completed in stages at the office at 9 Hill Street\", no later than 5 March 2027, 4:00pm.")
        self.assertEqual((["5 March 2027, 4:00pm"], ["bids@fern.example"]), (shown(got, "closing"), shown(got, "submission")))
        got = terms("| Documents | Mode of submission | Closing date |\n| All papers of the submission list | Tenders are submitted to bids@fern.example with the subject title <Tender for office lease advice> | 5 March 2027, 12.00 p.m. |")
        self.assertEqual((["5 March 2027, 12.00 p.m."], ["bids@fern.example"]), (shown(got, "closing"), shown(got, "submission")))

    def test_names_for_the_briefing_are_not_the_tender(self):
        got = terms("Tenderers give the names and email address(es) of the representatives who will attend the tender briefing to Ms Tan at tan@fern.example.", "All tender submissions shall be sent to Ms Tan at tan@fern.example.")
        self.assertEqual([[2]], [v["pages"] for v in got["submission"]["values"]])
        self.assertEqual(["bids@fern.example"], shown(terms("The winner attends a briefing. All tenders are to be e-mailed to bids@fern.example."), "submission"))
        self.assertTrue(got["submission"]["values"][0]["words"].startswith("All tender submissions"))

    def test_the_name_of_a_row_is_not_the_address(self):
        self.assertEqual(["Tender Box No.; 5 Fern Road, #01-02, Singapore 100000"], shown(terms("| Tender Box No. : | 5 Fern Road, #01-02, Singapore 100000 |\n| Closing Date : | 5March2027, 5pm |"), "submission"))

    def test_a_date_without_spaces(self):
        self.assertEqual(["5March2027, 5pm"], shown(terms("| Tender Box No. : | 5 Fern Road |\n| Closing Date : | 5March2027, 5pm |"), "closing"))

    def test_briefing_one_thing_to_a_line(self):
        value = "Venue: The Fern Hall; Date: 9 February 2027; Time: 10.00am"
        self.assertEqual([value], shown(terms("Tenderers have to attend the site briefing as follows:\n" + value.replace("; ", "\n") + "\nContact: Mr Lim"), "briefing"))
        self.assertEqual(["Date: 9 February 2027; Time: 10.00am"], shown(terms("The site visit is held as follows:\nDate: 9 February 2027\nTime: 10.00am"), "briefing"))
        self.assertEqual(["Date: 9 February 2027; Time: 10.00am"], shown(terms("The details of the tender briefing are as follows: Date: 9 February 2027\nTime: 10.00am"), "briefing"))
        self.assertEqual(["10.00 a.m. on 9 February 2027; Location shall be at 5 Fern Road"], shown(terms("4. There will be a site briefing at 10.00 a.m. on 9 February 2027. Location shall be at 5 Fern Road."), "briefing"))

    def test_criteria_one_to_a_line_without_weights(self):
        got = terms("8 EVALUATION\n8.1 Tenders are evaluated based on the following criteria:\na. Compliance with the brief\nb. Competitive price\nc. Past work\n8.2 The Owner need not give reasons.")
        self.assertEqual(["Compliance with the brief; Competitive price; Past work"], shown(got, "award_criteria"))
        self.assertEqual([], shown(terms("The forms are evaluated against the following criteria:\na. Signature\nb. Date"), "award_criteria"))        # nothing about the price: no award criteria

    def test_figures_apart_from_their_words(self):
        got = terms("21.1 The goods carry a warranty period of Twelve\n(12) months.", "5.3 The Date of Completion is on or before 4 June 2027. Total period shall be 4 0 days from the commencement date.")
        self.assertEqual(["Twelve (12) months"], shown(got, "defects_liability"))
        self.assertEqual(["4 June 2027", "40 days"], shown(got, "period"))

    def test_a_part_of_the_period_and_an_option_are_not_the_period(self):
        got = terms("2.1 The Contract Period (inclusive of 14 days to move in) shall be eight (8) weeks.", "2.3 The Owner has the option, at his sole discretion, to extend the contract period by one or several additional periods, together no longer than 12 months.")
        self.assertEqual(["eight (8) weeks"], shown(got, "period"))
        self.assertEqual(["option to extend: 12 months (page 2)"], got["period"]["values"][0]["notes"])

    def test_a_longer_validity_on_request_is_no_conflict(self):
        got = terms("5. Our tender is valid for three (3) months from the closing date.", "6. When asked by you, we shall extend the validity of this tender once or several times, together by no more than 1 month.")
        self.assertEqual((["three (3) months"], ""), (shown(got, "validity"), got["validity"]["note"]))
        self.assertIn("extend it by: 1 month (page 2)", got["validity"]["values"][0]["notes"][0])
        self.assertEqual(["ninety days"], shown(terms("The validity of the tender shall extend for a period of ninety days from the closing date."), "validity"))
        self.assertEqual(["90 days"], shown(terms("If the closing date is extended, tenders remain valid for 90 days from the new date."), "validity"))

    def test_payment_in_stages_and_by_an_owner_of_any_name(self):
        got = terms("10 PAYMENT\n10.1 20% of the Contract Value upon the order.\n10.2 The second payment is 80% of the Contract Value on completion, within thirty (30) days of the invoice.")
        self.assertEqual(["20% of the Contract Value upon the order", "80% of the Contract Value on completion, within thirty (30) days of the invoice"], shown(got, "payment"))
        got = terms("7. Final payment will be paid within 30 days after delivery.", "8. PAYMENT\n8.2 FERN shall pay the Contractor within thirty (30) days from the date of the invoice by bank transfer.\n8.3 The Contractor shall provide his bank details for the payment within ten (10) days.", "31. PAYMENT SCHEDULE\n31.1 21 days from the receipt of invoice.")
        self.assertEqual(["30 days after delivery", "thirty (30) days from the date of the invoice", "21 days from the receipt of invoice"], shown(got, "payment"))

    def test_a_monthly_something_else_is_no_note(self):
        got = terms("The Trust helps members to pay for treatment, and gives out a monthly food allowance.", "Payment shall be made within thirty (30) days of receipt of a tax invoice.")
        self.assertEqual([], got["payment"]["values"][0]["notes"])

    def test_every_page_has_its_own_words(self):
        got = terms("The closing date for tenders is 3 March 2026, 4 pm.", "Nothing.", "Tenders close on 3 Mar 2026 at 1600 hrs.")
        self.assertEqual([([1], "3 March 2026, 4 pm", "The closing date for tenders is 3 March 2026, 4 pm."), ([3], "3 Mar 2026 at 1600 hrs", "Tenders close on 3 Mar 2026 at 1600 hrs.")],
                         [(p["pages"], p["value"], p["words"]) for p in got["closing"]["values"][0]["places"]])
        row = next(line for line in et.to_markdown({"mode": "m", "unit": "page", "terms": got}).splitlines() if line.startswith("| Closing"))
        self.assertIn("(page 1) The closing date for tenders is 3 March 2026, 4 pm. (page 3) Tenders close on 3 Mar 2026 at 1600 hrs.", row)

    def test_long_words_are_cut_but_never_the_value(self):
        text = "word " * 150 + "the tender closes on 3 March 2026, 4 pm"
        self.assertIn("3 March 2026, 4 pm", et._around({"words": text, "value": "3 March 2026, 4 pm"}, 200))
        self.assertLess(len(et._around({"words": text, "value": "3 March 2026, 4 pm"}, 200)), 230)

    def test_not_found_says_where_to_look(self):
        got = et.read_text(pages("Nothing here.", "4.6 The Contractor provides the necessary insurance."), "off")
        self.assertEqual(("not found", [2]), (got["terms"]["insurance"]["state"], got["terms"]["insurance"]["look"]))
        self.assertIn("| Insurance | **not found** (words of this kind stand on page 2: look there) |", et.to_markdown(got))
        self.assertIn("| Payment terms | **not found** |", et.to_markdown(got))

    def test_the_words_stand_on_their_page_as_another_reading_of_the_file_has_it(self):
        """The gate checks against the reader's own text. Here: against the plain text pypdf gives for the page."""
        from pypdf import PdfReader

        def bare(text):
            return "".join(c for c in et._fold(text) if c.isalnum())
        checked = 0
        for path in sorted((BENCH / "made_up" / "files").glob("*.pdf")):
            plain = [bare(page.extract_text() or "") for page in PdfReader(str(path)).pages]
            for term, entry in et.read_file(path, "off")["terms"].items():
                for value in entry["values"]:
                    self.assertEqual(value["pages"], sorted({p for place in value["places"] for p in place["pages"]}))
                    for place in value["places"]:
                        near = "".join(plain[place["pages"][0] - 1:place["pages"][-1]])
                        for piece in (x for stretch in place["words"].split(" … ") for x in stretch.split(" | ")):
                            self.assertIn(bare(piece), near, (path.name, term, place))
                        checked += 1
        self.assertGreater(checked, 350)


class Model(unittest.TestCase):
    """The model proposes; the program decides. The model here is a script."""

    TEXT = ("Kindly note our house rule on lateness: S$250 is owed for each day behind programme.", "The Owner wishes everybody well.")

    def ask(self, reply, seen=None):
        def answer(_system, user):
            if seen is not None:
                seen.append(user)
            return reply if isinstance(reply, str) else json.dumps(reply)
        return answer

    def test_a_true_proposal_is_kept_and_marked(self):
        got = terms(*self.TEXT, ask=self.ask({"found": True, "value": "S$250 is owed for each day", "words": "S$250 is owed for each day behind programme"}))
        self.assertEqual(["S$250 is owed for each day"], shown(got, "liquidated_damages"))
        self.assertEqual("model", got["liquidated_damages"]["values"][0]["by"])
        self.assertEqual([1], got["liquidated_damages"]["values"][0]["pages"])
        self.assertEqual("not found", got["insurance"]["state"])       # the same answer to another question is not a value of that kind

    def test_an_invented_value_is_dropped(self):
        got = terms(*self.TEXT, ask=self.ask({"found": True, "value": "S$900 per day", "words": "S$900 per day for lateness"}))
        self.assertTrue(all(t["state"] == "not found" for t in got.values()), {k: v for k, v in got.items() if v["values"]})

    def test_a_true_stretch_of_the_wrong_kind_is_dropped(self):
        got = terms("The deposit for the key is S$80.", "The winner gives security of some kind.", ask=self.ask({"found": True, "value": "S$80", "words": "The deposit for the key is S$80."}))
        self.assertEqual("not found", got["tender_deposit"]["state"])
        self.assertEqual("not found", got["performance_security"]["state"])

    def test_the_cap_is_not_taken_for_the_rate(self):
        got = terms("The Owner keeps back for lateness 3% of the fee per week, at the most 10% of the fee.", "x", ask=self.ask({"found": True, "value": "10% of the fee", "words": "at the most 10% of the fee"}))
        self.assertEqual("not found", got["liquidated_damages"]["state"])

    def test_broken_and_negative_answers(self):
        for reply in ("", "no idea", "{", "[1]", {"found": False, "value": "S$250", "words": ""}, {"found": "true", "value": "S$250 is owed for each day", "words": ""}):
            self.assertEqual("not found", terms(*self.TEXT, ask=self.ask(reply))["liquidated_damages"]["state"], reply)

    def test_only_what_the_rules_did_not_find_is_asked(self):
        seen = []
        terms("Tenders remain valid for 90 days.", "The period is open.", ask=self.ask({"found": False, "value": "", "words": ""}, seen))
        self.assertTrue(seen)
        self.assertFalse([s for s in seen if "how long the tender stays valid" in s])

    def test_the_result_says_how_it_was_read(self):
        self.assertIn("no model was used", et.read_text(pages("Tenders remain valid for 90 days."), "off")["mode"])
        with patch.object(et, "_local", side_effect=OSError("nobody there")):
            self.assertIn("did not answer", et.read_text(pages("Tenders remain valid for 90 days."), "on")["mode"])

    def test_a_model_that_falls_silent_is_mentioned(self):
        self.assertIn("got no answer", et.read_text(pages(*self.TEXT), "on", self.ask(""))["mode"])
        self.assertNotIn("got no answer", et.read_text(pages(*self.TEXT), "on", self.ask({"found": False, "value": "", "words": ""}))["mode"])

    def test_the_model_is_on_this_computer(self):
        self.assertTrue(et.OLLAMA.startswith("http://127.0.0.1:"))


class Files(unittest.TestCase):
    def test_word_file_with_pages_and_without(self):
        files = BENCH / "made_up" / "files"
        paged, plain = et.read_file(files / "a1_town_council_cleaning.docx", "off"), et.read_file(files / "b2_condominium_repainting.docx", "off")
        self.assertEqual(("page", 5), (paged["unit"], paged["pages"]))
        self.assertEqual([4], paged["terms"]["period"]["values"][0]["pages"])
        self.assertEqual("paragraph", plain["unit"])
        self.assertIn("no page numbers", et.to_markdown(plain))

    def test_long_text_without_a_full_stop_ends_in_time(self):
        started = time.monotonic()
        et.read_text(pages("tender delay damages contract the conditions of contract applying to payment invoice " * 1500), "off")
        et.read_text(pages("1 2 3 4 5 " * 6000), "off")
        self.assertLess(time.monotonic() - started, 30)

    def test_a_file_without_text_or_of_another_kind(self):
        with tempfile.TemporaryDirectory() as folder:
            broken = Path(folder) / "x.pdf"
            broken.write_bytes(b"%PDF-1.4 nothing")
            err = io.StringIO()
            with contextlib.redirect_stderr(err):
                self.assertEqual(2, et.main([str(broken)]))
                self.assertEqual(2, et.main([str(Path(folder) / "absent.pdf")]))
            self.assertIn("was not read", err.getvalue())
        with self.assertRaises(ValueError):
            et.read_file(Path("x.xlsx"))

    def test_markdown_has_all_terms_and_no_broken_rows(self):
        rows = et.to_markdown(et.read_file(BENCH / "made_up" / "files" / "a2_statutory_board_building.pdf", "off")).splitlines()
        self.assertTrue(all(line.count("|") == 6 for line in rows if line.startswith("| ")), rows)      # words from a table hold bars of their own
        result = et.read_file(BENCH / "made_up" / "files" / "b6_museum_display_quotation.pdf", "off")
        table = [line for line in et.to_markdown(result).splitlines() if line.startswith("| ")]
        self.assertTrue(all(line.count("|") == 6 for line in table), table)
        for _term, name in et.TERMS:
            self.assertTrue(any(line.startswith(f"| {name} |") for line in table), name)
        self.assertIn("**not found**", et.to_markdown(result))


class ChineseStaysAsItIs(unittest.TestCase):
    def test_no_english_section_in_a_chinese_draft(self):
        from packing_assistant.tools.tender_parse import build_workbench_extract_table, parse_tender_text, run_tender_pipeline

        chinese = (ROOT / "test" / "benchmarks" / "real_tender" / "cn_selection.md").read_text(encoding="utf-8")
        blob = f"解析招标 招标文件.pdf\n\n### 招标文件.pdf\n〔第1页〕\n\n{chinese}"
        self.assertEqual("", et.draft_section(blob))
        self.assertFalse(et.is_english(chinese + "\nInvitation to Tender, Contract, Tenderer" * 40))
        self.assertEqual(build_workbench_extract_table(parse_tender_text(blob, source="t"), project_name="甲"),
                         run_tender_pipeline(blob, source="t", project_name="甲")["extract_table_markdown"])

    def test_an_english_draft_gets_the_section_per_file(self):
        from packing_assistant.tools.tender_parse import run_tender_pipeline

        body = (BENCH / "made_up" / "src" / "a3_uk_grounds_services.md").read_text(encoding="utf-8")
        paged = "\n".join(f"〔第{n}页〕\n\n{part}" for n, part in enumerate(body.split("\n===\n"), 1))
        draft = run_tender_pipeline(f"parse tender A.pdf\n\n### A.pdf\n{paged}\n\n### B.pdf\n{paged}", source="t")["extract_table_markdown"]
        self.assertEqual(1, draft.count("## English tender terms: A.pdf"))
        self.assertEqual(1, draft.count("## English tender terms: B.pdf"))
        self.assertLess(draft.index("## English tender terms: A.pdf"), draft.index("## 1 "))
        self.assertIn("| Tender validity | 120 days | 3 |", draft)
        self.assertIn("no model was used", draft)


class Scorer(unittest.TestCase):
    KEY = {"required": [{"has": ["9 March 2027", "3pm"], "pages": [2, 4]}]}

    def grade(self, term, entry, *values):
        return sc.grade(term, entry, [{"value": v, "pages": p} for v, p in values])[0]

    def test_the_five_grades(self):
        self.assertEqual("right", self.grade("closing", self.KEY, ("9 Mar 2027 at 15:00", [4])))
        self.assertEqual("partly right", self.grade("closing", self.KEY, ("9 March 2027", [4])))
        self.assertEqual("partly right", self.grade("closing", self.KEY, ("9 March 2027, 3.00 p.m.", [5])))
        self.assertEqual("partly right", self.grade("closing", self.KEY, ("9 March 2027, 3pm", [2]), ("2 March 2027, 3pm", [5])))
        self.assertEqual("wrong", self.grade("closing", self.KEY, ("2 March 2027, 3pm", [5])))
        self.assertEqual("wrong", self.grade("closing", {"absent": True}, ("2 March 2027, 3pm", [5])))
        self.assertEqual('right "not found"', self.grade("closing", {"absent": True}))
        self.assertEqual('wrong "not found"', self.grade("closing", self.KEY))

    def test_several_values_and_optional_ones(self):
        entry = {"required": [{"has": ["10%", "per week"], "pages": [3]}, {"has": ["$640", "per day"], "pages": [31]}], "optional": [{"has": ["20%"], "pages": [3]}]}
        week, day = ("10% of the award per week", [3]), ("$640 per day", [31])
        self.assertEqual("right", self.grade("liquidated_damages", entry, week, day))
        self.assertEqual("right", self.grade("liquidated_damages", entry, week, day, ("20% of the price", [3])))
        self.assertEqual("partly right", self.grade("liquidated_damages", entry, week))
        self.assertEqual("partly right", self.grade("liquidated_damages", entry, week, day, ("10% per month", [3])))
        self.assertEqual("partly right", self.grade("liquidated_damages", entry, week, day, ("$100 per day", [31])))
        self.assertEqual("partly right", self.grade("liquidated_damages", entry, ("20% of the price", [3])))

    def test_criteria_may_come_one_by_one(self):
        entry = {"required": [{"has": ["price", "60", "quality", "40"], "pages": [3]}]}
        self.assertEqual("right", self.grade("award_criteria", entry, ("Price 60 points", [3]), ("Quality 40 points", [3])))
        self.assertEqual("partly right", self.grade("award_criteria", entry, ("Price 60 points", [3])))

    def test_pieces(self):
        for piece, text, same in (("30 days", "thirty (30) days after", True), ("1 year", "twelve (12) months", True), ("30 days", "3 days", False), ("120 days", "one hundred twenty (120) calendar days", True), ("20 days", "one hundred twenty (120) calendar days", False),
                                  ("15 months", "15 (fifteen) months", True), ("5%", "five per cent (5%)", True),
                                  ("5%", "15%", False), ("5%", "0.5%", False), ("$640", "S$640.00 per day", True), ("$640", "$6,400", False), ("noon|2pm", "12:00 noon", True), ("60", "160 points", False),
                                  ("8 May 2026", "08/05/2026", True), ("Tender Box", "the tender-box at", True), ("2pm", "2.30 pm", False), ("9 March 2027", "9March2027", True)):
            self.assertEqual(same, sc.piece_in(piece, text), (piece, text))

    def test_a_key_must_answer_all_terms(self):
        good = {"files": [{"id": "X", "sha256": "0" * 64, "terms": {t: {"absent": True} for t in sc.TERMS}}]}
        self.assertEqual([], sc.check_key(good))
        del good["files"][0]["terms"]["payment"]
        self.assertEqual(1, len(sc.check_key(good)))
        self.assertEqual([t for t, _n in et.TERMS], list(sc.TERMS))


class FinalRunHappensOnce(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        base = Path(self.tmp.name).resolve()
        self.repo, self.files = base / "repo", base / "sealed"
        self.here = self.repo / "bench"
        self.here.mkdir(parents=True)
        self.files.mkdir()
        (self.here / "known_files.json").write_text('{"files": []}', encoding="utf-8")
        (self.files / "t.pdf").write_bytes(b"sealed")
        self.git("init", "-q")
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "x")
        self.head = self.git("rev-parse", "HEAD")
        self.digest = hashlib.sha256(b"sealed").hexdigest()
        self.key = {"set": "final", "files": [{"id": "F1", "file": "t.pdf", "sha256": self.digest, "terms": {t: {"absent": True} for t in sc.TERMS}}]}
        self.reads = 0

    def tearDown(self):
        self.tmp.cleanup()

    def git(self, *args):
        return subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t.invalid", "-c", "core.autocrlf=false", "-c", "gc.auto=0", "-c", "maintenance.auto=false", "-c", "core.fsmonitor=false",
                               *args], cwd=self.repo, stdin=subprocess.DEVNULL, capture_output=True, text=True, check=True, timeout=60).stdout.strip()

    def go(self, **change):
        def reader(_path):
            self.reads += 1
            if change.get("breaks"):
                raise KeyboardInterrupt
            return {"mode": "test", "terms": {}}
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code, record = sc.final_run(change.get("key", self.key), self.files, change.get("commit", self.head), change.get("seal", self.digest + "  t.pdf"),
                                        lambda: [("default", reader)], root=self.repo, here=self.here)
        return code, record, out.getvalue()

    def test_once_and_never_again(self):
        code, record, _ = self.go()
        self.assertEqual((0, 1), (code, self.reads))
        self.assertEqual(13, record["runs"][0]["total"]['right "not found"'])
        self.assertTrue(record["finished"])
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "the score")
        code, _, said = self.go(commit=self.git("rev-parse", "HEAD"))
        self.assertEqual((2, 1), (code, self.reads))
        self.assertIn("scored once already", said)
        (self.here / sc.LEDGER).unlink()                                    # the file beside the script gone: the one in the git folder still knows
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "forget it")
        self.assertEqual(2, self.go(commit=self.git("rev-parse", "HEAD"))[0])
        self.assertEqual(1, self.reads)

    def test_a_run_that_breaks_off_is_used_up(self):
        with self.assertRaises(KeyboardInterrupt):
            self.go(breaks=True)
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "x2")
        self.assertEqual(2, self.go(commit=self.git("rev-parse", "HEAD"))[0])

    def test_a_file_that_cannot_be_read_is_a_grade_not_a_crash(self):
        def broken(_path):
            raise ValueError("no text layer")
        with contextlib.redirect_stdout(io.StringIO()):
            key = {"files": [{**self.key["files"][0], "terms": {**self.key["files"][0]["terms"], "closing": Scorer.KEY}}]}
            total = sc.run(key, self.files, broken, final=True)["total"]
            with self.assertRaises(ValueError):                 # while developing, a fault has to be seen
                sc.run(key, self.files, broken)
        self.assertEqual((12, 1), (total['right "not found"'], total['wrong "not found"']))

    def test_what_stops_it_before_it_begins(self):
        other = {**self.key, "files": [{**self.key["files"][0], "sha256": "1" * 64}]}
        short = {**self.key, "files": [{**self.key["files"][0], "terms": {}}]}
        for change, reason in (({"commit": "f" * 40}, "not the named commit"), ({"commit": ""}, "not the named commit"), ({"seal": "2" * 64}, "seal list"), ({"key": other}, "sha256 differs"), ({"key": short}, "absent")):
            code, _, said = self.go(**change)
            self.assertEqual(2, code, change)
            self.assertIn(reason, said)
        (self.repo / "stray.txt").write_text("x", encoding="utf-8")
        self.assertIn("not clean", self.go()[2])
        (self.repo / "stray.txt").unlink()
        self.assertEqual(0, self.reads)
        self.assertEqual(0, self.go()[0])                                   # a refusal costs nothing: the one run is still there

    def test_a_development_file_is_no_final_file(self):
        (self.here / "known_files.json").write_text(json.dumps({"files": [{"sha256": self.digest}]}), encoding="utf-8")
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "known")
        self.assertIn("development file", self.go(commit=self.git("rev-parse", "HEAD"))[2])

    def test_unknown_files_are_not_scored_without_final(self):
        key = self.files / "key.json"
        key.write_text(json.dumps(self.key), encoding="utf-8")
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            self.assertEqual(2, sc.main(["--key", str(key), "--files", str(self.files)]))
        self.assertIn("use --final, once", out.getvalue())


class MadeUpTenders(unittest.TestCase):
    """Development floors, not results: the rules have seen these files (README of the benchmark)."""

    def test_floors(self):
        floors = json.loads((BENCH / "floors.json").read_text(encoding="utf-8"))
        for group, floor in floors.items():
            key = json.loads((BENCH / "made_up" / f"key_{group}.json").read_text(encoding="utf-8"))
            with contextlib.redirect_stdout(io.StringIO()) as out:
                total = sc.run(key, BENCH / "made_up" / "files", lambda path: et.read_file(path, "off"), verbose=True)["total"]
            good, bad = total["right"] + total['right "not found"'], total["wrong"]
            self.assertGreaterEqual(good, floor["right_min"], out.getvalue())
            self.assertLessEqual(bad, floor["wrong_max"], out.getvalue())


if __name__ == "__main__":
    unittest.main()
