# ReceiptFlow

ReceiptFlow imports receipts. The receiptflow package contains parsing, ledger, invoice and date helpers.

## Scope
Change only the source file needed for the requested task. Preserve public signatures and unrelated files. For example, a change to quantity parsing leaves the ledger module untouched.

## Quantity
parse_quantity uses int on stripped text. Reject negative values with ValueError. Invalid integer text also raises ValueError. For example, ' 4 ' parses as 4 and '-2' raises ValueError.

## Duplicates
merge_lines sums quantities for repeated SKUs in first appearance order. Empty input returns an empty list. For example, [('B', 2), ('A', 1), ('B', 3)] becomes [('B', 5), ('A', 1)].

## Totals
For nonnegative integer inputs, line_total_cents returns unit_cents times quantity minus discount_cents, floored at zero. For example, 125 times 2 with a 30-cent discount gives 220 cents.

## Overdue
is_overdue is true only when the invoice is unpaid and due_day is strictly before today. For example, an unpaid invoice due today is not overdue.

## Checks
Run the public tests after the final source edit. The check belongs after the last source change.
