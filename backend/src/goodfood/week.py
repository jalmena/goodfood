"""The week: what the owner ate in the last seven days, and what it adds up to.

A compass, not an account. It looks at the meals goodfood knows of: the dishes marked as cooked, counted for
what the owner ate of them, and the meals eaten away from the pantry that the owner wrote down. From those it
reads a few things against a yardstick that is named each time, with how firm it is: an official
recommendation, an estimate, or something still argued about. It gives no figure per dish and no daily total,
because it does not see everything anybody eats.

Nothing here is stored but the meals written down by hand. The rest is worked out from the log.

The same reading says what the week asks of the next dishes, which is how the compass weighs on the menu and
on the shopping list without anybody having to look at it.
"""

import uuid
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import date, datetime, time, timedelta, tzinfo
from typing import Literal

from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from goodfood import events, verdicts, words
from goodfood.catalogue import Catalogue, Food, fold
from goodfood.db.models import Eaten, Event
from goodfood.diners import Diner, Goal
from goodfood.ids import uuid7
from goodfood.plates import Plate, Plates
from goodfood.recipes import Library, Version, in_its_unit

#: The days the compass looks back over, today among them.
DAYS = 7
#: Grams of protein a meal should reach: the low end of what is advised per meal for somebody who trains.
ENOUGH_PROTEIN = 20.0
#: Servings a week the guidelines ask for, or stop at.
LEGUMES_A_WEEK = 4
FISH_A_WEEK = 3
MEAT_AT_MOST = 3
#: Different plants a week, from the study that made the number known.
PLANTS_A_WEEK = 30
#: Meals the week has to have seen before it says what it is short of: from fewer it cannot tell.
SEEN_ENOUGH = 3
#: Main meals in a week: what says whether the meals seen are on their way to a weekly yardstick.
MEALS_A_WEEK = 14
#: What a dish gains for bringing something the week asks for, and what it loses for more of what the week has
#: had its fill of. A nudge among dishes that are otherwise alike, never a reason to send anybody shopping.
PULL = 0.5
PUSH = 1.0

#: Grams of a food a meal needs to hold to count as a serving of its kind. Half a serving counts: a compass
#: that asked for the full 150 g of vegetables would say no to most honest plates.
LEGUMES_FROM = 60.0
FISH_FROM = 50.0
MEAT_FROM = 40.0
PROCESSED_FROM = 15.0
VEGETABLES_FROM = 75.0
FRUIT_FROM = 80.0
#: Dry pulses weigh about two and a half times less than cooked ones. They are told apart by their protein.
DRY_PULSE_FROM = 15.0
DRY_TO_COOKED = 2.5
#: Fish the guidelines call oily.
OILY = frozenset({"salmon", "canned-sardines", "canned-tuna"})
#: Vegetables in the catalogue's sense that the guidelines count as something else, and fruit used as seasoning.
STARCHY = frozenset({"potato"})
SOUR = frozenset({"lemon", "lime"})
#: The groups whose foods are plants, for counting how many different ones a week holds.
PLANT_GROUPS = frozenset({"vegetable", "fruit", "legume", "grain", "bread", "nut", "herb"})
#: The same plant in another shape counts once.
SAME_PLANT = {
    "macaroni": "wheat",
    "fusilli": "wheat",
    "spaghetti": "wheat",
    "soup-noodles": "wheat",
    "pasta": "wheat",
    "flour": "wheat",
    "couscous": "wheat",
    "bread": "wheat",
    "sliced-bread": "wheat",
    "hot-dog-bun": "wheat",
    "wheat-tortilla": "wheat",
    "ravioli": "wheat",
    "tortellini": "wheat",
    "round-rice": "rice",
    "basmati-rice": "rice",
    "rice-noodles": "rice",
    "corn-tortilla": "maize",
    "dried-chickpeas": "chickpeas",
    "dried-lentils": "cooked-lentils",
    "dried-beans": "white-beans",
    "crushed-tomato": "tomato",
    "fried-tomato": "tomato",
    "frozen-peas": "peas",
}

#: What counts as a serving of meat.
MEATS = frozenset({"poultry", "red-meat", "processed-meat"})

Standing = Literal["established", "estimated", "disputed"]
Reading = Literal["protein", "legumes", "fish", "vegetables", "variety", "meat"]
#: What a goal can ask of every meal.
Each = Literal["protein", "vegetables"]


@dataclass(frozen=True)
class Facts:
    """What a meal holds, as far as the week cares."""

    #: Grams of protein, by estimate. Empty when nothing in the meal has a figure.
    protein: float | None
    #: What it counts as: legumes, fish, oily-fish, poultry, red-meat, processed-meat, vegetables, fruit.
    has: frozenset[str]
    plants: frozenset[str]


NOTHING_KNOWN = Facts(protein=None, has=frozenset(), plants=frozenset())


def _weight(food: Food, amount: float) -> float:
    """An amount of a food, in grams as it is bought."""
    return amount * food.piece if food.unit == "piece" and food.piece else amount


def facts_of(parts: Iterable[tuple[Food, float]], also: Iterable[str] = ()) -> Facts:
    """What a meal made of those foods holds. Each comes with its amount in its own unit, as it is bought."""
    protein, known = 0.0, False
    grams: dict[str, float] = {}
    plants: set[str] = set()
    for food, amount in parts:
        weight = _weight(food, amount)
        if food.protein_g is not None:
            protein += weight * food.edible * food.protein_g / 100
            known = True
        if food.group == "legume":
            dry = (food.protein_g or 0) >= DRY_PULSE_FROM
            grams["legumes"] = grams.get("legumes", 0) + weight * (DRY_TO_COOKED if dry else 1)
        elif food.group == "fish":
            grams["fish"] = grams.get("fish", 0) + weight
            if food.id in OILY:
                grams["oily-fish"] = grams.get("oily-fish", 0) + weight
        elif food.meat is not None:
            kind = {"poultry": "poultry", "red": "red-meat", "processed": "processed-meat"}[food.meat]
            grams[kind] = grams.get(kind, 0) + weight
        elif food.group == "vegetable" and food.id not in STARCHY:
            grams["vegetables"] = grams.get("vegetables", 0) + weight
        elif food.group == "fruit" and food.id not in SOUR:
            grams["fruit"] = grams.get("fruit", 0) + weight
        if food.group in PLANT_GROUPS and weight >= (3 if food.group == "herb" else 10):
            plants.add(SAME_PLANT.get(food.id, food.id))
    least = {
        "legumes": LEGUMES_FROM,
        "fish": FISH_FROM,
        "oily-fish": FISH_FROM,
        "poultry": MEAT_FROM,
        "red-meat": MEAT_FROM,
        "processed-meat": PROCESSED_FROM,
        "vegetables": VEGETABLES_FROM,
        "fruit": FRUIT_FROM,
    }
    has = {kind for kind, weight in grams.items() if weight >= least[kind]} | set(also)
    return Facts(protein=round(protein, 1) if known else None, has=frozenset(has), plants=frozenset(plants))


def of_plate(plate: Plate, catalogue: Catalogue, servings: float = 1.0) -> Facts:
    """What that many standard plates hold."""
    if plate.made_of:
        parts = [(catalogue[food], amount * servings) for food, amount in plate.made_of.items()]
        return facts_of(parts, also=plate.has)
    protein = (plate.grams or 0) * (plate.protein_g or 0) / 100 * servings
    plants = {SAME_PLANT.get(food, food) for food in plate.plants}
    return Facts(protein=round(protein, 1), has=frozenset(plate.has), plants=frozenset(plants))


def of_dish(version: Version, portions: float, serves: int, catalogue: Catalogue) -> Facts:
    """What that many portions of one of goodfood's own dishes hold. What is optional is taken as left out."""
    parts = []
    for ingredient in version.ingredients:
        food = catalogue[ingredient.food]
        amount = in_its_unit(ingredient, food)
        if amount is not None and not ingredient.optional:
            parts.append((food, amount * portions / serves))
    return facts_of(parts)


def _each(goal: Goal) -> Each:
    """What a goal asks of every meal, and so what the week looks at first."""
    return "protein" if goal in ("gain", "lose") else "vegetables"


@dataclass(frozen=True)
class Leaning:
    """What the week so far asks of the next dishes.

    It says what it is short of only once it has seen a few meals, and then only what those meals show: a
    home that writes down its dinners alone is not told it eats no fish because of lunches nobody mentioned.
    """

    #: What it has seen too little of, legumes or fish, with the servings it did see.
    short: Mapping[str, int] = field(default_factory=dict)
    #: Whether it has seen as much meat as the guidelines stop at.
    enough_meat: bool = False
    #: What the owner's goal asks of every meal.
    each: Each | None = None

    def brings(self, facts: Facts) -> list[str]:
        """What a meal holds of what the week is short of."""
        return [kind for kind in self.short if kind in facts.has]

    def pull(self, facts: Facts) -> float:
        """How much more, or less, a meal is worth for what the week and the owner's goal ask."""
        pull = PULL * len(self.brings(facts))
        if self.enough_meat and facts.has & MEATS:
            pull -= PUSH
        if self.each == "protein" and (facts.protein or 0) >= ENOUGH_PROTEIN:
            pull += PULL
        if self.each == "vegetables" and "vegetables" in facts.has:
            pull += PULL
        return pull


def lean(meals: Sequence[Facts], goal: Goal) -> Leaning:
    """What those meals, the ones goodfood knows the contents of, ask of the next dishes.

    A weekly yardstick is read at the pace of the meals seen. Four servings of legumes a week are four in
    fourteen main meals, so two in the seven dinners somebody wrote down are on their way, and none is not.
    """
    seen = len(meals)
    if seen < SEEN_ENOUGH:
        return Leaning(each=_each(goal))
    short = {}
    for kind, wanted in (("legumes", LEGUMES_A_WEEK), ("fish", FISH_A_WEEK)):
        count = sum(kind in meal.has for meal in meals)
        if count < wanted and count * MEALS_A_WEEK < wanted * seen:
            short[kind] = count
    meat = sum(bool(meal.has & MEATS) for meal in meals)
    return Leaning(short=short, enough_meat=meat >= MEAT_AT_MOST, each=_each(goal))


class Meal(BaseModel):
    """One meal the week knows of."""

    #: What to name to take it back, when it was written down by hand. Empty for a dish that was cooked.
    id: uuid.UUID | None = None
    #: The group of events to take back for a dish that was cooked: the cooking, and what it took from the pantry.
    group_id: uuid.UUID | None = None
    day: date
    name: str
    #: Eaten away from the pantry, or cooked by somebody else.
    outside: bool
    #: Whether goodfood knows what it held. A meal known only by its name is listed and counts for nothing.
    known: bool = True
    #: Grams of protein, by estimate. Empty when nothing is known of the meal but its name.
    protein: float | None = None
    has: list[str] = []
    #: What the owner said of a dish they cooked: again, fine or no. Nothing until they say, and for a meal
    #: eaten out.
    liking: str | None = None


class Gauge(BaseModel):
    """One thing the week reads, against its yardstick."""

    key: Reading
    title: str
    #: What the week holds, and what it is measured against: so many meals, or the guidelines' number.
    count: int
    of: int
    #: Whether the yardstick is a ceiling rather than something to reach.
    at_most: bool = False
    says: str
    #: Where the yardstick comes from, and how firm it is.
    basis: str
    standing: Standing
    #: The one the owner's goal looks at first.
    leads: bool = False
    #: One mark for each thing counted, from 0 to 1: how far a meal got, or a serving that is there. A mark
    #: at 0 is a meal that did not get there, or a serving still wanted. A ceiling has no marks: a row of
    #: them would look like something reached.
    marks: list[float] = []


class Week(BaseModel):
    day: date
    since: date
    #: The owner, whose week this is, and what they are after.
    owner_id: uuid.UUID
    goal: Goal
    says: str
    meals: list[Meal]
    gauges: list[Gauge]


class Found(BaseModel):
    """Something that can be written down as eaten: an everyday plate, or one of goodfood's own dishes."""

    kind: Literal["plate", "dish"]
    id: str
    name: str
    vegetarian: bool = False


@dataclass(frozen=True)
class _Seen:
    meal: Meal
    facts: Facts


def _cooked(log: Sequence[Event], library: Library, catalogue: Catalogue, zone: tzinfo, since: date) -> list[_Seen]:
    """The dishes cooked in the week, each counted for what the owner ate of it."""
    seen = []
    for event in log:
        day = event.at.astimezone(zone).date()
        recipe = library.get(event.recipe_id) if event.kind == "cooked" and event.recipe_id else None
        if recipe is None or day < since:
            continue
        detail: Mapping[str, object] = event.detail or {}
        version = recipe.version(bool(detail.get("vegetarian")))
        mine = detail.get("mine")
        portions = float(mine) if isinstance(mine, int | float) else (event.portions or recipe.serves)
        facts = of_dish(version, portions, recipe.serves, catalogue)
        seen.append(_Seen(_meal(None, day, version.name, False, facts, cooked=event.group_id), facts))
    return seen


def _meal(
    meal_id: uuid.UUID | None, day: date, name: str, outside: bool, facts: Facts, cooked: uuid.UUID | None = None
) -> Meal:
    return Meal(
        id=meal_id,
        group_id=cooked,
        day=day,
        name=name,
        outside=outside,
        known=facts is not NOTHING_KNOWN,
        protein=facts.protein,
        has=sorted(facts.has),
    )


def _written_down(
    db: Session, library: Library, plates: Plates, catalogue: Catalogue, zone: tzinfo, since: date
) -> list[_Seen]:
    """The meals the owner wrote down, eaten away from the pantry."""
    seen = []
    for row in db.scalars(select(Eaten).where(Eaten.removed_at.is_(None)).order_by(Eaten.at)).all():
        day = row.at.astimezone(zone).date()
        if day < since:
            continue
        plate = plates.get(row.plate) if row.plate else None
        recipe = library.get(row.recipe) if row.recipe else None
        if plate is not None:
            name, facts = plate.name, of_plate(plate, catalogue, row.servings)
        elif recipe is not None:
            version = recipe.version(row.vegetarian)
            name, facts = version.name, of_dish(version, row.servings, recipe.serves, catalogue)
        else:
            name, facts = row.text or "", NOTHING_KNOWN
        seen.append(_Seen(_meal(row.id, day, name, True, facts), facts))
    return seen


def _marks(count: int, of: int) -> list[float]:
    """A mark for each serving the yardstick speaks of, filled for those that are there."""
    return [1.0] * count + [0.0] * max(0, of - count)


def _gauges(seen: Sequence[_Seen], goal: Goal) -> list[Gauge]:
    known = [one for one in seen if one.facts is not NOTHING_KNOWN]
    with_protein = [one.facts.protein for one in known if one.facts.protein is not None]
    reached = sum(protein >= ENOUGH_PROTEIN for protein in with_protein)

    def having(kind: str) -> int:
        return sum(kind in one.facts.has for one in known)

    meat = sum(bool(one.facts.has & MEATS) for one in known)
    heavy = sum(bool(one.facts.has & {"red-meat", "processed-meat"}) for one in known)
    plants = len({plant for one in known for plant in one.facts.plants})
    protein_leads = _each(goal) == "protein"
    gauges = [
        Gauge(
            key="protein",
            title=words.PROTEIN,
            count=reached,
            of=len(with_protein),
            says=words.protein_week(reached, len(with_protein)),
            basis=words.PROTEIN_BASIS,
            standing="estimated",
            leads=protein_leads,
            marks=[min(1.0, round(protein / ENOUGH_PROTEIN, 2)) for protein in with_protein],
        ),
        Gauge(
            key="vegetables",
            title=words.VEGETABLES,
            count=having("vegetables"),
            of=len(known),
            says=words.vegetables_week(having("vegetables"), having("fruit"), len(known)),
            basis=words.VEGETABLES_BASIS,
            standing="established",
            leads=not protein_leads,
            marks=[1.0 if "vegetables" in one.facts.has else 0.0 for one in known],
        ),
        Gauge(
            key="legumes",
            title=words.LEGUMES,
            count=having("legumes"),
            of=LEGUMES_A_WEEK,
            says=words.legumes_week(having("legumes")),
            basis=words.LEGUMES_BASIS,
            standing="established",
            marks=_marks(having("legumes"), LEGUMES_A_WEEK),
        ),
        Gauge(
            key="fish",
            title=words.FISH,
            count=having("fish"),
            of=FISH_A_WEEK,
            says=words.fish_week(having("fish"), having("oily-fish")),
            basis=words.FISH_BASIS,
            standing="established",
            marks=_marks(having("fish"), FISH_A_WEEK),
        ),
        Gauge(
            key="meat",
            title=words.MEAT,
            count=meat,
            of=MEAT_AT_MOST,
            at_most=True,
            says=words.meat_week(meat, heavy, MEAT_AT_MOST),
            basis=words.MEAT_BASIS,
            standing="established",
        ),
        Gauge(
            key="variety",
            title=words.VARIETY,
            count=plants,
            of=PLANTS_A_WEEK,
            says=words.variety_week(plants),
            basis=words.VARIETY_BASIS,
            standing="disputed",
        ),
    ]
    return sorted(gauges, key=lambda gauge: not gauge.leads)


def _seen(
    db: Session, catalogue: Catalogue, library: Library, plates: Plates, zone: tzinfo, since: date
) -> list[_Seen]:
    """Every meal goodfood knows of from that day on, the newest first."""
    seen = _cooked(events.live(db), library, catalogue, zone, since)
    seen += _written_down(db, library, plates, catalogue, zone, since)
    seen.sort(key=lambda one: one.meal.day, reverse=True)
    return seen


def leaning(
    db: Session, catalogue: Catalogue, library: Library, plates: Plates, now: datetime, zone: tzinfo, owner: Diner
) -> Leaning:
    """What the last seven days ask of the next dishes, for the owner's goal."""
    since = now.astimezone(zone).date() - timedelta(days=DAYS - 1)
    seen = _seen(db, catalogue, library, plates, zone, since)
    return lean([one.facts for one in seen if one.facts is not NOTHING_KNOWN], owner.goal)


def look(
    db: Session, catalogue: Catalogue, library: Library, plates: Plates, now: datetime, zone: tzinfo, owner: Diner
) -> Week:
    """The week as it stands: the last seven days, today among them."""
    today = now.astimezone(zone).date()
    since = today - timedelta(days=DAYS - 1)
    seen = _seen(db, catalogue, library, plates, zone, since)
    # What was said of each dish is shown beside it, so the week is also where it can be said again.
    said = verdicts.heard(db, events.live(db))
    meals = [
        one.meal.model_copy(update={"liking": said[one.meal.group_id].liking})
        if one.meal.group_id in said
        else one.meal
        for one in seen
    ]
    return Week(
        day=today,
        since=since,
        owner_id=owner.id,
        goal=owner.goal,
        says=words.meals_seen(len(seen), sum(one.facts is NOTHING_KNOWN for one in seen)),
        meals=meals,
        gauges=_gauges(seen, owner.goal),
    )


def find(text: str, plates: Plates, library: Library, limit: int = 8) -> list[Found]:
    """What can be written down as eaten under that name: everyday plates first, then goodfood's own dishes."""
    wanted = fold(text)
    if not wanted:
        return []
    found = [Found(kind="plate", id=plate.id, name=plate.name) for plate in plates.search(text, limit)]
    for recipe in library:
        for version in recipe.versions():
            if wanted in fold(version.name):
                found.append(Found(kind="dish", id=recipe.id, name=version.name, vegetarian=version.vegetarian))
    return found[:limit]


def eat(
    db: Session,
    now: datetime,
    zone: tzinfo,
    *,
    plate: Plate | None = None,
    recipe_id: str | None = None,
    vegetarian: bool = False,
    text: str | None = None,
    days_ago: int = 0,
    servings: float = 1.0,
) -> Eaten:
    """Write down a meal eaten away from the pantry: a plate, one of goodfood's dishes, or just a name.

    It was eaten today, or so many days ago within the week. The pantry is not touched.
    """
    name = " ".join((text or "").split())
    if sum((plate is not None, recipe_id is not None, bool(name))) != 1:
        raise ValueError("a meal is a plate, a dish or a name: one of the three")
    if not 0 <= days_ago < DAYS:
        raise ValueError("a meal is written down within the week it was eaten in")
    day = now.astimezone(zone).date() - timedelta(days=days_ago)
    row = Eaten(
        id=uuid7(),
        at=now if days_ago == 0 else datetime.combine(day, time(12), tzinfo=zone),
        plate=plate.id if plate is not None else None,
        recipe=recipe_id,
        vegetarian=vegetarian,
        text=name or None,
        servings=servings,
        created_at=now,
    )
    db.add(row)
    db.flush()
    return row


def forget(db: Session, meal_id: uuid.UUID, now: datetime) -> None:
    """Take back a meal that was written down by mistake."""
    row = db.get(Eaten, meal_id)
    if row is None or row.removed_at is not None:
        raise LookupError("there is no such meal")
    row.removed_at = now
    db.flush()
