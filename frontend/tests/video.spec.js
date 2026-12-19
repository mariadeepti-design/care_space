import { test, expect } from "@playwright/test";
import { execFileSync } from "node:child_process";
import { readFileSync } from "node:fs";

test("upload, extract, reopen, preview, download and delete", async ({
  page,
}, info) => {
  const clip = info.outputPath("sample.mp4");
  execFileSync("ffmpeg", [
    "-loglevel",
    "error",
    "-f",
    "lavfi",
    "-i",
    "testsrc2=size=320x180:rate=12:duration=3",
    "-c:v",
    "libx264",
    "-pix_fmt",
    "yuv420p",
    clip,
  ]);
  await page.goto("/video");
  await page.locator("input[type=file]").setInputFiles(clip);
  await expect(page.locator("video")).toHaveAttribute("src", /^blob:/);
  await page.getByRole("spinbutton").fill("2");
  await page.getByRole("button", { name: "Upload & extract" }).click();
  await expect(page.locator(".gallery figure")).toHaveCount(6, {
    timeout: 15000,
  });
  await expect(page.locator("dd")).toHaveText([
    "3.000 s",
    "12.00",
    "320 × 180",
    "36",
    "6",
  ]);
  await page.reload();
  await page.getByRole("button", { name: "Preview frame 2" }).click();
  const viewer = page.getByRole("dialog");
  await expect(viewer).toContainText("0.500 s");
  await viewer.getByRole("button", { name: "Next frame" }).click();
  await expect(viewer).toContainText("1.000 s");
  await expect
    .poll(() => viewer.locator("img").evaluate((image) => image.naturalWidth))
    .toBe(320);
  const download = page.waitForEvent("download");
  await viewer.getByRole("link", { name: "Download frame 3" }).click();
  const jpeg = await download;
  expect(jpeg.suggestedFilename()).toBe("frame-3.jpg");
  expect(
    readFileSync(await jpeg.path())
      .subarray(0, 2)
      .toString("hex"),
  ).toBe("ffd8");
  await page.keyboard.press("Escape");
  await page.setViewportSize({ width: 360, height: 740 });
  expect(
    await page.evaluate(
      () => document.documentElement.scrollWidth <= innerWidth,
    ),
  ).toBe(true);
  page.once("dialog", (dialog) => dialog.accept());
  await page.getByRole("button", { name: "Delete results" }).click();
  await expect(
    page.getByRole("button", { name: "Choose video" }),
  ).toBeVisible();
});

test("reject empty files locally and surface server validation", async ({
  page,
}) => {
  await page.goto("/video");
  const input = page.locator("input[type=file]");
  await input.setInputFiles({
    name: "empty.mp4",
    mimeType: "video/mp4",
    buffer: Buffer.alloc(0),
  });
  await expect(page.getByRole("alert")).toContainText("empty");
  await input.setInputFiles({
    name: "wrong.mov",
    mimeType: "video/quicktime",
    buffer: Buffer.from("This is not a movie"),
  });
  await page.getByRole("button", { name: "Upload & extract" }).click();
  await expect(
    page.getByText("Invalid MP4 or QuickTime container."),
  ).toBeVisible();
});

test("track a real pedestrian clip, switch views, download and clean up", async ({
  page,
}, info) => {
  const clip = info.outputPath("pedestrians.mp4");
  execFileSync("ffmpeg", [
    "-loglevel",
    "error",
    "-i",
    "../backend/.fixtures/vtest.avi",
    "-t",
    "3",
    "-c:v",
    "libx264",
    "-pix_fmt",
    "yuv420p",
    "-crf",
    "16",
    clip,
  ]);
  await page.goto("/video");
  await page.locator("input[type=file]").setInputFiles(clip);
  await page.getByRole("spinbutton").fill("2");
  await page.getByRole("button", { name: "Upload & extract" }).click();
  const start = page.getByRole("button", { name: "Human Detection" });
  await expect(start).toBeVisible({ timeout: 15000 });
  await start.click();
  await expect(page.getByText("Human detection complete")).toBeVisible({
    timeout: 15000,
  });
  const figures = page.locator(".gallery figure");
  await expect(figures).toHaveCount(6);
  await expect(figures.first()).toContainText("3 people");
  await expect(figures.first().locator(".person").first()).toHaveText(
    /T\d+ · D1 · \d+%/,
  );
  await expect(figures.nth(1)).toContainText("T1");
  await page.getByRole("button", { name: "Original" }).click();
  await expect(figures.first().locator("img")).toHaveAttribute(
    "src",
    /annotated=false/,
  );
  await page
    .getByRole("button", { name: "Preview frame 1", exact: true })
    .click();
  const dialog = page.getByRole("dialog");
  await dialog.getByRole("button", { name: "Annotated" }).click();
  await expect(dialog.locator("img")).toHaveAttribute("src", /annotated=true/);
  await expect
    .poll(() => dialog.locator("img").evaluate((image) => image.naturalWidth))
    .toBe(768);
  const download = page.waitForEvent("download");
  await dialog.getByRole("link", { name: "Download frame 1" }).click();
  const file = await download;
  expect(file.suggestedFilename()).toBe("annotated-frame-1.jpg");
  expect(
    readFileSync(await file.path())
      .subarray(0, 2)
      .toString("hex"),
  ).toBe("ffd8");
  await page.keyboard.press("Escape");
  await page.setViewportSize({ width: 360, height: 740 });
  await page.reload();
  await expect(figures.first()).toContainText("3 people");
  expect(
    await page.evaluate(
      () => document.documentElement.scrollWidth <= innerWidth,
    ),
  ).toBe(true);
  page.once("dialog", (dialog) => dialog.accept());
  await page.getByRole("button", { name: "Delete results" }).click();
  await expect(
    page.getByRole("button", { name: "Choose video" }),
  ).toBeVisible();
});
