class Wallet:
    """Holds money for one person and remembers every payment."""
    history = []

    def __init__(self, balance=0):
        self.balance = balance

    def pay(self, amount):
        """Take amount out of the balance and record it. Refuse to go below zero."""
        if amount > self.balance:
            raise ValueError("not enough money")
        self.balance -= amount
        self.history.append(amount)
