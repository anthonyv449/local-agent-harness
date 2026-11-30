"""Grading for the website trace benchmark. Expected lines stay here and in website_tasks.py.

check_citations and link_progress are grader-assisted: they decide coverage from expected lines.
Feedback built from them must be labeled grader-assisted (spec 003, FR-008).
"""
import re

from website_tasks import TASKS

BOOKS_LINKS = TASKS["books"].links


def cites_line(
    answer: str, path: str, candidates: set[int], *, observed: set[int] | None = None,
) -> bool:
    # Accepts path:12, `path`:12, path#L12, and "path (line 12)" style citations.
    link = r"(?:\x60?:|#L|\x60?(?:\s*\(|\s*,\s*|\s+at\s+)lines?\s+)"
    pattern = re.escape(path) + link + r"([0-9]{1,7})(?:\s*[-\u2013\u2014]\s*(?:L)?([0-9]{1,7}))?"
    for first, last in re.findall(pattern, answer):
        start, end = int(first), int(last or first)
        if observed is not None and (
            end - start + 1 > len(observed)
            or not all(line in observed for line in range(start, end + 1))
        ):
            continue
        if any(start <= target <= end for target in candidates):
            return True
    return False


def check_citations(
    answer: str, reads: dict[str, set[int]], links=BOOKS_LINKS,
) -> tuple[str, bool] | None:
    missing_reads = []
    missing_cites = []
    observed_cites = []
    for label, path, expected in links:
        observed = reads.get(path, set())
        available = observed & expected
        if not available:
            missing_reads.append(label)
            continue
        refs = ", ".join(f"{path}:{line}" for line in sorted(available))
        observed_cites.append(f"{label} ({refs})")
        if not cites_line(answer, path, expected, observed=observed):
            missing_cites.append(label)
    if not missing_reads and not missing_cites:
        return None
    feedback = "Return the complete trace, including all three links. Format citations as file_id:line."
    if missing_reads:
        feedback += (
            " Still missing a source read for: " + ", ".join(missing_reads)
            + ". Choose a relevant file and line range, or refine the search for that link."
        )
    if observed_cites:
        feedback += " Observed citation anchors: " + "; ".join(observed_cites) + "."
    return feedback, not missing_reads


def link_progress(reads: dict[str, set[int]], links=BOOKS_LINKS) -> str:
    # Grader-assisted: whether a read covered an anchor comes from the expected lines.
    # Only link labels reach the model, never unread file IDs or line numbers.
    done = [label for label, path, expected in links if reads.get(path, set()) & expected]
    open_links = [label for label, _, _ in links if label not in done]
    if not open_links:
        return ("Link checklist: every required link now has source evidence. "
                "Answer with all three links and cite each as file_id:line.")
    return ("Link checklist. Read so far: " + (", ".join(done) or "none")
            + ". Still missing source evidence for: " + ", ".join(open_links)
            + ". Search or read for the missing links before answering.")
