"""The menu: the dishes on offer for the coming days, built from what is at home.

Nothing here is stored either. The menu is worked out from the recipes and from what goodfood believes is at
home, every time it is asked for, so it readjusts as soon as anything changes.

How a dish earns its place, in short. It is weighed by how much of it is already at home, its main
ingredients counting for more than the rest. A dish that would use up something about to spoil goes to the
top. After that come what is in season and what the cook has not tried, and what was cooked in the last few
days steps back. A dish that brings what the week has seen too little of, or what the owner's goal asks of
every meal, is nudged up, and one more of what the week has had its fill of is nudged down. The menu never
fills up with one cuisine, and it always keeps dishes that can be made vegetarian with what is at home,
because the guest comes without notice.
"""

import uuid
from collections import Counter
from collections.abc import Collection, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import date
from typing import Literal

from pydantic import BaseModel

from goodfood import words
from goodfood.beliefs import Belief
from goodfood.catalogue import Catalogue, Food
from goodfood.diners import Diner, at_table, version_for
from goodfood.pantry import hurry
from goodfood.recipes import Ingredient, Library, Recipe, Version, diet_of, in_its_unit, needed
from goodfood.standins import StandIns, Taken, cover
from goodfood.verdicts import Liked
from goodfood.week import NOTHING_KNOWN, Facts, Leaning, of_dish

ReasonKind = Literal["good", "food", "plain"]

#: The most dishes a menu holds, and the fewest it shows when the pantry is known but short.
MOST = 6
FEWEST = 3
#: A dish this much at home, and lacking no more than this many things, is on the menu by right. Any other
#: only fills a menu that would be too short.
ENOUGH = 0.5
LACKING_AT_MOST = 2
#: From this much at home a dish counts as complete, and as worth hurrying for what it would use up.
COMPLETE = 0.999
NEARLY = 0.7
#: How much a main ingredient weighs against any other when saying how much of a dish is at home.
MAIN_WEIGHS = 3
#: Added to the weight of an ingredient that is not at home at all, to list it before those that only run short.
ABSENT = 10
#: Dishes of one family of cuisine the menu takes before looking elsewhere.
PER_FAMILY = 2
#: Dishes the menu always tries to keep that could be made vegetarian, for two, with what is at home.
GUEST_READY = 2
WITH_THE_GUEST = 2
#: A dish cooked this many days ago or fewer steps well back; up to the second figure, a little.
JUST_COOKED = (2, 6)
#: What a dish the owner said was worth repeating is lifted by: a little more than one never tried.
WORTH_REPEATING = 0.6
#: Main meals a day, and how many times one dish may count, when working out how many days the home holds.
MEALS_A_DAY = 2
REPEATS = 2
#: Food that keeps for this many days or fewer is fresh food.
FRESH_DAYS = 14


class Urgent(BaseModel):
    """What a dish would use up that will not wait."""

    #: The days it still keeps: none is today, one is tomorrow.
    days_left: int
    #: Said on its own, whatever else the dish has to say: "Las espinacas aguantan hasta mañana".
    says: str


class Dish(BaseModel):
    id: str
    name: str
    #: Minutes of hands-on work, and the whole time when it differs.
    hands_on_min: int
    total_min: int | None = None
    #: Why the dish is on the menu. "good" is about using up, balance or season; "food" about appetite.
    reason: str
    reason_kind: ReasonKind = "plain"
    #: How much of the dish is already at home, from 0 to 1.
    have: float = 1.0
    #: Whether it uses something that will spoil soon.
    soon: bool = False
    #: What that is and how long it keeps, when it does.
    urgent: Urgent | None = None
    #: Whether it is a dish without meat or fish, as written or in its vegetarian version.
    vegetarian: bool = False
    #: What is not at home, by name.
    missing: list[str] = []
    #: Whether it could be cooked vegetarian for two with what is at home, should the guest turn up.
    guest_ready: bool = False


class Ask(BaseModel):
    """A dish that was cooked and that the menu asks about, once: how was it?"""

    #: The cooking, which is what the answer is kept with.
    group_id: uuid.UUID
    dish_id: str
    #: As it was cooked: the name of its vegetarian version when that was the one.
    name: str


class Seat(BaseModel):
    """A guest who comes often, and whether they eat today."""

    id: uuid.UUID
    name: str
    eats: bool
    #: Here just for today: a guest added on the spot, who is listed because they eat and so starts at the table.
    today: bool = False


class Menu(BaseModel):
    day: date
    #: Days of good eating the home holds, and how they split.
    days: int
    fresh_days: int
    pantry_days: int
    #: The guests who come often, and who of them eats today.
    diners: list[Seat] = []
    #: The first of them by name and whether anybody eats with the owner: what the menu showed when a home
    #: had one guest. Kept for a page loaded before diners had profiles.
    guest: str = ""
    guest_eats: bool = False
    #: The meals each dish was weighed for (the owner's, and one for each guest who eats), and what they
    #: come to in the portions a recipe is written for.
    meals: int = 1
    portions: float = 1
    season: list[str]
    dishes: list[Dish]
    #: Kept for the screen built on the hand-written sample. The menu is no longer one.
    sample: bool = False
    #: Whether goodfood has been told anything about this kitchen. Until then there is nothing to build on.
    pantry_known: bool = True
    #: The dish cooked a while ago that nobody has said anything about, when it is worth one more question.
    ask: Ask | None = None
    #: The dishes this kitchen cannot cook, for want of something they need. A short menu may be its doing.
    left_out: int = 0


@dataclass
class Weighed:
    recipe: Recipe
    version: Version
    have: float
    lacking: list[Food]
    #: The ingredient at home that will spoil first, when it is worth hurrying for.
    urgent: tuple[Food, Belief] | None
    seasonal: Food | None
    #: Whether its vegetarian version could be cooked for two with what is at home, should the guest turn up.
    guest_ready: bool
    #: Whether one of its main ingredients is not at home at all. Cauliflower with tahini is not on offer
    #: without the cauliflower, however much tahini there is.
    lacks_a_main: bool = False
    score: float = 0.0
    #: What it would be cooked with instead of what it asks for: the food asked for, and what stands in for it.
    stood_in: list[tuple[Food, Taken]] = field(default_factory=list)
    #: What one meal of the owner's holds of it, which is what the week is read in.
    holds: Facts = NOTHING_KNOWN
    #: What to say of it when it is the dish that brings something the week is short of.
    balance: str | None = None

    @property
    def soon(self) -> bool:
        return self.urgent is not None and self.have >= NEARLY


def counted(version: Version, catalogue: Catalogue) -> list[tuple[Ingredient, Food]]:
    """The ingredients a dish is "at home" by: measured, not optional, not seasoning and not a staple."""
    found = []
    for ingredient in version.ingredients:
        food = catalogue[ingredient.food]
        measured = ingredient.amount is not None and not ingredient.optional and ingredient.role != "seasoning"
        if measured and not food.staple:
            found.append((ingredient, food))
    return found


@dataclass
class _Home:
    """How much of a dish is at home, what it lacks and which food at home it would use."""

    have: float
    lacking: list[Food]
    there: list[tuple[Food, Belief]]
    #: Whether one of its main ingredients is missing altogether.
    lacks_a_main: bool
    stood_in: list[tuple[Food, Taken]]


def _at_home(
    version: Version,
    serves: int,
    portions: float,
    catalogue: Catalogue,
    beliefs: Mapping[str, Belief],
    stand_ins: StandIns | None = None,
    avoid: Collection[str] = (),
) -> _Home:
    """How much of a dish is at home for that many portions.

    An ingredient is at home when the food itself is, or when something that can stand in for it in this
    recipe is. What the dish uses as an ingredient in its own right does not also stand in for another, and
    nothing that those who eat it avoid stands in for anything.
    """
    amounts = {food_id: belief.amount for food_id, belief in beliefs.items()}
    spoken_for = needed(version, portions, serves, catalogue)
    weight = covered = 0.0
    lacking: list[tuple[int, Food]] = []
    there: list[tuple[Food, Belief]] = []
    stood_in: list[tuple[Food, Taken]] = []
    for ingredient, food in counted(version, catalogue):
        wanted = (in_its_unit(ingredient, food) or 0) * portions / serves
        found = cover(ingredient, food, wanted, catalogue, amounts, stand_ins, spoken_for, avoid)
        weighs = MAIN_WEIGHS if ingredient.role == "main" else 1
        weight += weighs
        covered += weighs * found.share
        if not found.whole:
            lacking.append((weighs if found.share > 0 else weighs + ABSENT, food))
        if found.own > 0 and food.id in beliefs:
            there.append((food, beliefs[food.id]))
        for taken in found.taken:
            stood_in.append((food, taken))
            if taken.food.id in beliefs:
                there.append((taken.food, beliefs[taken.food.id]))
    have = covered / weight if weight else 1.0
    lacks_a_main = any(weighs >= ABSENT + MAIN_WEIGHS for weighs, _ in lacking)
    missing = [food for _, food in sorted(lacking, key=lambda pair: -pair[0])]
    return _Home(have, missing, there, lacks_a_main, stood_in)


def _grams(ingredient: Ingredient, food: Food) -> float:
    """Roughly how much of a dish an ingredient is, to tell the spinach from the squeeze of lemon."""
    return (ingredient.amount or 0) * (food.piece or 1 if ingredient.unit == "piece" else 1)


def weigh(
    recipe: Recipe,
    vegetarian: bool,
    portions: float,
    catalogue: Catalogue,
    beliefs: Mapping[str, Belief],
    month: int,
    *,
    stand_ins: StandIns | None = None,
    avoid: Collection[str] = (),
    if_guests: tuple[bool, float, Collection[str]] | None = None,
) -> Weighed:
    """Weigh a dish for that many portions, in the version asked for.

    `avoid` is what those who eat it cannot or will not eat. `if_guests` describes the table should every
    guest turn up: the version all of them can eat, the portions it would take and what they avoid. A dish
    that could be cooked for that table with what is at home is ready for the guests.
    """
    version = recipe.version(vegetarian)
    home = _at_home(version, recipe.serves, portions, catalogue, beliefs, stand_ins, avoid)
    hurried = [(food, belief) for food, belief in home.there if hurry(food, belief)]
    urgent = min(hurried, key=lambda pair: pair[1].days_left or 0) if hurried else None
    in_season = [pair for pair in counted(version, catalogue) if pair[1].in_season(month)]
    seasonal = max(in_season, key=lambda pair: (pair[0].role == "main", _grams(*pair)))[1] if in_season else None
    guest_ready = False
    if if_guests is not None:
        theirs, many, they_avoid = if_guests
        with_them = _at_home(recipe.version(theirs), recipe.serves, many, catalogue, beliefs, stand_ins, they_avoid)
        guest_ready = with_them.have >= COMPLETE
    return Weighed(
        recipe,
        version,
        home.have,
        home.lacking,
        urgent,
        seasonal,
        guest_ready,
        home.lacks_a_main,
        stood_in=home.stood_in,
    )


def _score(weighed: Weighed, cooked: Mapping[str, date], today: date) -> float:
    score = weighed.have * 3
    if weighed.soon and weighed.urgent is not None:
        score += 2 + max(0, 3 - (weighed.urgent[1].days_left or 0)) * 0.5
    if weighed.seasonal is not None:
        score += 0.5
    last = cooked.get(weighed.recipe.id)
    if last is None:
        score += 0.4
    else:
        ago = (today - last).days
        score -= 3 if ago <= JUST_COOKED[0] else 1 if ago <= JUST_COOKED[1] else 0
    return score


def _changed(weighed: Weighed) -> list[tuple[Food, Taken]]:
    """What changes a dish a little and is worth saying. One pasta shape for another is not."""
    return [(wanted, taken) for wanted, taken in weighed.stood_in if taken.stand_in.grade == "close"]


def _say_what_the_week_lacks(chosen: Sequence[Weighed], leaning: Leaning) -> None:
    """Give one dish the word for each thing the week is short of.

    It is the first dish that brings it and has nothing more pressing to say. A menu on which every dish of
    pulses said the same thing would stop being read.
    """
    said: set[str] = set()
    for one in chosen:
        if one.soon or one.have < COMPLETE or _changed(one):
            continue
        for kind in leaning.brings(one.holds):
            if kind not in said:
                one.balance = words.short_of(kind, leaning.short[kind])
                said.add(kind)
                break


def _dish(
    weighed: Weighed,
    catalogue: Catalogue,
    cooked: Mapping[str, date],
    today: date,
    guest: str | None,
    liked: Liked | None = None,
) -> Dish:
    """The dish as the menu shows it.

    `guest` is a guest who does not eat meat or fish, if the home has one. `liked` is what the owner said of
    the dish the last time, if they said.
    """
    recipe, version = weighed.recipe, weighed.version
    kind: ReasonKind = "plain"
    changed = _changed(weighed)
    changes = len({taken.food.id for _, taken in changed})
    urgent: Urgent | None = None
    if weighed.soon and weighed.urgent is not None:
        food, belief = weighed.urgent
        keeps = words.keeps_until(food, belief.until or today, today)
        urgent = Urgent(days_left=belief.days_left or 0, says=keeps)
        # What came home today is said as that, which is the better news of the two.
        reason = words.from_today(food) if belief.since == today else keeps
        reason, kind = words.with_changes(reason, changes), "good"
    elif weighed.have < COMPLETE:
        reason = words.with_changes(words.missing(weighed.lacking), changes)
    elif changed:
        # It can be cooked, and not quite as written: that is said before anything nicer about it.
        wanted, taken = changed[0]
        reason = words.instead_of(taken.food, wanted, more=changes - 1)
    elif weighed.balance is not None:
        reason, kind = weighed.balance, "good"
    elif weighed.seasonal is not None:
        reason, kind = words.in_season(weighed.seasonal), "good"
    elif recipe.id not in cooked:
        reason, kind = words.NEW, "food"
    elif liked is not None and liked.liking == "again":
        reason, kind = words.LIKED, "food"
    elif recipe.vegetarian is not None and not version.vegetarian and guest:
        swapped = [into.food for swap in recipe.vegetarian.swaps for into in swap.into if into.role == "main"]
        reason = words.if_the_guest_comes(catalogue[swapped[0]], guest) if swapped else words.KNOWN
    else:
        reason = words.KNOWN
    return Dish(
        id=recipe.id,
        name=version.name,
        hands_on_min=version.hands_on,
        total_min=version.total if version.total != version.hands_on else None,
        reason=reason,
        reason_kind=kind,
        have=round(weighed.have, 2),
        soon=weighed.soon,
        urgent=urgent,
        vegetarian=diet_of(version, catalogue) in ("vegan", "vegetarian"),
        missing=[food.name for food in weighed.lacking],
        guest_ready=weighed.guest_ready,
    )


def mains(version: Version) -> set[str]:
    """The foods a dish is built on."""
    return {ingredient.food for ingredient in version.ingredients if ingredient.role == "main"}


def _readiness(one: Weighed) -> int:
    """How ready a dish is: it would use up food about to spoil, it only needs cooking, or it lacks something."""
    return 0 if one.soon else 1 if one.have >= COMPLETE else 2


def _pick(worthy: list[Weighed], everything: list[Weighed]) -> list[Weighed]:
    """The best dishes that are also varied, with dishes for a vegetarian guest always among them.

    `worthy` are the dishes that earn a place; `everything` is every dish, best first. One dish is taken at a
    time. What would use up food about to spoil goes before what can be cooked whole, and that before what
    lacks something: a dish that only needs cooking is not passed over for one that needs a trip to the shop.
    Among those, the menu takes a couple of each cuisine before it looks further, and a dish built on
    something else before another one on the same chickpeas; the better dish settles what is left.

    When too few of the picked ones could feed the guest, the best that could are added: the menu grows
    before it hides a dish that would use up food about to spoil.
    """
    picked: list[Weighed] = []
    families: Counter[str | None] = Counter()
    built_on: Counter[str] = Counter()

    def turn(one: Weighed) -> tuple[int, bool, int, float, str]:
        crowded = families[one.recipe.family] >= PER_FAMILY
        repeated = sum(built_on[food] > 0 for food in mains(one.version))
        return _readiness(one), crowded, repeated, -one.score, one.recipe.id

    left = list(worthy)
    while left and len(picked) < MOST:
        best = min(left, key=turn)
        left.remove(best)
        picked.append(best)
        families[best.recipe.family] += 1
        built_on.update(mains(best.version))
    for weighed in everything:
        if sum(one.guest_ready for one in picked) >= GUEST_READY:
            break
        if weighed.guest_ready and weighed not in picked:
            picked.append(weighed)
    return picked


def fresh_food(food: Food, belief: Belief) -> bool:
    """Whether it is fresh food: it keeps for a couple of weeks at most and is not in the freezer."""
    return belief.place != "freezer" and food.keeps is not None and food.keeps <= FRESH_DAYS


def _takes(
    recipe: Recipe,
    vegetarian: bool,
    meal: float,
    catalogue: Catalogue,
    stock: Mapping[str, float],
    stand_ins: StandIns | None,
    avoid: Collection[str],
) -> dict[str, float]:
    """What one meal of a dish takes from the stock, stand-ins included. Nothing, if it cannot be made whole."""
    version = recipe.version(vegetarian)
    spoken_for = needed(version, meal, recipe.serves, catalogue)
    takes: dict[str, float] = {}
    for ingredient, food in counted(version, catalogue):
        wanted = (in_its_unit(ingredient, food) or 0) * meal / recipe.serves
        found = cover(ingredient, food, wanted, catalogue, stock, stand_ins, spoken_for, avoid)
        if not found.whole:
            return {}
        if found.own > 0:
            takes[food.id] = takes.get(food.id, 0) + wanted * found.own
        for taken in found.taken:
            takes[taken.food.id] = takes.get(taken.food.id, 0) + (taken.amount or 0)
    return takes


def autonomy(
    dishes: Sequence[Recipe],
    catalogue: Catalogue,
    beliefs: Mapping[str, Belief],
    stand_ins: StandIns | None = None,
    *,
    meal: float = 1.0,
    vegetarian: Collection[str] = (),
    avoid: Collection[str] = (),
) -> tuple[int, int, int]:
    """How many days of meals the home holds: in all, counting on fresh food, and from the pantry and freezer.

    Meals are cooked one at a time from what is believed to be there, what spoils first going first, until
    nothing more can be made. No dish counts more than a couple of times, so a sack of lentils is not a
    fortnight of good eating.

    `meal` is what one meal of the owner's comes to in the portions a recipe is written for. `vegetarian`
    names the dishes the owner eats in their vegetarian version, and `avoid` is what the owner does not eat.
    """
    stock = {food_id: belief.amount for food_id, belief in beliefs.items() if belief.amount > 0}
    times: Counter[str] = Counter()
    fresh = pantry = 0
    while fresh + pantry < MEALS_A_DAY * 14:
        possible = []
        for recipe in dishes:
            again = times[recipe.id] < REPEATS
            takes = _takes(recipe, recipe.id in vegetarian, meal, catalogue, stock, stand_ins, avoid) if again else {}
            if takes:
                used = [(catalogue[food_id], beliefs[food_id]) for food_id in takes if food_id in beliefs]
                last_days = [belief.days_left for _, belief in used if belief.days_left is not None]
                is_fresh = any(fresh_food(*pair) for pair in used)
                possible.append((min(last_days, default=10_000), recipe, takes, is_fresh))
        if not possible:
            break
        _, recipe, takes, is_fresh = min(possible, key=lambda option: (option[0], option[1].id))
        for food_id, amount in takes.items():
            stock[food_id] -= amount
        times[recipe.id] += 1
        fresh, pantry = fresh + is_fresh, pantry + (not is_fresh)
    days = (fresh + pantry) // MEALS_A_DAY
    fresh_days = min(days, round(fresh / MEALS_A_DAY))
    return days, fresh_days, days - fresh_days


def days_for(
    owner: Diner,
    dishes: Sequence[Recipe],
    catalogue: Catalogue,
    beliefs: Mapping[str, Belief],
    stand_ins: StandIns | None = None,
) -> tuple[int, int, int]:
    """The days of menu the home holds for its owner: what they can eat, cooked at their own size of meal."""
    avoid = at_table([owner], ()).avoid(catalogue)
    theirs = {recipe.id: flag for recipe in dishes if (flag := version_for(recipe, avoid)) is not None}
    return autonomy(
        [recipe for recipe in dishes if recipe.id in theirs],
        catalogue,
        beliefs,
        stand_ins,
        meal=owner.appetite,
        vegetarian=[recipe_id for recipe_id, flag in theirs.items() if flag],
        avoid=avoid,
    )


def compose(
    *,
    library: Library,
    catalogue: Catalogue,
    beliefs: Mapping[str, Belief],
    today: date,
    diners: Sequence[Diner],
    eating: Collection[uuid.UUID] = (),
    meals: int = 1,
    kitchen: frozenset[str] | None = None,
    cooked: Mapping[str, date] | None = None,
    stand_ins: StandIns | None = None,
    leaning: Leaning | None = None,
    liked: Mapping[str, Liked] | None = None,
    ask: Ask | None = None,
) -> Menu:
    """The menu for today.

    `diners` is everybody who eats at this home, the owner among them, and `eating` names the guests who eat
    today. Every dish comes in the version the whole table can eat, without what anybody at it avoids, and is
    weighed for what the table eats: `meals` of the owner's, and one for each guest. A dish nobody at the
    table could eat is left out.

    `kitchen` is the equipment the home has; a dish that needs anything else is left out. `cooked` is the last
    day each recipe was made. `stand_ins` is what can take the place of a food a recipe asks for. `leaning` is
    what the week so far asks of the next dishes, which weighs a little on every one of them.

    `liked` is what the owner said of each dish the last time they cooked it: one worth repeating is lifted a
    little and says so, and one that did not convince is left out until it has rested. `ask` is the dish the
    menu asks about, which it only carries to the screen.
    """
    cooked, liked = cooked or {}, liked or {}
    table, everybody = at_table(diners, eating), at_table(diners)
    avoid, they_avoid = table.avoid(catalogue), everybody.avoid(catalogue)
    served = table.portions(table.seats(meals))
    with_everybody = everybody.portions(everybody.seats(meals))
    mains = [
        recipe
        for recipe in library
        if recipe.meal == "main"
        and (kitchen is None or set(recipe.needs) <= kitchen)
        and not (recipe.id in liked and liked[recipe.id].rests(today))
    ]
    suited = {recipe.id: (recipe, version) for recipe in mains if (version := version_for(recipe, avoid)) is not None}
    pantry_known = any(belief.standing != "assumed" for belief in beliefs.values())
    weighed = []
    for recipe, vegetarian in suited.values():
        theirs = version_for(recipe, they_avoid) if everybody.guests else None
        if_guests = (theirs, with_everybody, they_avoid) if theirs is not None else None
        weighed.append(
            weigh(
                recipe,
                vegetarian,
                served,
                catalogue,
                beliefs,
                today.month,
                stand_ins=stand_ins,
                avoid=avoid,
                if_guests=if_guests,
            )
        )
    for one in weighed:
        # What the owner would eat of it, at the size of their own meal: the week is read in those.
        one.holds = of_dish(one.version, table.owner.appetite, one.recipe.serves, catalogue)
        one.score = _score(one, cooked, today) + (leaning.pull(one.holds) if leaning is not None else 0)
        if one.recipe.id in liked and liked[one.recipe.id].liking == "again":
            one.score += WORTH_REPEATING
    ranked = sorted(weighed, key=lambda one: (-one.score, one.recipe.id))

    chosen: list[Weighed] = []
    if pantry_known:
        worthy = [
            one for one in ranked if one.have >= ENOUGH and len(one.lacking) <= LACKING_AT_MOST and not one.lacks_a_main
        ]
        nearest = [one for one in ranked if one not in worthy and one.have > 0]
        chosen = _pick(worthy + nearest[: max(0, FEWEST - len(worthy))], ranked)
    # As the menu is read: what will not wait, the soonest first; then what only needs cooking; last what
    # lacks something. Among its like the better dish goes first, so no nudge lifts a dish over one that is ready.
    chosen.sort(
        key=lambda one: (
            _readiness(one),
            (one.urgent[1].days_left or 0) if one.soon and one.urgent else 0,
            -one.score,
            one.recipe.id,
        )
    )

    if leaning is not None:
        _say_what_the_week_lacks(chosen, leaning)

    # The days the home holds are the owner's: what they can cook for themselves, at their own size of meal.
    days, fresh_days, pantry_days = days_for(at_table(diners, ()).owner, mains, catalogue, beliefs, stand_ins)
    seasonal = sorted(
        (food for food in catalogue if food.in_season(today.month)), key=lambda f: (len(f.season), f.name)
    )
    without_meat = next((guest.name for guest in everybody.guests if guest.diet in ("vegan", "vegetarian")), None)
    return Menu(
        day=today,
        days=days,
        fresh_days=fresh_days,
        pantry_days=pantry_days,
        diners=[
            Seat(id=guest.id, name=guest.name, eats=guest in table.guests, today=guest.only_on is not None)
            for guest in everybody.guests
        ],
        guest=everybody.guests[0].name if everybody.guests else "",
        guest_eats=bool(table.guests),
        meals=table.seats(meals),
        portions=served,
        season=[words.one_of(food) for food in seasonal[:4]],
        dishes=[_dish(one, catalogue, cooked, today, without_meat, liked.get(one.recipe.id)) for one in chosen],
        pantry_known=pantry_known,
        ask=ask,
        left_out=sum(
            recipe.meal == "main" and kitchen is not None and not set(recipe.needs) <= kitchen for recipe in library
        ),
    )
