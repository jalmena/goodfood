"""The shopping list: what to bring home so that the coming days of menu work.

Most of the list is worked out and not stored. goodfood looks at how many days of menu the home holds, picks
the dishes worth shopping for, and lists what they lack in the sizes food is sold in, each line under the
shop it comes from. To that it adds what the household usually has and is running out of, something that
keeps for a vegetarian guest nobody expected, and whatever the owner wrote down.

Three things are the owner's word and are kept: the lines they added, the proposals they turned down, and
what they ticked while shopping, which is a purchase in the event log like any other.
"""

import math
import uuid
from collections import Counter
from collections.abc import Collection, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta, tzinfo
from typing import Literal

from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from goodfood import events, pantry, verdicts, words
from goodfood.beliefs import LOW_UP_TO, Belief, derive
from goodfood.catalogue import Catalogue, Food, alphabetical
from goodfood.db.models import Event, ShoppingItem, ShoppingRefusal
from goodfood.diners import Diner, at_table, version_for
from goodfood.ids import uuid7
from goodfood.menu import (
    COMPLETE,
    FRESH_DAYS,
    JUST_COOKED,
    MEALS_A_DAY,
    MOST,
    PER_FAMILY,
    Weighed,
    days_for,
    mains,
    weigh,
)
from goodfood.recipes import Library, Recipe, in_its_unit, needed
from goodfood.standins import StandIns, cover
from goodfood.week import Leaning, of_dish

#: Days of menu a trip is made for, unless the household says otherwise.
HORIZON = 7
#: The share of those days that should count on fresh food. More would spoil before it is cooked.
FRESH_SHARE = 0.55
#: With this many days of menu or fewer, a trip is worth making.
RUNNING_LOW = 2
#: A dish turned down is not proposed again for this many days.
TURNED_DOWN_DAYS = 14
#: Packs of ready, long-life vegetarian protein the home keeps for a guest nobody expected.
FOR_THE_GUEST = 2
#: Food that keeps at least this long, in days, is a jar or a tin: ready whenever it is wanted.
KEEPS_FOR_YEARS = 1000
#: Fruit, vegetables and herbs that keep for no longer than this are sold loose, at the greengrocer.
LOOSE_KEEPS = 90
PRODUCE = ("vegetable", "fruit", "herb")
#: Fresh food of these kinds comes home for a dish, not out of habit, so running out of it is not a reason to buy.
FOR_A_DISH = ("vegetable", "herb", "meat", "fish")

Shop = Literal["greengrocer", "supermarket", "other"]
#: Why a line is on the list: a dish asks for it, the household is running out, the guest, or the owner said so.
Why = Literal["dish", "restock", "guest", "own"]
SHOPS: tuple[Shop, ...] = ("greengrocer", "supermarket", "other")


class Line(BaseModel):
    #: What tells this line from the others: the food's id, or the id of the owner's own line when it is no food.
    key: str
    food: Food | None = None
    name: str
    #: How much to bring, in the food's own unit, and as the list says it: "3 latas", "800 g".
    amount: float | None = None
    reads: str = ""
    shop: Shop
    why: Why
    #: Said under the name when it is not a dish that asks for it: "Queda poco".
    reason: str = ""
    #: The dishes that ask for it, by name.
    dishes: list[str] = []
    #: Ticked today: it is at home, and it stays on the list for the rest of the day.
    bought: bool = False
    #: The owner's own line, when it is one: what to name to take it off the list.
    item_id: uuid.UUID | None = None


class Planned(BaseModel):
    """A dish the list is made for."""

    id: str
    name: str
    #: Minutes of hands-on work, and how much of the dish is already at home, from 0 to 1: what a row of the
    #: menu shows of a dish.
    hands_on_min: int
    have: float
    #: What it lacks, by name, and as a sentence: "Faltan salmón y espinacas".
    lacks: list[str]
    says: str


class ShoppingList(BaseModel):
    day: date
    #: Days of menu the home holds now, and how many it would hold with the list bought.
    days: int
    fresh_days: int
    days_after: int
    #: Whether a trip is worth making now, and what goodfood says about it: in full, and in the two words the
    #: menu has room for, which are empty when no trip is due.
    worth: bool
    says: str
    call: str = ""
    dishes: list[Planned]
    lines: list[Line]
    #: Whether goodfood has been told anything about this kitchen. Until then it has nothing to make a list from.
    pantry_known: bool


def fresh_days_wanted(horizon: int) -> int:
    """How many of the days a trip is made for should count on fresh food: about half, and never fewer than two."""
    return max(2, round(horizon * FRESH_SHARE))


def shop_of(food: Food) -> Shop:
    """Fruit, vegetables and herbs that are neither tinned nor frozen come from the greengrocer."""
    usual = food.usual or food.place
    loose = food.group in PRODUCE and usual != "freezer" and (food.keeps is None or food.keeps <= LOOSE_KEEPS)
    return "greengrocer" if loose else "supermarket"


def to_bring(food: Food, short: float) -> float:
    """How much to bring to cover what is short, in the sizes it is sold in.

    A supermarket sells packs. A greengrocer sells by the piece and by weight, so loose food is rounded up to
    whole pieces, or to a weight that is easy to ask for.
    """
    if shop_of(food) == "supermarket":
        return max(1, math.ceil(short / food.pack - 0.01)) * food.pack
    if food.unit == "piece":
        return float(max(1, math.ceil(short - 0.01)))
    step = min(100.0, food.pack) if short <= 500 else 250.0
    return max(1, math.ceil(short / step - 0.01)) * step


@dataclass
class _Asked:
    """What the planned dishes still lack of one food, after what is at home and what can stand in for it."""

    food: Food
    short: float = 0.0
    dishes: list[str] = field(default_factory=list)


def _asked(
    planned: Sequence[Weighed],
    catalogue: Catalogue,
    beliefs: Mapping[str, Belief],
    stand_ins: StandIns | None,
    portions: float,
    avoid: Collection[str],
) -> dict[str, _Asked]:
    """What the planned dishes lack, food by food, each cooked for a day of the owner's meals.

    The dishes are cooked one after another from what is at home, so the same tin is not counted for two of
    them, and a food at home that can stand in for one a dish asks for is used before anything is bought.

    Seasoning counts here though it does not when weighing a dish: a menu can offer a curry without its
    garlic, and a shopping list that left the garlic out would be a poor list. What a dish takes without
    measuring it, a pinch or a spoonful, counts as nothing: having any of it is enough.
    """
    stock = {food_id: belief.amount for food_id, belief in beliefs.items()}
    asked: dict[str, _Asked] = {}
    for one in planned:
        scale = portions / one.recipe.serves
        spoken_for = needed(one.version, portions, one.recipe.serves, catalogue)
        for ingredient in one.version.ingredients:
            food = catalogue[ingredient.food]
            if ingredient.optional or food.staple:
                continue
            written = in_its_unit(ingredient, food)
            wanted = written * scale if written is not None else None
            found = cover(ingredient, food, wanted, catalogue, stock, stand_ins, spoken_for, avoid)
            stock[food.id] = max(0.0, stock.get(food.id, 0.0) - (wanted or 0) * found.own)
            for taken in found.taken:
                stock[taken.food.id] = max(0.0, stock.get(taken.food.id, 0.0) - (taken.amount or 0))
            if not found.whole:
                entry = asked.setdefault(food.id, _Asked(food))
                entry.short += (wanted or 0) * (1 - found.share)
                entry.dishes.append(one.version.name)
    return asked


def _brings_fresh(one: Weighed, catalogue: Catalogue) -> bool:
    """Whether a dish is cooked with fresh food, the kind that keeps a couple of weeks at most."""
    for ingredient in one.version.ingredients:
        food = catalogue[ingredient.food]
        counts = ingredient.amount is not None and not ingredient.optional and ingredient.role != "seasoning"
        if counts and food.keeps is not None and food.keeps <= FRESH_DAYS and (food.usual or food.place) != "freezer":
            return True
    return False


def _appeal(one: Weighed, cooked: Mapping[str, date], today: date) -> float:
    """How much a dish is worth shopping for.

    What is in season and what the cook has not tried pull it up, as on the menu. So does having most of it
    at home already: it asks for little and uses what is there. Every extra thing to buy pulls it down a little.
    """
    score = one.have * 1.5 - 0.15 * len(one.lacking)
    score += 1.0 if one.seasonal is not None else 0.0
    score += 0.5 if one.urgent is not None else 0.0
    last = cooked.get(one.recipe.id)
    if last is None:
        return score + 0.4
    ago = (today - last).days
    return score - (3 if ago <= JUST_COOKED[0] else 1 if ago <= JUST_COOKED[1] else 0)


def plan(
    dishes: Sequence[Recipe],
    catalogue: Catalogue,
    beliefs: Mapping[str, Belief],
    today: date,
    *,
    days: int,
    fresh_days: int,
    cooked: Mapping[str, date],
    turned_down: frozenset[str] = frozenset(),
    stand_ins: StandIns | None = None,
    horizon: int = HORIZON,
    portions: float = MEALS_A_DAY,
    vegetarian: Collection[str] = (),
    avoid: Collection[str] = (),
    more: int = 0,
    leaning: Leaning | None = None,
) -> list[Weighed]:
    """The dishes worth shopping for: as many as bring the menu up to what a trip is made for.

    Each one is a day of menu: it is bought for `portions`, which is a day of the owner's meals in the
    portions a recipe is written for. `vegetarian` names the dishes the owner eats in their vegetarian
    version, and `avoid` is what the owner does not eat. `more` asks for that many dishes beyond what the
    days alone call for. While the home is short of fresh
    days, dishes cooked with fresh food go first. After that the plan is varied the way the menu is: no more
    than a couple of one cuisine, and a dish built on something the home cannot already cook before another
    one on the same chickpeas. `leaning` is what the week so far asks of the next dishes: a trip is where a
    week short of fish gets its fish.
    """
    fresh = fresh_days_wanted(horizon)
    wanted = min(MOST, max(horizon - days, fresh - fresh_days, 0) + more)
    weighed = [
        weigh(
            recipe, recipe.id in vegetarian, portions, catalogue, beliefs, today.month, stand_ins=stand_ins, avoid=avoid
        )
        for recipe in dishes
    ]
    built_on: Counter[str] = Counter()
    for one in weighed:
        if one.have >= COMPLETE:
            built_on.update(mains(one.version))
    left = [one for one in weighed if one.have < COMPLETE and one.recipe.id not in turned_down]
    families: Counter[str | None] = Counter()
    fresh_wanted = max(0, fresh - fresh_days)
    picked: list[Weighed] = []
    # What the week asks weighs on a dish for what one meal of the owner's holds of it.
    pulls = {
        one.recipe.id: leaning.pull(of_dish(one.version, portions / MEALS_A_DAY, one.recipe.serves, catalogue))
        for one in left
        if leaning is not None
    }

    def turn(one: Weighed) -> tuple[bool, bool, int, float, str]:
        stale = fresh_wanted > 0 and not _brings_fresh(one, catalogue)
        crowded = families[one.recipe.family] >= PER_FAMILY
        repeated = sum(built_on[food] > 0 for food in mains(one.version))
        appeal = _appeal(one, cooked, today) + pulls.get(one.recipe.id, 0)
        return stale, crowded, repeated, -appeal, one.recipe.id

    while left and len(picked) < wanted:
        best = min(left, key=turn)
        left.remove(best)
        picked.append(best)
        families[best.recipe.family] += 1
        built_on.update(mains(best.version))
        fresh_wanted -= _brings_fresh(best, catalogue)
    return picked


def _ticked(log: Sequence[Event], today: date, zone: tzinfo) -> dict[str, tuple[float, uuid.UUID]]:
    """What was ticked on the list today: for each food, how much came home and the purchase to take back."""
    ticked: dict[str, tuple[float, uuid.UUID]] = {}
    for event in log:
        if event.kind != "acquired" or event.source != "list" or event.food_id is None:
            continue
        if event.at.astimezone(zone).date() == today:
            before = ticked.get(event.food_id, (0.0, event.group_id))
            ticked[event.food_id] = (before[0] + (event.amount or 0), before[1])
    return ticked


def _came_home_since(log: Sequence[Event], food_id: str, moment: datetime) -> bool:
    """Whether a food was bought or seen at home after that moment."""
    for event in log:
        if event.food_id != food_id or event.at <= moment:
            continue
        seen = event.kind == "observed" and ((event.amount or 0) > 0 or event.level in ("low", "some", "plenty"))
        if event.kind == "acquired" or seen:
            return True
    return False


def _refused(db: Session, log: Sequence[Event], now: datetime) -> tuple[frozenset[str], frozenset[str]]:
    """The foods and the dishes the owner does not want proposed.

    A food stays turned down until it comes home again: saying no to restocking a gift does not need saying
    twice. A dish is turned down for a couple of weeks, which is about how long not fancying something lasts.
    """
    rows = db.scalars(select(ShoppingRefusal).where(ShoppingRefusal.lifted_at.is_(None))).all()
    foods = {row.food_id for row in rows if row.food_id and not _came_home_since(log, row.food_id, row.refused_at)}
    since = now - timedelta(days=TURNED_DOWN_DAYS)
    dishes = {row.recipe_id for row in rows if row.recipe_id and row.refused_at >= since}
    return frozenset(foods), frozenset(dishes)


def _running_out(catalogue: Catalogue, beliefs: Mapping[str, Belief]) -> list[tuple[Food, str]]:
    """What the household has had and is now short of, with what to say about it.

    Fresh vegetables, herbs, meat and fish are left out: they come home for a dish, and the plan sees to them.
    """
    short = []
    for food_id, belief in beliefs.items():
        food = catalogue.get(food_id)
        if food is None or food.retired or belief.amount > food.pack * LOW_UP_TO:
            continue
        if food.group in FOR_A_DISH and food.keeps is not None and food.keeps <= FRESH_DAYS:
            continue
        gone = words.LAPSED if belief.lapsed is not None else words.RUN_OUT
        short.append((food, gone if belief.amount <= 0 else words.RUNNING_LOW))
    return short


def _for_the_guest(
    library: Library, catalogue: Catalogue, beliefs: Mapping[str, Belief], coming: Mapping[str, float]
) -> Food | None:
    """A jar of pulses to add when the home holds too little that a vegetarian guest could be fed from at once.

    `coming` is what the list already brings. The one proposed is the one most dishes can be made vegetarian with.
    """
    ready = [
        food
        for food in catalogue.offered()
        if food.protein and food.suits("vegetarian") and food.keeps is not None and food.keeps >= KEEPS_FOR_YEARS
    ]
    packs = sum(
        ((beliefs[food.id].amount if food.id in beliefs else 0) + coming.get(food.id, 0)) / food.pack for food in ready
    )
    if not ready or packs >= FOR_THE_GUEST - 0.01:
        return None
    used: Counter[str] = Counter()
    for recipe in library:
        used.update(ingredient.food for ingredient in recipe.version(vegetarian=True).ingredients)
    return max(ready, key=lambda food: (used[food.id], food.id))


def _after(beliefs: Mapping[str, Belief], lines: Sequence[Line], today: date) -> dict[str, Belief]:
    """What the home would hold with the list bought, to say how many days of menu the trip gives."""
    after = dict(beliefs)
    for line in lines:
        food = line.food
        if food is None or line.bought or line.amount is None:
            continue
        known = after.get(food.id)
        there = known.amount if known is not None else 0.0
        left = known.days_left if known is not None and there > 0 else food.keeps
        after[food.id] = Belief(
            food_id=food.id,
            amount=there + line.amount,
            level="some",
            confidence=0.9,
            place=food.place,
            until=today + timedelta(days=left) if left is not None else None,
            days_left=left,
            since=today,
            standing="told",
        )
    return after


def _line(food: Food, amount: float, why: Why, *, reason: str = "", dishes: Sequence[str] = ()) -> Line:
    return Line(
        key=food.id,
        food=food,
        name=food.name,
        amount=amount,
        reads=words.to_buy(food, amount),
        shop=shop_of(food),
        why=why,
        reason=reason,
        dishes=list(dict.fromkeys(dishes)),
    )


def look(
    db: Session,
    library: Library,
    catalogue: Catalogue,
    now: datetime,
    zone: tzinfo,
    *,
    diners: Sequence[Diner],
    kitchen: frozenset[str] | None = None,
    stand_ins: StandIns | None = None,
    horizon: int = HORIZON,
    leaning: Leaning | None = None,
) -> ShoppingList:
    """The shopping list as it stands now.

    It is made for the owner: the dishes they can eat, in a day of their own meals each. `diners` is everybody
    who eats at this home, and `horizon` is how many days of menu the household shops for. `leaning` is what
    the week so far asks of the next dishes.
    """
    today = now.astimezone(zone).date()
    log = events.live(db)
    beliefs = derive(log, catalogue, now, zone)
    cooked = {
        event.recipe_id: event.at.astimezone(zone).date() for event in log if event.kind == "cooked" and event.recipe_id
    }
    owner = at_table(diners, ()).owner
    avoid = at_table([owner], ()).avoid(catalogue)
    # Nobody is sent shopping for a dish that did not convince them, while it rests.
    said = verdicts.liked(log, verdicts.heard(db, log), zone)
    resting = {recipe_id for recipe_id, liked in said.items() if liked.rests(today)}
    every_dish = [
        recipe
        for recipe in library
        if recipe.meal == "main" and (kitchen is None or set(recipe.needs) <= kitchen) and recipe.id not in resting
    ]
    theirs = {recipe.id: flag for recipe in every_dish if (flag := version_for(recipe, avoid)) is not None}
    dishes = [recipe for recipe in every_dish if recipe.id in theirs]
    without_meat = [recipe_id for recipe_id, flag in theirs.items() if flag]
    a_day = MEALS_A_DAY * owner.appetite
    pantry_known = any(belief.standing != "assumed" for belief in beliefs.values())
    days, fresh_days, _ = days_for(owner, dishes, catalogue, beliefs, stand_ins)
    no_foods, no_dishes = _refused(db, log, now)

    def propose(planned: Sequence[Weighed]) -> dict[str, Line]:
        """What goodfood would put on the list for those dishes, with what is running out and the guest's jar."""
        lines: dict[str, Line] = {}
        for food_id, asked in _asked(planned, catalogue, beliefs, stand_ins, a_day, avoid).items():
            if food_id not in no_foods:
                lines[food_id] = _line(asked.food, to_bring(asked.food, asked.short), "dish", dishes=asked.dishes)
        for food, reason in _running_out(catalogue, beliefs):
            if food.id not in lines and food.id not in no_foods:
                lines[food.id] = _line(food, food.pack, "restock", reason=reason)
        # A jar is kept for a guest who eats no meat or fish, when the home has one: they come without notice.
        guest = next((one.name for one in diners if one.kind == "guest" and one.diet in ("vegan", "vegetarian")), None)
        coming = {line.key: line.amount or 0 for line in lines.values()}
        spare = _for_the_guest(library, catalogue, beliefs, coming) if guest else None
        if guest and spare is not None and spare.id not in lines and spare.id not in no_foods:
            lines[spare.id] = _line(spare, spare.pack, "guest", reason=words.for_the_guest(guest))
        return lines

    planned: list[Weighed] = []
    lines: dict[str, Line] = {}
    # The plan is made for the days the home is short of, and then checked against its own count: dishes
    # share what they are made of, so a dish more is added until the trip really gives the days it is for.
    for more in range(MOST + 1 if pantry_known else 0):
        longer = plan(
            dishes,
            catalogue,
            beliefs,
            today,
            days=days,
            fresh_days=fresh_days,
            cooked=cooked,
            turned_down=no_dishes,
            stand_ins=stand_ins,
            horizon=horizon,
            portions=a_day,
            vegetarian=without_meat,
            avoid=avoid,
            more=more,
            leaning=leaning,
        )
        if more and len(longer) == len(planned):
            break  # there is no other dish to add
        planned, lines = longer, propose(longer)
        if days_for(owner, dishes, catalogue, _after(beliefs, list(lines.values()), today), stand_ins)[0] >= horizon:
            break

    # What the owner wrote down goes on whatever goodfood thinks, and their word is the one that stands.
    for item in db.scalars(
        select(ShoppingItem).where(ShoppingItem.removed_at.is_(None)).order_by(ShoppingItem.added_at)
    ).all():
        done_today = item.bought_at is not None and item.bought_at.astimezone(zone).date() == today
        if item.bought_at is not None and not done_today:
            continue
        wanted = catalogue.get(item.food_id) if item.food_id else None
        if wanted is not None:
            proposed = lines.get(wanted.id)
            thought = proposed.amount or 0 if proposed is not None else 0
            bring = max(item.amount or 0, thought) or wanted.pack
            line = _line(wanted, bring, "own", dishes=proposed.dishes if proposed is not None else ())
            lines[wanted.id] = line.model_copy(update={"item_id": item.id})
        elif item.text:
            lines[f"own:{item.id}"] = Line(
                key=f"own:{item.id}", name=item.text, shop="other", why="own", bought=done_today, item_id=item.id
            )

    # What was ticked today stays in sight, as bought, until the day is over.
    for food_id, (amount, _) in _ticked(log, today, zone).items():
        home = catalogue.get(food_id)
        if home is None:
            continue
        before = lines.get(food_id)
        why: Why = before.why if before is not None else "dish"
        ticked = _line(home, amount or home.pack, why, dishes=before.dishes if before is not None else ())
        lines[food_id] = ticked.model_copy(update={"bought": True, "item_id": before.item_id if before else None})

    ordered = sorted(lines.values(), key=lambda line: (SHOPS.index(line.shop), alphabetical(line.name)))
    days_after = days_for(owner, dishes, catalogue, _after(beliefs, ordered, today), stand_ins)[0]
    worth = pantry_known and any(not line.bought for line in ordered) and (days <= RUNNING_LOW or fresh_days == 0)
    if days <= RUNNING_LOW:
        says, call = words.time_to_shop(days), words.TIME_TO_SHOP
    elif fresh_days == 0:
        says, call = words.nothing_fresh(days), words.TIME_FOR_THE_GREENGROCER
    else:
        says, call = words.no_hurry(days), ""
    if any(line.bought for line in ordered):  # a trip is under way: what matters now is what is left to get
        says = words.left_to_get(sum(not line.bought for line in ordered))
    return ShoppingList(
        day=today,
        days=days,
        fresh_days=fresh_days,
        days_after=max(days, days_after),
        worth=worth,
        says=says,
        call=call if worth else "",
        dishes=[
            Planned(
                id=one.recipe.id,
                name=one.version.name,
                hands_on_min=one.version.hands_on,
                have=round(one.have, 2),
                lacks=[food.name for food in one.lacking],
                says=words.lacks(one.lacking),
            )
            for one in planned
        ],
        lines=ordered,
        pantry_known=pantry_known,
    )


# What the owner says about the list.


def _open_item(db: Session, food: Food) -> ShoppingItem | None:
    """The owner's own line for a food, while it is still on the list."""
    return db.scalar(
        select(ShoppingItem)
        .where(ShoppingItem.food_id == food.id, ShoppingItem.removed_at.is_(None))
        .order_by(ShoppingItem.added_at.desc())
        .limit(1)
    )


def tick(db: Session, food: Food, now: datetime, zone: tzinfo, *, amount: float | None = None) -> uuid.UUID:
    """The owner ticked a food while shopping: it is at home. Ticking it twice in a day is ticking it once.

    A page that lost its connection in the shop sends its ticks again when it finds it, and a tin must not
    come home twice for that.
    """
    today = now.astimezone(zone).date()
    already = _ticked(events.live(db, food_id=food.id), today, zone).get(food.id)
    if already is not None:
        return already[1]
    group = pantry.bought(db, food, now, zone, amount=amount or food.pack, source="list")
    item = _open_item(db, food)
    if item is not None and item.bought_at is None:
        item.bought_at = now
        db.flush()
    return group


def untick(db: Session, food: Food, now: datetime, zone: tzinfo) -> bool:
    """Take a tick back: the purchase stops counting. Says whether there was one to take back."""
    today = now.astimezone(zone).date()
    ticked = _ticked(events.live(db, food_id=food.id), today, zone).get(food.id)
    if ticked is None:
        return False
    events.undo(db, ticked[1], source="list")
    item = _open_item(db, food)
    if item is not None and item.bought_at is not None:
        item.bought_at = None
        db.flush()
    return True


def add(
    db: Session,
    now: datetime,
    *,
    item_id: uuid.UUID | None = None,
    food: Food | None = None,
    text: str | None = None,
    amount: float | None = None,
) -> ShoppingItem:
    """Write a line on the list: a food of the catalogue, or anything else in words.

    The page names the line, so sending it again adds nothing. A food already on the owner's list is not added
    twice either, and adding one they had turned down takes the refusal back.
    """
    wording = " ".join((text or "").split())
    if (food is None) == (not wording):
        raise ValueError("a line is a food or some words, one of the two")
    if item_id is not None:
        known = db.get(ShoppingItem, item_id)
        if known is not None:
            return known
    if food is not None:
        waiting = _open_item(db, food)
        if waiting is not None and waiting.bought_at is None:
            return waiting
        accept_food(db, food, now)
    item = ShoppingItem(
        id=item_id or uuid7(),
        food_id=food.id if food is not None else None,
        text=None if food is not None else wording,
        amount=amount,
        added_at=now,
    )
    db.add(item)
    db.flush()
    return item


def _item(db: Session, item_id: uuid.UUID) -> ShoppingItem:
    item = db.get(ShoppingItem, item_id)
    if item is None or item.removed_at is not None:
        raise LookupError("there is no such line on the list")
    return item


def remove(db: Session, item_id: uuid.UUID, now: datetime) -> None:
    """Take one of the owner's own lines off the list."""
    _item(db, item_id).removed_at = now
    db.flush()


def tick_item(db: Session, item_id: uuid.UUID, now: datetime, *, bought: bool = True) -> None:
    """Tick a line that is not a food, or take the tick back. A food is ticked by its food, to come home."""
    item = _item(db, item_id)
    if item.food_id is not None:
        raise ValueError("a food is ticked as a food, so that it comes home")
    item.bought_at = now if bought else None
    db.flush()


def _refusal(db: Session, *, food_id: str | None = None, recipe_id: str | None = None) -> ShoppingRefusal | None:
    """The standing refusal of a food or of a dish, whichever is named."""
    named = ShoppingRefusal.food_id == food_id if food_id is not None else ShoppingRefusal.recipe_id == recipe_id
    return db.scalar(
        select(ShoppingRefusal)
        .where(named, ShoppingRefusal.lifted_at.is_(None))
        .order_by(ShoppingRefusal.refused_at.desc())
        .limit(1)
    )


def refuse_food(db: Session, food: Food, now: datetime) -> None:
    """The owner does not want this food on the list. Their own line for it, if they had one, goes too."""
    item = _open_item(db, food)
    if item is not None and item.bought_at is None:
        item.removed_at = now
    known = _refusal(db, food_id=food.id)
    if known is None:
        db.add(ShoppingRefusal(id=uuid7(), food_id=food.id, refused_at=now))
    else:
        known.refused_at = now
    db.flush()


def accept_food(db: Session, food: Food, now: datetime) -> None:
    """Take a refusal back."""
    refusal = _refusal(db, food_id=food.id)
    if refusal is not None:
        refusal.lifted_at = now
        db.flush()


def refuse_dish(db: Session, recipe: Recipe, now: datetime) -> None:
    """The owner does not fancy this dish now: the list is made for another."""
    known = _refusal(db, recipe_id=recipe.id)
    if known is None:
        db.add(ShoppingRefusal(id=uuid7(), recipe_id=recipe.id, refused_at=now))
    else:
        known.refused_at = now
    db.flush()


def accept_dish(db: Session, recipe: Recipe, now: datetime) -> None:
    """Take a dish's refusal back."""
    refusal = _refusal(db, recipe_id=recipe.id)
    if refusal is not None:
        refusal.lifted_at = now
        db.flush()
