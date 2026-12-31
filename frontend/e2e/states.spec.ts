import { expect, test, type Page } from "@playwright/test";
import { accessible, fits, signIn } from "./helpers";

// What a screen shows in a state this run's server cannot be in. The server's answer is put in its place,
// and everything else is the real application. The service worker is kept out, so that the answer put in
// place is the one the page gets.
test.use({ serviceWorkers: "block" });

const notices = (page: Page) => page.locator("section", { has: page.getByRole("heading", { name: "Avisos", exact: true }) });

/** A day of the household's calendar, so many days back. */
const day = (ago: number) => new Date(Date.now() - ago * 86_400_000).toLocaleDateString("sv-SE", { timeZone: "Europe/Madrid" });

test("a server never told where to send notices says so, and offers nothing to press", async ({ page }) => {
  await signIn(page);
  await page.route("**/api/v1/notices", (route) => route.fulfill({ json: { on: false, hour: 10, last: null } }));
  await page.goto("/settings");
  const said = notices(page);
  await expect(said.getByText(/^Están sin conectar: el servidor no sabe adónde enviarlos\. Díselo con GOODFOOD_NOTIFY_URL/)).toBeVisible();
  await expect(said.getByRole("button")).toHaveCount(0);
  await accessible(page, "the settings, with notices not connected");
  await fits(page);
});

test("a notice that did not get through is set apart, and said as it stands", async ({ page }) => {
  await signIn(page);
  const message = "Te queda 1 día de carta. Toca compra. La lista ya está hecha.";
  let last = { day: day(0), message, sent: false };
  await page.route("**/api/v1/notices", (route) => route.fulfill({ json: { on: true, hour: 10, last } }));
  await page.goto("/settings");
  const said = notices(page);
  // Today's is still being tried, every quarter of an hour.
  await expect(said.getByText(`El último, hoy: «${message}»`)).toBeVisible();
  await expect(said.getByRole("alert")).toHaveText("Todavía no consigo entregarlo: lo sigo intentando.");
  await accessible(page, "the settings, with a notice that has not got through yet");
  await fits(page);

  // One of a day gone by is not tried any more.
  last = { ...last, day: day(3) };
  await page.reload();
  await expect(said.getByText(`El último, hace 3 días: «${message}»`)).toBeVisible();
  await expect(said.getByRole("alert")).toHaveText("No conseguí entregarlo.");

  // And one that got through has nothing set apart.
  last = { ...last, sent: true };
  await page.reload();
  await expect(said.getByText(`El último, hace 3 días: «${message}»`)).toBeVisible();
  await expect(said.getByRole("alert")).toHaveCount(0);
});
