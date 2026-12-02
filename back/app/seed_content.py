"""Small, source-backed approved corpus used until the database adapter is available."""
from app.contracts.retrieval import EvidenceItem


KHUFU_SOURCE_URL = "https://egymonuments.gov.eg/en/collections/khufu-statue-2"
KHUFU_SOURCE_TITLE = "Khufu Statue — Ministry of Tourism and Antiquities"


def approved_seed_evidence() -> tuple[EvidenceItem, ...]:
    """Return the first bilingual GEM-scope historical records with provenance."""
    return (
        EvidenceItem(
            content_id="khufu-history-v1",
            chunk_id="khufu-history-en-1",
            source_id="ministry-khufu-statue-2",
            source_title=KHUFU_SOURCE_TITLE,
            source_url=KHUFU_SOURCE_URL,
            locale="en",
            excerpt="King Khufu, known to the Greeks as Cheops, was the builder of the Great Pyramid of Giza.",
            approval_status="public_approved",
            museum_scope="gem",
            era_id="old-kingdom",
        ),
        EvidenceItem(
            content_id="khufu-history-v1",
            chunk_id="khufu-history-ar-1",
            source_id="ministry-khufu-statue-2",
            source_title=KHUFU_SOURCE_TITLE,
            source_url=KHUFU_SOURCE_URL,
            locale="ar",
            excerpt="الملك خوفو، المعروف لدى الإغريق باسم خوفوپس، هو باني الهرم الأكبر بالجيزة.",
            approval_status="public_approved",
            museum_scope="gem",
            era_id="old-kingdom",
        ),
    )
