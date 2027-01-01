import { test, expect } from "@playwright/test";
import AxeBuilder from "@axe-core/playwright";
import fs from "node:fs";
const records = JSON.parse(
  fs.readFileSync("public/data/index.json", "utf8"),
).records;
test("home, search, direct record, evidence, dark mode", async ({
  page,
}, info) => {
  await page.goto("./");
  await expect(page.locator("h1")).toContainText("Government");
  await page.screenshot({ path: "test-results/" + info.project.name + ".png" });
  const check = async () => {
    expect(
      await page.evaluate(
        () => document.documentElement.scrollWidth <= innerWidth,
      ),
    ).toBeTruthy();
    const result = await new AxeBuilder({ page })
      .withTags(["wcag2a", "wcag2aa", "wcag21aa", "wcag22aa"])
      .analyze();
    expect(
      result.violations.map((v) => [
        v.id,
        v.nodes[0].target,
        v.nodes[0].failureSummary,
      ]),
    ).toEqual([]);
  };
  await check();
  const item = records.find((r) => r.kind === "Contract");
  await page.getByRole("searchbox").fill(item.title);
  await page.getByRole("button", { name: "Search", exact: true }).click();
  await page
    .locator('a[href="#record/' + item.id + '"]')
    .first()
    .click();
  await page.reload();
  await expect(page.getByText("Open original")).toHaveAttribute(
    "href",
    /^https:/,
  );
  await page.getByRole("button", { name: "Dark mode" }).click();
  await check();
  await page.goto("./#Records?q=zzzzzzzzzzzzzzzzz");
  await expect(page.getByText("Data unavailable")).toBeVisible();
});
test("votes, totals, comparisons and coverage", async ({ page }) => {
  await page.goto("./#Money");
  const total = records
    .filter((r) => r.kind === "Contract")
    .reduce((n, r) => n + r.amount, 0);
  await expect(page.getByText("Selected contract approvals")).toContainText(
    (total / 100).toLocaleString("en-US", {
      style: "currency",
      currency: "USD",
      minimumFractionDigits: total % 100 ? 2 : 0,
    }),
  );
  await page.getByText("Selected contract approvals").click();
  await expect(
    page
      .locator(".panel")
      .filter({ hasText: "Selected contract approvals" })
      .locator(".row")
      .first(),
  ).toBeVisible();
  await page.goto("./#Votes?place=Minneapolis");
  await page.locator(".row").first().click();
  await expect(page.locator(".roll b").first()).toBeVisible();
  await page.goto("./#Compare");
  await expect(page.locator("ins,del").first()).toBeVisible();
  await page.goto("./#Sources");
  await expect(page.locator(".source").first()).toBeVisible();
  for (const city of new Set(records.map((r) => r.place))) {
    await page.goto("./#Records?place=" + city);
    await expect(page.locator(".row")).toHaveCount(
      Math.min(12, records.filter((r) => r.place === city).length),
    );
    await expect(page.locator(".row").first()).toContainText(String(city));
  }
});
test("evidence, official links and budget trail", async ({ page }) => {
  await page.goto("./#Evidence");
  const comparison = JSON.parse(
    fs.readFileSync("public/data/evidence.json", "utf8"),
  ).comparisons[0];
  await expect(
    page.getByText(comparison.growth + "%", { exact: true }),
  ).toBeVisible();
  await page.getByText("Follow the budget timeline").click();
  await expect(page.locator("article h1")).toBeVisible();
  await expect(page.getByText(/Vetoed by Mayor/).first()).toBeVisible();
  await page.goto("./#Officials");
  const person = records.find(
    (r) => r.legId && records.some((b) => b.authorIds?.includes(r.legId)),
  );
  await page.getByRole("searchbox").fill(person.title);
  await page.getByRole("searchbox").press("Enter");
  await page.locator('a[href="#record/' + person.id + '"]').click();
  await expect(page.locator("article .row").first()).toBeVisible();
  await page.goto("./#Sources");
  await page.locator(".source summary").first().click();
  await expect(page.locator("details[open] a").first()).toHaveAttribute(
    "href",
    /^https:/,
  );
  await expect
    .poll(() =>
      page.evaluate(() => document.documentElement.scrollWidth <= innerWidth),
    )
    .toBeTruthy();
});
test("long source text and revisions are keyboard accessible", async ({
  page,
}) => {
  const long = records.find((r) => r.kind === "Bill version");
  for (const url of ["./#Compare", "./#record/" + long.id]) {
    await page.goto(url);
    const text = page.locator(".excerpt").first();
    await text.focus();
    await expect(text).toBeFocused();
    await page.keyboard.press("PageDown");
    const result = await new AxeBuilder({ page })
      .withRules(["scrollable-region-focusable"])
      .analyze();
    expect(result.violations).toEqual([]);
  }
});
test("campaign scope, city bulletin links and dated profiles", async ({
  page,
}) => {
  await page.goto("./#Campaigns");
  await expect(
    page.getByText(/itemized campaign expenditures only/),
  ).toBeVisible();
  await page.locator(".row").first().click();
  await expect(page.locator("article")).toContainText("Committee disclosure");
  const refs = records.find(
    (r) =>
      r.refs?.length &&
      records.some((v) => v.place === r.place && r.refs.includes(v.group)),
  );
  await page.goto("./#record/" + refs.id);
  await expect(page.locator("article .row").first()).toBeVisible();
  const term = records.find((r) => r.place === "Savage" && r.term);
  await page.goto("./#record/" + term.id);
  await expect(page.locator("article")).toContainText(term.term.end);
  const response = await page.request.get("./data/directories.json");
  expect(
    (await response.json()).Savage.items.some(
      (x) => x.name === term.title && x.end === term.term.end,
    ),
  ).toBeTruthy();
});
