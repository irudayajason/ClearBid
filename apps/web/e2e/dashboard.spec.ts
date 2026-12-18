// P4-02 dashboard on the real tender, when one is loaded (skipped otherwise): the portfolio page, the tender
// overview, the M2 conflict with both sources, and a source opened on its page. Screenshots go to test-results/.
import { expect, test } from "@playwright/test";
import { openView, signIn } from "./ui";

const desk = { email: process.env.TIP_DEV_EMAIL!, password: process.env.TIP_DEV_PASSWORD! };
const TITLE = "Bank of Baroda: DPDP consent management platform";

test("dashboard, overview and conflicts on the Bank of Baroda tender", async ({ page }, info) => {
  test.skip(!desk.email, "set TIP_DEV_* logins (deploy/.env)");
  await page.setViewportSize({ width: 1440, height: 900 });
  await signIn(page, desk);
  await expect(page.locator(".tender-cards, .empty-state").first()).toBeVisible();          // the dashboard has loaded
  const link = page.getByRole("link", { name: TITLE });
  test.skip((await link.count()) === 0, "the Bank of Baroda tender is not loaded on this machine");
  await expect(page.getByLabel("Portfolio summary")).toBeVisible();
  await expect(page.getByRole("link", { name: /M1 browser test/ })).toHaveCount(0);
  await page.screenshot({ path: info.outputPath("1-portfolio.png"), fullPage: true });

  await link.click();
  await openView(page, "Overview");
  await expect(page.getByRole("heading", { name: "Key facts" })).toBeVisible();
  await expect(page.getByText("GeM bid number")).toBeVisible();
  await expect(page.getByLabel("Requirements by category")).toBeVisible();
  await page.screenshot({ path: info.outputPath("2-overview.png"), fullPage: true });

  await openView(page, /Conflicts/);
  const mse = page.getByTestId("conflict").filter({ hasText: "MSE relaxation" });
  await expect(mse).toBeVisible();
  await expect(mse).toContainText("No (GeM bid)");
  await expect(mse).toContainText("7.50 Crores");
  await page.screenshot({ path: info.outputPath("3-conflicts.png"), fullPage: true });

  await mse.getByRole("button", { name: "Show in document" }).nth(1).click();
  await expect(page.getByText("Page 77 of")).toBeVisible();
  await expect(page.getByTestId("highlight")).toBeVisible();
  await page.screenshot({ path: info.outputPath("4-source.png") });

  // A category bar on the overview opens the list filtered to that category.
  await openView(page, "Overview");
  await page.getByLabel("Requirements by category").getByRole("button", { name: /^Eligibility/ }).click();
  await expect(page.getByLabel("Category")).toHaveValue("eligibility");
  await expect(page.locator(".reqs .req-head").first()).toBeVisible();

  // P4-03 (D-007, FR-31): the checklist holds the 18 documents of the RFP's Annexure 01, each with its source.
  // Read only: this test never changes a status on the real tender.
  await openView(page, /Checklist/);
  const docs = page.locator(".check-group").filter({ hasText: "Documents the bid must contain" }).getByTestId("checklist-item");
  await expect(docs).toHaveCount(18);
  await expect(docs.filter({ hasText: "Integrity pact" })).toContainText("Annexure 20");
  await expect(page.locator(".check-group").filter({ hasText: "Proof for each eligibility criterion" })).toBeVisible();
  await page.screenshot({ path: info.outputPath("5-checklist.png"), fullPage: true });
  await docs.filter({ hasText: "Integrity pact" }).getByRole("button", { name: "Show in document" }).click();
  await expect(page.getByText("Page 73 of")).toBeVisible();
  await expect(page.getByTestId("highlight")).toBeVisible();

  // D-008: each document shows how long it took to read and to check with the model.
  const times = page.getByLabel("Processing time");
  await expect(times.first()).toBeVisible();
  await expect(times.first()).toContainText(/Read\s*\d+ (s|min)/);
  await page.locator(".ws-left").screenshot({ path: info.outputPath("6-timings.png") });
});
