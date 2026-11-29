import { expect, test } from "@playwright/test";

test("Templates page and dock template section render without CapCut configured", async ({ page }) => {
  await page.goto("/templates");
  await expect(page.getByRole("heading", { name: "Templates" })).toBeVisible();
  await page.goto("/dock");
  await expect(page.getByRole("heading", { name: "Template", exact: true })).toBeVisible();
  await expect(page.getByRole("button", { name: "Start Editing" })).toBeDisabled();
});
