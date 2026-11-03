from app.benchmark.generator import generate_corpus, generate_doc
from app.benchmark.metrics import Prediction, aggregate, score_doc
from app.benchmark.generator import GroundTruth
from app.agents.orchestrator import analyze


def test_generator_is_deterministic_and_labels_lines():
    a, b = generate_doc(7, 3), generate_doc(7, 3)
    assert a.text == b.text
    for g in a.ground_truth:
        assert all(1 <= n <= len(a.lines) for n in g.lines)


def test_clean_documents_produce_no_findings():
    for i in range(15):
        doc = generate_doc(11, i, n_injections=0)
        assert analyze(doc.text, "symbolic").findings() == [], doc.doc_id


def test_symbolic_arm_catches_non_semantic_injections():
    docs = generate_corpus(25, seed=3)
    scores = []
    for d in docs:
        preds = [Prediction(c.lines, c.kind) for c, _ in analyze(d.text, "symbolic").findings()]
        scores.append(score_doc([g for g in d.ground_truth if g.type != "semantic"], preds))
    m = aggregate(scores, [not d.ground_truth for d in docs])
    assert m["fp"] == 0
    assert m["recall"] >= 0.9


def test_matching_rules():
    gt = [GroundTruth("arithmetic", [10], ""), GroundTruth("temporal", [2, 13], "")]
    preds = [
        Prediction([8, 9, 10], "arithmetic"),
        Prediction([10, 20], "value_conflict"),  # same problem again -> duplicate
        Prediction([40], "semantic"),  # unrelated -> false positive
    ]
    s = score_doc(gt, preds)
    assert (s.tp, s.fp, s.fn, s.duplicates) == (1, 1, 1, 1)
