from __future__ import annotations

from app.ingestion.chunking import chunk_text
from app.ingestion.extractors import ExtractionError, extract_file
from app.nlp import extract_knowledge, normalize_name
from app.nlp.normalize import split_sentences


def test_entity_and_relationship_extraction_has_evidence():
    text = (
        "Python was created by Guido van Rossum. Guido van Rossum works at the Python "
        "Software Foundation. Django is a web framework that uses Python."
    )
    result = extract_knowledge(text)
    entities = {(entity.name, entity.type) for entity in result.entities}
    assert ("Python", "ProgrammingLanguage") in entities
    assert ("Guido van Rossum", "Person") in entities
    assert ("Django", "Technology") in entities
    assert any(entity.type == "Organization" and "Python" in entity.name for entity in result.entities)

    relationships = {(rel.source_name, rel.type, rel.target_name) for rel in result.relationships}
    assert ("Guido van Rossum", "CREATED", "Python") in relationships
    assert ("Guido van Rossum", "WORKS_AT", "Python Software Foundation") in relationships
    assert ("Django", "USES", "Python") in relationships
    # Passive constructions must not also produce a reversed active edge.
    assert ("Python", "CREATED", "Guido van Rossum") not in relationships
    for relationship in result.relationships:
        assert relationship.evidence
        assert len(relationship.evidence) > 10


def test_no_relationship_from_bare_cooccurrence():
    result = extract_knowledge("Python and Django are both popular with developers.")
    assert result.entities
    assert result.relationships == []


def test_entity_normalization():
    assert normalize_name("The Python Software Foundation") == "python software foundation"
    assert normalize_name("Guido  van-Rossum!") == "guido van rossum"


def test_sentence_split_and_chunking():
    sentences = split_sentences("One sentence. Another sentence! A third?")
    assert len(sentences) == 3
    text = "\n\n".join("Paragraph " + str(index) + ". " + "word " * 200 for index in range(5))
    chunks = chunk_text(text, max_chars=500, overlap=50)
    assert len(chunks) > 1
    assert all(len(chunk) <= 700 for chunk in chunks)


def test_text_html_and_docx_extraction():
    text_file = extract_file("note.txt", b"Knowledge graphs connect entities.")
    assert "Knowledge graphs" in text_file.text
    assert text_file.title == "note"

    html_file = extract_file(
        "page.html",
        b"<html><head><title>Example</title><script>alert(1)</script></head>"
        b"<body><h1>Heading</h1><p>Body text about Neo4j.</p></body></html>",
    )
    assert html_file.title == "Example"
    assert "Neo4j" in html_file.text
    assert "alert" not in html_file.text

    from docx import Document

    document = Document()
    document.add_heading("DOCX Title", level=1)
    document.add_paragraph("FastAPI is a Python framework.")
    buffer = __import__("io").BytesIO()
    document.save(buffer)
    docx_file = extract_file("sample.docx", buffer.getvalue())
    assert "FastAPI" in docx_file.text


def test_rejects_unsupported_and_fake_files():
    try:
        extract_file("malware.exe", b"MZ")
        raise AssertionError("expected rejection")
    except ExtractionError as exc:
        assert "Unsupported" in str(exc)
    try:
        extract_file("fake.pdf", b"not a pdf")
        raise AssertionError("expected rejection")
    except ExtractionError as exc:
        assert "PDF" in str(exc)
