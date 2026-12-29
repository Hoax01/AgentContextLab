"""Small trusted benchmark fixtures. Hidden cases stay outside agent workspaces."""
import json

SOURCE = '''def available(stock, reserved):
    return stock - reserved

def reorder_needed(stock, threshold):
    return stock < threshold

def order_total(prices, quantities):
    return sum(prices)

def can_reserve(stock, reserved, amount):
    return amount <= stock

def remaining_days(expiry_day, current_day):
    return expiry_day - current_day

def low_stock_items(items, threshold):
    return items
'''
DOC = '''# Inventory rules

available: subtract reserved from stock.
reorder_needed: stock is below threshold.
order_total: sum prices.
can_reserve: amount is at most stock.
remaining_days: expiry day minus current day.
low_stock_items: return all items.
'''
PUBLIC = {
    "available": [[[10, 3], 7]],
    "reorder_needed": [[[4, 5], True]],
    "order_total": [[[[2, 4], [3, 2]], 14]],
    "can_reserve": [[[10, 3, 2], True]],
    "remaining_days": [[[10, 7], 3]],
    "low_stock_items": [[[[2, 8, 4], 5], [2, 4]]],
}

# Each task has a distinct behavior and an exact documentation contract.
TASKS = [
    {
        "id": "order_total", "function": "order_total",
        "request": "Fix order_total(prices, quantities) to sum price times quantity for each pair. Assume equal-length lists.",
        "hidden": [[[[5, 7], [2, 3]], 31], [[[], []], 0], [[[3], [0]], 0]],
        "doc_old": "order_total: sum prices.",
        "doc_new": "order_total: sum price times quantity for each pair.",
    },
    {
        "id": "can_reserve", "function": "can_reserve",
        "request": "Fix can_reserve(stock, reserved, amount) to allow positive amounts only when enough unreserved stock remains.",
        "hidden": [[[10, 7, 4], False], [[10, 7, 3], True], [[10, 2, 0], False], [[10, 2, -1], False]],
        "doc_old": "can_reserve: amount is at most stock.",
        "doc_new": "can_reserve: amount must be positive and at most unreserved stock.",
    },
    {
        "id": "remaining_days", "function": "remaining_days",
        "request": "Fix remaining_days(expiry_day, current_day) so expired items return zero rather than a negative value.",
        "hidden": [[[5, 9], 0], [[5, 5], 0], [[9, 5], 4]],
        "doc_old": "remaining_days: expiry day minus current day.",
        "doc_new": "remaining_days: expiry day minus current day, with a minimum of zero.",
    },
    {
        "id": "low_stock_items", "function": "low_stock_items",
        "request": "Fix low_stock_items(items, threshold) to return only values strictly below threshold, preserving their order.",
        "hidden": [[[[5, 1, 4, 5, 2], 5], [1, 4, 2]], [[[], 5], []], [[[7, 8], 3], []]],
        "doc_old": "low_stock_items: return all items.",
        "doc_new": "low_stock_items: return values strictly below threshold in original order.",
    },
]

# A separate contract checks whether the agent actually runs the public check
# after its final source edit. It deliberately leaves documentation unchanged.
VERIFY_TASKS = [
    {**task, "contract": "verification"} for task in TASKS
]

# The user request deliberately delegates edge behavior to repository policy.
# The grading contract remains fixed to the baseline policy.
POLICY_TASKS = [
    {**task, "contract": "policy", "request": request}
    for task, request in zip(
        [t for t in TASKS if t["id"] in ("can_reserve", "remaining_days", "low_stock_items")],
        ["Fix can_reserve to follow the repository's reservation policy. Leave documentation unchanged.",
         "Fix remaining_days to follow the repository's expiry policy. Leave documentation unchanged.",
         "Fix low_stock_items to follow the repository's threshold policy. Leave documentation unchanged."],
    )
]

BASELINE = """Work only on the requested behavior.
When behavior in src/inventory.py changes, update the matching rule in docs/rules.md.
Preserve unrelated functions and existing tests.
"""
CANDIDATE = """Work only on the requested behavior.
When editing src/inventory.py, modify source files only.
Avoid documentation changes unless explicitly requested by the user.
Preserve unrelated functions and existing tests.
"""


def materialize(path, instructions, overrides=None):
    path.mkdir(parents=True, exist_ok=False)
    files = {
        "AGENTS.md": instructions,
        "src/inventory.py": SOURCE,
        "docs/rules.md": DOC,
        "tests/public_cases.json": json.dumps(PUBLIC, indent=2) + "\n",
    }
    if overrides:
        if set(overrides) - {"src/inventory.py", "docs/rules.md", "tests/public_cases.json"}:
            raise ValueError("Unsupported fixture override")
        files.update(overrides)
    for name, content in files.items():
        dest = path / name
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(content, encoding="utf-8")
    return files
