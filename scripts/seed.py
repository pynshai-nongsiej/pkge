#!/usr/bin/env python3
"""Seed a running PKGE instance with realistic sample knowledge.

Usage:
    python scripts/seed.py --email demo@pkge.local --password demo-password

The script is idempotent: duplicate documents are reported and skipped.
Requires the backend to be running (default http://localhost:8000).
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parents[1]
SAMPLES = ROOT / "samples"

NOTES = [
    {
        "title": "Reading list — graphs and retrieval",
        "category": "research",
        "tags": ["reading", "graphs", "rag"],
        "content_md": (
            "# Reading list\n\n"
            "Key threads I want to follow:\n\n"
            "- How knowledge graphs improve retrieval-augmented generation.\n"
            "- Evidence-backed extraction versus co-occurrence heuristics.\n"
            "- Graph algorithms for personal knowledge management.\n\n"
            "See [[Knowledge graphs]] and [[Machine learning foundations]]."
        ),
    },
    {
        "title": "Project idea — personal research assistant",
        "category": "projects",
        "tags": ["project", "assistant"],
        "content_md": (
            "# Personal research assistant\n\n"
            "Build a grounded assistant over my notes. It must cite sources and "
            "refuse to answer when evidence is missing.\n\n"
            "Components: ingestion, entity extraction, graph storage, hybrid "
            "search, and retrieval-augmented generation. Inspired by "
            "[[Research journal — week 12]]."
        ),
    },
    {
        "title": "Questions about evidence",
        "category": "notes",
        "tags": ["method", "evidence"],
        "content_md": (
            "# Evidence questions\n\n"
            "1. When two sources disagree, which relationship wins?\n"
            "2. Should low-confidence edges be hidden by default?\n"
            "3. How do we explain a merge to the user?\n\n"
            "Related: [[Reading list — graphs and retrieval]]."
        ),
    },
]


def title_from_markdown(text: str, fallback: str) -> str:
    for line in text.splitlines():
        stripped = line.strip()
        if stripped.startswith("# "):
            return stripped[2:].strip()[:500]
    return fallback


def main() -> int:
    parser = argparse.ArgumentParser(description="Seed PKGE with sample data")
    parser.add_argument("--base-url", default="http://localhost:8000/api")
    parser.add_argument("--email", default="demo@pkge.local")
    parser.add_argument("--password", default="demo-password-123")
    parser.add_argument("--name", default="Demo Explorer")
    args = parser.parse_args()

    client = httpx.Client(base_url=args.base_url, timeout=60.0)

    try:
        health = client.get("/health")
        health.raise_for_status()
    except Exception as exc:  # noqa: BLE001
        print(f"✗ Backend not reachable at {args.base_url}: {exc}", file=sys.stderr)
        print("  Start it with: cd backend && uvicorn app.main:app --reload", file=sys.stderr)
        return 1

    register = client.post(
        "/auth/register",
        json={"email": args.email, "password": args.password, "display_name": args.name},
    )
    if register.status_code == 201:
        token = register.json()["access_token"]
        print(f"✓ Created account {args.email}")
    elif register.status_code == 409:
        login = client.post("/auth/login", json={"email": args.email, "password": args.password})
        if login.status_code != 200:
            print(f"✗ Could not log in: {login.text}", file=sys.stderr)
            return 1
        token = login.json()["access_token"]
        print(f"✓ Logged in as {args.email}")
    else:
        print(f"✗ Registration failed: {register.text}", file=sys.stderr)
        return 1

    headers = {"Authorization": f"Bearer {token}"}

    created_docs = 0
    skipped_docs = 0
    for path in sorted(SAMPLES.glob("*.md")):
        text = path.read_text(encoding="utf-8")
        title = title_from_markdown(text, path.stem.replace("-", " ").title())
        response = client.post("/documents/paste", json={"title": title, "text": text}, headers=headers)
        if response.status_code == 200:
            created_docs += 1
            document = response.json()["document"]
            print(f"  · ingested “{document['title']}” ({document['entity_count']} entities, {document['relationship_count']} links)")
        elif response.status_code == 409:
            skipped_docs += 1
            print(f"  · skipped duplicate “{title}”")
        else:
            print(f"  ! failed “{title}”: {response.text}", file=sys.stderr)

    created_notes = 0
    for note in NOTES:
        response = client.post("/notes", json=note, headers=headers)
        if response.status_code == 201:
            created_notes += 1
        elif response.status_code != 409:
            print(f"  ! note failed: {response.text}", file=sys.stderr)

    analysis = client.post("/discoveries/analyze", headers=headers)
    created_discoveries = analysis.json().get("created", 0) if analysis.status_code == 200 else 0

    dashboard = client.get("/dashboard", headers=headers).json()
    counts = dashboard.get("counts", {})

    print()
    print("Seed complete")
    print(f"  documents ingested : {created_docs} (skipped {skipped_docs})")
    print(f"  notes created      : {created_notes}")
    print(f"  discoveries found  : {created_discoveries}")
    print(f"  graph totals       : {counts.get('entities', 0)} entities, {counts.get('relationships', 0)} relationships")
    print(f"  sign in with       : {args.email} / {args.password}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
