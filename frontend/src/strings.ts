// Every word the interface shows, in one place, so a second language is one more object.

import type { Level, Place } from "./api";

export const es = {
  tabs: { label: "Secciones", carta: "Carta", despensa: "Despensa", compra: "Compra", semana: "Semana" },
  carta: {
    daysOfCarta: "días de carta",
    split: (fresh: number, pantry: number) => `${fresh} con frescos. ${pantry} de despensa y congelador.`,
    guestEats: (name: string) => `Hoy come ${name}`,
    soon: "Conviene gastar pronto",
    later: "Cuando te apetezca",
    minutes: (n: number) => `${n} min`,
    total: (n: number) => `${n} en total.`,
    season: (foods: string) => `De temporada esta semana: ${foods}.`,
    handsOn: "Los minutos de la derecha son los de trabajo tuyo.",
    haveAll: "Lo tienes todo.",
    haveSome: "Te falta algo.",
    unknown: "Todavía no sé qué hay en tu cocina. Cuéntamelo y la carta se llena sola.",
    tell: "Repasar la cocina",
    empty: "Con lo que hay en casa no sale ningún plato. Toca ir a comprar.",
    loading: "Preparando la carta",
    error: "No he podido traer la carta. El servidor no responde.",
    retry: "Volver a intentarlo",
  },
  pantry: {
    title: "Despensa",
    lead: "Lo que creo que hay en casa. Toca cualquier cosa para corregirme.",
    places: { fridge: "Nevera", freezer: "Congelador", pantry: "Armarios" } satisfies Record<Place, string>,
    basics: "Lo básico",
    basicsNote: "Doy por hecho que lo tienes. Avísame cuando se acabe.",
    levels: { none: "No queda", low: "Queda poco", some: "Hay", plenty: "Hay mucho" } satisfies Record<Level, string>,
    likely: "Creo que sigue ahí.",
    doubtful: "No estoy seguro de que siga ahí.",
    lapsed: "Se le pasó el tiempo. ¿Sigue ahí?",
    days: (n: number) => (n <= 0 ? "hoy" : n === 1 ? "mañana" : `${n} días`),
    howMuch: (name: string) => `Cuánto hay de ${name}`,
    bought: "Lo he comprado hoy",
    toFreezer: "Al congelador",
    toFridge: "A la nevera",
    add: "Añadir algo",
    addHint: "Escribe qué es: pollo, arroz, tomates",
    nothingFound: "No conozco nada con ese nombre todavía.",
    empty: "Aún no me has contado qué hay. Con un repaso de dos minutos me pongo al día.",
    review: "Repasar la cocina",
    reviewAgain: "Repasar la cocina entera",
    loading: "Mirando la despensa",
    error: "No he podido mirar la despensa. El servidor no responde.",
    failed: "No he podido apuntarlo. Inténtalo otra vez.",
  },
  review: {
    title: "Repaso de la cocina",
    lead: "Toca lo que tienes. Un toque, hay. Otro, queda poco. Otro más, lo quito.",
    step: (n: number, of: number) => `${n} de ${of}`,
    little: "poco",
    groups: {
      vegetable: "Verduras",
      fruit: "Fruta",
      herb: "Hierbas",
      meat: "Carne",
      fish: "Pescado",
      egg: "Huevos",
      dairy: "Lácteos",
      legume: "Legumbres",
      grain: "Arroz, pasta y cereales",
      bread: "Pan",
      nut: "Frutos secos",
      oil: "Aceite",
      condiment: "Salsas y botes",
      spice: "Especias",
      sweet: "Dulce",
      prepared: "Preparados",
    } as Record<string, string>,
    state: { none: "no hay", some: "hay", low: "queda poco" } as Record<string, string>,
    back: "Atrás",
    next: (place: string) => `Sigue: ${place.toLowerCase()}`,
    save: "Guardar el repaso",
    chosen: (n: number) => (n === 1 ? "1 cosa marcada" : `${n} cosas marcadas`),
    nothing: "Marca al menos una cosa para guardar.",
    error: "No he podido guardar el repaso. Inténtalo otra vez.",
  },
  dish: {
    back: "Volver a la carta",
    work: (handsOn: number, total: number) =>
      total > handsOn ? `${handsOn} min de trabajo tuyo. ${total} en total.` : `${handsOn} min, todos de trabajo tuyo.`,
    needs: (things: string) => `Necesita ${things}.`,
    portions: "Raciones",
    fewer: "Una ración menos",
    more: "Una ración más",
    asVegetarian: (name: string) => `En vegetariano es ${name}.`,
    asWritten: (name: string) => `Con carne o pescado es ${name}.`,
    seeOther: "Ver esa versión",
    untried: "Receta sin probar todavía en tu cocina. Fíate más de lo que veas que del reloj.",
    ingredients: "Qué lleva",
    have: { all: "en casa", some: "no hay bastante", none: "falta", uncounted: "" } as Record<string, string>,
    optional: "si tienes",
    label: "Mira la etiqueta: no todas las marcas lo hacen igual.",
    steps: "Cómo se hace",
    technique: "Lo que enseña este plato",
    cooked: "Lo he cocinado",
    loading: "Buscando la receta",
    error: "No he podido traer la receta. El servidor no responde.",
    failed: "No he podido apuntarlo. Inténtalo otra vez.",
  },
  said: {
    undo: "Deshacer",
    undone: "Deshecho.",
    seen: (name: string, level: string) => `Apuntado: ${name}, ${level.toLowerCase()}.`,
    bought: (name: string) => `Apuntado: ${name}, de hoy.`,
    moved: (name: string, place: string) => `Apuntado: ${name}, ${place.toLowerCase()}.`,
    cooked: "Apuntado. La despensa ya ha descontado lo que llevaba.",
    reviewed: (n: number) => (n === 1 ? "Repaso guardado: 1 cosa." : `Repaso guardado: ${n} cosas.`),
  },
  account: {
    claimTitle: "Esta goodfood aún no es de nadie",
    claimLead: "Ponle tu nombre y una contraseña. Será la única cuenta: quien llegue después ya no podrá crear otra.",
    name: "Tu nombre",
    password: "Contraseña",
    passwordHint: "Diez caracteres o más.",
    claim: "Quedármela",
    signInTitle: "Hola otra vez",
    signInLead: "Esta goodfood ya tiene dueño. Entra con su contraseña.",
    signIn: "Entrar",
    wrong: "Esa no es la contraseña.",
    tooMany: "Demasiados intentos. Espera unos minutos.",
    failed: "No he podido hacerlo. El servidor no responde.",
    loading: "Abriendo goodfood",
    signedInAs: (name: string) => `Sesión de ${name}.`,
    signOut: "Cerrar sesión",
  },
  later: {
    compra: "Aquí estará la lista, hecha cuando compense ir.",
    semana: "Aquí estará la brújula de tu semana.",
    notYet: "Todavía no está construida.",
  },
};

/** "lunes, 29 de diciembre" as the carta's date line: "Lunes 29 de diciembre". */
export function dayLine(isoDay: string): string {
  const text = new Intl.DateTimeFormat("es-ES", { weekday: "long", day: "numeric", month: "long" })
    .format(new Date(`${isoDay}T12:00:00`))
    .replace(",", "");
  return text.charAt(0).toUpperCase() + text.slice(1);
}

/** "a, b, c y d" */
export function listed(words: string[]): string {
  return new Intl.ListFormat("es", { style: "long", type: "conjunction" }).format(words);
}

/** A name as it opens a sentence: "espinacas" as "Espinacas". */
export function capital(text: string): string {
  return text.charAt(0).toUpperCase() + text.slice(1);
}
