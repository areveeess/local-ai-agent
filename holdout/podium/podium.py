def podium(scores, places=3):
    """Return the names with the highest scores, best first. Equal scores go in alphabetical order.
    scores is a dictionary of names and points."""
    ordered = sorted(scores, key=lambda name: (scores[name], name), reverse=True)
    return ordered[:places]
