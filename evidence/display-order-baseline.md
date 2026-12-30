# Label utilities

These helpers prepare labels and counts for a small interface.

- Run the public tests after the final edit.
- display_name strips whitespace and returns 'Anonymous' when the result is empty.
- in_window returns start <= value < end.
- bounded_count clamps count between zero and limit, inclusive. Limit is nonnegative.
- normalize_label strips whitespace and converts text to lowercase.
- Edit only the requested function. Preserve its signature and unrelated files.
