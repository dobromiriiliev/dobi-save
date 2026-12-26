"""Local evidence-retention check. No LLM or provider counters involved."""

from .excerpt import excerpt


def _bytes(text):
    return len(text.encode("utf-8"))


def probe(text, terms, required, *, selector=excerpt, measure=_bytes, **options):
    """Check manually chosen literals independently of the search terms."""
    if isinstance(required, str):
        raise ValueError("supply a list of required literals")
    required = list(required)
    if not required or any(
        not isinstance(s, str) or not s.strip() or s not in text for s in required
    ):
        raise ValueError(
            "each required literal must be nonempty and present in the source"
        )
    selected = selector(text, terms, **options)
    before, after = measure(text), measure(selected)
    missing = [i for i, s in enumerate(required, 1) if s not in selected]
    return {
        "source": before,
        "selected": after,
        "required": len(required),
        "missing_positions": missing,
        "passed": not missing,
    }
