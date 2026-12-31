// Every word the interface shows, in one place, so a second language is one more object.

import type { Level, Place, Shop } from "./api";

export const es = {
  tabs: { label: "Secciones", menu: "Carta", pantry: "Despensa", shopping: "Compra", week: "Semana" },
  /** Words more than one screen says. */
  common: { retry: "Volver a intentarlo" },
  menu: {
    daysOfMenu: "días de carta",
    split: (fresh: number, pantry: number) => `${fresh} con frescos. ${pantry} de despensa y congelador.`,
    guestEats: (name: string) => `Hoy come ${name}`,
    someoneElse: "Hoy come alguien más",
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
    askHow: "¿Qué tal estaba?",
    askLater: "No contestar",
    askPassed: "Vale, no pregunto más. Si cambias de idea, toca una respuesta.",
    askFailed: "No he podido apuntarlo. Inténtalo otra vez.",
    kitchenShort: (dishes: number) =>
      dishes === 1
        ? "Tu cocina deja fuera 1 plato: pide algo que me has dicho que no tienes."
        : `Tu cocina deja fuera ${dishes} platos: piden algo que me has dicho que no tienes.`,
    kitchenLink: "Revisarla en ajustes",
  },
  /** The moment a dish is cooked: what it says, and what it asks. */
  moment: {
    done: "Hecho",
    noted: "Ya lo he descontado de la despensa.",
    ask: "¿Qué tal ha salido?",
    likings: { again: "Para repetir", fine: "Bien", no: "No me convenció" } as Record<string, string>,
    said: {
      again: "Para repetir. Volverá antes a la carta.",
      fine: "Bien. Apuntado.",
      no: "No te convenció. Tardará en volver.",
    } as Record<string, string>,
    next: "¿Algo para la próxima vez?",
    remarks: {
      longer: "Me llevó más tiempo",
      underdone: "Le faltó horno",
      little: "Salió poco",
      plenty: "Sobró",
    } as Record<string, string>,
    gone: "¿Se ha acabado algo?",
    ready: "Listo",
    undo: "No lo he cocinado",
    undoAsk: "¿Lo quito? La despensa recupera lo que descontó y se borra lo que has contestado.",
    undoYes: "Sí, no lo cociné",
    undoNo: "No, dejarlo",
    failed: "No he podido apuntarlo. Inténtalo otra vez.",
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
    edit: "Retocar",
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
  diners: {
    title: "Comensales",
    lead: "Quién come en casa y cómo. Cada plato se piensa para quien se sienta a la mesa.",
    add: "Añadir un invitado",
    newGuest: "Nuevo invitado",
    back: "Volver a ajustes",
    name: "Nombre",
    comes: "Viene",
    comesHint: "A quien viene solo hoy lo quito yo de la lista mañana.",
    comesNames: { often: "A menudo", today: "Solo hoy" } as Record<string, string>,
    summaryGuest: (diet: string, appetite: string) => `${diet}. ${appetite}.`,
    summaryToday: (diet: string, appetite: string) => `${diet}. ${appetite}. Solo\u00a0hoy.`,
    diet: "Forma de comer",
    diets: {
      omnivore: "De todo",
      pescatarian: "Pescado, pero no carne",
      vegetarian: "Ni carne ni pescado",
      vegan: "Nada de origen animal",
    } as Record<string, string>,
    appetite: "Tamaño de la ración",
    appetiteHint: "Frente a la ración para la que está escrita una receta.",
    appetites: {
      "0.75": "Tres cuartos",
      "1": "Una ración",
      "1.25": "Ración y cuarto",
      "1.5": "Ración y media",
      "2": "Ración doble",
    } as Record<string, string>,
    goal: "Objetivo",
    goalHint: "Lo que pido a cada plato de la carta, y lo primero que mira la brújula de la semana.",
    goals: { health: "Comer bien", maintain: "Mantenerse", lose: "Perder grasa", gain: "Ganar músculo" } as Record<string, string>,
    allergies: "Alergias e intolerancias",
    allergiesHint: "Nada de lo que marques entrará en un plato para esta persona.",
    allergens: {
      gluten: "Gluten",
      crustaceans: "Crustáceos",
      eggs: "Huevo",
      fish: "Pescado",
      peanuts: "Cacahuete",
      soy: "Soja",
      milk: "Leche",
      nuts: "Frutos de cáscara",
      celery: "Apio",
      mustard: "Mostaza",
      sesame: "Sésamo",
      sulphites: "Sulfitos",
      lupin: "Altramuces",
      molluscs: "Moluscos",
    },
    dislikes: "Lo que no quiere en el plato",
    dislikesHint: "Busca un alimento y tócalo. No le propondré platos que lo lleven.",
    find: "Buscar un alimento",
    findHint: "cilantro, champiñones",
    nothingFound: "No conozco nada con ese nombre.",
    save: "Guardar",
    unsaved: "Cambios sin guardar.",
    remove: "Ya no viene",
    removeAsk: (name: string) => `¿Quito a ${name}? Su perfil se borra y deja de salir en la carta.`,
    removeYes: "Sí, quitar",
    removeNo: "No, dejarlo",
    summary: (diet: string, appetite: string, goal: string) => `${diet}. ${appetite}. ${goal}.`,
    loading: "Abriendo el perfil",
    error: "No he podido traer el perfil. El servidor no responde.",
    gone: "Ese comensal ya no está.",
    failed: "No he podido guardarlo. Inténtalo otra vez.",
  },
  week: {
    title: "Semana",
    standing: { established: "Recomendación oficial.", estimated: "Estimación.", disputed: "En discusión." },
    steers: "La carta y la compra ya cuentan con ello: lo que le falta a la semana va primero.",
    goal: (goal: string) => `Miro antes que nada lo que pide tu objetivo: ${goal.toLowerCase()}.`,
    changeGoal: "Cambiarlo en tu perfil",
    log: "Apuntar una comida de fuera",
    logHint: "paella, lentejas de la yaya",
    logNote: "Si comes fuera o te traen un táper. Cuenta para la semana y no toca la despensa.",
    when: "Cuándo fue",
    which: "Qué plato era",
    daysAgo: ["Hoy", "Ayer", "Anteayer"],
    onlyName: "Apuntarlo tal cual. No sabré qué lleva.",
    written: (name: string, daysAgo: number) =>
      daysAgo === 0 ? `Apuntado: ${name}.` : `Apuntado: ${name}, ${daysAgo === 1 ? "ayer" : "anteayer"}.`,
    seen: "Lo que he visto",
    seenLead: "Si algo no lo comiste o no lo cocinaste, tócalo y lo quito.",
    outside: "De fuera.",
    unknown: "De fuera. No sé qué lleva.",
    about: (name: string) => `Qué hacer con ${name}`,
    howWasIt: "¿Qué tal estaba?",
    notEaten: "No lo comí",
    notCooked: "No lo cociné",
    notCookedNote: "La despensa recupera lo que descontó.",
    loading: "Mirando la semana",
    error: "No he podido mirar la semana. El servidor no responde.",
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
    liked: "Apuntado.",
    reviewed: (n: number) => (n === 1 ? "Repaso guardado: 1 cosa." : `Repaso guardado: ${n} cosas.`),
    listed: (name: string) => `Apuntado en la lista: ${name}.`,
    unlisted: (name: string) => `Fuera de la lista: ${name}.`,
    atHome: (name: string) => `Apuntado: ya hay ${name} en casa.`,
  },
  settings: {
    title: "Ajustes",
    portions: "Raciones",
    portionsLead: "Cuántas comidas tuyas cocino de una vez cuando abro una receta. Cada invitado que coma suma la suya, a su medida.",
    shopping: "Compra",
    horizon: "Días",
    horizonLead: "Para cuántos días de carta preparo la lista cada vez que toca ir.",
    fewerDays: "Un día menos",
    moreDays: "Un día más",
    kitchen: "Cocina",
    kitchenLead: "Con qué cuentas para cocinar. Toca lo que no tengas: un plato que lo pida no sale en la carta ni en la compra.",
    equipment: {
      hob: "Fuego",
      blender: "Batidora",
      microwave: "Microondas",
      "forced-air": "Aire forzado",
      crisp: "Plato crisp",
      grill: "Grill",
      steamer: "Vaporera",
    } as Record<string, string>,
    back: "Volver a ajustes",
    pantry: "Despensa",
    placesNote: "Nevera, congelador o armarios, alimento por alimento.",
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
    placesLoading: "Mirando dónde guardas cada cosa",
    placesError: "No he podido traer los alimentos. El servidor no responde.",
    backups: "Copias",
    backupsLead: "Cada noche guardo una copia cifrada de todo, y la releo antes de darla por buena.",
    backupsLatest: (days: number, count: number) =>
      `La última es de ${ago(days)}. ${count === 1 ? "Guardo 1" : `Guardo ${count}`}: un mes de días y un año de meses.`,
    backupsNone: (hour: number) => `Todavía no hay ninguna. La primera se hace esta noche, ${past(hour)}.`,
    backupsLate: (days: number) => `La última copia buena es de ${ago(days)}. Algo falla en el servidor: mira su registro.`,
    backupsFailing: "No consigo hacer la copia. Algo falla en el servidor: mira su registro.",
    backupsOwnKey:
      "Están en la carpeta backups del servidor, con su clave al lado, en backup.key. Para que sobrevivan al disco, copia la carpeta a otro sitio y guarda la clave aparte.",
    backupsPassphrase:
      "Están en la carpeta backups del servidor, cifradas con la frase de paso que pusiste. Para que sobrevivan al disco, copia la carpeta a otro sitio.",
    notices: "Avisos",
    noticesLead:
      "Como mucho uno al día, y solo si ayuda: cuando toca compra, cuando algo solo aguanta hasta mañana o cuando no consigo hacer la copia.",
    noticesNone: (hour: number) => `Todavía no te he enviado ninguno. Miro cada día, ${past(hour)}, si hay algo que decirte.`,
    noticesLast: (days: number, message: string) => `El último, ${ago(days)}: «${message}»`,
    // A notice that did not get through is tried again for the rest of its day, and no longer after it.
    noticesUndelivered: (days: number) =>
      days <= 0 ? "Todavía no consigo entregarlo: lo sigo intentando." : "No conseguí entregarlo.",
    noticesOff:
      "Están sin conectar: el servidor no sabe adónde enviarlos. Díselo con GOODFOOD_NOTIFY_URL, en su configuración.",
    noticesTry: "Enviar uno de prueba",
    // How the one sent to try it went. It is named every time, so that it is not taken for the day's.
    noticesTrial: {
      sending: "Enviando el de prueba",
      sent: "El de prueba ha salido. Si no te llega al móvil, revisa quién lo recibe.",
      unanswered: "El de prueba no ha salido: quien tiene que recibirlo no contesta.",
      refused: "El de prueba no ha salido: quien tiene que recibirlo no lo ha aceptado.",
      failed: "No he podido enviar el de prueba. Inténtalo otra vez.",
    },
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
};

/** "lunes, 29 de diciembre" as the carta's date line: "Lunes 29 de diciembre". */
export function dayLine(isoDay: string): string {
  const text = new Intl.DateTimeFormat("es-ES", { weekday: "long", day: "numeric", month: "long" })
    .format(new Date(`${isoDay}T12:00:00`))
    .replace(",", "");
  return text.charAt(0).toUpperCase() + text.slice(1);
}

/** How a day of the week just past reads from today: "hoy", "ayer", or its name. */
export function dayName(isoDay: string, today: string): string {
  const days = Math.round((Date.parse(`${today}T12:00:00`) - Date.parse(`${isoDay}T12:00:00`)) / 86_400_000);
  if (days <= 0) return "hoy";
  if (days === 1) return "ayer";
  return new Intl.DateTimeFormat("es-ES", { weekday: "long" }).format(new Date(`${isoDay}T12:00:00`));
}

/** How long ago a day was, in words: "hoy", "ayer", "hace 3 días". */
const ago = (days: number) => (days <= 0 ? "hoy" : days === 1 ? "ayer" : `hace ${days} días`);

/** After an hour of the clock, as it is said: "pasadas las 10", "pasada la 1", "pasada la medianoche". */
const past = (hour: number) => (hour === 0 ? "pasada la medianoche" : hour === 1 ? "pasada la 1" : `pasadas las ${hour}`);

/** The days between a moment and now, as the calendar here counts them. */
export function daysSince(moment: string): number {
  const day = (when: Date) => new Date(when.getFullYear(), when.getMonth(), when.getDate()).getTime();
  return Math.round((day(new Date()) - day(new Date(moment))) / 86_400_000);
}

/** A text somebody typed, cut to fit on a button that says it back. */
export const short = (text: string, most = 24) => (text.length > most ? `${text.slice(0, most - 1).trimEnd()}…` : text);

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
