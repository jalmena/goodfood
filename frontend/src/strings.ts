// Every word the interface shows, in one place, so a second language is one more object.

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
    tell: "Contarle qué hay en casa",
    empty: "Con lo que hay en casa no sale ningún plato. Toca ir a comprar.",
    loading: "Preparando la carta",
    error: "No he podido traer la carta. El servidor no responde.",
    retry: "Volver a intentarlo",
  },
  later: {
    despensa: "Aquí verás lo que goodfood cree que hay en casa, y cuánto se fía.",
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
