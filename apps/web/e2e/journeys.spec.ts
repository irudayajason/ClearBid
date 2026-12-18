// P8 (D-015, T-410): browser journeys through the screens added in P4-04 to P7, on the dev stack.
// Nothing on the real tender is changed: it is only read. Writes happen on a throwaway tender (cancelled, then archived)
// and a temporary company record (retired at the end), so the real eligibility results are not affected.
import { expect, test, type Page } from "@playwright/test";
import { archiveTender, createTender, openView, signIn as signInAs } from "./ui";

const desk = { email: process.env.TIP_DEV_EMAIL!, password: process.env.TIP_DEV_PASSWORD! };
const REAL = "Bank of Baroda: DPDP consent management platform";

async function signIn(page: Page) {
  await page.setViewportSize({ width: 1440, height: 900 });
  await signInAs(page, desk);
}

test("a new tender: decision tab, cancel with a reason, read-only afterwards, found by search", async ({ page }, info) => {
  test.skip(!desk.email, "set TIP_DEV_* logins (deploy/.env)");
  await signIn(page);
  const title = `E2E journey ${Date.now()}`;
  await createTender(page, title);
  await openView(page, "Decision");
  await expect(page.getByRole("heading", { name: "Bid or no bid" })).toBeVisible();
  await expect(page.getByText("Nothing blocks a bid.")).toBeVisible();
  await page.screenshot({ path: info.outputPath("1-decision-new.png"), fullPage: true });

  const cancel = page.getByRole("button", { name: "Cancel the tender" });
  await page.getByLabel("Reason for the move").fill("E2E journey: test tender");
  await cancel.click();
  await expect(page.getByText(/This tender is closed \(Cancelled\)/)).toBeVisible();
  await expect(page.locator(".history")).toContainText("E2E journey: test tender");
  await page.screenshot({ path: info.outputPath("2-closed.png"), fullPage: true });

  await page.getByRole("link", { name: "Tenders" }).first().click();
  await page.getByLabel("Find a tender").fill(title);
  await page.getByRole("button", { name: "Find" }).click();
  await expect(page.locator(".archived-list").getByRole("link", { name: title })).toBeVisible();
  await page.locator(".archived-list").getByRole("link", { name: title }).click();          // the search result, not the portfolio row
  await expect(page.getByText(/This tender is closed \(Cancelled\)\. It is read-only/)).toBeVisible();   // loaded, and read-only
  await expect(page.getByLabel("Upload documents")).toHaveCount(0);
  await archiveTender(page);
  await expect(page.getByText(/Archived/)).toBeVisible();
});

test("the real tender: brief, eligibility, compliance and tasks are readable", async ({ page }, info) => {
  test.skip(!desk.email, "set TIP_DEV_* logins (deploy/.env)");
  await signIn(page);
  const link = page.getByRole("link", { name: REAL });
  test.skip((await link.count()) === 0, "the Bank of Baroda tender is not loaded on this machine");
  await link.click();
  await openView(page, "Decision");
  await expect(page.getByRole("heading", { name: "Eligibility against the company records" })).toBeVisible();
  await expect(page.getByTestId("elig-row").first()).toBeVisible();
  await expect(page.getByRole("heading", { name: "Where it stands" })).toBeVisible();
  await page.screenshot({ path: info.outputPath("3-brief-real.png"), fullPage: true });
  await openView(page, "Compliance");
  await expect(page.getByRole("heading", { name: "Compliance against our documents" })).toBeVisible();
  await expect(page.getByRole("button", { name: "Compliance sheet (Excel)" })).toBeVisible();
  await openView(page, "Tasks");
  await expect(page.getByRole("heading", { name: "Assign work" })).toBeVisible();
  await expect(page.locator(".pick-list li").first()).toBeVisible();
  await page.screenshot({ path: info.outputPath("4-tasks-real.png"), fullPage: true });
});

test("company records, library, my tasks, improvement and administration pages", async ({ page }, info) => {
  test.skip(!desk.email, "set TIP_DEV_* logins (deploy/.env)");
  await signIn(page);
  await page.getByRole("link", { name: "Company" }).click();
  await expect(page.getByRole("heading", { name: "Evidence library" })).toBeVisible();
  await page.getByRole("radio", { name: /Facts/ }).click();
  await expect(page.getByRole("heading", { name: "Company records" })).toBeVisible();
  await page.getByLabel("Record kind").selectOption("certification");
  const name = `E2E certificate ${Date.now()}`;
  await page.getByLabel("Record title").fill(name);
  await page.getByLabel("Valid to").fill("2025-01-31");
  await page.getByRole("button", { name: "Add record" }).click();
  const row = page.getByTestId("evidence-row").filter({ hasText: name });
  await expect(row).toContainText("Expired");
  await page.screenshot({ path: info.outputPath("5-company.png"), fullPage: true });
  await row.getByRole("button", { name: "Retire" }).click();
  await expect(page.getByTestId("evidence-row").filter({ hasText: name })).toHaveCount(0);

  await page.getByRole("link", { name: "My tasks" }).click();
  await expect(page.getByRole("heading", { name: "My tasks" })).toBeVisible();
  await expect(page.getByRole("heading", { name: "Waiting for your review" })).toBeVisible();

  await page.getByRole("link", { name: "Improvement" }).click();
  await expect(page.getByRole("heading", { name: "Intelligence packs" })).toBeVisible();
  await expect(page.getByRole("heading", { name: "Corrections from review" })).toBeVisible();

  await page.getByRole("link", { name: "Administration" }).click();
  await expect(page.getByRole("heading", { name: "Administration" })).toBeVisible();
  await expect(page.getByTestId("user-row").first()).toBeVisible();
  await page.screenshot({ path: info.outputPath("6-admin.png"), fullPage: true });
});
