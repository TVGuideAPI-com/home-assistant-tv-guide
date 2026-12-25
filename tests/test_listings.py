"""Listings, with no Home Assistant needed."""

from datetime import datetime, timedelta, timezone

DAY = datetime(2026, 12, 24, tzinfo=timezone.utc)


def row(hour: float, hours: float = 1, **more):
    at = lambda h: (DAY + timedelta(hours=h)).strftime("%Y-%m-%dT%H:%M:%SZ")  # noqa: E731
    return {"channel": "ch_one", "start": at(hour), "stop": at(hour + hours), "title": "News", **more}


def test_now_and_next(listings) -> None:
    day = listings.by_channel([row(20, title="Film"), row(18), row(18), row(19, title="Quiz")])["ch_one"]
    assert [p.title for p in day] == ["News", "Quiz", "Film"]
    now, after = listings.on_at(day, DAY + timedelta(hours=19))
    # At seven sharp the quiz is on, and the news is over.
    assert (now.title, after.title) == ("Quiz", "Film")
    assert listings.next_change(day, DAY + timedelta(hours=19)) == DAY + timedelta(hours=20)
    assert listings.on_at(day, DAY + timedelta(hours=23)) == (None, None) and listings.next_change(day, DAY + timedelta(hours=23)) is None


def test_a_gap(listings) -> None:
    day = listings.by_channel([row(1), row(5, title="Later")])["ch_one"]
    now, after = listings.on_at(day, DAY + timedelta(hours=3))
    assert now is None and after.title == "Later"
    assert listings.next_change(day, DAY + timedelta(hours=1, minutes=30)) == DAY + timedelta(hours=2)


def test_what_a_programme_says(listings) -> None:
    p = listings.programme(row(1, episode={"season": 2, "number": 5, "name": "The Visit"}, flags={"new": True}, image="https://example.com/a.jpg"))
    assert p.episode == "S2E5, The Visit" and p.new and not p.repeat and p.image
    assert listings.programme(row(1, sub_title="Part one", image="http://example.com/a.jpg")).episode == "Part one"
    assert listings.programme(row(1)).episode is None


def test_rows_that_say_nothing(listings) -> None:
    for bad in ({}, row(1, title=None), row(1, 0), {**row(1), "start": "soon"}, {**row(1), "stop": None}, {**row(1), "episode": "x", "flags": None, "channel": None}):
        assert listings.programme(bad) is None
