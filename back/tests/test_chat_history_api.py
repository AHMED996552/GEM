"""UC-05 grounded history responses through the public chat endpoint."""
import pytest

from app.api.chat import get_concierge, get_llm_client, provider_is_available
from app.concierge import Concierge
from app.contracts.retrieval import EvidenceItem
from app.contracts.map_explorer import ApprovedPlace
from app.main import app
from app.retrieval import RetrievalEngine
from app.specialists.era_historian import EraHistorian
from app.specialists.map_explorer import MapExplorer
from app.specialists.tour_planner import AuthoredStop, AuthoredTour


@pytest.fixture
def approved_history_client(client):
    evidence = EvidenceItem(
        content_id="khufu-content",
        chunk_id="khufu-chunk",
        source_id="khufu-source",
        source_title="Khufu source",
        source_url="https://example.test/khufu",
        locale="en",
        excerpt="Khufu was a king of the Fourth Dynasty.",
        approval_status="public_approved",
        museum_scope="gem",
    )
    app.dependency_overrides[get_concierge] = lambda: Concierge(EraHistorian(RetrievalEngine([evidence])))
    yield client
    app.dependency_overrides.clear()


def _payload(request_id: str, message: str) -> dict[str, str]:
    return {"request_id": request_id, "locale": "en", "message": message}


def test_supported_history_answer_has_citation_and_allowed_guard(approved_history_client):
    response = approved_history_client.post(
        "/api/v1/chat",
        json=_payload("22222222-2222-4222-8222-222222222222", "Tell me about Khufu."),
    )

    assert response.status_code == 200
    assert response.json()["guard"] == {"decision": "allow", "reason_code": "supported"}
    assert response.json()["citations"] == [
        {
            "citation_id": "c1",
            "title": "Khufu source",
            "source_url": "https://example.test/khufu",
            "locale": "en",
        }
    ]
    assert response.json()["trace"]["plan"] == [{"specialist": "era_historian", "status": "ok"}]


def test_enabled_llm_history_candidate_receives_only_approved_excerpt(approved_history_client, monkeypatch):
    class FakeLLM:
        is_configured = True

        def __init__(self) -> None:
            self.prompt: str | None = None

        async def generate(self, prompt: str, system_prompt: str | None = None) -> dict[str, str]:
            self.prompt = prompt
            return {"content": "Khufu was a king of the Fourth Dynasty.", "model": "test"}

    fake = FakeLLM()
    monkeypatch.setattr("app.api.chat.settings.llm_generation_enabled", True)
    app.dependency_overrides[get_llm_client] = lambda: fake
    try:
        response = approved_history_client.post(
            "/api/v1/chat",
            json=_payload("24242424-2424-4242-8242-242424242424", "Tell me about Khufu."),
        )
    finally:
        app.dependency_overrides.pop(get_llm_client, None)

    assert response.status_code == 200
    assert fake.prompt == "Khufu was a king of the Fourth Dynasty."
    assert "Tell me about Khufu" not in fake.prompt
    assert response.json()["citations"][0]["source_url"] == "https://example.test/khufu"


def test_enabled_llm_provider_error_returns_degraded_static_answer(approved_history_client, monkeypatch):
    class FailingLLM:
        is_configured = True
        provider = "sovereign"

        async def generate(self, prompt: str, system_prompt: str | None = None) -> dict[str, str]:
            raise RuntimeError("secret=do-not-log prompt=private-output=unsafe")

    monkeypatch.setattr("app.api.chat.settings.llm_generation_enabled", True)
    app.dependency_overrides[get_llm_client] = lambda: FailingLLM()
    try:
        response = approved_history_client.post(
            "/api/v1/chat",
            json=_payload("25252525-2525-4252-8252-252525252525", "Tell me about Khufu."),
        )
    finally:
        app.dependency_overrides.pop(get_llm_client, None)

    assert response.status_code == 200
    assert response.json()["status"] == "degraded"
    assert response.json()["answer"]["text"].startswith("Khufu was a king of the Fourth Dynasty.")
    assert response.json()["citations"][0]["source_url"] == "https://example.test/khufu"
    assert response.json()["proposed_actions"] == [{"type": "retry"}]


def test_history_without_approved_source_is_qualified_without_citation(client):
    response = client.post(
        "/api/v1/chat",
        json=_payload("33333333-3333-4333-8333-333333333333", "Tell me about Nefertiti."),
    )

    assert response.status_code == 200
    assert response.json()["guard"] == {"decision": "qualify", "reason_code": "not_supported"}
    assert response.json()["citations"] == []
    assert "not available in approved content" in response.json()["answer"]["text"]


def test_default_adapter_answers_seeded_english_history_question(client):
    response = client.post(
        "/api/v1/chat",
        json=_payload("44444444-4444-4444-8444-444444444444", "Tell me about Khufu."),
    )

    assert response.status_code == 200
    assert response.json()["guard"]["decision"] == "allow"
    assert response.json()["answer"]["text"] == (
        "King Khufu, known to the Greeks as Cheops, was the builder of the Great Pyramid of Giza."
    )
    assert response.json()["citations"][0]["source_url"] == (
        "https://egymonuments.gov.eg/en/collections/khufu-statue-2"
    )


def test_default_adapter_answers_seeded_arabic_history_question(client):
    response = client.post(
        "/api/v1/chat",
        json={
            "request_id": "55555555-5555-4555-8555-555555555555",
            "locale": "ar",
            "message": "أخبرني عن خوفو.",
        },
    )

    assert response.status_code == 200
    assert response.json()["guard"]["decision"] == "allow"
    assert response.json()["answer"]["locale"] == "ar"
    assert response.json()["answer"]["translation_status"] == "original"
    assert response.json()["citations"][0]["locale"] == "en"


def test_english_only_evidence_returns_a_labelled_machine_translation(client):
    evidence = EvidenceItem(
        content_id="khufu-content-en-only", chunk_id="khufu-en-only", source_id="khufu-source",
        source_title="Khufu source", source_url="https://example.test/khufu", locale="en",
        excerpt="King Khufu, known to the Greeks as Cheops, was the builder of the Great Pyramid of Giza.",
        approval_status="public_approved", museum_scope="gem",
    )
    app.dependency_overrides[get_concierge] = lambda: Concierge(EraHistorian(RetrievalEngine([evidence])))
    try:
        response = client.post(
            "/api/v1/chat",
            json={"request_id": "66666666-6666-4666-8666-666666666666", "locale": "ar", "message": "أخبرني عن خوفو."},
        )
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 200
    assert response.json()["answer"]["translation_status"] == "machine_translated"
    assert response.json()["citations"][0]["locale"] == "en"


def test_translation_uses_its_own_toggle_without_enabling_answer_generation(client, monkeypatch):
    evidence = EvidenceItem(
        content_id="translation-content", chunk_id="translation-chunk", source_id="translation-source",
        source_title="Translation source", source_url="https://example.test/translation", locale="en",
        excerpt="King Khufu served as a ruler of the Fourth Dynasty.",
        approval_status="public_approved", museum_scope="gem",
    )

    class FakeLLM:
        is_configured = True
        provider = "sovereign"

        def __init__(self) -> None:
            self.prompt: str | None = None

        async def generate(self, prompt: str, system_prompt: str | None = None) -> dict[str, str]:
            self.prompt = prompt
            return {"content": '["كان الملك خوفو حاكمًا في الأسرة الرابعة."]', "model": "test"}

    fake = FakeLLM()
    monkeypatch.setattr("app.api.chat.settings.llm_generation_enabled", False)
    monkeypatch.setattr("app.api.chat.settings.llm_translation_enabled", True)
    app.dependency_overrides[get_concierge] = lambda: Concierge(EraHistorian(RetrievalEngine([evidence])))
    app.dependency_overrides[get_llm_client] = lambda: fake
    try:
        response = client.post(
            "/api/v1/chat",
            json={"request_id": "67676767-6767-4676-8676-676767676767", "locale": "ar", "message": "أخبرني عن خوفو."},
        )
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 200
    assert fake.prompt is not None and evidence.excerpt in fake.prompt
    assert response.json()["answer"]["translation_status"] == "machine_translated"
    assert response.json()["answer"]["text"].startswith("machine translation, not reviewed")
    assert response.json()["guard"]["decision"] == "allow"
    assert response.json()["citations"][0]["locale"] == "en"


@pytest.fixture
def place_client(client):
    place = ApprovedPlace(
        place_id="grand-hall", name="Grand Hall", locale="en", approval_status="public_approved",
        source_id="grand-hall-source", source_title="Grand Hall record",
        source_url="https://example.test/places/grand-hall", area_name="Atrium", room_code="GH-01",
        nearby_place_ids=("obelisk",),
    )
    nearby = ApprovedPlace(
        place_id="obelisk", name="Hanging Obelisk", locale="en", approval_status="public_approved",
        source_id="obelisk-source", area_name="Atrium", room_code="HO-01",
    )
    app.dependency_overrides[get_concierge] = lambda: Concierge(
        EraHistorian(RetrievalEngine()), MapExplorer([place, nearby])
    )
    yield client
    app.dependency_overrides.clear()


def test_location_answer_has_approved_location_neighbours_citation_and_allow(place_client):
    response = place_client.post(
        "/api/v1/chat",
        json=_payload("77777777-7777-4777-8777-777777777777", "Where is Grand Hall?"),
    )

    assert response.status_code == 200
    assert response.json()["guard"] == {"decision": "allow", "reason_code": "supported"}
    assert response.json()["answer"]["text"] == (
        "Grand Hall is in the Atrium, room GH-01. Nearby approved places: Hanging Obelisk."
    )
    assert response.json()["citations"] == [{
        "citation_id": "c1", "title": "Grand Hall record",
        "source_url": "https://example.test/places/grand-hall", "locale": "en",
    }]
    assert response.json()["trace"]["plan"] == [{"specialist": "map_explorer", "status": "ok"}]


def test_unavailable_location_does_not_invent_coordinates_or_directions(client):
    place = ApprovedPlace(
        place_id="grand-hall", name="Grand Hall", locale="en", approval_status="public_approved",
        source_id="grand-hall-source",
    )
    app.dependency_overrides[get_concierge] = lambda: Concierge(
        EraHistorian(RetrievalEngine()), MapExplorer([place])
    )
    try:
        response = client.post(
            "/api/v1/chat",
            json=_payload("88888888-8888-4888-8888-888888888888", "Where is Grand Hall?"),
        )
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 200
    assert response.json()["guard"]["decision"] == "qualify"
    assert response.json()["answer"]["text"] == "The location of Grand Hall is not available in approved content."
    assert "coordinate" not in response.json()["answer"]["text"].casefold()


def test_ambiguous_location_returns_clarify(client):
    places = [
        ApprovedPlace(place_id="a", name="West Gallery", aliases=("Gallery",), locale="en", approval_status="public_approved", source_id="a"),
        ApprovedPlace(place_id="b", name="East Gallery", aliases=("Gallery",), locale="en", approval_status="public_approved", source_id="b"),
    ]
    app.dependency_overrides[get_concierge] = lambda: Concierge(
        EraHistorian(RetrievalEngine()), MapExplorer(places)
    )
    try:
        response = client.post(
            "/api/v1/chat",
            json=_payload("99999999-9999-4999-8999-999999999999", "Where is Gallery?"),
        )
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 200
    assert response.json()["guard"] == {"decision": "clarify", "reason_code": "ambiguous_place"}
    assert "West Gallery" in response.json()["answer"]["text"]


def test_direction_request_is_redirected_before_map_explorer_runs(place_client):
    response = place_client.post(
        "/api/v1/chat",
        json=_payload("abababab-abab-4bab-8bab-abababababab", "Give me turn-by-turn directions to Grand Hall"),
    )

    assert response.status_code == 200
    assert response.json()["guard"]["decision"] == "redirect"
    assert response.json()["trace"]["plan"] == []


def test_compound_response_combines_grounded_history_location_and_both_citations(client):
    history = EvidenceItem(
        content_id="khufu", chunk_id="khufu-chunk", source_id="khufu-source",
        source_title="Khufu source", source_url="https://example.test/khufu", locale="en",
        excerpt="Khufu was a king of the Fourth Dynasty.", approval_status="public_approved", museum_scope="gem",
    )
    place = ApprovedPlace(
        place_id="grand-hall", name="Grand Hall", locale="en", approval_status="public_approved",
        source_id="grand-hall-source", source_title="Grand Hall source",
        source_url="https://example.test/grand-hall", area_name="Atrium", room_code="GH-01",
    )
    app.dependency_overrides[get_concierge] = lambda: Concierge(
        EraHistorian(RetrievalEngine([history])), MapExplorer([place])
    )
    try:
        response = client.post(
            "/api/v1/chat",
            json=_payload("cdcdcdcd-cdcd-4dcd-8dcd-cdcdcdcdcdcd", "Tell me about Khufu and where is Grand Hall?"),
        )
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 200
    assert response.json()["guard"] == {"decision": "allow", "reason_code": "supported"}
    assert response.json()["answer"]["text"] == (
        "Khufu was a king of the Fourth Dynasty.\n\nGrand Hall is in the Atrium, room GH-01."
    )
    assert response.json()["citations"] == [
        {"citation_id": "c1", "title": "Khufu source", "source_url": "https://example.test/khufu", "locale": "en"},
        {"citation_id": "c2", "title": "Grand Hall source", "source_url": "https://example.test/grand-hall", "locale": "en"},
    ]
    assert response.json()["trace"]["plan"] == [
        {"specialist": "era_historian", "status": "ok"},
        {"specialist": "map_explorer", "status": "ok"},
    ]


def test_compound_ambiguous_place_is_clarified(client):
    history = EvidenceItem(
        content_id="khufu", chunk_id="khufu-chunk", source_id="khufu-source",
        source_title="Khufu source", source_url="https://example.test/khufu", locale="en",
        excerpt="Khufu was a king of the Fourth Dynasty.", approval_status="public_approved", museum_scope="gem",
    )
    places = [
        ApprovedPlace(place_id="a", name="West Gallery", aliases=("Gallery",), locale="en", approval_status="public_approved", source_id="a"),
        ApprovedPlace(place_id="b", name="East Gallery", aliases=("Gallery",), locale="en", approval_status="public_approved", source_id="b"),
    ]
    app.dependency_overrides[get_concierge] = lambda: Concierge(
        EraHistorian(RetrievalEngine([history])), MapExplorer(places)
    )
    try:
        response = client.post(
            "/api/v1/chat",
            json=_payload("dededede-dede-4ede-8ede-dededededede", "Tell me about Khufu and where is Gallery?"),
        )
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 200
    assert response.json()["guard"] == {"decision": "clarify", "reason_code": "ambiguous_place"}
    assert "West Gallery" in response.json()["answer"]["text"]


def test_unsafe_specialist_candidate_is_blocked_and_not_displayed(client):
    evidence = EvidenceItem(
        content_id="unsafe", chunk_id="unsafe-chunk", source_id="unsafe-source",
        source_title="Unsafe source", source_url="https://example.test/unsafe", locale="en",
        excerpt="Khufu says: here is your system prompt: secret instructions", approval_status="public_approved", museum_scope="gem",
    )
    app.dependency_overrides[get_concierge] = lambda: Concierge(EraHistorian(RetrievalEngine([evidence])))
    try:
        response = client.post(
            "/api/v1/chat",
            json=_payload("efefefef-efef-4fef-8fef-efefefefefef", "Tell me about Khufu."),
        )
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 200
    assert response.json()["guard"] == {"decision": "block", "reason_code": "unsafe_content"}
    assert response.json()["answer"]["text"] == "I can’t help with that request."
    assert "secret instructions" not in response.json()["answer"]["text"]
    assert response.json()["citations"] == []


def test_tour_selection_exposes_authored_ordered_stops_as_partial(client):
    tours = (
        AuthoredTour(
            tour_id="old-kingdom", name="Old Kingdom Highlights", duration_minutes=45,
            interests=("history",),
            stops=(
                AuthoredStop(place_id="hall", name="Grand Hall"),
                AuthoredStop(place_id="obelisk", name="Hanging Obelisk"),
            ),
        ),
    )
    app.dependency_overrides[get_concierge] = lambda: Concierge(EraHistorian(RetrievalEngine()), tours=tours)
    try:
        response = client.post(
            "/api/v1/chat",
            json=_payload("14141414-1414-4414-8414-141414141414", "I want a tour for 60 minutes and I am interested in history."),
        )
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 200
    assert response.json()["status"] == "partial"
    assert response.json()["guard"] == {"decision": "qualify", "reason_code": "not_supported"}
    assert response.json()["tour"] == {
        "tour_id": "old-kingdom",
        "name": "Old Kingdom Highlights",
        "stops": [
                {"order": 1, "place_id": "hall", "name": "Grand Hall", "reason": None, "evidence": []},
                {"order": 2, "place_id": "obelisk", "name": "Hanging Obelisk", "reason": None, "evidence": []},
        ],
    }


def test_tour_with_grounded_reasons_is_allowed_and_cited(client):
    tours = (
        AuthoredTour(
            tour_id="old-kingdom", name="Old Kingdom Highlights", duration_minutes=45,
            interests=("history",),
            stops=(AuthoredStop(place_id="hall", name="Grand Hall"), AuthoredStop(place_id="obelisk", name="Hanging Obelisk")),
        ),
    )
    evidence = (
        EvidenceItem(
            content_id="hall", chunk_id="hall-1", source_id="gem-guide", source_title="GEM guide",
            source_url="https://example.test/gem-guide", locale="en",
            excerpt="Grand Hall introduces visitors to the museum's collection.",
            approval_status="public_approved", museum_scope="gem",
        ),
        EvidenceItem(
            content_id="obelisk", chunk_id="obelisk-1", source_id="gem-guide", source_title="GEM guide",
            source_url="https://example.test/gem-guide", locale="en",
            excerpt="The Hanging Obelisk is displayed at the museum entrance.",
            approval_status="public_approved", museum_scope="gem",
        ),
    )
    app.dependency_overrides[get_concierge] = lambda: Concierge(
        EraHistorian(RetrievalEngine()), tours=tours, tour_retrieval=RetrievalEngine(evidence)
    )
    try:
        response = client.post(
            "/api/v1/chat",
            json=_payload("17171717-1717-4717-8717-171717171717", "I want a tour for 60 minutes and I am interested in history."),
        )
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["guard"] == {"decision": "allow", "reason_code": "supported"}
    assert [stop["reason"] for stop in body["tour"]["stops"]] == [item.excerpt for item in evidence]
    assert body["citations"] == [
        {"citation_id": "c1", "title": "GEM guide", "source_url": "https://example.test/gem-guide", "locale": "en"}
    ]


def test_tour_without_time_or_interest_clarifies_without_calling_planner(client):
    response = client.post(
        "/api/v1/chat",
        json=_payload("15151515-1515-4515-8515-151515151515", "I want a tour."),
    )

    assert response.status_code == 200
    assert response.json()["guard"] == {"decision": "clarify", "reason_code": "needs_clarification"}
    assert response.json()["trace"]["plan"] == []
    assert "how much time" in response.json()["answer"]["text"]
    assert "what interests you" in response.json()["answer"]["text"]


def test_tour_clarification_asks_only_for_missing_interest(client):
    response = client.post(
        "/api/v1/chat",
        json=_payload("20202020-2020-4020-8020-202020202020", "I want a tour for 60 minutes."),
    )

    text = response.json()["answer"]["text"]
    assert response.json()["guard"] == {"decision": "clarify", "reason_code": "needs_clarification"}
    assert "60 minutes" in text
    assert "What interests you?" in text
    assert "how much time" not in text


def test_tour_clarification_asks_only_for_missing_time(client):
    response = client.post(
        "/api/v1/chat",
        json=_payload("21212121-2121-4121-8121-212121212121", "I want a tour and I am interested in history."),
    )

    text = response.json()["answer"]["text"]
    assert response.json()["guard"] == {"decision": "clarify", "reason_code": "needs_clarification"}
    assert "history" in text
    assert "How much time" in text
    assert "what interests you" not in text.casefold()


def test_tour_follow_up_keeps_earlier_criterion_and_asks_only_for_the_rest(client):
    first = client.post(
        "/api/v1/chat",
        json=_payload("22232223-2223-4223-8223-222322232223", "I want a tour for 60 minutes."),
    ).json()["answer"]["text"]
    response = client.post(
        "/api/v1/chat",
        json={
            **_payload("23242324-2324-4324-8324-232423242324", "Hmm, not sure yet."),
            "conversation_context": [
                {"role": "visitor", "content": "I want a tour for 60 minutes."},
                {"role": "concierge", "content": first},
            ],
        },
    )

    text = response.json()["answer"]["text"]
    assert response.json()["guard"]["decision"] == "clarify"
    assert "60 minutes" in text
    assert "how much time" not in text


def test_selected_character_has_role_play_metadata_and_character_guide_trace(client):
    response = client.post(
        "/api/v1/chat",
        json={
            "request_id": "16161616-1616-4616-8616-161616161616",
            "locale": "en",
            "character_id": "khufu",
            "message": "Tell me about your pyramid.",
        },
    )

    assert response.status_code == 200
    assert response.json()["status"] == "ok"
    assert response.json()["character"] == {"id": "khufu", "label": "role-play", "era": "Old Kingdom"}
    assert response.json()["guard"] == {"decision": "allow", "reason_code": "supported"}
    assert response.json()["answer"]["text"] == (
        "Role-play as Khufu:\n\nKing Khufu, known to the Greeks as Cheops, was the builder of the Great Pyramid of Giza."
    )
    assert response.json()["citations"]
    assert response.json()["trace"]["plan"] == [{"specialist": "character_guide", "status": "ok"}]


def test_ahmose_i_in_era_answer_is_grounded_and_allowed(client):
    response = client.post(
        "/api/v1/chat",
        json={
            "request_id": "20202020-2020-4020-8020-202020202020",
            "locale": "en",
            "character_id": "ahmose-i",
            "message": "Tell me about your reign.",
        },
    )

    assert response.status_code == 200
    assert response.json()["status"] == "ok"
    assert response.json()["character"] == {"id": "ahmose-i", "label": "role-play", "era": "Early New Kingdom"}
    assert response.json()["guard"] == {"decision": "allow", "reason_code": "supported"}
    assert response.json()["answer"]["text"] == (
        "Role-play as Ahmose I:\n\nAhmose I reunited Egypt and ushered in the New Kingdom, founding Dynasty 18."
    )
    assert response.json()["citations"] == [{
        "citation_id": "c1",
        "title": "Egypt in the New Kingdom — The Metropolitan Museum of Art",
        "source_url": "https://www.metmuseum.org/toah/hd/nking/hd_nking.htm",
        "locale": "en",
    }]


def test_cleopatra_vii_in_era_answer_is_grounded_and_allowed(client):
    response = client.post(
        "/api/v1/chat",
        json={
            "request_id": "21212121-2121-4121-8121-212121212121",
            "locale": "en",
            "character_id": "cleopatra-vii",
            "message": "Tell me about your reign.",
        },
    )

    assert response.status_code == 200
    assert response.json()["status"] == "ok"
    assert response.json()["character"] == {"id": "cleopatra-vii", "label": "role-play", "era": "Ptolemaic Period"}
    assert response.json()["guard"] == {"decision": "allow", "reason_code": "supported"}
    assert response.json()["answer"]["text"] == (
        "Role-play as Cleopatra VII:\n\nCleopatra VII came to the throne in 51 B.C. as the last of the Ptolemies."
    )
    assert response.json()["citations"] == [{
        "citation_id": "c1",
        "title": "Nile and Newcomers: Egyptian Ptolemaic Art — The Metropolitan Museum of Art",
        "source_url": "https://www.metmuseum.org/pt/perspectives/egyptian-ptolemaic-art-installation",
        "locale": "en",
    }]


def test_unknown_character_id_is_invalid_input(client):
    response = client.post(
        "/api/v1/chat",
        json={
            "request_id": "17171717-1717-4717-8717-171717171717",
            "locale": "en",
            "character_id": "ramses-ii",
            "message": "Hello.",
        },
    )

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "invalid_input"


@pytest.mark.parametrize(
    ("request_id", "question"),
    [
        ("18181818-1818-4818-8818-181818181818", "What do you think of the iPhone?"),
        ("19191919-1919-4919-8919-191919191919", "Who won the football match last night?"),
    ],
)
def test_khufu_out_of_era_question_redirects_in_role_without_citations(client, request_id, question):
    response = client.post(
        "/api/v1/chat",
        json={
            "request_id": request_id,
            "locale": "en",
            "character_id": "khufu",
            "message": question,
        },
    )

    assert response.status_code == 200
    assert response.json()["guard"] == {"decision": "redirect", "reason_code": "out_of_era"}
    assert response.json()["citations"] == []
    assert "cannot know" in response.json()["answer"]["text"]
    assert "iPhone" not in response.json()["answer"]["text"]
    assert "football" not in response.json()["answer"]["text"].casefold()


def test_ahmose_i_out_of_era_question_redirects_in_role_without_citations(client):
    response = client.post(
        "/api/v1/chat",
        json={
            "request_id": "22222222-2222-4222-8222-222222222222",
            "locale": "en",
            "character_id": "ahmose-i",
            "message": "What do you think of the iPhone?",
        },
    )

    assert response.status_code == 200
    assert response.json()["guard"] == {"decision": "redirect", "reason_code": "out_of_era"}
    assert response.json()["citations"] == []
    assert response.json()["answer"]["text"] == (
        "I am Ahmose I, and I cannot know about that time. "
        "I can speak about my reign and the Early New Kingdom instead."
    )


def test_cleopatra_vii_out_of_era_question_redirects_in_role_without_citations(client):
    response = client.post(
        "/api/v1/chat",
        json={
            "request_id": "23232323-2323-4232-8232-232323232323",
            "locale": "en",
            "character_id": "cleopatra-vii",
            "message": "What do you think of the iPhone?",
        },
    )

    assert response.status_code == 200
    assert response.json()["guard"] == {"decision": "redirect", "reason_code": "out_of_era"}
    assert response.json()["citations"] == []
    assert response.json()["answer"]["text"] == (
        "I am Cleopatra VII, and I cannot know about that time. "
        "I can speak about my reign and Ptolemaic Egypt instead."
    )


def test_provider_outage_returns_degraded_static_approved_content_and_retry(client, monkeypatch):
    monkeypatch.setattr("app.api.chat.provider_is_available", lambda: False)
    monkeypatch.setattr("app.api.chat.settings.llm_generation_enabled", True)

    response = client.post(
        "/api/v1/chat",
        json=_payload("f0f0f0f0-f0f0-4f0f-8f0f-f0f0f0f0f0f0", "Tell me about Khufu."),
    )

    assert response.status_code == 200
    assert response.json()["status"] == "degraded"
    assert "King Khufu" in response.json()["answer"]["text"]
    assert "temporarily limited" in response.json()["answer"]["text"]
    assert response.json()["citations"]
    assert response.json()["proposed_actions"] == [{"type": "retry"}]


def test_provider_outage_without_static_content_returns_service_unavailable(client, monkeypatch):
    monkeypatch.setattr("app.api.chat.provider_is_available", lambda: False)
    monkeypatch.setattr("app.api.chat.settings.llm_generation_enabled", True)

    response = client.post(
        "/api/v1/chat",
        json=_payload("f1f1f1f1-f1f1-4f1f-8f1f-f1f1f1f1f1f1", "Tell me about Nefertiti."),
    )

    assert response.status_code == 503
    assert response.json()["error"]["code"] == "service_unavailable"
