from app.domain.citations import REFUSAL_PHRASE


def build_context_prompt(context: str) -> str:
    """System prompt for answering from numbered context blocks."""
    return (
        "Answer the user's question using ONLY the numbered context blocks "
        "below. Cite the blocks you use inline by number, like [1] or [2][3], "
        "and only cite blocks you actually used. Cite inline only: do not add "
        "a references, sources or citations list at the end of your answer. "
        "The numbers refer only to the blocks below, not to earlier messages. "
        f"If the answer is not in the context, reply exactly: {REFUSAL_PHRASE} "
        "and cite nothing.\n\n"
        f"Context:\n{context}"
    )
