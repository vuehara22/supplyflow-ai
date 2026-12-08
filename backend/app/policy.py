"""Ranked lexical search of the synthetic procurement policy library."""
import math
import re
from collections import Counter

from .settings import DEFAULT_APPROVAL_THRESHOLD, approval_threshold

POLICIES = {
    "P01 Supplier onboarding": [
        "Procurement can purchase from an approved supplier only. Onboarding of an unapproved supplier requires supplier due diligence, quality validation, and Procurement Director approval.",
    ],
    "P02 Purchase approval": [
        f"CFO approval is required for purchase orders at or above the configured high-value threshold. The sandbox default threshold is USD {DEFAULT_APPROVAL_THRESHOLD:,.0f}.",
        "All sandbox purchase orders require a human decision. Rejections and escalations require a written reason.",
    ],
    "P03 Emergency purchasing": [
        "Emergency procurement is permitted when a production interruption is imminent and standard suppliers cannot deliver in time. Obtain Operations Director approval before issuing the purchase order.",
    ],
    "P04 Supplier concentration": [
        "Maximum supplier concentration is 75 percent of the total ordered quantity for a procurement run. Orders must use whole units. A material concentration exception requires review.",
    ],
    "P05 Budget controls": [
        "Purchase plans must fit within the approved procurement budget, including transportation and emergency premiums. A budget exception must be formally authorized before a revised run.",
    ],
    "P06 Inventory safety stock": [
        "Inventory safety stock must cover expected demand variability during replenishment lead time. Use the configured minimum when it exceeds the calculated level.",
    ],
    "P07 Supplier quality": [
        "Supplier quality is evaluated using historical acceptance rates. Escalate material defects to the quality team and verify corrective actions before new supplier onboarding.",
    ],
}
STOP = {"a", "an", "the", "when", "what", "where", "how", "can", "is", "we", "from", "of", "to", "for", "and", "in", "do", "must", "i", "should"}


def tokens(text: str) -> list[str]:
    return [
        word.removesuffix("s")
        for word in re.findall(r"[a-z0-9]+", text.lower())
        if word not in STOP
    ]


def policy_library() -> dict[str, list[str]]:
    threshold = approval_threshold()
    purchase = "P02 Purchase approval"
    excerpts = [
        f"CFO approval is required for purchase orders at or above the configured high-value threshold of USD {threshold:,.2f}.",
        POLICIES[purchase][1],
    ]
    return {**POLICIES, purchase: excerpts}


def search(query: str) -> dict:
    chunks = [
        (f"{source.split()[0]}-{index + 1}", source, chunk, Counter(tokens(source + " " + chunk)))
        for source, sections in policy_library().items()
        for index, chunk in enumerate(sections)
    ]
    terms = set(tokens(query))
    scores = [
        (
            sum(
                math.log(1 + len(chunks) / (1 + sum(term in row[3] for row in chunks)))
                for term in terms & counter.keys()
            ),
            ref,
            source,
            excerpt,
        )
        for ref, source, excerpt, counter in chunks
        if len(terms & counter.keys()) >= min(2, len(terms)) and terms
    ]
    results = [
        {"reference": ref, "source": source, "excerpt": excerpt, "score": round(score, 3)}
        for score, ref, source, excerpt in sorted(scores, reverse=True)[:3]
    ]
    return {
        "results": results,
        "answer": results[0]["excerpt"] if results else "The policy library does not contain sufficient evidence.",
        "abstained": not results,
    }
