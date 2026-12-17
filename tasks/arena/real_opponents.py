"""Read real opponents shown in Arena → Opponents and compare them with our team.

The game never shows an opponent's CP. What it does show is up to four defence
heroes per player with their level badges (1–60), so an opponent is judged by
the sum of those levels against the sum of our own team's levels, read on the
battle preparation screen. Gear is invisible: this picks a safer opponent, it
does not predict the battle.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from types import SimpleNamespace

import cv2

from module.ocr.ocr import Ocr
from tasks.arena.assets.assets_arena_real_opponents import OCR_ARENA_RATING, OCR_TEAM_CP


# Screen regions in the 1280×720 client. Text region includes the name and
# points columns.
TEXT_READ_AREA = (385, 170, 940, 540)
ROW_BANDS = ((170, 298), (298, 430), (430, 540))
FULL_TEAM_LEVEL_SUM = 4 * 60

# Portraits sit on a fixed grid. Each badge is read on its own, so a hero whose
# level cannot be read stays visible as a hero instead of vanishing from the sum.
SLOT_CENTERS_X = (616, 698, 780, 862)
ROW_CENTERS_Y = (230, 358, 486)
PORTRAIT_HALF_SIZE = 18
PORTRAIT_MIN_STD = 27  # empty slots measure below 20, portraits above 34
BADGE_OFFSET = (17, -35, 41, -15)
BADGE_OCR_SCALE = 3.0

# Our formation on the battle preparation screen.
TEAM_LEVEL_READ_AREA = (150, 80, 545, 450)
TEAM_LEVEL_OCR_SCALE = 2.0


@dataclass(frozen=True)
class RealOpponent:
    index: int
    name: str
    points: int | None
    levels: tuple[int, ...]
    win_chance: int


def _row_index(y: float) -> int | None:
    for index, (top, bottom) in enumerate(ROW_BANDS):
        if top <= y < bottom:
            return index
    return None


def estimate_win_chance(levels) -> int:
    """Return a 0–100 heuristic from visible hero levels (1–60)."""
    values = [int(level) for level in levels if 1 <= int(level) <= 60]
    if not values:
        return 0
    strength = sum(values) / FULL_TEAM_LEVEL_SUM
    return max(0, min(100, int(round(100.0 * (1.0 - strength)))))


def parse_real_opponents(text_results, slot_levels) -> tuple[RealOpponent, ...]:
    """Build the three opponent rows.

    Args:
        text_results: OCR results of names and points.
        slot_levels: per row, per portrait slot: None for an empty slot,
            otherwise the raw OCR text of that hero's level badge.

    A row with no heroes, a gap between heroes or any unreadable level gets
    empty `levels`, which makes it ineligible. An empty tuple means that no row
    at all could be read.
    """
    levels: dict[int, tuple[int, ...]] = {}
    for row in range(3):
        slots = list(slot_levels[row])
        while slots and slots[-1] is None:
            slots.pop()
        values = []
        for raw in slots:
            digits = re.sub(r"\D", "", raw or "")
            level = int(digits) if len(digits) in (1, 2) else 0
            if 60 < level < 70:
                # Level 60 is the cap; the badge border often reads as a 1.
                level = 60
            if not 1 <= level <= 60:
                values = []
                break
            values.append(level)
        levels[row] = tuple(values)
    if not any(levels.values()):
        return ()

    points: dict[int, int] = {}
    names: dict[int, tuple[str, float]] = {}
    for result in text_results:
        text = str(getattr(result, "ocr_text", "")).strip()
        if not text:
            continue
        left, top, right, bottom = result.box
        row = _row_index((top + bottom) / 2)
        if row is None:
            continue
        points_match = re.search(r"(\d[\d.,]*)\s*pts", text.lower())
        if points_match:
            digits = re.sub(r"\D", "", points_match.group(1))
            if digits and len(digits) <= 8:
                points[row] = int(digits)
            continue
        if (left + right) / 2 < 555 and len(text) >= 2:
            score = float(getattr(result, "score", 0.0) or 0.0)
            if row not in names or score > names[row][1]:
                names[row] = (text, score)

    opponents = []
    for row in range(3):
        hero_levels = levels[row]
        opponents.append(
            RealOpponent(
                index=row,
                name=names.get(row, (f"Opponent {row + 1}",))[0],
                points=points.get(row),
                levels=hero_levels,
                win_chance=estimate_win_chance(hero_levels),
            )
        )
    return tuple(opponents)


def read_slot_levels(image, lang: str = "en") -> tuple[tuple[str | None, ...], ...]:
    rows = []
    half = PORTRAIT_HALF_SIZE
    left, top, right, bottom = BADGE_OFFSET
    for y in ROW_CENTERS_Y:
        slots = []
        for x in SLOT_CENTERS_X:
            if image[y - half:y + half, x - half:x + half].std() < PORTRAIT_MIN_STD:
                slots.append(None)
                continue
            badge = cv2.resize(
                image[y + top:y + bottom, x + left:x + right],
                None,
                fx=BADGE_OCR_SCALE,
                fy=BADGE_OCR_SCALE,
                interpolation=cv2.INTER_CUBIC,
            )
            region = SimpleNamespace(
                area=(0, 0, badge.shape[1], badge.shape[0]), name="ArenaRealOpponentLevel"
            )
            slots.append(
                Ocr(region, lang=lang, name="ArenaRealOpponentLevel").ocr_single_line(
                    badge, direct_ocr=True
                )
            )
        rows.append(tuple(slots))
    return tuple(rows)


def read_real_opponents(image, lang: str = "en") -> tuple[RealOpponent, ...]:
    """OCR the real-opponent list from a 1280×720 RGB screenshot."""
    text_region = SimpleNamespace(area=TEXT_READ_AREA, name="ArenaRealOpponentText")
    text_results = Ocr(text_region, lang=lang, name="ArenaRealOpponentText").detect_and_ocr(
        image
    )
    return parse_real_opponents(text_results, read_slot_levels(image, lang=lang))


def read_team_levels(image, lang: str = "en") -> tuple[int, ...]:
    """Levels of our heroes on the battle preparation screen, empty if unreadable.

    A missed badge lowers our sum, which only makes the opponent check stricter.
    """
    left, top, right, bottom = TEAM_LEVEL_READ_AREA
    crop = cv2.resize(
        image[top:bottom, left:right],
        None,
        fx=TEAM_LEVEL_OCR_SCALE,
        fy=TEAM_LEVEL_OCR_SCALE,
        interpolation=cv2.INTER_CUBIC,
    )
    region = SimpleNamespace(area=(0, 0, crop.shape[1], crop.shape[0]), name="ArenaTeamLevels")
    levels = []
    for result in Ocr(region, lang=lang, name="ArenaTeamLevels").detect_and_ocr(
        crop, direct_ocr=True
    ):
        text = str(result.ocr_text).strip()
        if result.score < 0.5 or not re.fullmatch(r"\d{1,2}", text):
            continue
        if 1 <= int(text) <= 60:
            levels.append(int(text))
    return tuple(levels) if 1 <= len(levels) <= 4 else ()


def is_opponent_allowed(levels, max_percent: int, own_level_sum: int) -> bool:
    return bool(levels) and sum(levels) * 100 <= max_percent * own_level_sum


def choose_best_opponent(
    opponents: tuple[RealOpponent, ...],
    max_percent: int,
    own_level_sum: int = FULL_TEAM_LEVEL_SUM,
) -> RealOpponent | None:
    """Return the opponent with the lowest level sum among the allowed ones."""
    allowed = [
        opponent for opponent in opponents
        if is_opponent_allowed(opponent.levels, max_percent, own_level_sum)
    ]
    if not allowed:
        return None
    return min(allowed, key=lambda item: (sum(item.levels), len(item.levels), item.index))


def _first_integer(text: str) -> int | None:
    digits = re.sub(r"\D", "", text or "")
    if not digits or len(digits) > 9:
        return None
    return int(digits)


def parse_arena_rating(text: str) -> int | None:
    """Parse the current Arena rating from e.g. ``3,004/3,200``."""
    match = re.search(r"(\d[\d,.\s]*)\s*/\s*(\d[\d,.\s]*)", text or "")
    if not match:
        return None
    value = _first_integer(match.group(1))
    if value is None:
        return None
    return value


def read_arena_rating(image, lang: str = "en") -> int | None:
    """Read the left-panel Arena rating shown on the Opponents list."""
    text = Ocr(OCR_ARENA_RATING, lang=lang, name="ArenaRating").ocr_single_line(image)
    return parse_arena_rating(text)


def read_team_cp(image, lang: str = "en") -> int | None:
    """Read our selected team's CP from the battle preparation screen."""
    text = Ocr(OCR_TEAM_CP, lang=lang, name="ArenaTeamCP").ocr_single_line(image)
    return _first_integer(text)


def infer_arena_outcome(
    rating_before: int | None, rating_after: int | None
) -> str:
    """Infer win/loss from the rating change caused by a completed Arena fight."""
    if rating_before is None or rating_after is None:
        return "unknown"
    if rating_after > rating_before:
        return "win"
    if rating_after < rating_before:
        return "loss"
    return "unknown"
