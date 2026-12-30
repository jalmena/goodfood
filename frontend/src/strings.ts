// Every word the interface shows, in one place, so a second language is one more object.

import type { Level, Place, Shop } from "./api";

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
    seeList: "Ver la lista",
    loading: "Preparando la carta",
    error: "No he podido traer la carta. El servidor no responde.",
    retry: "Volver a intentarlo",
  },
  pantry: {
    title: "Despensa",
    lead: "Lo que creo que hay en casa. Toca cualquier cosa para corregirme.",
    places: { fridge: "Nevera", freezer: "Congelador", pantry: "Armarios" } satisfies Record<Place, string>,
    to: { fridge: "a la nevera", freezer: "al congelador", pantry: "a los armarios" } satisfies Record<Place, string>,
    inPlace: { fridge: "la nevera", freezer: "el congelador", pantry: "los armarios" } satisfies Record<Place, string>,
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
    lead: "Toca lo que tienes. Un toque, hay. Otro, queda poco. Otro más, lo quito. Lo que ya me contaste sale marcado.",
    elsewhere: "¿Guardas algo en otra zona?",
    settings: "Cámbialo en ajustes",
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
      oil: "Aceites y grasas",
      condiment: "Salsas y botes",
      spice: "Especias",
      sweet: "Dulce",
      drink: "Bebidas",
      prepared: "Preparados",
    } as Record<string, string>,
    state: { none: "no hay", some: "hay", low: "queda poco" } as Record<string, string>,
    back: "Atrás",
    next: (place: string) => `Sigue: ${place.toLowerCase()}`,
    save: "Guardar el repaso",
    chosen: (n: number) => (n === 1 ? "1 cambio" : `${n} cambios`),
    nothing: "Toca algo para cambiarlo.",
    error: "No he podido guardar el repaso. Inténtalo otra vez.",
  },
  shopping: {
    title: "Compra",
    unknown: "Todavía no sé qué hay en tu cocina. Cuéntamelo y te traigo la lista hecha.",
    review: "Repasar la cocina",
    shops: { greengrocer: "Frutería", supermarket: "Súper", other: "Otras cosas" } satisfies Record<Shop, string>,
    add: "Añadir algo",
    addHint: "leche, pilas, papel de horno",
    asWritten: (text: string) => `Apuntar «${text}»`,
    nothing: "No hay nada que comprar.",
    after: (days: number) =>
      days === 1 ? "Con todo comprado tendrás carta para 1 día." : `Con todo comprado tendrás carta para ${days} días.`,
    dishes: "Para cocinar estos días",
    edit: "Retocar la lista",
    done: "Listo",
    editLead: "Toca una línea para quitarla o para decirme que ya lo tienes.",
    about: (name: string) => `Qué hacer con ${name}`,
    askedBy: (dishes: string) => `Para ${dishes}.`,
    notThis: "No lo compro",
    haveIt: "Ya lo tengo",
    remove: "Quitar",
    notThisDish: "No me apetece",
    offline: "Sin conexión con casa. Lo que marques se guarda aquí y se envía al volver.",
    unsent: (count: number) => (count === 1 ? "Queda 1 cambio por enviar." : `Quedan ${count} cambios por enviar.`),
    loading: "Haciendo la lista",
    error: "No he podido traer la lista. El servidor no responde.",
    failed: "No he podido apuntarlo. Inténtalo otra vez.",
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
    adapted: "Los pasos están escritos para la receta tal cual. Donde nombren algo que no tienes, usa lo que te digo arriba.",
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
    listed: (name: string) => `Apuntado en la lista: ${name}.`,
    unlisted: (name: string) => `Fuera de la lista: ${name}.`,
    atHome: (name: string) => `Apuntado: ya hay ${name} en casa.`,
  },
  settings: {
    title: "Ajustes",
    portions: "Raciones",
    portionsLead: "Con cuántas abro cada receta y para cuántas miro si hay bastante en casa. Cuando come alguien más, cuento una más.",
    portionsSaid: (count: number) => (count === 1 ? "Apuntado: 1 ración." : `Apuntado: ${count} raciones.`),
    shopping: "Compra",
    horizon: "Días",
    horizonLead: "Para cuántos días de carta preparo la lista cada vez que toca ir.",
    fewerDays: "Un día menos",
    moreDays: "Un día más",
    horizonSaid: (days: number) => `Apuntado: compra para ${days} días.`,
    places: "Dónde guardas cada cosa",
    placesLead: "Yo propongo un sitio para cada cosa. Si tú la guardas en otro, dímelo: te preguntaré por ella allí y le daré el plazo que tiene allí.",
    find: "Buscar",
    findHint: "cebollas, pan, huevos",
    nothing: "No conozco nada con ese nombre.",
    usually: (place: string) => `Lo habitual es guardarlo en ${place}.`,
    whereIs: (name: string) => `Dónde guardas ${name}`,
    moved: (name: string, place: string) => `Apuntado: ${name}, ${place}.`,
    failed: "No he podido apuntarlo. Inténtalo otra vez.",
    link: "Ajustes",
    fromPantry: "Dónde guardo cada cosa",
    loading: "Abriendo los ajustes",
    error: "No he podido traer los ajustes. El servidor no responde.",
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

/** Lower case and without accents, to compare what somebody typed with a name. */
export function fold(text: string): string {
  return text
    .trim()
    .toLowerCase()
    .normalize("NFD")
    .replace(/\p{Diacritic}/gu, "");
}
