from __future__ import annotations


def test_keyword_entity_and_hybrid_search(client, auth, sample_document):
    keyword = client.get("/api/search", params={"q": "Guido", "mode": "keyword"}, headers=auth)
    assert keyword.status_code == 200
    kinds = {result["kind"] for result in keyword.json()["results"]}
    assert "document" in kinds
    assert "entity" in kinds

    entity = client.get("/api/search", params={"q": "Python", "mode": "entity"}, headers=auth)
    assert entity.status_code == 200
    assert any(result["title"] == "Python" for result in entity.json()["results"])

    hybrid = client.get("/api/search", params={"q": "Python framework", "mode": "hybrid"}, headers=auth)
    assert hybrid.status_code == 200
    assert hybrid.json()["results"]
    assert hybrid.json()["mode"] == "hybrid"


def test_semantic_search_returns_source_with_score(client, auth, sample_document):
    response = client.post(
        "/api/search/semantic",
        json={"query": "artificial intelligence", "limit": 10},
        headers=auth,
    )
    assert response.status_code == 200
    results = response.json()["results"]
    assert results
    assert any(result["document_id"] == sample_document["id"] for result in results)
    assert results[0]["score"] > 0


def test_assistant_grounded_answer_has_citations_and_history(client, auth, sample_document):
    chat = client.post(
        "/api/assistant/chat",
        json={"message": "What do I know about Python?"},
        headers=auth,
    )
    assert chat.status_code == 200, chat.text
    body = chat.json()
    assert body["grounded"] is True
    assert body["mode"] == "extractive"
    assert body["citations"]
    assert "[S1]" in body["answer"]
    assert body["evidence"]
    assert any(citation["title"] == sample_document["title"] for citation in body["citations"])

    history = client.get(
        "/api/assistant/history",
        params={"conversation_id": body["conversation_id"]},
        headers=auth,
    )
    assert history.status_code == 200
    messages = history.json()["messages"]
    assert len(messages) == 2
    assert messages[0]["role"] == "user"
    assert messages[1]["role"] == "assistant"
    assert messages[1]["citations"]

    conversations = client.get("/api/assistant/conversations", headers=auth)
    assert conversations.status_code == 200
    assert any(item["id"] == body["conversation_id"] for item in conversations.json())


def test_assistant_does_not_invent_when_no_evidence(client, second_auth):
    chat = client.post(
        "/api/assistant/chat",
        json={"message": "What do I know about quantum chromodynamics?"},
        headers=second_auth,
    )
    assert chat.status_code == 200, chat.text
    body = chat.json()
    assert body["grounded"] is False
    assert body["citations"] == []
    assert "could not find" in body["answer"].lower()
    assert "quantum chromodynamics" not in body["answer"].lower() or "guess" in body["answer"].lower()


def test_assistant_refuses_offtopic_when_documents_exist(client, auth, sample_document):
    # Regression: hashing-vector similarity alone used to surface unrelated
    # documents for questions like "who is the president".
    for question in ("Who is the president of France?", "Tell me a joke about pizza."):
        chat = client.post(
            "/api/assistant/chat",
            json={"message": question},
            headers=auth,
        )
        assert chat.status_code == 200, chat.text
        body = chat.json()
        assert body["grounded"] is False, (question, body["evidence"])
        assert body["citations"] == []


def test_semantic_search_ignores_offtopic_query(client, auth, sample_document):
    response = client.get(
        "/api/search",
        params={"q": "quantum chromodynamics zzz", "mode": "semantic"},
        headers=auth,
    )
    assert response.status_code == 200
    assert response.json()["results"] == []


def test_assistant_still_answers_related_question(client, auth, sample_document):
    chat = client.post(
        "/api/assistant/chat",
        json={"message": "Who created Python?"},
        headers=auth,
    )
    assert chat.status_code == 200, chat.text
    body = chat.json()
    assert body["grounded"] is True
    assert body["citations"]



def test_search_validation_and_graph_search(client, auth, sample_document):
    assert client.get("/api/search", params={"q": "", "mode": "hybrid"}, headers=auth).status_code == 422
    assert client.get("/api/search", params={"q": "x", "mode": "bogus"}, headers=auth).status_code == 422

    entity = client.get("/api/search", params={"q": "Python", "mode": "entity"}, headers=auth).json()
    python = next(item for item in entity["results"] if item["title"] == "Python")
    graph = client.get(
        "/api/search",
        params={"q": "", "mode": "graph", "entity_id": python["id"]},
        headers=auth,
    )
    assert graph.status_code == 200
    assert graph.json()["results"]
