def parse_quantity(text):
    """Parse the quantity field from a receipt row."""
    return int(text.strip())
