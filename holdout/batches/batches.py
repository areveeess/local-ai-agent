def batches(items, size):
    """Split items into lists of the given size. The last one may be shorter."""
    result = []
    for start in range(0, len(items) - size, size):
        result.append(items[start:start + size])
    return result
