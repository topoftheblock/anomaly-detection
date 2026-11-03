from app.symbolic import pattern_extractor

DOC = """INVOICE
VAT ID: DE123456789
Invoice No: INV-2026-1003
Date of issue: September 2, 2026
Your PO: PO-5012
Pos | Description | Qty | Unit Price | Amount
1 | Spare parts | 34 | 57.15 | 1,943.10
Net total: 1,943.10
VAT 7%: 136.02
Grand total: EUR 2,079.12
Payment terms: net 30 days
An early payment discount of 2% applies if paid within 7 days.
Complaints regarding visible damage must be raised within 5 days of delivery.
This delivery is governed by our framework agreement FA-2019-07 dated 12.05.2019.
Please quote the invoice number with your payment.""".split("\n")


def slots():
    return {(f.entity, f.attribute): f.value for f in pattern_extractor.extract(DOC)}


def test_labeled_fields_and_table():
    s = slots()
    assert s[("document", "invoice_number")] == "INV20261003"
    assert s[("document", "po_number")] == "5012"
    assert s[("document", "subtotal")] == 1943.10
    assert s[("document", "tax_rate")] == 7.0
    assert s[("document", "tax_amount")] == 136.02
    assert s[("document", "total_amount")] == 2079.12
    assert s[("document", "currency")] == "EUR"
    assert s[("line_item:1", "amount")] == 1943.10


def test_distractors_do_not_land_on_document_slots():
    facts = pattern_extractor.extract(DOC)
    terms = [f.value for f in facts if f.attribute == "payment_terms_days"]
    assert terms == [30]
    assert [f.value for f in facts if f.attribute == "early_payment_discount_days"] == [7]
    assert not [f for f in facts if f.attribute == "tax_rate" and f.value == 2.0]
    assert len([f for f in facts if f.attribute == "invoice_number"]) == 1
    assert not [f for f in facts if f.attribute == "issue_date" and f.value.year == 2019]


def test_grounding_reanchors_and_drops():
    from app.symbolic.facts import FactBuilder
    from app.symbolic.grounding import ground

    b = FactBuilder("llm")
    off_by_one = b.add("document", "total_amount", "2079.12", [9])  # actually on line 10
    invented = b.add("document", "total_amount", "9999.00", [10])
    claim = b.add("document", "prices_include_tax", "false", [8], value_type="boolean",
                  quote="Prices are stated exclusive of VAT.")
    assert ground(off_by_one, DOC).lines == [10]
    assert ground(invented, DOC) is None
    assert ground(claim, DOC) is None  # quote not on/near the cited line
