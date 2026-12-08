"""Input : `free` = seats free for the WHOLE ride, sorted (car, row, letter);
           each is a dict with car_no / row_no / seat_letter.
   Output: the seats to sell, or an ApiError that says why not."""

from app.core import config
from app.core.errors import ApiError

WINDOW_LETTERS = {"A", "E"}
AISLE_LETTERS = {"C", "D"}   # B is the middle seat: neither window nor aisle


def pick_seats(free, count, preference, adjacent):
    # 1) not enough free seats at all -> NO_SEAT (checked first, as the spec orders it)
    if len(free) < count:
        raise ApiError(409, "NO_SEAT", "指定區間沒有足夠座位")

    # 2) single ticket with a preference
    if preference is not None:
        wanted = WINDOW_LETTERS if preference == "window" else AISLE_LETTERS
        for seat in free:
            if seat["seat_letter"] in wanted:
                return [seat]
        raise ApiError(409, "NO_PREFERENCE", "沒有符合偏好的座位")

    # 3) several tickets that must sit together
    if adjacent:
        group = _find_adjacent(free, count)
        if group is None:
            raise ApiError(409, "NO_ADJACENT_SEATS", "沒有足夠的連號座位")
        return group

    # 4) no constraint: first N free seats
    return free[:count]


def _find_adjacent(free, count):
    """`count` seats in the same car + row with consecutive letters.
    The aisle is not a gap, so C and D are neighbours: letters are simply A B C D E."""
    rows = {}
    for seat in free:   # `free` is sorted, so rows come out in car/row order
        rows.setdefault((seat["car_no"], seat["row_no"]), {})[seat["seat_letter"]] = seat

    letters = config.SEAT_LETTERS
    for by_letter in rows.values():
        for start in range(len(letters) - count + 1):
            window = letters[start : start + count]
            if all(letter in by_letter for letter in window):
                return [by_letter[letter] for letter in window]
    return None
