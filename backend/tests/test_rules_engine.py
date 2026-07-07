import datetime as dt
from types import SimpleNamespace

from app.agents import rules_engine


def make_doc(**overrides):
    defaults = dict(
        document_creation_date=dt.datetime(2026, 1, 1),
        transaction_date=dt.datetime(2026, 1, 2),
        delivery_date=dt.datetime(2026, 1, 3),
        contract_end_date=dt.datetime(2027, 1, 1),
        submission_date=dt.datetime(2026, 1, 2),
        processing_date=dt.datetime(2026, 1, 3),
        line_items=[{"description": "item", "quantity": 1, "unit_price": 100.0, "amount": 100.0}],
        tax_amount=19.0,
        discount_amount=0.0,
        total_amount=119.0,
        vendor_name="Acme Industrial Supply GmbH",
        tax_id="DE123456789",
        po_number="PO-1",
    )
    defaults.update(overrides)
    return SimpleNamespace(**defaults)


def test_a1_date_causality():
    doc = make_doc(document_creation_date=dt.datetime(2026, 2, 1))
    violations = rules_engine.check_temporal_rules(doc, sla_hours=48)
    assert any(v.rule_code == "A1" for v in violations)


def test_a2_expired_contract():
    doc = make_doc(contract_end_date=dt.datetime(2020, 1, 1))
    violations = rules_engine.check_temporal_rules(doc, sla_hours=48)
    assert any(v.rule_code == "A2" for v in violations)


def test_a3_sla_violation():
    doc = make_doc(processing_date=dt.datetime(2026, 1, 10))
    violations = rules_engine.check_temporal_rules(doc, sla_hours=48)
    assert any(v.rule_code == "A3" for v in violations)


def test_b1_reconciliation_failure():
    doc = make_doc(total_amount=999.0)
    violations = rules_engine.check_financial_rules(doc, historical_avg=None, variance_threshold=0.2)
    assert any(v.rule_code == "B1" for v in violations)


def test_b2_variance_threshold():
    doc = make_doc(total_amount=1000.0, line_items=[{"quantity": 1, "unit_price": 981.0, "amount": 981.0}], tax_amount=19.0)
    violations = rules_engine.check_financial_rules(doc, historical_avg=500.0, variance_threshold=0.2)
    assert any(v.rule_code == "B2" for v in violations)


def test_b3_negative_quantity():
    doc = make_doc(line_items=[{"description": "x", "quantity": -1, "unit_price": 10.0, "amount": -10.0}], total_amount=9.0, tax_amount=19.0)
    violations = rules_engine.check_financial_rules(doc, historical_avg=None, variance_threshold=0.2)
    assert any(v.rule_code == "B3" for v in violations)


def test_c1_placeholder_fields():
    doc = make_doc(po_number="TBD")
    violations = rules_engine.check_entity_rules(doc, master_vendors=["Acme Industrial Supply GmbH"])
    assert any(v.rule_code == "C1" for v in violations)


def test_c2_unknown_vendor():
    doc = make_doc(vendor_name="Totally Unknown Corp")
    violations = rules_engine.check_entity_rules(doc, master_vendors=["Acme Industrial Supply GmbH"])
    assert any(v.rule_code == "C2" for v in violations)


def test_c3_bad_tax_id_format():
    doc = make_doc(tax_id="XX1")
    violations = rules_engine.check_entity_rules(doc, master_vendors=["Acme Industrial Supply GmbH"], vendor_country="DE")
    assert any(v.rule_code == "C3" for v in violations)


def test_clean_document_has_no_violations():
    doc = make_doc()
    violations = rules_engine.run_all_rules(
        doc,
        sla_hours=48,
        variance_threshold=0.2,
        historical_avg=119.0,
        master_vendors=["Acme Industrial Supply GmbH"],
    )
    assert violations == []
