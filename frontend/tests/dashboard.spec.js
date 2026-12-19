import { test, expect } from "@playwright/test";

test("dashboard checks the FastAPI service and keeps detection inactive", async ({
  page,
}) => {
  await page.goto("/");
  await expect(page.getByText("Connected", { exact: true })).toBeVisible();
  await expect(page.getByText("Not loaded")).toBeVisible();
  await expect(page.getByText("Inactive")).toBeVisible();
  await page.route("**/health", (route) => route.abort());
  await page.getByRole("button", { name: "Refresh API status" }).click();
  await expect(page.getByText("Unavailable")).toBeVisible();
});

test("mobile navigation reaches all pages without horizontal overflow", async ({
  page,
}) => {
  await page.setViewportSize({ width: 360, height: 740 });
  await page.goto("/");
  for (const title of [
    "Video Analysis",
    "Live Monitoring",
    "Patient Portal",
    "Caregiver Portal",
    "Model Training",
    "Reports and History",
    "Dashboard",
  ]) {
    await page.getByLabel("Open navigation").click();
    await page.locator("nav").getByText(title).click();
    await expect(page.locator("h1")).toHaveText(title);
    expect(
      await page.evaluate(
        () => document.documentElement.scrollWidth <= innerWidth,
      ),
      title,
    ).toBe(true);
  }
});

test("camera preview releases the stream and only logs a session event", async ({
  page,
}) => {
  await page.goto("/live");
  await page.getByText("Start camera").click();
  await page.waitForFunction(
    () => document.querySelector("video")?.readyState >= 2,
  );
  const track = await page
    .locator("video")
    .evaluateHandle((video) => video.srcObject.getVideoTracks()[0]);
  await page.getByText("Close preview").click();
  await expect.poll(() => track.evaluate((t) => t.readyState)).toBe("ended");
  await page.locator("nav").getByText("Reports and History").click();
  await expect(page.locator("li")).toContainText("Camera preview started");
  await page.reload();
  await expect(page.getByText("No activity yet")).toBeVisible();
});
