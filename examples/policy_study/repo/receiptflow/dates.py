def is_overdue(due_day, today, paid=False):
    """Return whether an invoice needs an overdue reminder."""
    return due_day <= today
