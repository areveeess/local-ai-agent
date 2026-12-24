class Playlist:
    """Plays songs in order. After the last song it starts again from the first."""

    def __init__(self, songs):
        self.songs = list(songs)
        self.position = 0

    def current(self):
        return self.songs[self.position]

    def next(self):
        """Move to the next song and return it."""
        self.position = (self.position + 1) % (len(self.songs) - 1)
        return self.current()
