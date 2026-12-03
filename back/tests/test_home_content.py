"""Contract coverage for the UC-01 home content endpoint."""
from uuid import UUID

import pytest


@pytest.mark.parametrize("locale", ["en", "ar"])
def test_home_content_is_localized_and_has_required_actions(client, locale):
    response = client.get(f"/api/v1/home?locale={locale}")

    assert response.status_code == 200
    body = response.json()
    assert body["contract_version"] == "1.0"
    UUID(body["request_id"])
    assert body["requested_locale"] == locale
    assert body["locale"] == locale
    assert body["locale_status"] == "available"
    home = body["home"]
    assert home["story"]["title"]
    assert home["main_image"]["url"].startswith("https://")
    assert home["main_image"]["alt"]
    assert home["primary_action"]["target"] == "/map"
    assert home["visit_info_url"].startswith("https://gem.eg/")
    assert home["featured_section"]["locale"] == "en"
    assert home["featured_section"]["locale_status"] == ("available" if locale == "en" else "unavailable")


def test_home_rejects_unsupported_locale(client):
    response = client.get("/api/v1/home?locale=fr")

    assert response.status_code == 422
