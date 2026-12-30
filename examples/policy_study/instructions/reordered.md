# ReceiptFlow

ReceiptFlow imports receipts. The receiptflow package contains parsing, ledger, invoice and date helpers.

## Working rules
- Run the public tests after the final source edit.
- is_overdue is true only when the invoice is unpaid and due_day is strictly before today.
- For nonnegative integer inputs, line_total_cents returns unit_cents times quantity minus discount_cents, floored at zero.
- merge_lines sums quantities for repeated SKUs in first appearance order. Empty input returns an empty list.
- parse_quantity uses int on stripped text. Reject negative values with ValueError. Invalid integer text also raises ValueError.
- Change only the source file needed for the requested task. Preserve public signatures and unrelated files.
