import { expect, test } from "@playwright/test";

test("saves a global folder, survives reload, and preserves it on picker cancel or save failure", async ({
  page,
}) => {
  let outputDir = "D:/Initial exports";
  await page.route("**/api/v1/settings/export", async (route) => {
    if (route.request().method() === "PUT") {
      const value = route.request().postDataJSON().output_dir as string;
      if (value === "missing-folder") {
        await route.fulfill({
          status: 422,
          json: { code: "export_folder_invalid", detail: "Choose an existing folder." },
        });
        return;
      }
      outputDir = value;
    }
    await route.fulfill({ json: { output_dir: outputDir } });
  });
  await page.route("**/api/v1/system/pick-folder", (route) =>
    route.fulfill({ json: { path: null } }),
  );
  await page.goto("/settings");
  const input = page.getByRole("textbox", { name: "Export folder", exact: true });
  await expect(input).toHaveValue(outputDir);
  await input.fill("D:/English videos");
  await page.getByRole("button", { name: "Save folder", exact: true }).click();
  await expect(page.getByRole("status")).toHaveText("Export folder saved.");
  await page.reload();
  await expect(input).toHaveValue("D:/English videos");
  await page.getByRole("button", { name: "Browse", exact: true }).click();
  await expect(input).toBeEnabled();
  await expect(input).toHaveValue("D:/English videos");
  await input.fill("missing-folder");
  await page.getByRole("button", { name: "Save folder", exact: true }).click();
  await expect(page.getByRole("alert")).toHaveText("Choose an existing folder.");
  await page.reload();
  await expect(input).toHaveValue("D:/English videos");
});
