import { expect, test } from "@playwright/test";

/**
 * Build a minimal, valid single-page PDF containing the given ASCII text.
 * Avoids relying on any static binary fixture on disk.
 */
function buildSyntheticPdfBuffer(lines: string[]): Buffer {
  const escapedLines = lines
    .map((line, i) => {
      const safe = line.replace(/\\/g, "\\\\").replace(/\(/g, "\\(").replace(/\)/g, "\\)");
      const dy = i === 0 ? "720" : "-18";
      const x = i === 0 ? "72" : "0";
      return `${x} ${dy} Td (${safe}) Tj`;
    })
    .join("\n");

  const streamBody = `BT\n/F1 11 Tf\n${escapedLines}\nET\n`;
  const objs: string[] = [
    "1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n",
    "2 0 obj\n<< /Type /Pages /Kids [3 0 R] /Count 1 >>\nendobj\n",
    "3 0 obj\n<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >>\nendobj\n",
    `4 0 obj\n<< /Length ${Buffer.byteLength(streamBody, "ascii")} >>\nstream\n${streamBody}endstream\nendobj\n`,
    "5 0 obj\n<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>\nendobj\n",
  ];

  let pdf = "%PDF-1.4\n";
  const offsets: number[] = [0];
  for (const obj of objs) {
    offsets.push(Buffer.byteLength(pdf, "ascii"));
    pdf += obj;
  }
  const xrefStart = Buffer.byteLength(pdf, "ascii");
  pdf += `xref\n0 ${objs.length + 1}\n0000000000 65535 f \n`;
  for (let i = 1; i <= objs.length; i++) {
    pdf += `${String(offsets[i]).padStart(10, "0")} 00000 n \n`;
  }
  pdf += `trailer\n<< /Size ${objs.length + 1} /Root 1 0 R >>\nstartxref\n${xrefStart}\n%%EOF\n`;
  return Buffer.from(pdf, "ascii");
}

test.describe("CareerMatch AI End-to-End Verification", () => {
  test("full user workflow: upload -> skills -> job -> match -> improvement -> history -> reload -> delete", async ({
    page,
  }) => {
    const consoleErrors: string[] = [];
    page.on("console", (msg) => {
      if (msg.type() === "error") consoleErrors.push(msg.text());
    });

    // 1. Open Dashboard
    await page.setViewportSize({ width: 1280, height: 800 });
    await page.goto("/");
    await expect(page.getByText("Your next career move starts here.")).toBeVisible();
    await expect(page.getByText("Semantic AI Ready")).toBeVisible({ timeout: 20000 });

    // 2. Navigate to New Analysis and upload synthetic PDF
    await page.getByRole("button", { name: "New Analysis" }).first().click();
    await expect(
      page.getByRole("heading", { name: /Prepare Resume & Role Comparison/i })
    ).toBeVisible();
    const pdfBuffer = buildSyntheticPdfBuffer([
      "Jane Doe | jane@example.com | 555-123-4567",
      "Summary",
      "Backend Python engineer.",
      "Experience",
      "- Worked on backend APIs using Python and FastAPI.",
      "- Helped with PostgreSQL database queries.",
      "Skills",
      "Python, FastAPI, PostgreSQL",
    ]);

    await page.locator('input[type="file"]').setInputFiles({
      name: "e2e_synthetic_jane.pdf",
      mimeType: "application/pdf",
      buffer: pdfBuffer,
    });

    // 3. Review extracted text & skills
    await expect(
      page.getByRole("heading", { name: "e2e_synthetic_jane.pdf" })
    ).toBeVisible({ timeout: 15000 });
    await expect(page.getByText("Extracted Skills (3)")).toBeVisible();
    await page.getByRole("button", { name: /Continue to Job Details/i }).click();

    // 4. Enter job title, company, and job description
    await page.getByLabel(/Job Title/i).fill("Senior Cloud Python Engineer");
    await page.getByLabel(/Company Name/i).fill("Acme E2E");
    await page
      .getByLabel(/Job Description/i)
      .fill("Required: Python, FastAPI, Docker, and Kubernetes. Nice to have Redis.");
    await page.getByRole("button", { name: /Analyze Job & Continue/i }).click();

    // 5. Run hybrid AI matching
    await expect(page.getByText("Ready to Run AI Matching")).toBeVisible();
    await page.getByRole("button", { name: /Run AI Matching/i }).click();

    // 6-8. View matching scores, actual job title/company, skills, and skill gaps
    await expect(page.getByText("Document Similarity")).toBeVisible({ timeout: 20000 });
    await expect(page.getByText(/Senior Cloud Python Engineer \(Acme E2E\)/)).toBeVisible();
    await expect(page.getByText("Hybrid (TF-IDF + Semantic AI)")).toBeVisible();
    await expect(page.getByText("High Priority Gaps")).toBeVisible();
    await page.screenshot({ path: "e2e/screenshots/matching-results.png", fullPage: true });

    // 9-13. Keyboard arrow navigation to Resume Improvements tab & copy bullet
    const matchingTab = page.getByRole("tab", { name: /Match Analysis/i });
    await matchingTab.focus();
    await page.keyboard.press("ArrowRight");
    await expect(
      page.getByRole("tab", { name: /Resume Improvements/i })
    ).toHaveAttribute("aria-selected", "true");
    await page.getByRole("button", { name: /Generate Improvement Report/i }).click();
    await expect(
      page.getByText("Resume Quality Score", { exact: true })
    ).toBeVisible({ timeout: 20000 });
    await expect(page.getByText("Bullet Point Improvements")).toBeVisible();
    await page.screenshot({ path: "e2e/screenshots/resume-improvement.png", fullPage: true });

    await page.getByRole("button", { name: "Copy", exact: true }).first().click();
    await expect(page.getByText("Copied", { exact: true })).toBeVisible();

    // Dedicated Learning Roadmap tab via keyboard navigation
    await page.getByRole("tab", { name: /Resume Improvements/i }).focus();
    await page.keyboard.press("ArrowRight");
    await expect(
      page.getByRole("tab", { name: /Learning Roadmap/i })
    ).toHaveAttribute("aria-selected", "true");
    await expect(page.getByText("Personalized Learning Roadmap")).toBeVisible();
    await page.screenshot({ path: "e2e/screenshots/learning-roadmap.png", fullPage: true });

    // 14-15. Open Resume Library & reuse resume
    await page.getByRole("button", { name: "Resumes" }).first().click();
    await expect(
      page.getByText("e2e_synthetic_jane.pdf", { exact: true }).first()
    ).toBeVisible();
    await page.screenshot({ path: "e2e/screenshots/resume-library.png", fullPage: true });
    await page.getByRole("button", { name: "Use for Analysis" }).first().click();
    await expect(page.getByText("Extracted Skills (3)")).toBeVisible();

    // 16-18. Open Analysis History, reload browser, verify persistence, reopen report
    await page.getByRole("button", { name: "History" }).first().click();
    await expect(page.getByText("Senior Cloud Python Engineer").first()).toBeVisible();
    await page.screenshot({ path: "e2e/screenshots/analysis-history.png", fullPage: true });

    await page.reload();
    await page.getByRole("button", { name: "History" }).first().click();
    await expect(page.getByText("Senior Cloud Python Engineer").first()).toBeVisible();
    await page.getByRole("button", { name: "Open Report" }).first().click();
    await expect(page.getByRole("tab", { name: /Match Analysis/i })).toBeVisible();
    await expect(page.getByText("Document Similarity")).toBeVisible();

    // Capture populated workspace & settings
    await page.getByRole("button", { name: "Workspace" }).first().click();
    await expect(page.getByText("Recent Analyses")).toBeVisible();
    await page.screenshot({ path: "e2e/screenshots/dashboard.png", fullPage: true });

    await page.getByRole("button", { name: "Settings" }).first().click();
    await expect(page.getByText("Settings and Privacy")).toBeVisible();
    await page.screenshot({ path: "e2e/screenshots/settings.png", fullPage: true });

    // 19. Delete test resume (cascades analyses & reports)
    await page.getByRole("button", { name: "Resumes" }).first().click();
    await page.getByRole("button", { name: "Delete e2e_synthetic_jane.pdf" }).click();
    await page.getByRole("button", { name: "Delete", exact: true }).click();
    await expect(page.getByText("No Persisted Resumes Found")).toBeVisible({ timeout: 10000 });

    expect(consoleErrors).toEqual([]);
  });

  test("error handling, fixed dark theme, keyboard focus, and responsive viewports", async ({
    page,
  }) => {
    await page.addInitScript(() => {
      window.localStorage.setItem("careermatch-theme", "light");
    });
    await page.goto("/");

    // Validation checks on New Analysis
    await page.getByRole("button", { name: "New Analysis" }).first().click();
    await expect(
      page.getByRole("heading", { name: /Prepare Resume & Role Comparison/i })
    ).toBeVisible();
    await page.locator('input[type="file"]').setInputFiles({
      name: "invalid.txt",
      mimeType: "text/plain",
      buffer: Buffer.from("not a pdf"),
    });
    await expect(page.getByText("Only PDF (.pdf) files are supported.")).toBeVisible();

    // Fixed editorial light theme (no theme switcher, stored preference ignored)
    await expect(page.locator("html")).not.toHaveClass(/dark/);
    await expect(
      page.getByRole("button", { name: /Switch to (dark|light) mode/i })
    ).toHaveCount(0);

    // Responsive overflow checks at Desktop, Laptop, Tablet, Mobile
    for (const vp of [
      { width: 1920, height: 1080 },
      { width: 1366, height: 768 },
      { width: 768, height: 1024 },
      { width: 375, height: 812 },
    ]) {
      await page.setViewportSize(vp);
      const overflow = await page.evaluate(
        () => document.documentElement.scrollWidth > window.innerWidth
      );
      expect(overflow, `Horizontal overflow at ${vp.width}x${vp.height}`).toBe(false);
    }

    // Mobile drawer navigation
    await page.setViewportSize({ width: 375, height: 812 });
    await page.getByRole("button", { name: "Open navigation" }).click();
    await page.getByRole("button", { name: "Settings" }).click();
    await expect(page.getByText("AI Engine Status")).toBeVisible();
    await expect(page.getByText("Appearance & Theme")).toHaveCount(0);
  });

  test("mobile layout keeps target job title visible with long resume filename", async ({
    page,
  }) => {
    const longFilename =
      "jordan_taylor_senior_backend_python_engineer_master_resume_final_version_2026_updated.pdf";
    await page.setViewportSize({ width: 375, height: 812 });
    await page.goto("/");
    await expect(page.getByText("Your next career move starts here.")).toBeVisible({
      timeout: 20000,
    });
    await page.screenshot({ path: "e2e/screenshots/workspace-mobile.png", fullPage: true });

    await page.getByRole("button", { name: "New Analysis" }).first().click();
    await expect(
      page.getByRole("heading", { name: /Prepare Resume & Role Comparison/i })
    ).toBeVisible();
    const pdfBuffer = buildSyntheticPdfBuffer([
      "Jordan Long | jordan@example.com",
      "Experience",
      "- Built FastAPI REST APIs with SQLAlchemy handling 450+ daily requests.",
      "Skills: Python, FastAPI, PostgreSQL, SQLAlchemy, REST API",
    ]);
    await page.locator('input[type="file"]').setInputFiles({
      name: longFilename,
      mimeType: "application/pdf",
      buffer: pdfBuffer,
    });
    await expect(
      page.getByRole("button", { name: /Continue to Job Details/i })
    ).toBeVisible({ timeout: 15000 });
    await page.getByRole("button", { name: /Continue to Job Details/i }).click();

    await page.getByLabel(/Job Title/i).fill("Platform Backend Architect");
    await page.getByLabel(/Company Name/i).fill("MobileVerify");
    await page
      .getByLabel(/Job Description/i)
      .fill("Python, FastAPI, PostgreSQL, and SQLAlchemy are required. Redis is preferred but not required.");
    await page.getByRole("button", { name: /Analyze Job & Continue/i }).click();
    await page.getByRole("button", { name: /Run AI Matching/i }).click();

    const heading = page.getByRole("heading", {
      name: "Platform Backend Architect (MobileVerify)",
    });
    await expect(heading).toBeVisible({ timeout: 20000 });
    const box = await heading.boundingBox();
    expect(box).not.toBeNull();
    expect((box?.height ?? 0) > 0 && (box?.width ?? 0) > 0).toBe(true);
    expect((box?.x ?? 0) >= 0 && (box?.x ?? 0) + (box?.width ?? 0) <= 375).toBe(true);

    const overflow = await page.evaluate(
      () => document.documentElement.scrollWidth > window.innerWidth
    );
    expect(overflow, "Horizontal overflow on mobile results page").toBe(false);

    await page.screenshot({
      path: "e2e/screenshots/matching-results-mobile.png",
      fullPage: true,
    });

    // Clean up test resume
    await page.getByRole("button", { name: "Open navigation" }).click();
    await page.getByRole("button", { name: "Resumes" }).click();
    await page.getByRole("button", { name: `Delete ${longFilename}` }).click();
    await page.getByRole("button", { name: "Delete", exact: true }).click();
    await expect(page.getByText(longFilename)).toHaveCount(0, { timeout: 10000 });
  });
});
