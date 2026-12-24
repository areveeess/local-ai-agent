class Thermostat:
    """Keeps a target temperature between 10 and 30 degrees."""
    LOWEST = 10
    HIGHEST = 30

    def __init__(self, target=20):
        self.target = target

    def change(self, degrees):
        """Move the target up or down, but never past the limits. Return the new target."""
        self.target = max(self.HIGHEST, min(self.LOWEST, self.target + degrees))
        return self.target
