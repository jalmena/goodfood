"""What goodfood says, in Spanish. Every sentence built from a food passes through here.

A food brings its own article, which gives its gender and whether it is spoken of in the plural, so a
sentence about "las alcachofas" agrees with them and one about "el pollo" with it.
"""

from collections.abc import Sequence
from datetime import date
from typing import TYPE_CHECKING

from goodfood.catalogue import Food

if TYPE_CHECKING:
    from goodfood.recipes import Ingredient, Program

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


def instead_of(use: Food, wanted: Food, more: int = 0) -> str:
    """A dish is cooked with something else than it asks for: "Con tomate frito en lugar de tomate triturado"."""
    said = f"Con {use.name} en lugar de {wanted.name}"
    if more <= 0:
        return said
    return f"{said} y {more} {'cambio' if more == 1 else 'cambios'} más"


def with_changes(reason: str, changes: int) -> str:
    """A reason that has something more to say: the dish would not be cooked quite as written."""
    return f"{reason}. Con {changes} {'cambio' if changes == 1 else 'cambios'}" if changes > 0 else reason


def use_instead(use: Food, amount: float | None, says: str, *, some_is_there: bool = False) -> str:
    """Under an ingredient that is missing, what to use in its place and how: "Usa 200 g de tomate frito. Ya lleva…".

    An amount too small to weigh at home is left to the advice, which gives it in spoonfuls.
    """
    if amount is None or (use.unit != "piece" and amount < 20):
        what = use.name
    elif use.unit == "piece":
        halves = max(0.5, round(amount * 2) / 2)
        what = f"{count(halves)} {use.one if halves <= 1 else use.many}"
    else:
        what = f"{measure(amount)} {use.unit} de {use.name}"
    return f"{'Completa con' if some_is_there else 'Usa'} {what}. {says}"


#: How much somebody eats, said as a cook would: against the portion a recipe is written for.
SIZES = {0.75: "tres cuartos de ración", 1.25: "ración y cuarto", 1.5: "ración y media", 2.0: "ración doble"}


def sized(owner: float, guests: list[tuple[str, float]]) -> str | None:
    """What a dish was scaled to when somebody does not eat a plain portion: "Cuento para ti ración y media"."""
    parts = [f"para ti {SIZES[owner]}"] if owner in SIZES else []
    parts += [f"para {name} {SIZES[size]}" for name, size in guests if size in SIZES]
    return f"Cuento {_and(parts)}" if parts else None


# Notices: what goodfood says to the owner's phone, at most once a day.

NOTICE_TITLE = "goodfood"
NOTICE_TEST = "Así te llegarán mis avisos. Como mucho, uno al día."
NOTICE_BACKUPS = "No consigo hacer la copia de seguridad. Mira el registro del servidor."


def notice_trip(says: str) -> str:
    """The home is running out, as the shopping list says it, and the list is waiting."""
    return f"{says} La lista ya está hecha."


def notice_soon(keeps: str, dish: str, minutes: int) -> str:
    """Something will not keep, and a dish uses it: "Las espinacas aguantan hasta mañana. En la carta: …"."""
    return f"{keeps}. En la carta: {dish}, {minutes} min."


NEW = "Nueva para ti"
KNOWN = "Ya la conoces"
LIKED = "Te gustó la última vez"
FROM_THE_PANTRY = "Sale de la despensa"

#: What the owner may say of a dish for the next time, as the dish says it back.
_REMARKS = {
    "longer": "te llevó más tiempo del que digo",
    "underdone": "le faltó horno",
    "little": "salió poco",
    "plenty": "sobró",
}
_LIKING = {"again": "La última vez fue para repetir.", "no": "La última vez no te convenció."}


def last_time(liking: str | None, remarks: Sequence[str]) -> str | None:
    """What was said of a dish the last time it was cooked, for the next: "La última vez le faltó horno y sobró."."""
    said = _and([_REMARKS[remark] for remark in remarks if remark in _REMARKS])
    liked = _LIKING.get(liking or "")
    if liked and said:
        return f"{liked} {said[0].upper()}{said[1:]}."
    if said:
        return f"La última vez {said}."
    return liked


def one_of(food: Food) -> str:
    """A food as the season line names it, in the singular when it has one: "alcachofa"."""
    return food.one or food.name


# The shopping list.

RUN_OUT = "Se ha acabado"
RUNNING_LOW = "Queda poco"
LAPSED = "Se le pasó la fecha"


def for_the_guest(guest: str) -> str:
    """Why a jar of chickpeas is on the list when no dish asks for it: "Por si viene Ana"."""
    return f"Por si viene {guest}"


def days_of_menu(days: int) -> str:
    """How long the home holds out: "carta para 3 días"."""
    return f"carta para {days} {'día' if days == 1 else 'días'}"


def time_to_shop(days: int) -> str:
    """The home is running out: a trip is worth it now."""
    if days <= 0:
        return "No te queda carta. Toca compra."
    return f"Te {'queda' if days == 1 else 'quedan'} {days} {'día' if days == 1 else 'días'} de carta. Toca compra."


def nothing_fresh(days: int) -> str:
    """The cupboards hold out and the fridge does not: the greengrocer is the trip worth making."""
    return f"Tienes {days_of_menu(days)}, pero nada fresco. Una vuelta por la frutería lo arregla."


def no_hurry(days: int) -> str:
    return f"Tienes {days_of_menu(days)}. No hace falta ir todavía; cuando vayas, esto es lo que traería."


def left_to_get(count: int) -> str:
    """A trip is under way: something was ticked today. "Quedan 3 cosas por coger"."""
    if count <= 0:
        return "Ya lo tienes todo."
    return f"{'Queda' if count == 1 else 'Quedan'} {count} {'cosa' if count == 1 else 'cosas'} por coger."


def _and(names: list[str]) -> str:
    """Names in a row, as Spanish joins them: "a, b y c", and "e" before a word that begins with the sound of i."""
    if len(names) < 2:
        return "".join(names)
    last = names[-1].lower()
    joiner = "e" if last.startswith(("i", "í", "hi")) and not last.startswith("hie") else "y"
    return f"{', '.join(names[:-1])} {joiner} {names[-1]}"


def lacks(foods: list[Food]) -> str:
    """What a dish lacks, each thing by its name: "Faltan salmón, salsa de soja y espinacas"."""
    several = len(foods) > 1 or any(food.plural for food in foods)
    return f"{'Faltan' if several else 'Falta'} {_and([food.name for food in foods])}"


#: The same, in the two words the menu has room for.
TIME_TO_SHOP = "Toca compra."
TIME_FOR_THE_GREENGROCER = "Toca frutería."


def to_buy(food: Food, amount: float) -> str:
    """How much to bring home, as a shopping list says it: "6", "3 latas", "800 g", "1,5 kg"."""
    if food.unit == "piece":
        number = max(1, round(amount))
        # "3 latas" of tuna says something the name does not; "12 tortillas" of tortillas would say it twice.
        holds = [(form or "").split(" de ")[0] for form in (food.one, food.many) if " de " in (form or "")]
        word = holds[0 if number == 1 else -1] if holds and food.name.split()[0] not in holds else ""
        return f"{number} {word}".strip()
    if amount >= 1000:
        big = amount / 1000
        number_of = str(int(big)) if big == int(big) else f"{big:.2f}".rstrip("0").replace(".", ",")
        return f"{number_of} {'kg' if food.unit == 'g' else 'l'}"
    return f"{measure(amount)} {food.unit}"


# The week.

PROTEIN = "Proteína en cada comida"
PROTEIN_BASIS = "De 20 a 40 g por comida para quien entrena (ISSN, 2017). Lo calculo con lo que lleva cada plato."
LEGUMES = "Legumbres"
LEGUMES_BASIS = "Al menos 4 raciones a la semana (AESAN, 2022)."
FISH = "Pescado"
FISH_BASIS = "3 raciones o más a la semana, mejor de pescado azul (AESAN, 2022)."
VEGETABLES = "Verdura y fruta"
VEGETABLES_BASIS = (
    "Al menos 3 raciones de hortalizas y 2 o 3 de fruta al día (AESAN, 2022). Solo veo lo que cocinas o apuntas."
)
VARIETY = "Variedad"
VARIETY_BASIS = (
    "Quien pasa de 30 a la semana tiene una microbiota más variada (American Gut Project, 2018). "
    "Es una asociación observada, no una prueba."
)
MEAT = "Carne"
MEAT_BASIS = "Como mucho 3 raciones a la semana, mejor de ave, y la procesada cuanto menos (AESAN, 2022)."


def meals_seen(count: int, unknown: int = 0) -> str:
    """What the week is made of: "6 comidas en siete días…", and how many of them are only a name."""
    if count == 0:
        return "Todavía no he visto qué comes. Marca «Lo he cocinado» en un plato, o apunta aquí lo que comas fuera."
    seen = "Una comida" if count == 1 else f"{count} comidas"
    said = f"{seen} en siete días, entre lo que has cocinado y lo que has apuntado."
    if unknown == 0:
        return said
    if count == 1:
        return f"{said} No sé qué llevaba, así que no cuenta."
    if unknown == 1:
        return f"{said} De una no sé qué llevaba, así que no cuenta."
    return f"{said} De {unknown} no sé qué llevaban, así que no cuentan."


def protein_week(reached: int, known: int) -> str:
    if known == 0:
        return "No sé la proteína de ninguna comida todavía"
    if known == 1:
        return f"La comida {'llega' if reached else 'no llega'} a 20 g de proteína"
    if reached == known:
        return f"Las {known} comidas llegan a 20 g de proteína"
    if reached == 0:
        return f"Ninguna de las {known} comidas llega a 20 g de proteína"
    return f"{reached} de {known} comidas {'llega' if reached == 1 else 'llegan'} a 20 g de proteína"


def _servings(count: int, of: str) -> str:
    if count == 0:
        return f"Ninguna ración de {of}"
    return f"{count} {'ración' if count == 1 else 'raciones'} de {of}"


def legumes_week(count: int) -> str:
    return _servings(count, "legumbres")


def fish_week(count: int, oily: int) -> str:
    return f"{_servings(count, 'pescado')}, {oily} de azul" if oily else _servings(count, "pescado")


def vegetables_week(with_vegetables: int, with_fruit: int, meals: int) -> str:
    if meals == 0:
        return "Ninguna comida que mirar todavía"
    fruit = f" y {with_fruit} {'lleva' if with_fruit == 1 else 'llevan'} fruta" if with_fruit else ""
    if meals == 1:
        return f"La comida {'lleva' if with_vegetables else 'no lleva'} verdura{fruit}"
    if with_vegetables == meals:
        return f"Las {meals} comidas llevan verdura{fruit}"
    if with_vegetables == 0:
        return f"Ninguna de las {meals} comidas lleva verdura{fruit}"
    return f"{with_vegetables} de {meals} comidas {'lleva' if with_vegetables == 1 else 'llevan'} verdura{fruit}"


def variety_week(count: int) -> str:
    if count == 0:
        return "Ningún vegetal todavía"
    return "1 vegetal distinto" if count == 1 else f"{count} vegetales distintos"


def short_of(kind: str, seen: int) -> str:
    """Why a dish that brings what the week lacks is worth cooking: "Esta semana no he visto legumbres"."""
    what = {"legumes": "legumbres", "fish": "pescado"}[kind]
    if seen == 0:
        return f"Esta semana no he visto {what}"
    return f"Esta semana solo he visto {_servings(seen, what)}"


def meat_week(count: int, red_or_processed: int, at_most: int) -> str:
    """How much meat the week holds, and whether that is more than the guidelines stop at."""
    said = _servings(count, "carne")
    if red_or_processed:
        said = f"{said}, {red_or_processed} de roja o procesada"
    return f"{said}: más de las {at_most} que se aconsejan" if count > at_most else said


# The dish as the cook reads it.

EQUIPMENT = {
    "hob": "fuego",
    "blender": "batidora",
    "microwave": "microondas",
    "forced-air": "aire forzado",
    "crisp": "plato crisp",
    "grill": "grill",
    "steamer": "vaporera",
}

_PARTS = {0.25: "¼", 0.5: "½", 0.75: "¾"}


def count(number: float) -> str:
    """A number of pieces, to the nearest quarter and never less than one: "2", "½", "1½"."""
    quarters = max(0.25, round(number * 4) / 4)
    whole, part = divmod(quarters, 1)
    return (str(int(whole)) if whole else "") + _PARTS.get(part, "")


def measure(number: float) -> str:
    """Grams or millilitres as a cook would weigh them: to the nearest five from fifty up."""
    return str(int(round(number / 5) * 5)) if number >= 50 else str(max(1, round(number)))


def ingredient(item: "Ingredient", food: Food, scale: float = 1.0) -> str:
    """One ingredient as it reads, for a recipe scaled by that much: "400 g de merluza, en lomos"."""
    if item.text is not None:
        line = item.text  # not measured, so not scaled either: "sal"
    elif item.shown is not None:
        number = item.shown.amount * scale
        line = f"{count(number)} {item.shown.one if number <= 1 else item.shown.many}"
    elif item.unit == "piece":
        number = (item.amount or 0) * scale
        line = f"{count(number)} {food.one if number <= 1 else food.many}"
    else:
        line = f"{measure((item.amount or 0) * scale)} {item.unit} de {food.name}"
    return f"{line}, {item.cut}" if item.cut else line


def oven(program: "Program") -> str:
    """One use of the oven, as its panel would be set: "Aire forzado a 200 °C, 15 min, con el horno ya caliente"."""
    if program.mode == "forced-air":
        return f"Aire forzado a {program.temperature} °C, {program.minutes} min, con el horno ya caliente"
    if program.mode == "microwave":
        return f"Microondas a {program.power} W, {program.minutes} min"
    name = {"crisp": "Crisp", "grill": "Grill", "steam": "Vapor"}[program.mode]
    return f"{name}, {program.minutes} min"
