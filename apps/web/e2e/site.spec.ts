import { expect, test } from "@playwright/test";

const PAGES = [
  { path: "/", title: "RetailEdge: answers from company filings, with proof" },
  { path: "/product", title: "Product tour | RetailEdge" },
  { path: "/filings", title: "Filing explorer | RetailEdge" },
  { path: "/how-it-works", title: "How it works | RetailEdge" },
  { path: "/trust", title: "Test results and safety | RetailEdge" },
];

for (const { path, title } of PAGES) {
  test(`${path} renders with SEO tags, landmarks and no sideways scroll`, async ({ page }, info) => {
    const errors: string[] = [];
    page.on("pageerror", (e) => errors.push(e.message));
    await page.goto(path);
    await expect(page).toHaveTitle(title);
    await expect(page.getByRole("heading", { level: 1 })).toHaveCount(1);
    await expect(page.locator('link[rel="canonical"]')).toHaveAttribute("href", new RegExp(`${path === "/" ? "/" : path}$`));
    await expect(page.locator('meta[name="description"]')).toHaveAttribute("content", /.{60,}/);
    await expect(page.locator('meta[property="og:title"]')).toHaveAttribute("content", title);
    await expect(page.getByRole("navigation", { name: "Main" })).toBeVisible();
    await expect(page.getByRole("main")).toBeVisible();
    await expect(page.getByRole("contentinfo")).toBeAttached();

    const overflow = await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
    expect(overflow).toBeLessThanOrEqual(0);

    await page.waitForTimeout(400); // let the page transition settle before the screenshot
    await info.attach(`${info.project.name}${path.replace(/\//g, "_") || "_home"}.png`, {
      body: await page.screenshot({ fullPage: true }),
      contentType: "image/png",
    });
    expect(errors).toEqual([]);
  });
}

test("robots.txt and sitemap.xml are served", async ({ request }) => {
  const robots = await request.get("/robots.txt");
  expect(await robots.text()).toContain("Disallow: /workspace");
  const sitemap = await request.get("/sitemap.xml");
  expect(await sitemap.text()).toContain("/how-it-works</loc>");
});

test("the hero demo shows where a number comes from", async ({ page }) => {
  await page.goto("/");
  await page.getByRole("button", { name: "1.11%" }).click();
  await expect(page.getByRole("article", { name: /page 21/ })).toBeVisible();
});

test("navigation works on this screen size", async ({ page }, info) => {
  await page.goto("/");
  if (info.project.name === "tablet") {
    await page.getByRole("button", { name: "Open menu" }).click();
    await page.locator("#site-drawer").getByRole("link", { name: /How it works/ }).click();
  } else {
    await page.getByRole("button", { name: "Explore" }).click();
    await page.getByRole("link", { name: /How it works/ }).first().click();
  }
  await expect(page).toHaveURL(/\/how-it-works$/);
  await expect(page.getByRole("heading", { level: 1 })).toHaveText("From a filing to a sentence you can check");
});

test("Ctrl K opens quick jump and goes to a page", async ({ page }) => {
  await page.goto("/");
  await page.getByRole("heading", { level: 1 }).click(); // focus the page without following a link
  await page.keyboard.press("Control+k");
  await page.getByRole("combobox", { name: "Search pages and example questions" }).fill("trust");
  await page.keyboard.press("Enter");
  await expect(page).toHaveURL(/\/trust$/);
});

test("the theme choice carries into the workspace", async ({ page }) => {
  await page.goto("/");
  const before = await page.evaluate(() => document.documentElement.dataset.theme);
  await page.getByRole("button", { name: /Switch to (light|dark) theme/ }).click();
  const after = await page.evaluate(() => document.documentElement.dataset.theme);
  expect(after).not.toBe(before);
  await page.goto("/workspace");
  await expect.poll(() => page.evaluate(() => document.documentElement.dataset.theme)).toBe(after);
});

test("a question from the filing explorer runs in the workspace", async ({ page }) => {
  await page.goto("/filings");
  await page.getByRole("link", { name: "What is HDFC Bank's gross NPA ratio?" }).click();
  await expect(page).toHaveURL(/\/workspace\?q=/);
  await expect(page.getByRole("heading", { level: 1, name: "What is HDFC Bank's gross NPA ratio?" })).toBeVisible();
  await expect(page.getByTestId("citation-chip").first()).toBeVisible();
});

test("unknown pages show the 404", async ({ page }) => {
  await page.goto("/does-not-exist");
  await expect(page.getByRole("heading", { level: 1 })).toHaveText("This page isn't in any filing");
  await expect(page.locator('meta[name="robots"]')).toHaveAttribute("content", "noindex, nofollow");
});
