"""Synthetic demo dataset: master vendor DB + normal/anomalous invoices.

Stands in for the "Data Science Team: provide sample datasets of normal
and anomalous documents" action item from the agenda. Deterministic
(seeded) so the demo is reproducible on every fresh `docker compose up` /
`uvicorn` start.
"""

from __future__ import annotations

import datetime as dt
import random
from types import SimpleNamespace

from sqlalchemy.orm import Session

from app import models, schemas
from app.agents import orchestrator
from app.agents.ml_model import build_feature_rows, ml_model

random.seed(42)

VENDORS = [
    ("Acme Industrial Supply GmbH", "DE123456789", 4200.0),
    ("Nordwind Logistics AG", "DE987654321", 8600.0),
    ("Blue Harbor Consulting Ltd", "GB123456789", 3100.0),
    ("Sterling Office Solutions", "12-3456789", 1500.0),
    ("Pinnacle Manufacturing Co", "DE111222333", 15200.0),
    ("Rheinland Facility Services", "DE444555666", 2600.0),
    ("Atlas Freight Partners", "GB987654321", 5400.0),
    ("Meridian Software Systems", "98-7654321", 9800.0),
]


def _date(days_from_now: int) -> dt.date:
    return dt.date.today() + dt.timedelta(days=days_from_now)


def _normal_invoice(vendor_name: str, base_amount: float, idx: int) -> schemas.DocumentIngest:
    variance = random.uniform(-0.12, 0.12)
    total = round(base_amount * (1 + variance), 2)
    tax = round(total * 0.19 / 1.19, 2)
    subtotal = round(total - tax, 2)
    creation = _date(-random.randint(20, 40))
    return schemas.DocumentIngest(
        source_filename=f"seed_normal_{idx}.json",
        vendor_name=vendor_name,
        tax_id=next(t for n, t, _ in VENDORS if n == vendor_name),
        po_number=f"PO-{2000 + idx}",
        currency="EUR",
        document_creation_date=creation,
        transaction_date=creation + dt.timedelta(days=1),
        delivery_date=creation + dt.timedelta(days=3),
        contract_end_date=_date(180),
        submission_date=creation + dt.timedelta(days=4),
        processing_date=creation + dt.timedelta(days=5),
        line_items=[
            {
                "description": "Standard goods/services",
                "quantity": 1,
                "unit_price": subtotal,
                "amount": subtotal,
            }
        ],
        tax_amount=tax,
        discount_amount=0.0,
        total_amount=total,
    )


def _anomalous_invoices() -> list[schemas.DocumentIngest]:
    vendor = VENDORS[0][0]
    creation = _date(-10)

    return [
        # A1: creation date after transaction date.
        schemas.DocumentIngest(
            source_filename="seed_anomaly_A1.json",
            vendor_name=vendor,
            tax_id="DE123456789",
            po_number="PO-3001",
            document_creation_date=_date(-1),
            transaction_date=_date(-15),
            delivery_date=_date(-12),
            contract_end_date=_date(200),
            submission_date=_date(-1),
            processing_date=_date(0),
            line_items=[{"description": "Bulk hardware order", "quantity": 10, "unit_price": 420.0, "amount": 4200.0}],
            tax_amount=798.0,
            discount_amount=0.0,
            total_amount=4998.0,
        ),
        # A2: expired contract.
        schemas.DocumentIngest(
            source_filename="seed_anomaly_A2.json",
            vendor_name=VENDORS[4][0],
            tax_id="DE111222333",
            po_number="PO-3002",
            document_creation_date=creation,
            transaction_date=creation,
            delivery_date=creation + dt.timedelta(days=2),
            contract_end_date=_date(-30),
            submission_date=creation + dt.timedelta(days=3),
            processing_date=creation + dt.timedelta(days=4),
            line_items=[{"description": "Annual maintenance", "quantity": 1, "unit_price": 15200.0, "amount": 15200.0}],
            tax_amount=2888.0,
            discount_amount=0.0,
            total_amount=18088.0,
        ),
        # A3: SLA breach (submission -> processing > 48h).
        schemas.DocumentIngest(
            source_filename="seed_anomaly_A3.json",
            vendor_name=VENDORS[1][0],
            tax_id="DE987654321",
            po_number="PO-3003",
            document_creation_date=creation,
            transaction_date=creation,
            delivery_date=creation + dt.timedelta(days=2),
            contract_end_date=_date(200),
            submission_date=creation,
            processing_date=creation + dt.timedelta(days=6),
            line_items=[{"description": "Freight services", "quantity": 1, "unit_price": 8600.0, "amount": 8600.0}],
            tax_amount=1634.0,
            discount_amount=0.0,
            total_amount=10234.0,
        ),
        # B1: reconciliation equation fails (classic OCR extra-zero error).
        schemas.DocumentIngest(
            source_filename="seed_anomaly_B1.json",
            vendor_name=vendor,
            tax_id="DE123456789",
            po_number="PO-3004",
            document_creation_date=creation,
            transaction_date=creation,
            delivery_date=creation + dt.timedelta(days=2),
            contract_end_date=_date(200),
            submission_date=creation + dt.timedelta(days=1),
            processing_date=creation + dt.timedelta(days=2),
            line_items=[{"description": "Consulting hours", "quantity": 10, "unit_price": 100.0, "amount": 1000.0}],
            tax_amount=100.0,
            discount_amount=0.0,
            total_amount=11100.0,  # should be 1100.0
        ),
        # B2: amount deviates >20% from vendor's historical average.
        schemas.DocumentIngest(
            source_filename="seed_anomaly_B2.json",
            vendor_name=VENDORS[2][0],
            tax_id="GB123456789",
            po_number="PO-3005",
            document_creation_date=creation,
            transaction_date=creation,
            delivery_date=creation + dt.timedelta(days=2),
            contract_end_date=_date(200),
            submission_date=creation + dt.timedelta(days=1),
            processing_date=creation + dt.timedelta(days=2),
            line_items=[{"description": "Strategy workshop", "quantity": 1, "unit_price": 6200.0, "amount": 6200.0}],
            tax_amount=1178.0,
            discount_amount=0.0,
            total_amount=7378.0,  # vendor's historical average is ~3100
        ),
        # B3: negative quantity.
        schemas.DocumentIngest(
            source_filename="seed_anomaly_B3.json",
            vendor_name=VENDORS[3][0],
            tax_id="12-3456789",
            po_number="PO-3006",
            document_creation_date=creation,
            transaction_date=creation,
            delivery_date=creation + dt.timedelta(days=2),
            contract_end_date=_date(200),
            submission_date=creation + dt.timedelta(days=1),
            processing_date=creation + dt.timedelta(days=2),
            line_items=[{"description": "Office chairs", "quantity": -5, "unit_price": 150.0, "amount": -750.0}],
            tax_amount=0.0,
            discount_amount=0.0,
            total_amount=-750.0,
        ),
        # C1: missing/placeholder mandatory fields.
        schemas.DocumentIngest(
            source_filename="seed_anomaly_C1.json",
            vendor_name=VENDORS[5][0],
            tax_id="TBD",
            po_number="N/A",
            document_creation_date=creation,
            transaction_date=creation,
            delivery_date=creation + dt.timedelta(days=2),
            contract_end_date=_date(200),
            submission_date=creation + dt.timedelta(days=1),
            processing_date=creation + dt.timedelta(days=2),
            line_items=[{"description": "Facility cleaning", "quantity": 1, "unit_price": 2600.0, "amount": 2600.0}],
            tax_amount=494.0,
            discount_amount=0.0,
            total_amount=3094.0,
        ),
        # C2: vendor name not in master DB (spoofed / unonboarded vendor).
        schemas.DocumentIngest(
            source_filename="seed_anomaly_C2.json",
            vendor_name="Atlas Freightt Partnerz LLC",
            tax_id="GB987654321",
            po_number="PO-3008",
            document_creation_date=creation,
            transaction_date=creation,
            delivery_date=creation + dt.timedelta(days=2),
            contract_end_date=_date(200),
            submission_date=creation + dt.timedelta(days=1),
            processing_date=creation + dt.timedelta(days=2),
            line_items=[{"description": "Expedited shipping", "quantity": 1, "unit_price": 5400.0, "amount": 5400.0}],
            tax_amount=1026.0,
            discount_amount=0.0,
            total_amount=6426.0,
        ),
        # C3: malformed tax ID.
        schemas.DocumentIngest(
            source_filename="seed_anomaly_C3.json",
            vendor_name=VENDORS[6][0],
            tax_id="GB1234",
            po_number="PO-3009",
            document_creation_date=creation,
            transaction_date=creation,
            delivery_date=creation + dt.timedelta(days=2),
            contract_end_date=_date(200),
            submission_date=creation + dt.timedelta(days=1),
            processing_date=creation + dt.timedelta(days=2),
            line_items=[{"description": "Software license", "quantity": 1, "unit_price": 9800.0, "amount": 9800.0}],
            tax_amount=1862.0,
            discount_amount=0.0,
            total_amount=11662.0,
        ),
    ]


def _seed_vendors(db: Session) -> None:
    for name, tax_id, avg in VENDORS:
        db.add(models.Vendor(name=name, tax_id=tax_id, historical_avg_amount=avg))
    db.commit()


def _train_ml_model(db: Session) -> None:
    historical_avgs = {name: avg for name, _, avg in VENDORS}
    synthetic_docs = []
    for i in range(60):
        name, _, avg = random.choice(VENDORS)
        variance = random.uniform(-0.12, 0.12)
        total = round(avg * (1 + variance), 2)
        tax = round(total * 0.19 / 1.19, 2)
        synthetic_docs.append(
            SimpleNamespace(
                vendor_name=name,
                total_amount=total,
                tax_amount=tax,
                discount_amount=0.0,
                line_items=[{"description": "x", "quantity": 1, "unit_price": total - tax, "amount": total - tax}],
            )
        )
    feature_rows = build_feature_rows(synthetic_docs, historical_avgs)
    ml_model.train(feature_rows)


def seed(db: Session, force: bool = False) -> bool:
    """Populates the DB with vendors + demo documents. Returns True if seeding ran."""
    if not force and db.query(models.Vendor).count() > 0:
        return False

    _seed_vendors(db)
    _train_ml_model(db)

    for idx, (name, _, avg) in enumerate(VENDORS):
        for j in range(3):
            orchestrator.run_pipeline(db, _normal_invoice(name, avg, idx * 10 + j))

    for payload in _anomalous_invoices():
        orchestrator.run_pipeline(db, payload)

    return True
