import { expect, test } from "@playwright/test";

test("ask, stream, open a citation and land on the highlighted box", async ({ page }) => {
  const ranges: number[] = [];
  page.on("response", (r) => {
    if (r.url().includes(":8333/") && r.status() === 206) ranges.push(r.status());
  });
  await page.goto("/workspace");
  await page.getByLabel("Question about the indexed filings").fill("What is HDFC Bank's gross NPA ratio?");
  await page.getByRole("button", { name: "Ask" }).click();

  const chip = page.getByTestId("citation-chip").first();
  await expect(chip).toBeVisible();
  await expect(chip).toContainText("HDFC Bank");
  await chip.click();

  const box = page.getByTestId("citation-box");
  await expect(box).toBeVisible();
  const label = (await chip.textContent()) ?? "";
  const cited = Number(/:p(\d+)/.exec(label)?.[1]);
  await expect(page.getByText(new RegExp(`page ${cited} of [0-9]+`))).toBeVisible();

  // The box sits inside its page and inside the visible scroll area.
  // The highlight remounts when the viewer settles its width, so measure until all three exist.
  const pageEl = page.locator(`[data-page="${cited}"]`);
  const measure = () =>
    Promise.all([box.boundingBox(), pageEl.boundingBox(), page.getByTestId("pdf-scroller").boundingBox()]);
  let rects: Awaited<ReturnType<typeof measure>> = [null, null, null];
  await expect
    .poll(async () => {
      rects = await measure();
      return rects.every(Boolean);
    })
    .toBe(true);
  const [b, p, s] = rects;
  expect(b!.x).toBeGreaterThanOrEqual(p!.x - 1);
  expect(b!.x + b!.width).toBeLessThanOrEqual(p!.x + p!.width + 1);
  expect(b!.y - p!.y).toBeGreaterThanOrEqual(-1);
  expect(b!.y + b!.height - (p!.y + p!.height)).toBeLessThanOrEqual(1);
  // Smooth scrolling may still be running: wait until the box centre settles inside the viewer.
  await expect
    .poll(async () => {
      const r = await box.boundingBox();
      return r ? r.y + r.height / 2 : -1;
    })
    .toBeGreaterThan(s!.y);
  await expect
    .poll(async () => {
      const r = await box.boundingBox();
      return r ? r.y + r.height / 2 : Number.POSITIVE_INFINITY;
    })
    .toBeLessThan(s!.y + s!.height);
  await expect(page.locator(`[data-page="${cited}"] canvas`)).toBeVisible();
  expect(ranges.length).toBeGreaterThan(0); // pdf.js streamed with HTTP range requests

  await page.keyboard.press("Escape");
  await expect(box).toHaveCount(0);
  await page.keyboard.press("j");
  await expect(page.getByTestId("citation-box")).toBeVisible();
});

test("advice questions are refused", async ({ page }) => {
  await page.goto("/workspace");
  await page.getByLabel("Question about the indexed filings").fill("Should I buy HDFC Bank shares?");
  await page.keyboard.press("Enter");
  await expect(page.getByText("Not answered: this asks for investment advice.")).toBeVisible();
  await expect(page.getByTestId("citation-chip")).toHaveCount(0);
});

test("companies without filings are not disclosed", async ({ page }) => {
  await page.goto("/workspace");
  await page.getByLabel("Question about the indexed filings").fill("What was Infosys's revenue this quarter?");
  await page.keyboard.press("Enter");
  await expect(page.getByText("Not disclosed in indexed filings.")).toBeVisible();
  await expect(page.getByText("RetailEdge has no filings for that company yet.")).toBeVisible();
});

test("Ctrl+K focuses the question field", async ({ page }) => {
  await page.goto("/workspace");
  // The workspace is a lazy route chunk: wait for it before pressing the shortcut.
  await expect(page.getByLabel("Question about the indexed filings")).toBeVisible();
  await page.locator("body").click();
  await page.keyboard.press("Control+k");
  await expect(page.getByLabel("Question about the indexed filings")).toBeFocused();
});
