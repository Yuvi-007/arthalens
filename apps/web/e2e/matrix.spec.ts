import { readFileSync } from "node:fs";
import { expect, test } from "@playwright/test";

test("build a matrix, open a cell's source, move with the keyboard, export to Excel", async ({ page }) => {
  test.setTimeout(180_000);
  await page.goto("/workspace");
  await page.getByRole("button", { name: "Matrix", exact: true }).click();
  await expect(page).toHaveURL(/\/matrix$/);
  await page.getByRole("button", { name: "Run matrix" }).click();

  const cells = page.getByTestId("matrix-cell");
  await expect(cells).toHaveCount(6);
  await expect(page.locator('[data-testid=matrix-cell][data-status="pending"]')).toHaveCount(0, { timeout: 150_000 });

  // HDFC Bank row: the YoY figure comes from the sandbox, not the model.
  const hdfcRow = page.getByRole("row", { name: /HDFC Bank/ });
  await expect(hdfcRow).toContainText("4.66%");
  await expect(hdfcRow).toContainText("worked out:");
  // Bajaj Finserv has no prior-year net profit fact: shown honestly, not invented.
  await expect(page.getByRole("row", { name: /Bajaj Finserv/ })).toContainText("Not disclosed");

  await hdfcRow.getByTestId("citation-chip").first().click();
  await expect(page.getByTestId("citation-box")).toBeVisible();
  await page.keyboard.press("Escape");

  const first = cells.first();
  await first.focus();
  await page.keyboard.press("ArrowRight");
  await expect(page.locator('[data-cell="0-1"]')).toBeFocused();

  const download = page.waitForEvent("download");
  await page.getByRole("button", { name: "Export to Excel" }).click();
  const file = await download;
  expect(file.suggestedFilename()).toMatch(/^retailedge-matrix-\d{4}-\d{2}-\d{2}\.xlsx$/);
  const bytes = readFileSync(await file.path());
  expect(bytes.subarray(0, 2).toString()).toBe("PK"); // a real .xlsx (zip) archive
});

test("an Excel citation link opens the cited page directly", async ({ page }) => {
  const cite = "[1a25f460842bbd8e:2:270.76,360.96,300.54,365.84]";
  await page.goto(`/?cite=${encodeURIComponent(cite)}`);
  // Old Excel links point at the homepage; they must land in the workspace with the citation kept.
  await expect.poll(() => new URL(page.url()).pathname).toBe("/workspace");
  expect(new URL(page.url()).searchParams.get("cite")).toBe(cite);
  await expect(page.getByTestId("citation-box")).toBeVisible();
  await expect(page.getByText(/page 2 of [0-9]+/)).toBeVisible();
});
