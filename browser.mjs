import { chromium } from "playwright-core";
import { base, listener } from "./fixture.mjs";
const browser = await chromium.launch({
  channel: process.env.BROWSER_CHANNEL || "msedge",
  headless: true,
});
try {
  const page = await browser.newPage();
  page.setDefaultTimeout(6000);
  page.on("pageerror", (e) => console.error(e));
  await page.goto(base);
  for (let [key, value] of Object.entries({
    email: "demo@example.com",
    password: "test-password",
    address: "Central",
    budget: "1200",
  }))
    await page.fill("[name=" + key + "]", value);
  await page.click("#account .primary");
  async function send(text) {
    await page.fill("[name=message]", text);
    await page.click("#compose .primary");
  }
  await send("dosa");
  await page.waitForSelector("#lines p");
  await send("make it two");
  await page.locator("#lines").getByText("2 ×").waitFor();
  await send("yes");
  await page.locator("#status").getByText("PLACED").waitFor();
  await page.setViewportSize({ width: 375, height: 810 });
  console.log(
    "Mobile width",
    await page.evaluate(() => document.body.scrollWidth),
  );
  console.log(await page.innerText("#status"));
} finally {
  await browser.close();
  listener.close();
}
