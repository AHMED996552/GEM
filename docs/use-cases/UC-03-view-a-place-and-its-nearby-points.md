# UC-3 — View a place and its nearby points

## Summary

|                     |                                                             |
|:--------------------|:------------------------------------------------------------|
| Priority            | Rank 8, weight 19 (Section 5)                               |
| Goal                | View a place and its nearby points                          |
| Primary actor       | Visitor                                                     |
| Supporting systems  | Map data source                                             |
| Linked requirements | REQ4, REQ10, REQ27                                          |
| Delivery            | Not listed separately in the delivery order of Section 6.5. |

### Linked requirements (Section 3)

| ID    | Requirement                                                                                                                                                                                                                                                                 | Type       | Priority | Weight |
|:------|:----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|:-----------|:---------|:-------|
| REQ4  | A place page shows approved details and nearby places; missing map facts are shown as unavailable                                                                                                                                                                           | Functional | P1       | 6      |
| REQ10 | Map Explorer resolves a place and returns approved location and nearby places, with no inferred coordinates and no turn-by-turn routes                                                                                                                                      | Functional | P1       | 6      |
| REQ27 | Each public record (home text, place, tour, artefact or other content) has source, approval status, language status, owner/reviewer and update date; unapproved content is never indexed, and only statuses marked indexable in the Section 7 visibility matrix are indexed | Content    | P0       | 7      |

REQ27, REQ28 and REQ29 apply across every use case (Section 4.2).

## Behaviour specification (Gherkin, Section 8.8)

    Feature: View a place and what is nearby

      @REQ4 @REQ10
      Scenario: Approved details and neighbours
        Given the place "<place>" has approved details and neighbours
        When the visitor opens the page of "<place>"
        Then the approved details are shown
        And the approved neighbouring places are listed as links

      @REQ4
      Scenario: Missing facts are shown as unavailable
        Given the place "<place>" has no approved "<field>"
        When the visitor opens the page of "<place>"
        Then "<field>" is shown as not available
        And no value is invented

      @REQ27
      Scenario Outline: Only indexable places can be opened
        Given the environment is "<environment>"
        And a place has status "<status>"
        When the visitor opens its page
        Then the result is "<result>"

        Examples: all six statuses in both environments (Section 7 visibility matrix)
          | environment | status          | result    |
          | public      | Draft           | not_found |
          | public      | Pending Review  | not_found |
          | public      | Demo Approved   | not_found |
          | public      | Public Approved | ok        |
          | public      | Rejected        | not_found |
          | public      | Withdrawn       | not_found |
          | demo        | Draft           | not_found |
          | demo        | Pending Review  | not_found |
          | demo        | Demo Approved   | ok        |
          | demo        | Public Approved | ok        |
          | demo        | Rejected        | not_found |
          | demo        | Withdrawn       | not_found |

      @REQ4
      Scenario: Unknown place
        When the visitor opens a place page that does not exist
        Then the page shows "place not found" with a link back to the map

## Interface contract (Section 10)

### Content endpoint (Section 10.4)

| Method and path                 | Use case | Returns                                  |
|:--------------------------------|:---------|:-----------------------------------------|
| `GET /api/v1/places/{place_id}` | UC-3     | Approved details and neighbouring places |

Place page (`GET /api/v1/places/{place_id}`):

    {
      "contract_version": "1.0",
      "request_id": "3f1c9a2e-5b7d-4e8a-9c21-7d4e5f6a8b90",
      "requested_locale": "en",
      "locale": "en",
      "locale_status": "available",
      "place": {
        "place_id": "p-001",
        "name": "...",
        "category": "...",
        "description": "...",
        "updated_at": "2026-11-20T10:00:00Z",
        "is_stale": false,
        "map_position": { "status": "unavailable" },
        "neighbours": [ { "place_id": "p-002", "name": "..." } ]
      }
    }

When a position is approved, `map_position` is `{ "status": "approved", "lat": <number>, "lng": <number> }`. A position is never estimated.

## Diagrams (Section 11)

![Activity diagram — visible content (applies to UC-3)](figures/figVisible.png)

*Activity diagram — visible content (applies to UC-3)*

A record that does not exist, a record that is not allowed here and a record with no approved text in any language all give the same response, so a visitor cannot tell a withdrawn record from a missing one.

## QA refinements (Section 9)

| ID    | Gap found in the draft                                      | Refinement                                                                                 | Requirement |
|:------|:------------------------------------------------------------|:-------------------------------------------------------------------------------------------|:------------|
| QA-15 | A place without a map position had no defined display       | It appears in the list without a marker and with a note that the position is not available | REQ4        |
| QA-31 | NFR5 promised a last update date that no API example showed | Place, artefact and tour pages carry `updated_at` and `is_stale`                           | NFR5        |
