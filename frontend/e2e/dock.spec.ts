import { expect, test } from "@playwright/test";

test("OBS dock shows the disabled editing action", async ({ page }) => {
  await page.goto("/dock");
  await expect(page.getByRole("heading", { name: "Recording dock" })).toBeVisible();
  await expect(page.getByRole("button", { name: "Start Editing" })).toBeDisabled();
});
