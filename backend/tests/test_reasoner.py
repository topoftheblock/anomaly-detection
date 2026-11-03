from app.symbolic.facts import FactBuilder
from app.symbolic.reasoner import check


def invoice(total="1309.00"):
    b = FactBuilder("pattern")
    b.add("line_item:1", "quantity", "10", [5])
    b.add("line_item:1", "unit_price", "100.00", [5])
    b.add("line_item:1", "amount", "1,000.00", [5])
    b.add("line_item:2", "quantity", "2", [6])
    b.add("line_item:2", "unit_price", "50", [6])
    b.add("line_item:2", "amount", "100", [6])
    b.add("document", "subtotal", "1,100.00", [8])
    b.add("document", "tax_rate", "19%", [9])
    b.add("document", "tax_amount", "209.00", [9])
    b.add("document", "total_amount", total, [10])
    b.add("document", "issue_date", "2026-03-01", [2])
    b.add("document", "payment_terms_days", "30", [12])
    b.add("document", "due_date", "2026-03-31", [13])
    return b


def test_consistent_invoice_has_no_conflicts():
    assert check(invoice().facts) == []


def test_wrong_total_is_one_finding_with_repair():
    conflicts = check(invoice(total="1390.00").facts)
    assert len(conflicts) == 1
    c = conflicts[0]
    assert c.kind == "arithmetic"
    assert c.suspect.lines == [10]
    assert c.expected == "1,309.00"


def test_restated_value_conflict():
    b = invoice()
    b.add("document", "total_amount", "1,390.00", [20])
    conflicts = check(b.facts)
    assert len(conflicts) == 1
    assert conflicts[0].kind == "value_conflict"
    assert set(conflicts[0].lines) == {10, 20}


def test_due_date_and_order_axioms():
    b = invoice()
    b.facts[-1].value = b.facts[-1].value.replace(day=25)  # due date 2026-03-25
    b.add("document", "order_date", "2026-02-20", [3])
    b.add("document", "delivery_date", "2026-02-10", [4])
    kinds = sorted(c.kind for c in check(b.facts))
    assert kinds == ["temporal", "temporal"]


def test_semantic_claims():
    b = invoice()
    b.add("delivery", "complete", "true", [30], value_type="boolean")
    b.add("delivery", "complete", "false", [31], value_type="boolean")
    b.add("document", "fully_paid", "true", [32], value_type="boolean")
    conflicts = check(b.facts)
    assert sorted(c.kind for c in conflicts) == ["semantic", "semantic"]
    assert any(set(c.lines) == {30, 31} for c in conflicts)
    assert any(32 in c.lines and 10 in c.lines for c in conflicts)


def test_free_form_non_boolean_facts_are_not_asserted():
    b = invoice()
    b.add("document", "reference_date", "2019-05-12", [40], value_type="date")
    b.add("document", "reference_date", "2020-01-01", [41], value_type="date")
    assert check(b.facts) == []
