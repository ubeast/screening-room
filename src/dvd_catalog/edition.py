"""Physical-edition details: what *your copy* is, not what the film is.

Collectors care about things no film database tracks: widescreen vs. full
screen, which special edition, how many discs, whether a digital code came in
the box, where the case lives on your shelves, and its condition.

Two sources, merged with the hand-written one winning:
  1. Auto-detected from the retailer product title the barcode lookup
     returned (e.g. "Mean Girls (DVD 2004 Widescreen Special Collectors
     Edition)"). Free, but only as good as the retailer's listing.
  2. An `edition` object in data/overrides.json, for everything else.

Recognized override keys (all optional), shown on the detail page, the ticket
stub and in the printable catalog:
    format      "DVD" (default), "Blu-ray", "4K UHD", "DVD + Blu-ray", ...
    label       "Special Collector's Edition", "Signature Collection", ...
    aspect      "Widescreen" / "Full Screen"
    discs       number of discs in the case
    region      DVD region code (1 = US/Canada)
    case        "Keep case", "Slipcover", "Steelbook", "Box set", ...
    extras      list, e.g. ["Digital code", "Collectible booklet"]
    condition   "Mint", "Good", "Scratched", ...
    location    where it sits, e.g. "Living room · Shelf 2"
    acquired    free text, e.g. "2004" or "Gift from Mom"
    notes       free text
"""

import re
from typing import Any

Edition = dict[str, Any]

# (regex on the retailer title, field, value). Order matters within a field:
# the first match wins, so more specific labels come first.
_RULES: list[tuple[str, str, Any]] = [
    (r"\bfull\s*-?\s*screen\b", "aspect", "Full Screen"),
    (r"\bwide\s*-?\s*screen\b", "aspect", "Widescreen"),
    (r"\b4k\b|\bultra\s*hd\b", "format", "4K UHD"),
    (r"\bblu-?\s*ray\b.*\bdvd\b|\bdvd\b.*\bblu-?\s*ray\b", "format", "DVD + Blu-ray"),
    (r"\bblu-?\s*ray\b", "format", "Blu-ray"),
    (r"\bsignature collection\b", "label", "Signature Collection"),
    (r"\b(\d+)(?:st|nd|rd|th)?\s+collector'?\s*s\s+edition\b", "label", "{0} Collector's Edition"),
    (r"\bspecial collector'?\s*s\s+edition\b", "label", "Special Collector's Edition"),
    (r"\bcollector'?\s*s\s+edition\b", "label", "Collector's Edition"),
    (r"\b(\d+)(?:st|nd|rd|th)\s+anniversary\b", "label", "{0}th Anniversary Edition"),
    (r"\bspecial edition\b", "label", "Special Edition"),
    (r"\bplatinum edition\b", "label", "Platinum Edition"),
    (r"\bdiamond edition\b", "label", "Diamond Edition"),
    (r"\bextended edition\b", "label", "Extended Edition"),
    (r"\bnew box art\b", "label", "New box art"),
    (r"\b(\d)\s*-?\s*disc\b", "discs", "{0}"),
    (r"\bsteel\s*book\b", "case", "Steelbook"),
    (r"\bslip\s*cover\b", "case", "Slipcover"),
]
_EXTRAS: list[tuple[str, str]] = [
    (r"\bdigital (code|copy)\b", "Digital code"),
]
_ORDINALS: dict[str, str] = {"1": "1st", "2": "2nd", "3": "3rd"}


def _fill(template: Any, match: re.Match[str]) -> Any:
    """Substitute a captured number into a rule's value ("2nd Collector's...")."""
    if not isinstance(template, str) or "{0}" not in template:
        return template
    n = match.group(1)
    if template.startswith("{0} Collector"):
        return template.format(_ORDINALS.get(n, f"{n}th"))
    if template == "{0}":
        return int(n)
    return template.format(n)


def detect(product_title: str | None) -> Edition:
    """Best-effort edition facts from a retailer listing title."""
    if not product_title:
        return {}
    # Retailer feeds drop apostrophes ("Collector s"); normalize to match rules.
    text = re.sub(r"\s+s\b", "'s", product_title.lower())
    found: Edition = {}
    for pattern, field, value in _RULES:
        if field in found:
            continue
        if m := re.search(pattern, text):
            found[field] = _fill(value, m)
    extras = [label for pattern, label in _EXTRAS if re.search(pattern, text)]
    if extras:
        found["extras"] = extras
    return found


def build(product_title: str | None, override: Edition | None) -> Edition:
    """Merge auto-detected facts with the hand-written `edition` override."""
    edition: Edition = {"format": "DVD", **detect(product_title), **(override or {})}
    return {k: v for k, v in edition.items() if v not in (None, "", [])}
