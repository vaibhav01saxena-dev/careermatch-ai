import { expect, test } from "@playwright/test";

test.describe("Cold-Start Recovery and Diagnostics Regression", () => {
  test("displays Starting AI Engine during transient 503 cold start and recovers automatically", async ({
    page,
  }) => {
    let healthCalls = 0;
    let sessionPosts = 0;

    await page.route("**/health", async (route) => {
      healthCalls += 1;
      if (healthCalls <= 2) {
        await route.fulfill({ status: 503, body: "Service waking up" });
        return;
      }
      await route.fulfill({
        status: 200,
        contentType: "application/json",
        body: JSON.stringify({
          status: "healthy",
          api_status: "operational",
          demo_mode: true,
        }),
      });
    });

    await page.route("**/api/v1/sessions", async (route) => {
      sessionPosts += 1;
      await route.fulfill({
        status: 201,
        headers: { "X-Demo-Session": "pub_test_token_1234567890.abcdef0123456789abcdef0123456789" },
        contentType: "application/json",
        body: JSON.stringify({
          active: true,
          demo_mode: true,
          ttl_minutes: 60,
          resume_count: 0,
          analysis_count: 0,
        }),
      });
    });

    await page.route("**/api/v1/matching/model-status", async (route) => {
      await route.fulfill({
        status: 200,
        contentType: "application/json",
        body: JSON.stringify({
          ready: true,
          model_name: "sentence-transformers/all-MiniLM-L6-v2",
          semantic_available: true,
          backend: "onnxruntime-cpu",
          cached_locally: true,
          message: "Semantic embedding model is loaded and ready on CPU.",
        }),
      });
    });

    await page.route("**/api/v1/resumes*", async (route) => {
      await route.fulfill({
        status: 200,
        contentType: "application/json",
        body: JSON.stringify({ total: 0, limit: 20, offset: 0, items: [] }),
      });
    });

    await page.route("**/api/v1/matching/history*", async (route) => {
      await route.fulfill({
        status: 200,
        contentType: "application/json",
        body: JSON.stringify({ total: 0, limit: 20, offset: 0, items: [] }),
      });
    });

    await page.goto("/");

    // While /health is returning 503, UI must show Starting AI Engine, never API Offline
    await expect(page.getByTestId("backend-starting-banner")).toBeVisible();
    await expect(page.getByText("API Offline")).toHaveCount(0);

    // Automatically recovers without manual refresh
    await expect(page.getByText("Semantic AI Ready").first()).toBeVisible({
      timeout: 20000,
    });
    expect(sessionPosts).toBe(1);
  });

  test("Settings distinguishes unreachable backend from genuine lexical fallback", async ({
    page,
  }) => {
    let allowSuccess = false;

    await page.route("**/health", async (route) => {
      if (!allowSuccess) {
        await route.fulfill({ status: 503, body: "Offline" });
        return;
      }
      await route.fulfill({
        status: 200,
        contentType: "application/json",
        body: JSON.stringify({
          status: "healthy",
          api_status: "operational",
          demo_mode: false,
        }),
      });
    });

    await page.route("**/", async (route) => {
      if (route.request().resourceType() === "xhr" || route.request().resourceType() === "fetch") {
        if (!allowSuccess) {
          await route.fulfill({ status: 503, body: "Offline" });
          return;
        }
        await route.fulfill({
          status: 200,
          contentType: "application/json",
          body: JSON.stringify({ name: "CareerMatch AI", version: "1.0.0", status: "running" }),
        });
        return;
      }
      await route.continue();
    });

    await page.route("**/api/v1/matching/model-status", async (route) => {
      await route.fulfill({
        status: 200,
        contentType: "application/json",
        body: JSON.stringify({
          ready: false,
          model_name: "sentence-transformers/all-MiniLM-L6-v2",
          semantic_available: false,
          backend: null,
          cached_locally: false,
          message: "Model weights missing; using TF-IDF fallback.",
        }),
      });
    });

    await page.route("**/api/v1/resumes*", async (route) => {
      await route.fulfill({
        status: 200,
        contentType: "application/json",
        body: JSON.stringify({ total: 0, limit: 20, offset: 0, items: [] }),
      });
    });

    await page.route("**/api/v1/matching/history*", async (route) => {
      await route.fulfill({
        status: 200,
        contentType: "application/json",
        body: JSON.stringify({ total: 0, limit: 20, offset: 0, items: [] }),
      });
    });

    await page.goto("/");
    await page.getByRole("button", { name: "Settings" }).first().click();

    // After retries exhaust (~28s), backend is unreachable and model status is Unknown (never Lexical Fallback)
    await expect(page.getByText("Unknown (Backend unreachable)")).toBeVisible({
      timeout: 40000,
    });
    await expect(page.getByText("Unavailable (Lexical Fallback)")).toHaveCount(0);
    await expect(page.getByText("Not cached")).toHaveCount(0);

    // When backend comes back with ready: false, Settings genuinely reports Unavailable (Lexical Fallback)
    allowSuccess = true;
    await page.getByRole("button", { name: /Retry/i }).first().click();
    await expect(page.getByText("Unavailable (Lexical Fallback)")).toBeVisible({
      timeout: 15000,
    });
  });
});
