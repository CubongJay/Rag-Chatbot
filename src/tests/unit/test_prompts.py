from app.domain.citations import REFUSAL_PHRASE
from app.domain.prompts import build_context_prompt


def test_prompt_ends_with_the_context():
    prompt = build_context_prompt("[1] (a.pdf, p.1)\ntext")
    assert prompt.endswith("Context:\n[1] (a.pdf, p.1)\ntext")


def test_prompt_asks_for_inline_numbered_citations():
    prompt = build_context_prompt("ctx")
    assert "Cite the blocks you use inline by number" in prompt
    assert "only cite blocks you actually used" in prompt


def test_prompt_forbids_a_references_list():
    prompt = build_context_prompt("ctx")
    assert "do not add a references, sources or citations list" in prompt


def test_prompt_gives_the_exact_refusal_phrase():
    assert f"reply exactly: {REFUSAL_PHRASE}" in build_context_prompt("ctx")
