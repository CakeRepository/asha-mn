import { chromium } from "@playwright/test";
import AxeBuilder from "@axe-core/playwright";
import fs from "node:fs";
const records = JSON.parse(fs.readFileSync("public/data/index.json")).records;
const paths = [
  "Home",
  "Records",
  "Meetings",
  "Money",
  "Votes",
  "Campaigns",
  "Officials",
  "Evidence",
  "Compare",
  "Sources",
  ...Array.from(new Set(records.map((r) => r.kind))).map(
    (k) => "record/" + records.find((r) => r.kind === k).id,
  ),
];
const browser = await chromium.launch();
const ctx = await browser.newContext({ viewport: { width: 360, height: 790 } });
const page = await ctx.newPage();
let bad = 0;
page.on("pageerror", (e) => {
  bad++;
  console.log(e.message);
});
for (const id of paths) {
  await page.goto("https://cakerepository.github.io/asha-mn/#" + id);
  await page.locator("main h1").first().waitFor({ timeout: 12000 });
  await page.waitForTimeout(130);
  if (
    await page.evaluate(() => document.documentElement.scrollWidth > innerWidth)
  ) {
    bad++;
    console.log("overflow", id);
  }
  const check = await new AxeBuilder({ page })
    .withTags(["wcag2a", "wcag2aa", "wcag21aa", "wcag22aa"])
    .analyze();
  for (const v of check.violations) {
    bad++;
    console.log(id, v.id, v.nodes[0].target, v.nodes[0].failureSummary);
  }
}
console.log("Checked", paths.length, "issues", bad);
await browser.close();
if (bad) process.exitCode = 1;
