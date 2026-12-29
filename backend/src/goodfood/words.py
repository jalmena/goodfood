"""What goodfood says, in Spanish. Every sentence built from a food passes through here.

A food brings its own article, which gives its gender and whether it is spoken of in the plural, so a
sentence about "las alcachofas" agrees with them and one about "el pollo" with it.
"""

from datetime import date

from goodfood.catalogue import Food

WEEKDAYS = ("lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo")


def the(food: Food) -> str:
    """The food with its article, opening a sentence: "Las alcachofas"."""
    return f"{food.article.capitalize()} {food.name}"


def _verb(food: Food, singular: str, plural: str) -> str:
    return plural if food.plural else singular


def keeps_until(food: Food, last_day: date, today: date) -> str:
    """Why to hurry: "El pollo aguanta hasta el miércoles"."""
    left = (last_day - today).days
    if left <= 0:
        return f"{the(food)} no {_verb(food, 'pasa', 'pasan')} de hoy"
    if left == 1:
        return f"{the(food)} {_verb(food, 'aguanta', 'aguantan')} hasta mañana"
    return f"{the(food)} {_verb(food, 'aguanta', 'aguantan')} hasta el {WEEKDAYS[last_day.weekday()]}"


def from_today(food: Food) -> str:
    """It came home today and will not wait: "La merluza es de hoy"."""
    return f"{the(food)} {_verb(food, 'es', 'son')} de hoy"


def missing(foods: list[Food]) -> str:
    """What a dish lacks: "Faltan tortillas de maíz"."""
    if len(foods) == 1:
        return f"{_verb(foods[0], 'Falta', 'Faltan')} {foods[0].name}"
    if len(foods) == 2:
        return f"Faltan {foods[0].name} y {foods[1].name}"
    return f"Faltan {len(foods)} cosas"


def in_season(food: Food) -> str:
    return f"Es temporada de {food.name}"


def if_the_guest_comes(food: Food, guest: str) -> str:
    """The vegetarian version is one swap away: "Con tofu firme si viene Ana"."""
    return f"Con {food.name} si viene {guest}"


NEW = "Nueva para ti"
KNOWN = "Ya la conoces"
FROM_THE_PANTRY = "Sale de la despensa"


def one_of(food: Food) -> str:
    """A food as the season line names it, in the singular when it has one: "alcachofa"."""
    return food.one or food.name
