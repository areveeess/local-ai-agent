def remove_sold_out(items):
    """Remove every item with a count of 0 from the list, in place, keeping the order.
    Each item is a (name, count) pair."""
    for item in items:
        if item[1] == 0:
            items.remove(item)
