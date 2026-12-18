// M1 journey (P3-05; Document 10 milestone M1): upload a GeM-like bid through the upload button, wait for the worker,
// open a field with its highlight, correct it, reload, see both values and the history; a viewer cannot review.
import { expect, test } from "@playwright/test";
import { gemLikeBid } from "./pdf";
import { archiveTender, createTender, openView, signIn, signOut } from "./ui";

const desk = { email: process.env.TIP_DEV_EMAIL!, password: process.env.TIP_DEV_PASSWORD! };
const viewer = { email: process.env.TIP_DEV_VIEWER_EMAIL!, password: process.env.TIP_DEV_VIEWER_PASSWORD! };

test("M1: upload, extract, display with evidence, correct, persist; viewer is read-only", async ({ page }) => {
  test.skip(!desk.email || !viewer.email, "set TIP_DEV_* logins (deploy/.env)");
  const tag = `e2e-${Date.now()}`;
  await signIn(page, desk);

  // Create a tender and upload through the real upload button.
  await createTender(page, `M1 browser test ${tag}`);
  const tenderUrl = page.url();
  await openView(page, "Requirements");
  await page.getByLabel("Document type").selectOption("bid_document");
  await page.getByLabel("Upload documents").setInputFiles({ name: `gem-like-${tag}.pdf`, mimeType: "application/pdf", buffer: gemLikeBid(tag) });
  await expect(page.locator(".docs .doc-name", { hasText: `gem-like-${tag}.pdf` })).toBeVisible();

  // The worker parses it; the workspace polls until the tender is ready.
  await expect(page.getByText("Ready for review")).toBeVisible({ timeout: 14 * 60_000 });
  await expect(page.getByText(/All \d+ pages read|pages recovered/)).toBeVisible();      // real worker: 1 page; mock: example CDR
  await expect(page.getByTestId("review-progress")).toContainText("0 of");

  // Open the first field that has evidence: page and highlight are shown.
  const first = page.locator(".reqs .req-head").filter({ hasNotText: "not stated" }).first();
  const label = ((await first.locator(".req-text").textContent()) ?? "").trim();
  await first.click();
  await expect(page.getByTestId("highlight")).toBeVisible();
  await expect(page.locator(".quote")).not.toBeEmpty();

  // Correct it: number fields keep a number, text fields get a marked value.
  await page.getByRole("button", { name: "Correct" }).click();
  const input = page.getByLabel("Correct value");
  const numeric = (await input.getAttribute("inputmode")) === "decimal";
  const current = await input.inputValue();
  const corrected = numeric ? current : `${current} (checked ${tag})`;
  await input.fill(corrected);
  await page.getByLabel("Reason").selectOption("other");
  await page.getByLabel("Comment").fill(`browser test ${tag}`);
  await page.getByRole("button", { name: "Save correction" }).click();
  await expect(page.getByTestId("corrected-value")).toContainText(corrected.replace(/,/g, ""));
  await expect(page.getByTestId("review-progress")).toContainText("1 of");

  // Reload: the correction persists beside the untouched original, with history naming the reviewer.
  await page.reload();
  await page.locator(".reqs .req-head").filter({ hasText: label }).first().click();
  const panel = page.getByTestId("review-panel");
  await expect(panel.getByText("Extracted by the system")).toBeVisible();
  await expect(panel.getByText(label)).toBeVisible();
  await expect(page.getByTestId("corrected-value")).toContainText(corrected.replace(/,/g, ""));
  await expect(panel.locator(".history")).toContainText("Corrected by");
  await expect(panel.locator(".history")).toContainText(`browser test ${tag}`);

  // Test runs must not clutter the tender list (D-006): archive it. It stays readable by its link.
  await archiveTender(page);
  await expect(page.getByText(/^Archived /)).toBeVisible();

  // A viewer sees the state and history but cannot review or upload. A tender opens on its steps.
  await signOut(page);
  await signIn(page, viewer);
  await expect(page.getByRole("link", { name: `M1 browser test ${tag}` })).toHaveCount(0);
  await page.goto(tenderUrl.split("?")[0]);
  await openView(page, "Overview");
  await expect(page.getByRole("heading", { name: "Key facts" })).toBeVisible();
  await openView(page, "Requirements");
  await page.locator(".reqs .req-head").filter({ hasText: label }).first().click();
  await expect(page.getByTestId("review-panel").locator(".history")).toContainText("Corrected by");
  await expect(page.getByRole("button", { name: "Approve" })).toHaveCount(0);
  await expect(page.getByText("You can see this review but not change it.")).toBeVisible();
  await expect(page.getByLabel("Upload documents")).toHaveCount(0);
});
