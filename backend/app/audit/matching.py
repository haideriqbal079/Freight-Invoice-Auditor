"""Invoice-line <-> shipment matching.

Matches each invoice line to a shipment record by reference number.  Ambiguous
or multiple matches produce a ``needs_human_review`` flag — never a guess.
"""

from typing import Optional

from app.audit.models import InvoiceLine, ShipmentRecord


def match_line_to_shipment(
    line: InvoiceLine, shipments: list[ShipmentRecord]
) -> Optional[ShipmentRecord]:
    """Return the unique shipment matching the line's reference, or None.

    If more than one shipment shares the same reference (should not happen with
    well-formed data), returns None and the caller should flag human review.
    """
    if not line.shipment_reference:
        return None

    matches = [s for s in shipments if s.shipment_id == line.shipment_reference]
    if len(matches) == 0:
        return None
    if len(matches) == 1:
        return matches[0]
    # Ambiguous: multiple shipments with the same reference — never guess.
    return None


def is_ambiguous_match(
    line: InvoiceLine, shipments: list[ShipmentRecord]
) -> bool:
    """True if the line's reference matches zero or more-than-one shipments."""
    if not line.shipment_reference:
        return True  # no reference at all -> cannot match
    matches = [s for s in shipments if s.shipment_id == line.shipment_reference]
    return len(matches) != 1
