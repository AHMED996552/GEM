"""Deterministic claim and citation composition from retrieved evidence."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

from app.contracts.retrieval import EvidenceItem
from app.guard import Guard
from app.translation import MachineTranslator


@dataclass(frozen=True)
class Claim:
    """A displayable fact whose text must be backed by an evidence chunk."""

    claim_id: str
    text: str
    evidence_ids: tuple[str, ...]
    source_text: str | None = None


@dataclass(frozen=True)
class Citation:
    """The public reference corresponding to one cited evidence item."""

    citation_id: str
    title: str
    source_url: str
    locale: str


@dataclass(frozen=True)
class ComposedHistoryAnswer:
    """A Guard-approved-or-qualified response before API serialization."""

    text: str
    claims: tuple[Claim, ...]
    citations: tuple[Citation, ...]
    decision: Literal["allow", "qualify"]
    reason_code: Literal["supported", "not_supported"]
    translation_status: Literal["original", "machine_translated"]


def compose_history_answer(
    evidence: tuple[EvidenceItem, ...], *, locale: str, translator: MachineTranslator | None = None
) -> ComposedHistoryAnswer:
    """Compose evidence locally, or a flagged translation validated against its source."""
    local_evidence = tuple(item for item in evidence if item.locale == locale)
    translation_status: Literal["original", "machine_translated"] = "original"
    if not local_evidence:
        translator = translator or MachineTranslator()
        translated = tuple(
            (item, translator.translate(item.excerpt, target_locale=locale)) for item in evidence
        )
        translated = tuple((item, text) for item, text in translated if text is not None)
        if not translated:
            return ComposedHistoryAnswer(
                text="The requested information is not available in approved content.",
                claims=(), citations=(), decision="qualify", reason_code="not_supported",
                translation_status="original",
            )
        local_evidence = tuple(item for item, _ in translated)
        translated_text = {item.chunk_id: text for item, text in translated}
        translation_status = "machine_translated"
    else:
        translated_text = {}

    claims = tuple(
        Claim(
            claim_id=f"claim-{index}",
            text=translated_text.get(item.chunk_id, item.excerpt),
            evidence_ids=(item.chunk_id,),
            source_text=item.excerpt if translation_status == "machine_translated" else None,
        )
        for index, item in enumerate(local_evidence, start=1)
    )
    guard_result = Guard.check_provenance(claims, local_evidence)
    supported_claims = tuple(claim for claim in claims if claim.claim_id in guard_result.allowed_claim_ids)
    citations = tuple(
        Citation(
            citation_id=f"c{index}",
            title=item.source_title,
            source_url=item.source_url,
            locale=item.source_locale,
        )
        for index, item in enumerate(local_evidence, start=1)
        if any(item.chunk_id in claim.evidence_ids for claim in supported_claims)
    )
    if not supported_claims:
        return ComposedHistoryAnswer(
            text="The requested information is not available in approved content.",
            claims=(),
            citations=(),
            decision="qualify",
            reason_code="not_supported",
            translation_status="original",
        )
    return ComposedHistoryAnswer(
        text=(
            "machine translation, not reviewed\n\n" if translation_status == "machine_translated" else ""
        ) + "\n\n".join(claim.text for claim in supported_claims),
        claims=supported_claims,
        citations=citations,
        decision="allow" if len(supported_claims) == len(claims) else "qualify",
        reason_code="supported" if len(supported_claims) == len(claims) else "not_supported",
        translation_status=translation_status,
    )
