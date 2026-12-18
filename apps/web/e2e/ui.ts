// Shared steps for the browser journeys, written for the 4 Dec 2026 layout: two-step sign-in, the tender views as
// bubbles with a "More" menu, the account menu behind the avatar, and "create with a title" folded on the home page.
import { expect, type Page } from "@playwright/test";

export async function signIn(page: Page, who: { email: string; password: string }) {
  await page.goto("/");
  await page.getByLabel("Email").fill(who.email);
  await page.getByLabel("Password").fill(who.password);
  await page.getByRole("button", { name: "Sign in" }).click();
  const code = page.getByLabel("One-time code");
  const home = page.getByRole("heading", { name: "Tenders" });
  await expect(code.or(home)).toBeVisible();
  if (await code.isVisible()) {
    // Fixed-code mode (TIP_OTP_FIXED_CODE) or development mode, where the screen shows the code.
    // Read the on-screen code only when the note is there; textContent() on a missing element waits until the test times out.
    const note = page.locator(".dev-note strong");
    const shown = (await note.count()) ? await note.textContent() : null;
    await code.fill(process.env.TIP_OTP_FIXED_CODE || shown || "");
    await page.getByRole("button", { name: "Continue" }).click();
  }
  await expect(home).toBeVisible();
}

export async function signOut(page: Page) {
  await page.getByRole("button", { name: /account menu/ }).click();
  await page.getByRole("menuitem", { name: "Sign out" }).click();
}

export async function createTender(page: Page, title: string) {
  await page.getByRole("button", { name: "Or create with a title" }).click();
  await page.getByLabel("Tender title").fill(title);
  await page.getByRole("button", { name: "Create tender" }).click();
  await expect(page.getByRole("heading", { name: title })).toBeVisible();
}

/** A tender view: a bubble in the row, or an entry in its "More" menu. */
export async function openView(page: Page, name: string | RegExp) {
  // count() does not wait, so wait for the tender's tab row first; otherwise a slow load sends us to the More menu.
  await expect(page.getByRole("tablist").first()).toBeVisible();
  const tab = page.getByRole("tab", { name });
  if (await tab.count()) return tab.first().click();
  await page.getByRole("button", { name: /^More/ }).click();
  await page.getByRole("menuitem", { name }).click();
}

export async function archiveTender(page: Page) {
  await page.getByRole("button", { name: /^More/ }).click();
  await page.getByRole("menuitem", { name: "Archive tender" }).click();
}
