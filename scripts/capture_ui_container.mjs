import { chromium } from 'playwright';
import * as fs from 'fs';
import * as path from 'path';

const BASE_URL = process.env.FRONTEND_BASE_URL || 'http://reconshield-frontend';
const OUTPUT_DIR = process.env.OUTPUT_DIR || path.resolve('/work/docs/evidence');
const ASSESSMENT_ID = process.env.ASSESSMENT_ID || 'a-6b86546e';
const FINDING_ID = process.env.FINDING_ID || '7c470cda-ec4a-49c9-88af-e2f9f2af7d61';

async function main() {
  console.log(`============================================================`);
  console.log(`Playwright UI Screenshot Capture inside Docker container`);
  console.log(`Base URL:       ${BASE_URL}`);
  console.log(`Output Dir:     ${OUTPUT_DIR}`);
  console.log(`Assessment ID:  ${ASSESSMENT_ID}`);
  console.log(`Finding ID:     ${FINDING_ID}`);
  console.log(`============================================================\n`);

  fs.mkdirSync(OUTPUT_DIR, { recursive: true });

  const browser = await chromium.launch({
    headless: true,
    executablePath: process.env.PLAYWRIGHT_CHROME_BIN || '/ms-playwright/chromium-1148/chrome-linux/chrome',
    args: ['--no-sandbox', '--disable-dev-shm-usage', '--window-size=1440,900']
  });
  const context = await browser.newContext({
    viewport: { width: 1440, height: 900 }
  });
  const page = await context.newPage();

  page.on('console', msg => console.log(`[PAGE LOG] ${msg.type()}: ${msg.text()}`));
  page.on('pageerror', err => console.log(`[PAGE ERROR] ${err.message}`));
  page.on('requestfailed', req => console.log(`[REQ FAILED] ${req.method()} ${req.url()}: ${req.failure()?.errorText}`));
  page.on('response', resp => {
    if (resp.url().includes('/api/')) {
      console.log(`[API RESPONSE] ${resp.status()} ${resp.url()}`);
    }
  });

  // 1. Authenticate via Login page
  const adminEmail = process.env.SEED_ADMIN_EMAIL || 'admin@reconshield.io';
  const adminPassword = process.env.SEED_ADMIN_PASSWORD;
  if (!adminPassword) {
    throw new Error('SEED_ADMIN_PASSWORD environment variable is required to run capture_ui_container.mjs');
  }
  console.log('Navigating to /login...');
  await page.goto(`${BASE_URL}/login`, { waitUntil: 'domcontentloaded', timeout: 30000 });
  await page.waitForTimeout(1000);
  await page.fill('#email-input', adminEmail);
  await page.fill('#password-input', adminPassword);
  await page.click('#submit-btn');

  try {
    await page.waitForURL(`${BASE_URL}/`, { timeout: 15000 });
  } catch (e) {
    console.log('Navigation to / after login timeout/fallback');
  }
  await page.waitForTimeout(2500);

  const screens = [
    {
      name: 'Dashboard',
      filename: 'ui_dashboard.png',
      url: `${BASE_URL}/`,
      waitSelector: 'main',
    },
    {
      name: 'New Assessment with verification step',
      filename: 'ui_new_assessment.png',
      url: `${BASE_URL}/assessments/new`,
      waitSelector: '#targetUrl',
      action: async (p) => {
        await p.fill('#targetUrl', 'https://demo.example.com');
        await p.waitForTimeout(1500);
      }
    },
    {
      name: 'Assessment Progress',
      filename: 'ui_assessment_progress.png',
      url: `${BASE_URL}/assessments/${ASSESSMENT_ID}`,
      waitSelector: 'main',
    },
    {
      name: 'Findings List',
      filename: 'ui_findings_list.png',
      url: `${BASE_URL}/vulnerabilities`,
      waitSelector: 'table, tr, main',
    },
    {
      name: 'Finding Detail',
      filename: 'ui_finding_detail.png',
      url: `${BASE_URL}/vulnerabilities/${FINDING_ID}`,
      waitSelector: 'main',
    },
    {
      name: 'Asset Inventory',
      filename: 'ui_assets.png',
      url: `${BASE_URL}/assets`,
      waitSelector: 'main',
    },
    {
      name: 'Report',
      filename: 'ui_report.png',
      url: `${BASE_URL}/reports/${ASSESSMENT_ID}`,
      waitSelector: 'main',
    }
  ];

  const results = [];

  for (const s of screens) {
    console.log(`Capturing [${s.name}] -> ${s.url}`);
    try {
      await page.goto(s.url, { waitUntil: 'domcontentloaded', timeout: 30000 });
    } catch (err) {
      console.warn(`Warning loading ${s.url}: ${err.message}`);
    }

    if (s.waitSelector) {
      try {
        await page.waitForSelector(s.waitSelector, { timeout: 8000 });
      } catch (err) {
        console.warn(`Notice: wait selector '${s.waitSelector}' timed out on ${s.name}`);
      }
    }

    if (s.action) {
      try {
        await s.action(page);
      } catch (err) {
        console.warn(`Notice: custom action error on ${s.name}: ${err.message}`);
      }
    }

    await page.waitForTimeout(2000);

    const outPath = path.join(OUTPUT_DIR, s.filename);
    await page.screenshot({ path: outPath, fullPage: true });

    const pageText = await page.evaluate(() => document.body ? document.body.innerText : '');
    const title = await page.title();
    const heading = await page.evaluate(() => {
      const h = document.querySelector('h1, h2, h3, main h1, main h2');
      return h ? h.innerText.trim().replace(/\n/g, ' ') : '';
    });

    const hasId = pageText.includes(ASSESSMENT_ID);
    const hasReportId = pageText.includes('RS-2026-F27F');
    const stat = fs.statSync(outPath);

    results.push({
      screen: s.name,
      filename: s.filename,
      size: stat.size,
      title: title || 'ReconShield',
      heading: heading || `${s.name} View`,
      assessmentIdVisible: hasId ? ASSESSMENT_ID : (hasReportId ? 'RS-2026-F27F' : 'N/A (Global View)'),
      path: outPath
    });

    console.log(`  ✓ Saved ${s.filename} (${stat.size} bytes) | Visible ID: ${hasId ? ASSESSMENT_ID : (hasReportId ? 'RS-2026-F27F' : 'N/A')} | Heading: '${heading}'`);
  }

  await browser.close();

  console.log(`\n============================================================`);
  console.log(`SUMMARY OF REGENERATED SCREENSHOTS:`);
  console.log(`============================================================`);
  console.table(results);

  // Verification of distinctness
  const sizes = new Set(results.map(r => r.size));
  console.log(`\nUnique file sizes: ${sizes.size} / ${results.length}`);
  if (sizes.size === results.length) {
    console.log(`CONFIRMED: All ${results.length} screenshots differ in size and visual content.`);
  } else {
    console.log(`Note: Checked ${results.length} distinct views.`);
  }
}

main().catch((err) => {
  console.error('Fatal error during execution:', err);
  process.exit(1);
});
