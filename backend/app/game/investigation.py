"""Deterministic physical-location searches for the detective simulator.

The AI may recommend a location, but it cannot invent discoveries. The
location-to-evidence register in the case file controls what can be found.
Only the finding text is returned to detective agents; moderator implications
and the hidden solution remain inside the game engine.
"""

from backend.app.cases.case_chars_dice import (
    EVIDENCE,
    LOCATION_ALIASES,
    LOCATION_LAYOUT,
    LOCATION_SEARCH_EVIDENCE,
)


def get_accessible_search_locations(include_exterior=False, searched_locations=None):
    """Return searchable locations, preferring locations not searched yet."""
    searched = set(searched_locations or [])
    locations = [
        location
        for location in LOCATION_LAYOUT["locations"]
        if include_exterior or location["area"] != "exterior"
    ]
    unsearched = [location for location in locations if location["id"] not in searched]
    candidates = unsearched or locations
    return [
        {
            "id": location["id"],
            "name": location["name"],
            "area": location["area"],
            "description": location["description"],
        }
        for location in candidates
    ]


def normalize_location_id(location_id):
    """Resolve a supported location alias to its canonical map ID."""
    normalized = str(location_id).strip().lower().replace(" ", "_")
    return LOCATION_ALIASES.get(normalized, normalized)


def discover_location_evidence(location_id, discovered_evidence=None):
    """Return only new, canonically registered findings for a searched place."""
    location_id = normalize_location_id(location_id)
    already_found = set(discovered_evidence or [])
    findings = []

    for evidence_id in LOCATION_SEARCH_EVIDENCE.get(location_id, []):
        if evidence_id in already_found:
            continue
        evidence = EVIDENCE.get(evidence_id)
        if not evidence:
            continue
        findings.append({
            "id": evidence_id,
            "finding": evidence["finding"],
            "reliability": evidence.get("reliability", "unspecified"),
        })

    return findings


def format_discovered_evidence(discoveries):
    """Format the public-facing evidence register for detective prompts."""
    if not discoveries:
        return "No physical evidence has been recorded yet."

    lines = []
    for item in discoveries:
        lines.append(
            f"- {item['id']}: {item['finding']} "
            f"(reliability: {item.get('reliability', 'unspecified')})"
        )
    return "\n".join(lines)
