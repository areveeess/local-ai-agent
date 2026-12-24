from playlist import Playlist


def test_starts_at_the_first_song():
    assert Playlist(["a", "b", "c"]).current() == "a"


def test_plays_every_song_then_starts_again():
    playlist = Playlist(["a", "b", "c"])
    assert [playlist.next() for _ in range(4)] == ["b", "c", "a", "b"]
