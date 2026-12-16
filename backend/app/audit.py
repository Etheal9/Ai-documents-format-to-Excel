from collections.abc import Sequence

from app.models import AuditDetails, AuditStatus, DocumentHeader, LineItemInput

ROUNDING_TOLERANCE = 0.02
EXACT_EPS = 1e-4


def run_math_audit(header: DocumentHeader, line_items: Sequence[LineItemInput]) -> tuple[AuditStatus, AuditDetails]:
    mismatched_lines: list[int] = []
    notes: list[str] = []
    has_warning = False

    line_totals: list[float] = []
    for idx, item in enumerate(line_items):
        if item.quantity is not None and item.unit_price is not None and item.line_total is not None:
            expected_line = item.quantity * item.unit_price
            diff = abs(expected_line - item.line_total)
            if diff > ROUNDING_TOLERANCE:
                mismatched_lines.append(idx)
                notes.append(
                    f"Line {idx + 1}: {item.quantity} × {item.unit_price:.2f} = {expected_line:.2f}, extracted {item.line_total:.2f}"
                )
            elif diff > EXACT_EPS:
                has_warning = True
                notes.append(f"Line {idx + 1}: minor rounding difference of {diff:.2f}")
        elif item.line_total is not None and (item.quantity is None or item.unit_price is None):
            has_warning = True
            notes.append(f"Line {idx + 1}: missing quantity or unit price for line arithmetic check")

        if item.line_total is not None:
            line_totals.append(item.line_total)

    all_lines_have_totals = len(line_items) > 0 and len(line_totals) == len(line_items)
    lines_sum = sum(line_totals) if all_lines_have_totals else None

    subtotal_mismatch = False
    if lines_sum is not None and header.subtotal is not None:
        diff = abs(lines_sum - header.subtotal)
        if diff > ROUNDING_TOLERANCE:
            subtotal_mismatch = True
            notes.append(f"Subtotal mismatch: line items sum to {lines_sum:.2f}, header subtotal is {header.subtotal:.2f}")
        elif diff > EXACT_EPS:
            has_warning = True
            notes.append(f"Subtotal rounding difference of {diff:.2f}")

    grand_total_mismatch = False
    if header.grand_total is not None:
        base_subtotal = header.subtotal if header.subtotal is not None else lines_sum
        if base_subtotal is not None:
            expected_grand = (
                base_subtotal
                + (header.tax_total or 0.0)
                + (header.shipping or 0.0)
                - (header.discount or 0.0)
            )
            diff = abs(expected_grand - header.grand_total)
            if diff > ROUNDING_TOLERANCE:
                grand_total_mismatch = True
                notes.append(
                    f"Grand total mismatch: expected {expected_grand:.2f}, header grand total is {header.grand_total:.2f}"
                )
            elif diff > EXACT_EPS:
                has_warning = True
                notes.append(f"Grand total rounding difference of {diff:.2f}")
        else:
            has_warning = True
            notes.append("Grand total could not be verified without subtotal or itemized line totals")
    else:
        has_warning = True
        notes.append("Grand total is missing")

    if mismatched_lines or subtotal_mismatch or grand_total_mismatch:
        status = AuditStatus.MISMATCH
    elif has_warning:
        status = AuditStatus.WARNING
    else:
        status = AuditStatus.PASSED

    return status, AuditDetails(
        mismatched_line_indices=mismatched_lines,
        subtotal_mismatch=subtotal_mismatch,
        grand_total_mismatch=grand_total_mismatch,
        notes=notes,
    )
