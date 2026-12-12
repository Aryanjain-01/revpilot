from fastapi.testclient import TestClient
from backend.app import main
from tools.currency import indian_amount
from tools.data_loader import reporting_window, get_sales_data
from tools.home_intelligence import briefing

client = TestClient(main.app)
scope = {"workspace": "retail-demo", "year": 2023, "quarter": 2}


def test_scoped_evidence_and_cache():
    result = briefing(**scope)
    assert result is briefing(**scope)
    assert result.period == "2023-07-01 to 2023-09-30"
    assert result.performance and result.questions
    assert all(item.evidence and item.action for item in result.performance + result.alerts)
    assert not briefing("retail-demo", 2040, 1).performance
    assert client.get("/intelligence?year=2023&workspace=unknown").status_code == 422


def test_chat_scope_and_unavailable_payments(monkeypatch):
    monkeypatch.setenv("DEMO_MODE", "true")
    with reporting_window("2023-07-01", "2023-09-30"):
        expected = get_sales_data().revenue.sum()
    assert get_sales_data().revenue.sum() > expected
    result = client.post("/intelligence/ask", json={**scope, "question": "What was total revenue?"}).json()
    assert indian_amount(expected) in result["answer"]
    assert "2023-07-01" in result["evidence"][0]
    result = client.post("/intelligence/ask", json={**scope, "question": "Which payments are overdue?"}).json()
    assert "due dates" in result["answer"]


def test_live_model_failure_preserves_evidence(monkeypatch):
    monkeypatch.setenv("DEMO_MODE", "false")
    def fail(*args):
        raise RuntimeError("Unavailable")
    monkeypatch.setattr(main, "investigate", fail)
    result = client.post("/intelligence/ask", json={**scope, "question": "Why did revenue change?"}).json()
    assert result["source"] == "Dashboard fallback"
    assert result["evidence"]


def test_cached_live_briefing_uses_scoped_graph(monkeypatch):
    monkeypatch.setenv("DEMO_MODE", "false")
    calls = []

    class Graph:
        def invoke(self, inputs, config):
            calls.append(inputs["user_question"])
            dates = get_sales_data().order_date
            assert str(dates.min().date()) >= "2023-07-01"
            assert str(dates.max().date()) <= "2023-09-30"
            return {"final_answer": "Review the recorded sales trend.",
                    "verification_results": {"verified_claims": [
                        {"classification": "SUPPORTED", "claim": "Sales recorded", "evidence": "sales.csv"}]}}

    main.explain_briefing.cache_clear()
    monkeypatch.setattr(main, "get_graph", lambda: Graph())
    try:
        for _ in range(2):
            response = client.post("/intelligence/ask?explain=true", json={**scope, "question": "Explain"})
            assert response.json()["source"] == "Verified investigation"
        assert len(calls) == 1
    finally:
        main.explain_briefing.cache_clear()


def test_unsupported_synthesis_figure_falls_back(monkeypatch):
    monkeypatch.setenv("DEMO_MODE", "false")

    class Graph:
        def invoke(self, inputs, config):
            return {"final_answer": "Revenue was ₹999.99.",
                    "verification_results": {"verified_claims": [
                        {"classification": "SUPPORTED", "claim": "Sales recorded", "evidence": "sales.csv"}]}}

    monkeypatch.setattr(main, "get_graph", lambda: Graph())
    response = client.post("/intelligence/ask", json={**scope, "question": "Revenue?"}).json()
    assert response["source"] == "Dashboard fallback"
    assert "999.99" not in response["answer"]
