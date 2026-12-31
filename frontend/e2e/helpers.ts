import AxeBuilder from "@axe-core/playwright";
import { expect, type Page } from "@playwright/test";

/** The owner every run starts with. The first test claims the goodfood under this name. */
export const OWNER = { name: "Luz", password: "una contraseña larga" };

/** Where this run's goodfood sends its notices: a receiver of the run's own (see receiver.ts). */
export const RECEIVER = "http://127.0.0.1:8796";

/**
 * Fails on a serious or critical WCAG 2.2 AA finding on what the page shows now.
 *
 * The size of what a thumb has to hit is measured here and not by axe. Its rule also counts a control as too
 * small while the tabs at the foot of the screen happen to cover part of it, which changes with every scroll
 * and says nothing about the control.
 */
export async function accessible(page: Page, name: string) {
  const results = await new AxeBuilder({ page })
    .withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"])
    .disableRules(["target-size"])
    .analyze();
  const blocking = results.violations.filter((found) => found.impact === "serious" || found.impact === "critical");
  const where = (found: (typeof blocking)[number]) => found.nodes.map((node) => node.target.join(" ")).join(", ");
  expect(blocking.map((found) => `${name}: ${found.id} at ${where(found)}`)).toEqual([]);

  // 24 by 24 at least (WCAG 2.2, 2.5.8). A link inside a sentence is as tall as its line, and is exempt.
  // What counts is where a tap lands on the control, which is often larger than its box: the name of a row
  // of the menu answers for the whole row. So each control is brought to the middle of the screen and felt
  // for, a pixel at a time, up, down and to each side.
  const small = await page.evaluate(() => {
    const scrolled = window.scrollY;
    const within: ParentNode = document.querySelector("dialog[open]") ?? document;
    const found: string[] = [];
    for (const control of within.querySelectorAll<HTMLElement>('a[href], button, input, select, textarea, [role="switch"]')) {
      if (control.getClientRects().length === 0 || getComputedStyle(control).display === "inline") continue;
      control.scrollIntoView({ block: "center", inline: "nearest" });
      const box = control.getBoundingClientRect();
      const x = box.left + box.width / 2;
      const y = box.top + box.height / 2;
      const lands = (px: number, py: number) => {
        const hit = document.elementFromPoint(px, py);
        return hit !== null && (hit === control || control.contains(hit));
      };
      let [width, height] = [box.width, box.height];
      if (lands(x, y)) {
        const reach = (dx: number, dy: number) => {
          let far = 0;
          while (far < 24 && lands(x + dx * (far + 1), y + dy * (far + 1))) far += 1;
          return far;
        };
        width = reach(-1, 0) + reach(1, 0) + 1;
        height = reach(0, -1) + reach(0, 1) + 1;
      }
      if (width < 24 || height < 24) {
        const said = (control.getAttribute("aria-label") ?? control.textContent ?? "").trim().slice(0, 30);
        found.push(`${control.tagName.toLowerCase()} "${said}" takes a tap on ${Math.round(width)} by ${Math.round(height)}`);
      }
    }
    window.scrollTo(0, scrolled);
    return found;
  });
  expect(small.map((one) => `${name}: ${one}`)).toEqual([]);
}

/** Comes in as the owner: claims the goodfood when nobody has yet, and signs in to it otherwise. */
export async function signIn(page: Page) {
  await page.goto("/");
  const claim = page.getByRole("button", { name: "Quedármela", exact: true });
  const enter = page.getByRole("button", { name: "Entrar", exact: true });
  await expect(claim.or(enter)).toBeVisible();
  const nobodyYet = await claim.isVisible();
  if (nobodyYet) await page.getByLabel("Tu nombre").fill(OWNER.name);
  await page.getByLabel("Contraseña", { exact: true }).fill(OWNER.password);
  await (nobodyYet ? claim : enter).click();
  await expect(page.getByRole("navigation", { name: "Secciones" })).toBeVisible();
}

/** Asks the server something as the page would, with the session the page holds. */
export async function tell<Answer = unknown>(page: Page, method: string, path: string, body: unknown = {}) {
  return page.evaluate(
    async ([method, path, body]) => {
      const answer = await fetch(path as string, {
        method: method as string,
        headers: { "Content-Type": "application/json" },
        body: method === "GET" ? undefined : JSON.stringify(body),
      });
      if (!answer.ok) throw new Error(`${method} ${path}: ${answer.status}`);
      return answer.status === 204 ? null : answer.json();
    },
    [method, path, body] as const,
  ) as Promise<Answer>;
}

/** Fills the pantry in one go, as a walk through the kitchen would: each food seen, and plenty of it. */
export async function stock(page: Page, foods: string[]) {
  await tell(page, "POST", "/api/v1/pantry/review", { seen: foods.map((food_id) => ({ food_id, level: "plenty" })) });
}

/** Nothing on the page is wider than the screen. */
export async function fits(page: Page) {
  const wider = await page.evaluate(
    () => [...document.querySelectorAll("body *")].filter((el) => el.getBoundingClientRect().right > window.innerWidth + 1).length,
  );
  expect(wider).toBe(0);
}
