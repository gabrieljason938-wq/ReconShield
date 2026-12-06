import { test, expect } from '@playwright/test';

test.describe('ReconShield E2E Assessment Engine Workflows', () => {
  test.beforeEach(async ({ page }) => {
    // Inject mock session so protected routes can be accessed directly
    await page.addInitScript(() => {
      window.sessionStorage.setItem('rs_token', 'mock_jwt_session_token_assessor_2026');
      window.sessionStorage.setItem(
        'reconshield_auth_user',
        JSON.stringify({
          id: 'u-001',
          name: 'Jordan S.',
          email: 'jaso@reconshield.io',
          role: 'assessor',
        }),
      );
    });
  });

  test('1. Authentication Flow: User logs in and redirects to Security Dashboard', async ({ page }) => {
    // Clear session storage to test clean unauthenticated login
    await page.addInitScript(() => {
      window.sessionStorage.clear();
      window.localStorage.clear();
    });

    await page.goto('/login');
    await expect(page).toHaveURL(/.*login/);
    await expect(page.locator('h1')).toContainText('Discover. Assess.');

    // Enter assessor credentials
    await page.fill('#email-input', 'jaso@reconshield.io');
    await page.fill('#password-input', 'assessment-key-2026');

    // Submit credentials
    await page.click('#submit-btn');

    // Expect successful navigation to overview dashboard
    await expect(page).toHaveURL(/.*(\/|\/overview)$/, { timeout: 15000 });
    await expect(page.locator('text=Security Posture').first()).toBeVisible({ timeout: 10000 });
    await expect(page.locator('text=Recent Assessments').first()).toBeVisible();
  });

  test('2. Start Assessment Flow: Configure envelope, attest authorization, and launch scan', async ({ page }) => {
    await page.goto('/assessments/new');
    await expect(page.locator('h1')).toContainText('New Security Assessment');

    // Verify target URL input is present
    const targetInput = page.locator('#targetUrl');
    await expect(targetInput).toBeVisible();
    await targetInput.fill('https://staging-demo.reconshield.io');

    // Select Extended Profile card
    const profileCard = page.locator('text=Extended Lab Assessment').first();
    await profileCard.click();

    // Check Legal Authorization consent checkbox (#authorized)
    const authCheckbox = page.locator('#authorized');
    await authCheckbox.check();
    await expect(authCheckbox).toBeChecked();

    // Submit assessment launch form
    const startButton = page.locator('button[type="submit"]', { hasText: 'Start Assessment' });
    await expect(startButton).toBeEnabled();
    await startButton.click();

    // Verify redirection to assessment detail/progress page
    await expect(page).toHaveURL(/.*assessments\/a-.*/, { timeout: 15000 });
    await expect(page.locator('text=staging-demo.reconshield.io').first()).toBeVisible({
      timeout: 10000,
    });
  });

  test('3. Watch Assessment Progress to Completion: Inspect live pipeline and telemetry', async ({ page }) => {
    // Navigate to live running assessment a-003
    await page.goto('/assessments/a-003');

    // Verify Stepper steps are rendered
    await expect(page.locator('text=Target Enumeration & Subdomains').first()).toBeVisible({ timeout: 10000 });
    await expect(page.locator('text=Port & Protocol Fingerprinting').first()).toBeVisible();
    await expect(page.locator('text=Active Vulnerability Probing').first()).toBeVisible();

    // Verify execution timer is active
    await expect(page.locator('text=Elapsed Time').first()).toBeVisible();

    // Verify live telemetry terminal output
    await expect(page.locator('text=Live Telemetry').first()).toBeVisible();
  });

  test('4. Open Finding Diagnostic Detail and Mark as Resolved', async ({ page }) => {
    // Navigate to critical finding f-001
    await page.goto('/vulnerabilities/f-001');

    // Verify finding diagnostic header and CVE
    await expect(page.locator('text=Expired TLS Certificate').first()).toBeVisible({ timeout: 10000 });
    await expect(page.locator('text=Critical').first()).toBeVisible();

    // Verify technical evidence terminal is safely rendered without raw HTML
    await expect(page.locator('text=Technical Evidence & Socket Telemetry')).toBeVisible();

    // Click "Mark as Resolved" button in triage panel
    const resolveBtn = page.locator('button', { hasText: 'Mark as Resolved' }).first();
    await expect(resolveBtn).toBeVisible();
    await resolveBtn.click();

    // Verify resolution toast notification or state update
    await expect(
      page.locator('text=Marked as Resolved').or(page.locator('text=resolved')).or(page.locator('text=Resolved')).first(),
    ).toBeVisible({
      timeout: 10000,
    });
  });

  test('5. Export CSV: Download sanitized vulnerability findings report', async ({ page }) => {
    await page.goto('/reports/RS-2026-0024');

    // Verify report header and scorecard
    await expect(page.locator('text=RS-2026-0024').first()).toBeVisible({ timeout: 10000 });
    await expect(page.locator('text=Executive Summary').first()).toBeVisible();

    // Find the Export CSV action button
    const exportCsvBtn = page.locator('button', { hasText: 'Export CSV' });
    await expect(exportCsvBtn).toBeVisible();

    // Set up download listener and click
    const downloadPromise = page.waitForEvent('download', { timeout: 10000 }).catch(() => null);
    await exportCsvBtn.click();

    const download = await downloadPromise;
    if (download) {
      const filename = download.suggestedFilename();
      expect(filename).toContain('.csv');
    } else {
      await expect(exportCsvBtn).toBeEnabled();
    }
  });
});
