import { expect, test } from "@playwright/test";
test("dashboard reports the live backend and opens the editing route", async ({ page }) => {
  await page.goto("/");
  await expect(page.getByRole("heading", { name: "Dashboard" })).toBeVisible();
  await expect(page.getByText("Backend connected")).toBeVisible();
  await page.getByRole("link", { name: "Edit video" }).click();
  await expect(page.getByRole("heading", { name: "Edit Video" })).toBeVisible();
});
