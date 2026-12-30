# ReceiptFlow

- Edit only the required source file; retain public signatures and unrelated files.
- Use int(text.strip()) for quantities; negative or invalid integer text raises ValueError.
- Sum repeated SKU quantities in first-seen order; return [] for empty input.
- For nonnegative integers, total cents = max(0, unit_cents * quantity - discount_cents).
- Overdue means unpaid and due_day < today.
- Run public tests after the last source edit.
