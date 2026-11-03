"""Neurosymbolic path with the LLM stubbed out (no network)."""

from app.agents import extraction_agent, orchestrator, verifier_agent
from app.benchmark.generator import generate_doc
from app.config import settings
from app.llm import LLMResult, Usage


def test_grounding_and_verifier_filter_bad_llm_facts(monkeypatch):
    doc = generate_doc(7, 3, n_injections=2)  # semantic "settled in full" + restated PO
    text = doc.text + "\nThis delivery is governed by framework agreement FA-2019-07 dated 2019-05-12."
    lines = text.split("\n")
    paid_line = next(i for i, l in enumerate(lines, 1) if "settled in full" in l)
    framework_line = len(lines)

    def fake_extract(system, user, schema, **kw):
        facts = [
            {"slot": "document.fully_paid", "value": "true", "value_type": "boolean",
             "lines": [paid_line], "quote": lines[paid_line - 1]},
            # Real text, wrong meaning: grounding passes, the verifier must reject it.
            {"slot": "document.issue_date", "value": "2019-05-12", "value_type": "date",
             "lines": [framework_line], "quote": "dated 2019-05-12"},
            # Fabricated value: grounding must drop it before the solver sees it.
            {"slot": "document.total_amount", "value": "123456.78", "value_type": "money",
             "lines": [paid_line], "quote": "total"},
        ]
        return LLMResult({"facts": facts}, Usage(1000, 200, 1))

    def fake_verify(system, user, schema, **kw):
        fact_lines = [l for l in user.split("\n") if l.startswith("- ")]
        facts = [{"key": l[2:].split(":")[0], "supported": "2019-05-12" not in l} for l in fact_lines]
        n = sum(1 for l in user.split("\n") if l.startswith("["))
        return LLMResult({"facts": facts, "findings": [{"id": i, "explanation": "stub"} for i in range(n)]}, Usage(500, 100, 1))

    monkeypatch.setattr(settings, "llm_provider", "openai")
    monkeypatch.setattr(settings, "openai_api_key", "test-key")
    monkeypatch.setattr(extraction_agent, "structured_call", fake_extract)
    monkeypatch.setattr(verifier_agent, "structured_call", fake_verify)

    a = orchestrator.analyze(text, "neurosymbolic")
    assert not any(f.value == 123456.78 for f in a.facts)  # dropped by grounding
    kinds = {c.kind for c, _ in a.findings()}
    assert "semantic" in kinds  # fully_paid=true vs. a positive total
    assert "value_conflict" in kinds  # PO restated differently (from pattern facts)
    assert any(v.genuine is False for v in a.verdicts)  # framework date rejected by the verifier
    assert a.ctx.usage.calls == 2
