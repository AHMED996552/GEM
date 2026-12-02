"""Approved-content retrieval with visibility and language boundaries."""
from __future__ import annotations

import re
from collections import defaultdict
from collections.abc import Iterable

from app.contracts.retrieval import Environment, EvidenceItem, RetrievalResult


class RetrievalEngine:
    """Retrieve only indexable evidence; storage adapters supply candidate chunks."""

    def __init__(self, evidence: Iterable[EvidenceItem] = ()) -> None:
        self._evidence = tuple(evidence)

    _CROSS_LOCALE_ALIASES = {"خوفو": "khufu", "khufu": "خوفو"}

    @staticmethod
    def _is_indexable(status: str, environment: Environment) -> bool:
        return status == "public_approved" or (
            environment == "demo" and status == "demo_approved"
        )

    @staticmethod
    def _query_terms(query: str) -> set[str]:
        return {term for term in re.findall(r"[^\W_]+", query.casefold()) if len(term) > 1}

    def _matching(
        self,
        *,
        query: str,
        locale: str,
        environment: Environment,
        museum_scope: str,
        era_id: str | None,
    ) -> list[EvidenceItem]:
        terms = self._query_terms(query)
        candidates = [
            item
            for item in self._evidence
            if item.locale == locale
            and item.museum_scope == museum_scope
            and (era_id is None or item.era_id == era_id)
            and self._is_indexable(item.approval_status, environment)
        ]
        if terms:
            candidates = [
                item for item in candidates if terms & self._query_terms(item.excerpt)
            ]
        return sorted(candidates, key=lambda item: item.similarity, reverse=True)

    async def retrieve(
        self,
        query: str,
        *,
        locale: str,
        environment: Environment,
        museum_scope: str = "gem",
        era_id: str | None = None,
        top_k: int = 5,
    ) -> RetrievalResult:
        """Use requested locale first, then the other locale only when needed."""
        matches = self._matching(
            query=query,
            locale=locale,
            environment=environment,
            museum_scope=museum_scope,
            era_id=era_id,
        )
        other_locale = False
        if not matches:
            other_locale = True
            fallback_locale = "ar" if locale == "en" else "en"
            query_terms = self._query_terms(query)
            aliases = {self._CROSS_LOCALE_ALIASES[term] for term in query_terms if term in self._CROSS_LOCALE_ALIASES}
            fallback_query = f"{query} {' '.join(aliases)}"
            matches = self._matching(
                query=fallback_query,
                locale=fallback_locale,
                environment=environment,
                museum_scope=museum_scope,
                era_id=era_id,
            )

        per_record: defaultdict[str, int] = defaultdict(int)
        kept: list[EvidenceItem] = []
        for item in matches:
            if per_record[item.content_id] >= 2:
                continue
            kept.append(item)
            per_record[item.content_id] += 1
            if len(kept) == top_k:
                break
        return RetrievalResult(evidence=tuple(kept), other_locale=other_locale and bool(kept))
