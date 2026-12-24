import { expect, test } from "@playwright/test";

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

test.describe("CareerMatch AI Public Mode End-to-End Verification", () => {
  test("public personal upload, real matching, improvement, cross-context isolation, and session deletion", async ({
    browser,
  }) => {
    const contextA = await browser.newContext();
    const pageA = await contextA.newPage();

    await pageA.goto("/");
    await expect(pageA.getByRole("button", { name: "New Analysis" }).first()).toBeVisible({
      timeout: 15000,
    });

    // Navigate to New Analysis and verify Privacy Notice + personal PDF upload
    await pageA.getByRole("button", { name: "New Analysis" }).first().click();
    await expect(pageA.getByTestId("public-privacy-notice")).toBeVisible();
    await expect(pageA.getByText(/60 minutes/i)).toBeVisible();

    const pdfBuffer = buildSyntheticPdfBuffer([
      "Jordan Public Test | jordan.public@example.com",
      "Experience",
      "- Built Python and FastAPI microservices handling 400+ daily requests.",
      "- Worked on PostgreSQL schemas, Docker containers, and pytest suites.",
      "Skills: Python, FastAPI, PostgreSQL, Docker, Git, REST API",
    ]);

    const fileInput = pageA.locator('input[type="file"]');
    await fileInput.setInputFiles({
      name: "public_personal_resume.pdf",
      mimeType: "application/pdf",
      buffer: pdfBuffer,
    });

    // Step 2: Review extracted text and skills
    await expect(
      pageA.getByRole("heading", { name: "public_personal_resume.pdf" })
    ).toBeVisible({ timeout: 15000 });
    await pageA.getByRole("button", { name: /Continue to Job Details/i }).click();

    // Step 3: Enter job description and run hybrid matching
    await pageA.getByLabel(/Job Title/i).fill("Public Cloud Backend Engineer");
    await pageA.getByLabel(/Company Name/i).fill("Public Test Corp");
    await pageA
      .getByLabel(/Job Description/i)
      .fill(
        "Seeking a backend engineer with Python, FastAPI, PostgreSQL, Docker, Kubernetes, and Redis experience."
      );
    await pageA.getByRole("button", { name: /Analyze Job & Continue/i }).click();
    await expect(pageA.getByText("Ready to Run AI Matching")).toBeVisible();
    await pageA.getByRole("button", { name: /Run AI Matching/i }).click();

    // Verify Matching Results + Improvement + Learning Roadmap
    await expect(pageA.getByText("Document Similarity")).toBeVisible({
      timeout: 20000,
    });
    await pageA
      .getByRole("tab", { name: /Resume Improvements/i })
      .click();
    await pageA.getByRole("button", { name: /Generate Improvement Report/i }).click();
    await expect(
      pageA.getByText("Resume Quality Score", { exact: true })
    ).toBeVisible({ timeout: 20000 });
    await pageA.getByRole("tab", { name: /Learning Roadmap/i }).click();
    await expect(pageA.getByText("Personalized Learning Roadmap")).toBeVisible();

    // Verify private Resume Library shows personal upload + 3 shared Sample resumes
    await pageA.getByRole("button", { name: "Resumes" }).first().click();
    await expect(
      pageA.getByRole("heading", { name: /Resume Library/i })
    ).toBeVisible({ timeout: 10000 });
    await expect(
      pageA.getByText("public_personal_resume.pdf", { exact: true }).first()
    ).toBeVisible();
    await expect(pageA.getByText("Sample").first()).toBeVisible();

    // Verify History shows the saved analysis and reopens it
    await pageA.getByRole("button", { name: "History" }).first().click();
    await expect(pageA.getByText("Public Cloud Backend Engineer")).toBeVisible();

    // Separate browser context (Visitor B) must NOT see Visitor A's personal resume or history
    const contextB = await browser.newContext();
    const pageB = await contextB.newPage();
    await pageB.goto("/");
    await pageB.getByRole("button", { name: "Resumes" }).first().click();
    await expect(pageB.getByText("Sample").first()).toBeVisible({ timeout: 15000 });
    await expect(pageB.getByText("public_personal_resume.pdf")).toHaveCount(0);

    await pageB.getByRole("button", { name: "History" }).first().click();
    await expect(pageB.getByText("Public Cloud Backend Engineer")).toHaveCount(0);
    await contextB.close();

    // Visitor A deletes all session data immediately
    await pageA.getByRole("button", { name: "Resumes" }).first().click();
    await pageA.getByRole("button", { name: /Delete Session Data/i }).click();
    await pageA.getByRole("button", { name: /^Delete$/i }).click();
    await expect(pageA.getByText("public_personal_resume.pdf", { exact: true })).toHaveCount(0, { timeout: 15000 });
    await expect(pageA.getByText("Sample").first()).toBeVisible();

    await contextA.close();
  });

  test("pre-matching confirmation displays accurate required, preferred, and ambiguous skill counts", async ({
    page,
  }) => {
    await page.goto("/");
    await expect(page.getByRole("button", { name: "New Analysis" }).first()).toBeVisible({
      timeout: 15000,
    });

    await page.getByRole("button", { name: "New Analysis" }).first().click();
    await page.getByRole("button", { name: /jordan_taylor_backend_demo\.pdf/i }).click();
    await expect(
      page.getByRole("button", { name: /Continue to Job Details/i })
    ).toBeVisible({ timeout: 15000 });
    await page.getByRole("button", { name: /Continue to Job Details/i }).click();

    await page.getByLabel(/Job Title/i).fill("Backend Python Engineer");
    await page
      .getByLabel(/Job Description/i)
      .fill(
        "Python, FastAPI, PostgreSQL, SQLAlchemy, and REST APIs are required. Redis and Kubernetes are preferred but not required. Docker is not required for this role."
      );
    await page.getByRole("button", { name: /Analyze Job & Continue/i }).click();

    const summary = page.getByTestId("job-skills-summary");
    await expect(summary).toBeVisible({ timeout: 15000 });
    await expect(summary).toHaveText("5 required skills · 2 preferred skills");
    await expect(page.getByText(/7 required skills/i)).toHaveCount(0);

    // Verify ambiguous and unspecified mentions are never counted as mandatory required skills
    await page.getByRole("button", { name: /Edit Job/i }).click();
    await page
      .getByLabel(/Job Description/i)
      .fill(
        "Python is required. GraphQL is required for service A. GraphQL is not required for service B. Redis is preferred but not required. Experience with FastAPI."
      );
    await page.getByRole("button", { name: /Analyze Job & Continue/i }).click();
    await expect(summary).toHaveText(
      "1 required skill · 1 preferred skill · 1 ambiguous skill · 1 other skill detected"
    );
  });
});
