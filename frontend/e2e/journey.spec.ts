import { expect, test } from "@playwright/test";
import { OWNER, RECEIVER, accessible, fits, signIn, stock, tell } from "./helpers";

// One kitchen from the first test to the last, in order: a goodfood nobody owns is claimed, its pantry is
// told, a dish is cooked, the list is ticked, a meal eaten out is written down, the household says how it
// cooks, and somebody turns up for lunch.
const TUNA = "Macarrones con atún y tomate";

test("a goodfood nobody owns is claimed, and a walk through the kitchen fills its menu", async ({ page }) => {
  await page.goto("/");
  await expect(page.getByRole("heading", { name: "Esta goodfood aún no es de nadie" })).toBeVisible();
  await accessible(page, "claiming");
  await page.getByLabel("Tu nombre").fill(OWNER.name);
  await page.getByLabel("Contraseña", { exact: true }).fill(OWNER.password);
  await page.getByRole("button", { name: "Quedármela", exact: true }).click();

  await expect(page.getByText("Todavía no sé qué hay en tu cocina")).toBeVisible();
  await accessible(page, "a menu with nothing to build on");
  await page.getByRole("link", { name: "Repasar la cocina" }).click();

  // The fridge, the freezer and the cupboards, one after another. A tap says there is some.
  await expect(page.getByRole("heading", { name: "Repaso de la cocina" })).toBeVisible();
  await expect(page.getByRole("heading", { name: "Nevera" })).toBeVisible();
  await page.getByRole("button", { name: /^Huevos/ }).click();
  await expect(page.getByText("1 cambio", { exact: true })).toBeVisible();
  await accessible(page, "the walk through the kitchen");
  await fits(page);
  await page.getByRole("button", { name: "Sigue: congelador" }).click();
  await page.getByRole("button", { name: "Sigue: armarios" }).click();
  for (const food of ["Macarrones", "Atún en lata", "Tomate frito", "Cebollas"]) {
    await page.getByRole("button", { name: new RegExp(`^${food}`) }).click();
  }
  await expect(page.getByText("5 cambios", { exact: true })).toBeVisible();
  await page.getByRole("button", { name: "Guardar el repaso" }).click();

  await expect(page.getByRole("link", { name: TUNA })).toBeVisible();
  await expect(page.getByText("días de carta")).toBeVisible();
  await accessible(page, "the menu");
  await fits(page);
});

test("a dish is cooked: the moment says so and asks, and what is answered is kept", async ({ page }) => {
  await signIn(page);
  await page.getByRole("link", { name: TUNA }).click();
  await expect(page.getByRole("heading", { name: TUNA })).toBeVisible();
  await expect(page.getByText("Receta sin probar todavía en tu cocina")).toBeVisible();
  await accessible(page, "a dish");
  await fits(page);

  await page.getByRole("button", { name: "Lo he cocinado" }).click();
  const moment = page.getByRole("dialog");
  await expect(moment.getByRole("heading", { level: 1 })).toContainText(TUNA);
  await expect(moment.getByRole("heading", { level: 1 })).toContainText("Hecho");
  // A tap on the figure ends the movement at once, and the screen is as it will stay.
  await moment.locator(".fried").click();
  await expect(moment.getByRole("heading", { name: "¿Qué tal ha salido?" })).toBeVisible();
  await expect
    .poll(() => moment.evaluate((sheet) => sheet.getAnimations({ subtree: true }).filter((one) => one.playState === "running").length))
    .toBe(0);
  await expect(moment.getByRole("heading", { name: "¿Algo para la próxima vez?" })).toBeHidden();
  await accessible(page, "the moment a dish is cooked");
  await fits(page);

  await moment.getByRole("button", { name: "Para repetir" }).click();
  await expect(moment.getByRole("status")).toHaveText("Para repetir. Volverá antes a la carta.");
  await moment.getByRole("button", { name: "Me llevó más tiempo" }).click();
  await expect(moment.getByRole("button", { name: "Me llevó más tiempo" })).toHaveAttribute("aria-pressed", "true");
  await expect(moment.getByRole("button", { name: "Le faltó horno" })).toHaveCount(0); // nothing in it goes in the oven
  await moment.getByRole("button", { name: "Macarrones", exact: true }).click();
  await expect(moment.getByRole("button", { name: "Macarrones", exact: true })).toHaveAttribute("aria-pressed", "true");
  await accessible(page, "the moment, answered");
  await fits(page);
  await moment.getByRole("button", { name: "Listo" }).click();
  await expect(moment).toBeHidden();
  await expect(page.getByRole("button", { name: "Lo he cocinado" })).toBeFocused();

  // The dish says it back, the pantry has no macaroni left, and the week has seen a meal.
  await expect(page.getByText("La última vez fue para repetir. Te llevó más tiempo del que digo.")).toBeVisible();
  await expect(page.getByText("Receta sin probar todavía en tu cocina")).toBeHidden();
  const pantry = await tell<{ food: { id: string } }[]>(page, "GET", "/api/v1/pantry");
  expect(pantry.map((item) => item.food.id)).not.toContain("macaroni");
  const week = await tell<{ meals: { name: string }[] }>(page, "GET", "/api/v1/week");
  expect(week.meals.map((meal) => meal.name)).toEqual([TUNA]);
});

test("a cooking said by mistake is taken back from the moment itself", async ({ page }) => {
  await signIn(page);
  await stock(page, ["macaroni"]);
  await page.goto("/dishes/macaroni-with-tuna-and-tomato");
  await page.getByRole("button", { name: "Lo he cocinado" }).click();
  const moment = page.getByRole("dialog");
  await expect(moment.getByRole("heading", { level: 1 })).toContainText("Hecho");
  // What has not come up yet is not there to be hit: the keyframe it rises from hides it.
  const risesFrom = await page.evaluate(() =>
    [...document.styleSheets]
      .flatMap((sheet) => [...sheet.cssRules])
      .filter((rule): rule is CSSKeyframesRule => rule instanceof CSSKeyframesRule && rule.name === "moment-rise")
      .map((rule) => (rule.cssRules[0] as CSSKeyframeRule).style.visibility),
  );
  expect(risesFrom).toEqual(["hidden"]);

  // Taking it back gives the food to the pantry again, so it asks first, and "no" leaves everything as it was.
  await moment.getByRole("button", { name: "No lo he cocinado" }).click();
  await expect(moment.getByText("¿Lo quito?")).toBeVisible();
  await accessible(page, "the moment, asking before it takes the cooking back");
  await moment.getByRole("button", { name: "No, dejarlo" }).click();
  await expect(moment.getByRole("button", { name: "Listo" })).toBeVisible();
  await moment.getByRole("button", { name: "No lo he cocinado" }).click();
  await moment.getByRole("button", { name: "Sí, no lo cociné" }).click();

  await expect(moment).toBeHidden();
  await expect(page.getByText("Deshecho.")).toBeVisible();
  const week = await tell<{ meals: unknown[] }>(page, "GET", "/api/v1/week");
  expect(week.meals).toHaveLength(1);

  // Escape closes the moment and leaves the dish cooked.
  await page.getByRole("button", { name: "Lo he cocinado" }).click();
  await expect(moment.getByRole("heading", { level: 1 })).toContainText("Hecho");
  await page.keyboard.press("Escape");
  await expect(moment).toBeHidden();
  expect((await tell<{ meals: unknown[] }>(page, "GET", "/api/v1/week")).meals).toHaveLength(2);
});

test("the pantry is corrected by a tap, and the tap is taken back", async ({ page }) => {
  await signIn(page);
  await page.getByRole("link", { name: "Despensa", exact: true }).click();
  await expect(page.getByRole("heading", { name: "Despensa", exact: true })).toBeVisible();
  await accessible(page, "the pantry");
  await fits(page);

  await page.getByRole("button", { name: /^Cebollas/ }).click();
  await page.getByRole("group", { name: "Cuánto hay de cebollas" }).getByRole("button", { name: "Queda poco" }).click();
  await expect(page.getByText("Apuntado: cebollas, queda poco.")).toBeVisible();
  await page.getByRole("button", { name: "Deshacer" }).click();
  await expect(page.getByText("Deshecho.")).toBeVisible();
});

test("the shopping list takes something written by hand, and a tick puts it at home", async ({ page }) => {
  await signIn(page);
  await page.getByRole("link", { name: "Compra", exact: true }).click();
  await expect(page.getByRole("heading", { name: "Compra", exact: true })).toBeVisible();
  await accessible(page, "the shopping list");
  await fits(page);

  await page.getByLabel("Añadir algo").fill("papel de horno");
  await page.getByRole("button", { name: "Apuntar «papel de horno»" }).click();
  await expect(page.getByText("Apuntado en la lista: papel de horno.")).toBeVisible();
  const line = page.getByRole("button", { name: "Papel de horno", exact: true });
  await expect(line).toHaveAttribute("aria-pressed", "false");
  await line.click();
  await expect(line).toHaveAttribute("aria-pressed", "true");
});

test("a meal eaten out is written down by name and counts for the week alone", async ({ page }) => {
  await signIn(page);
  await page.getByRole("link", { name: "Semana", exact: true }).click();
  await expect(page.getByRole("heading", { name: "Semana", exact: true })).toBeVisible();
  await accessible(page, "the week");
  await fits(page);

  await page.getByLabel("Apuntar una comida de fuera").fill("paella");
  await expect(page.getByRole("group", { name: "Cuándo fue" }).getByRole("button", { name: "Hoy" })).toHaveAttribute("aria-pressed", "true");
  await page.getByRole("list", { name: "Qué plato era" }).getByRole("button").first().click();
  const seen = await tell<{ meals: { name: string; outside: boolean }[] }>(page, "GET", "/api/v1/week");
  expect(seen.meals.filter((meal) => meal.outside)).toHaveLength(1);
  const pantry = await tell<{ food: { id: string } }[]>(page, "GET", "/api/v1/pantry");
  expect(pantry.map((item) => item.food.id)).toContain("canned-tuna"); // the pantry heard nothing of it

  // What was said of a dish that was cooked shows beside it, and can be said again here.
  // The macaroni were cooked twice: the first time is the one something was said of.
  await page.getByRole("button", { name: TUNA, exact: true }).first().click();
  const how = page.getByRole("group", { name: "¿Qué tal estaba?" });
  await expect(how.getByRole("button", { name: "Para repetir" })).toHaveAttribute("aria-pressed", "true");
  await how.getByRole("button", { name: "Bien", exact: true }).click();
  await expect(how.getByRole("button", { name: "Bien", exact: true })).toHaveAttribute("aria-pressed", "true");
  await expect(page.getByText("Bien. Apuntado.")).toBeVisible();
  await accessible(page, "the week, with a dish opened");
});

test("the household says how it cooks, and somebody turns up for lunch", async ({ page, baseURL }) => {
  await signIn(page);
  await page.goto("/settings");
  await expect(page.getByRole("heading", { name: "Ajustes", exact: true })).toBeVisible();
  const portions = page.getByRole("group", { name: "Raciones" });
  await portions.getByRole("button", { name: "Una ración más" }).click();
  await expect(portions.getByRole("status")).toHaveText("2");
  await portions.getByRole("button", { name: "Una ración menos" }).click();
  await expect(portions.getByRole("status")).toHaveText("1");

  const kitchen = page.getByRole("group", { name: "Cocina" });
  await expect(kitchen.getByRole("button", { pressed: true })).toHaveCount(7);
  await kitchen.getByRole("button", { name: "Vaporera" }).click();
  await expect(kitchen.getByRole("button", { name: "Vaporera" })).toHaveAttribute("aria-pressed", "false");
  await kitchen.getByRole("button", { name: "Vaporera" }).click();
  await expect(kitchen.getByRole("button", { pressed: true })).toHaveCount(7);
  // The backups look after themselves: the settings say how they are, and what is the owner's to do.
  const copies = page.locator("section", { has: page.getByRole("heading", { name: "Copias", exact: true }) });
  await expect(copies.getByText(/Todavía no hay ninguna|La última es de hoy/)).toBeVisible();
  await expect(copies.getByText(/guarda la clave aparte/)).toBeVisible();
  // Notices go to an address the server was given: here, a receiver of this run's own. One sent from the
  // settings to try it gets there, saying where a tap on it should lead.
  const said = page.locator("section", { has: page.getByRole("heading", { name: "Avisos", exact: true }) });
  const tryOne = said.getByRole("button", { name: "Enviar uno de prueba" });
  const answer = said.getByRole("status");
  // Pressed from the keyboard, with the page wherever reaching the button left it: under the tabs, at worst.
  await page.evaluate(() => window.scrollTo(0, 0));
  await tryOne.focus();
  await page.keyboard.press("Enter");
  await expect(answer).toHaveText("El de prueba ha salido. Si no te llega al móvil, revisa quién lo recibe.");
  // The answer is where it can be read, clear of the tabs, and the keyboard is where it was.
  const tabs = page.getByRole("navigation", { name: "Secciones" });
  const [written, covered] = [await answer.boundingBox(), await tabs.boundingBox()];
  expect(written!.y + written!.height).toBeLessThanOrEqual(covered!.y);
  await expect(tryOne).toBeFocused();
  const taken: { path: string; json: { kind: string } }[] = await (await page.request.get(`${RECEIVER}/taken`)).json();
  expect(taken.filter((one) => one.json.kind === "test")).toEqual([
    {
      path: "/api/webhook/goodfood-e2e",
      json: {
        title: "goodfood",
        message: "Así te llegarán mis avisos. Como mucho, uno al día.",
        kind: "test",
        path: "/",
        url: `${baseURL}/`,
      },
    },
  ]);
  await accessible(page, "the settings");
  await fits(page);
  // When whoever should take it will not, the settings say so in the same place, and nothing has moved.
  const before = await tryOne.boundingBox();
  await page.request.post(`${RECEIVER}/refuse`);
  await tryOne.click();
  await expect(answer).toHaveText("El de prueba no ha salido: quien tiene que recibirlo no lo ha aceptado.");
  expect(await tryOne.boundingBox()).toEqual(before);
  await page.request.post(`${RECEIVER}/accept`);
  await accessible(page, "the settings, with a notice that did not go out");

  // A kitchen without a hob cooks next to nothing. The menu says that is why it is short, and where to look.
  await kitchen.getByRole("button", { name: "Fuego" }).click();
  await expect(kitchen.getByRole("button", { name: "Fuego" })).toHaveAttribute("aria-pressed", "false");
  await page.goto("/");
  await expect(page.getByText(/Tu cocina deja fuera \d+ platos/)).toBeVisible();
  await accessible(page, "a menu the kitchen leaves short");
  await page.getByRole("link", { name: "Revisarla en ajustes" }).click();
  await page.getByRole("group", { name: "Cocina" }).getByRole("button", { name: "Fuego" }).click();
  await expect(page.getByRole("group", { name: "Cocina" }).getByRole("button", { pressed: true })).toHaveCount(7);

  // The menu leads to a guest for today, and gets them back at the table.
  await page.goto("/");
  await page.getByRole("link", { name: "Hoy come alguien más" }).click();
  await expect(page.getByRole("heading", { name: "Nuevo invitado" })).toBeVisible();
  await expect(page.getByRole("group", { name: "Viene" }).getByRole("button", { name: "Solo hoy" })).toHaveAttribute("aria-pressed", "true");
  await expect(page.getByRole("button", { name: "Guardar" })).toBeDisabled();
  await page.getByLabel("Nombre", { exact: true }).fill("Pau");
  await page.getByRole("group", { name: "Forma de comer" }).getByRole("button", { name: "Ni carne ni pescado" }).click();
  await accessible(page, "a guest for today");
  await fits(page);
  await page.getByRole("button", { name: "Guardar" }).click();

  await expect(page.getByRole("switch", { name: "Hoy come Pau" })).toBeChecked();
  // Whoever eats today stays at the table: a dish opened and left, and the application opened again.
  await page.getByRole("list").getByRole("link").first().click();
  await page.getByRole("link", { name: "Volver a la carta" }).click();
  await expect(page.getByRole("switch", { name: "Hoy come Pau" })).toBeChecked();
  await page.reload();
  await expect(page.getByRole("switch", { name: "Hoy come Pau" })).toBeChecked();
  // Switched off by the cook, they stay off.
  await page.getByRole("switch", { name: "Hoy come Pau" }).uncheck();
  await page.reload();
  await expect(page.getByRole("switch", { name: "Hoy come Pau" })).not.toBeChecked();

  await page.goto("/settings");
  await expect(page.getByText("Ni carne ni pescado. Una ración. Solo\u00a0hoy.")).toBeVisible();
  // What somebody wants from their food is asked of the owner alone. A guest who stays keeps no goal either.
  await page.getByRole("link", { name: "Pau", exact: true }).click();
  await expect(page.getByRole("group", { name: "Objetivo" })).toHaveCount(0);
  await page.getByRole("group", { name: "Viene" }).getByRole("button", { name: "A menudo" }).click();
  await page.getByRole("button", { name: "Guardar" }).click();
  await expect(page.getByText("Ni carne ni pescado. Una ración.", { exact: true })).toBeVisible();
  await page.getByRole("link", { name: "Pau", exact: true }).click();
  await expect(page.getByRole("heading", { name: "Pau" })).toBeVisible();
  await expect(page.getByRole("group", { name: "Objetivo" })).toHaveCount(0);
  await page.goto("/settings");
  await page.getByRole("link", { name: OWNER.name, exact: true }).click();
  await expect(page.getByRole("group", { name: "Objetivo" })).toBeVisible();
});

test("an address nobody serves leads home", async ({ page }) => {
  await signIn(page);
  for (const old of ["/despensa", "/ajustes/comensal/nuevo", "/nowhere"]) {
    await page.goto(old);
    await expect(page).toHaveURL("/");
    await expect(page.getByText("días de carta")).toBeVisible();
  }
});
