import fs from 'fs';
import path from 'path';
import { fileURLToPath } from 'url';
import { chromium } from 'playwright';
import { createServer } from 'vite';

const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);
const projectRoot = path.resolve(__dirname, '..');
const fidelityDir = path.resolve(projectRoot, 'docs', 'fidelity');
const stitchDir = path.resolve(fidelityDir, 'stitch');
const appDir = path.resolve(fidelityDir, 'app');

fs.mkdirSync(stitchDir, { recursive: true });
fs.mkdirSync(appDir, { recursive: true });

const STITCH_SCREENS = [
  // Desktop
  {
    key: 'login-desktop',
    url: 'https://lh3.googleusercontent.com/aida/AEtjO1WAwki9A2lg6mu4qOj0olSK2bCERoUgPusHp9YxRmklmedqtGQ7ZuLM0esAcWpZYSOyAaKkdwWQBVFfvtgqoBP9XdNEcGoybw5w0gam-U5NzgNdcxgilRRGKesdu7yW-Tjhxlh0AzxfyJbjW9paAo9H7pK-F9af8ZdgogZ8c7PMgpein5ZX5rxMhQ237HHIh8OJAHTuEBZNE5QQwDTpWzQ1CngJaUwO0WTIy9LZU7eIl02APBNHZfMfQrk',
  },
  {
    key: 'dashboard-desktop',
    url: 'https://lh3.googleusercontent.com/aida/AEtjO1VhFVvbUlZQCT1wbCj-pf1PY8Zf0Ynix2pMGwx3q4F20Q1of-0BvzuzbsKF-Nv_10OUHlZiY3JmxIdlAo1azbGvb1f2uvUeny27QY6HrpbYT7FuEV3VCqyBBJMQdOD_wXLoSIHfkZ4a4l_0btz3Q1NFoAJi5izEmA3kn8Oe-bhPSqCbPia0I6IG7-cwPaDm2If4J3M2lRf321mg9pTj9CIEgHg1QeV1TVSS-Tf_dsNortbgjnM8qetVz68',
  },
  {
    key: 'assessments-history-desktop',
    url: 'https://lh3.googleusercontent.com/aida/AEtjO1XRVk5buQYMOMuVnHfJ7McZ6844AcauZEOCc22s4GyaUxhWI9cyq8AzUTRZr8ftbZJfS1F7xskg9kiItY3EIu7Nbg_Ml9xmVhGZpjnV0MDarbIPx3sjqobxIii0Cr2TjYQWXQrHjuIXQ2cyKEZHWWRaJAe2l9F6ogy3kCSE8ynLgWmWGRAPuSBqzQMrTpWOJipx6ktG7Ps31Sg0N03ZSHob7DZq831q5UYiHHRf3y-zFr0JjRcBBoUbiow',
  },
  {
    key: 'new-assessment-desktop',
    url: 'https://lh3.googleusercontent.com/aida/AEtjO1WBwzZCH7WNgEOJ6I3_D6iza51LQAYM5H1jB_TENXNw4fQ1biVh_synwprgjt8Q_NpmM3en1qDeiFUGge4zplmHdJNUb8G7LQAaOkot6EAXPGabZVn_7eABIVYGD__z7-PpzwvyB9O5qVIlAeWF7ts0M0vaWllfiZP-i7WZ55trDN_90p5ERLkDihsJEHFIQePlzhGUs7HZZnhXqWO57lY2swG6WFeEuxD6MvkFFaqbFcqEiVpSVbGiyF4',
  },
  {
    key: 'assessment-progress-desktop',
    url: 'https://lh3.googleusercontent.com/aida/AEtjO1XnkA1HqmYTmaKxes_O-8WNQP48uYrRvtxNkvCSwEuRTomSR80mS7VldOrvo0BY6T3itczNuY6J5QD0sLbots0wyq4Hr2FxG0qgz5Plp8aRtXy2Alo5JNjJE5LzRHTxfkOUQK19i1lBQ6toLvseqf8EyI7kuofrFXbjhbW3sEZ2Gex_KLe6vZ2YYiCoyuYQzXHu_mdEuynroTdho4R5YNOdN8EfzuM1AbfMmvhu8HJRTtd1pzy-8e2uIA',
  },
  {
    key: 'assets-desktop',
    url: 'https://lh3.googleusercontent.com/aida/AEtjO1Ux8rdOQx_d6SKHjevlzageimdDkCTejpOi7VrsWxBLPCc4DCe3yJRW_pitb1Wa5VKRPQVxULG-uHf3Hx5cRX5QbMvzC3Nb7mJ8rdj4W2hph3hufBqMdhrr9nj2IFlNuxcwWR7AsAdGsQYyOSAcwDkwOm9IOO07rQVqfhnPhmDjyN38lJdXwGwsZohc1EmLOMpLkNKYOJBI5BkkLo7Kf7YmWrDcJGoV5whViD8RzOhwYGmjRWMowpdVU7E',
  },
  {
    key: 'vulnerabilities-desktop',
    url: 'https://lh3.googleusercontent.com/aida/AEtjO1VRgkAGB4kinuCABO5hzLswDW_xIgXHwsafw3bpUbsiomBU1Bly1p4-m3IpXyuO5bjJADCT5Scb-8ptrcqZvQNw1f5HBRiS2QFRtWe0Wf2sRcM_4j2TttvxY68mxO49YMuPCo6RRIaCdDynRakt1lKw73ppOZl-4n5nqk3edy8e6Zn0rldYB5vSfght-0ACzWw76hqsahpZS9e1OfwNS51zy6_9jcDNYan4t-Z2zCja0sI627VpUGlOTQ',
  },
  {
    key: 'vulnerability-detail-desktop',
    url: 'https://lh3.googleusercontent.com/aida/AEtjO1UjnQESCHY7V75sO-W69f2P53bcILcys9xWX-VVb7UK5t71GSf31hK7vUg_qkIRn3f1pi1PAh3HKAysdBvjnQDnC2M2E-5NZG1JElIMitNWviFx4bNm-pzngQANwDs7-akG0Fm4Ifc5xz8FfCX1NqPgIvnAK3KGaQN_mnFuK-zHd8bCuex3HM244WBHQkt63nmzTyoJxKp_rPuNiB-Ub2MniUYzehULyONZe9ePrLabaH2BoMZ6hRX58Q',
  },
  {
    key: 'report-detail-desktop',
    url: 'https://lh3.googleusercontent.com/aida/AEtjO1W062U5wJwEkvb3BYdrK9D11bniqbV3k9RRlGFg4a0zphrw7-ypJa4iNWgyihAYe1gOiS3lcY6ZJk2YSGdSI8esPIkmbA8Bx-GBaCtm5Eiz5FSIeC-mVTEC_S72Gf_hh8yksoWipH-8Tbp9gCdsg_Ua-PtVjA46IR9SMZGgKQ6yAwGteZ1oM9b-GXinUc5Dml5zKBzvoauhO6f6nSDrGMmbCEi2Jc1rGhg4SRzH5bp5srfaRHkiOrcNgg',
  },
  {
    key: 'settings-desktop',
    url: 'https://lh3.googleusercontent.com/aida/AEtjO1VUkL3bdwdUaRnjdT2QviSqq26LBuu5Zczfnmh776p86YT9OibeUj5ySa25CYIjWxrtgoJM62QOG8nJSX-bOQwVhxkYp8C0m4H01lwSonZWOLhOUZrmWmsAZeNHD1vWRpBC6rztakKMGIBHcFjtavtCZojz3lB2OcmlesTMHJVSCunnHMeAmxtJ_6hdNUhdQYDkSBW0mA7GO3jiW8tQuMldWpAZiSry2XiXyGLnsLhpycdVKZi3_RtoOds',
  },

  // Mobile
  {
    key: 'dashboard-mobile',
    url: 'https://lh3.googleusercontent.com/aida/AEtjO1XA7kmpKI1XLwPgtzKpY-raMvAN07NUqZfMBN3-50HsScZCTPQQ6YritQc0JhBDM0bhvPcR8w1e-OZ5LMlUg3QkUnHnWZVVLUqy1EagBv0azJWIa0_cOrYTXbbZv0kema0LICB713tDPnQiGtnbmdAHX61_N9OG30VUTRaMi3KhPDgs-Rkm6MuPNZs_2Pn59J2mvj3S2o0uGo6z_cqn3ZQ33hzMAmyzCKWbqvNar9XRA6doZJzsCLET4A',
  },
  {
    key: 'new-assessment-mobile',
    url: 'https://lh3.googleusercontent.com/aida/AEtjO1UMKrihIcIG4eSaFllGriv5HhG1TjbyBTi20NFFD0ZOscpulKUVNv_siKSg-j7TAxZvpFW227njNN5OkgiuCs659k5VT8UxEo-uvBrCzsxx5UW3595VV8pDrzzVf5jxzT68Zw9MAwUhADe8GltbkPsWo0441EjLThPDkEjVn_bpemvH-zOm3lf48V5_4gqW4nqzrZlxBj7eSn8u7irJK0OS-hdbzH4Fdu0m3R79Eo_AE4Ov9xeUvT5gxJY',
  },
  {
    key: 'assessment-progress-mobile',
    url: 'https://lh3.googleusercontent.com/aida/AEtjO1VNxwxrgIO2oyomUEG4AKfVvW0Wn1Gw4sMbOFDTGNrTG9vJFJjbX_gVjJA6KcVpAA0V1qCgfiyb9JPdaDJtbSjSsLMrhsxXdjKUMtC-zZs3gtg4ZzT86Ysj72EIF2c4feiUxJuF6cfveLV5HbNXIX0dLcUgiRzCrcct42vL_lecY8cOrqGsq-evaWaUgtEaUHbCQYYUXOEERDp1qjPXkZKNM0wa-yNFvVOtR8acO6FaHfuuJchjylzv6Q',
  },
  {
    key: 'assets-mobile',
    url: 'https://lh3.googleusercontent.com/aida/AEtjO1VpJulZt3GkgmrSDCmvPgpopSCv0-FvaxEkPWonLD0YjUQd8aMVZEoiWp-Dd1dKGxYhpNemTAvAdm_88-hVK4MxFufT0dwkHTAUGAUAUwuR99-vmslczb6ZDDUA1FEr_AJz7ewVaHYl_ymqIxamoVVzbTM2QcgJZKaD_IwD7NJQ-xm2rrBCEJC5jyOIGsO8MmJhqTSpqdzW7PK-lUl4NOGeJl9jEa6dAGmIRK2PBiGCvYOefK6glNXhm8I',
  },
  {
    key: 'vulnerabilities-mobile',
    url: 'https://lh3.googleusercontent.com/aida/AEtjO1XnoYY_V5IZg_24K7v64MPfMNs5-VHlpvCsP0cx0gPGf_x6j1lB0Z7l9tFpJR_lrx5XiSKvW4hUWUr5AgVZgo_BD9t1NK3FVGlApPWOmVyWCir6uJtjk0QPgGJsjY1hvLzlrqXLGjlOqMjJOM1GTGOpWe3aGo3jf4IwtO8v088bbswuUSfkRMqfc3PkWbFbBJsObzGQE1ERdrPd8VPrn3OGWLNL8EJPIkoARsSNHmBkZhZmAxr07apjClY',
  },
  {
    key: 'vulnerability-detail-mobile',
    url: 'https://lh3.googleusercontent.com/aida/AEtjO1WmGVvwL9Jycvb4koDXpjDUDx80wDEzpNe7Ir4XgRDy5lIPA4wnEeoErDfqetW3Xk7Ppkk86PDHJ3Exx0bw08b3DbeeKccy_IKaEkXpD50hUY04RsXo6RXViY226xldD1xh4qdXCLI1Kbxk9CD6HiKEoJtOuTE4mETm95CKOIQoK7eetHQDN7PzfpQfclbzgYFFZawfUf9Wlcr0HIzDYeqeuMKIDxET-hQ7ps9_yFIB4YpZtZmsBNpD0Lg',
  },
  {
    key: 'report-detail-mobile',
    url: 'https://lh3.googleusercontent.com/aida/AEtjO1UCRzvrUgMyn5AK6nduHDoqAf88j4TjxSDiISb2rGBkg_LsVD17pzj8C5BZvFvN9LAa7OZiSINSs7olOnG4rSFW3Saaog-7dn5U4X2yrCoaZUJDoqdW4btyVBjGcBDpA8A9gWln6gSBU7e2zcKfeO-2rs2N8sjqXD_5XJcougLOvqXBydb5IM21IJhaDvkh7JTe-6yVNX9ks9gerNd7OqTzjV5PTV37NWS5U73Caq5KTnO5Lg4bYEEm8A',
  },
  {
    key: 'drawer-mobile',
    url: 'https://lh3.googleusercontent.com/aida/AEtjO1UGWZBoSYuUlTJbSzdPDoOB0_YogKqzM6pEhAwTwgUTc3oyo6FNjGCjb7i0sBZVG1LTeky0VVniL1P8cHmJbwP7aQ_3mhsmMxngOiQ7Z2ENbLJC809N2PttdOknvcFxSY_4AJ1ql6M_vI4l80SRIEY0vPUA5mLdE9GFnsqlTnhiVN4unmfJTOlikH-R2awwSuVMEzyP62gjxmkKl1CZ-xcFCCO4cKhrAfUFd_o6gPjw_axkOoP2l3uV7WA',
  },
];

const APP_ROUTES = [
  { name: 'login', path: '/login', hasDrawer: false },
  { name: 'dashboard', path: '/', hasDrawer: true },
  { name: 'assessments-history', path: '/assessments', hasDrawer: false },
  { name: 'new-assessment', path: '/assessments/new', hasDrawer: false },
  { name: 'assessment-progress', path: '/assessments/a-003', hasDrawer: false },
  { name: 'assets', path: '/assets', hasDrawer: false },
  { name: 'vulnerabilities', path: '/vulnerabilities', hasDrawer: false },
  { name: 'vulnerability-detail', path: '/vulnerabilities/f-001', hasDrawer: false },
  { name: 'reports', path: '/reports', hasDrawer: false },
  { name: 'report-detail', path: '/reports/RS-2026-0024', hasDrawer: false },
  { name: 'settings', path: '/settings', hasDrawer: false },
];

async function downloadStitchScreenshots() {
  console.log('Downloading Stitch screenshots...');
  for (const screen of STITCH_SCREENS) {
    const dest = path.join(stitchDir, `${screen.key}.png`);
    if (fs.existsSync(dest) && fs.statSync(dest).size > 1000) {
      console.log(`  Already downloaded: ${screen.key}.png`);
      continue;
    }
    try {
      console.log(`  Fetching ${screen.key}...`);
      const resp = await fetch(screen.url);
      if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
      const arrayBuffer = await resp.arrayBuffer();
      fs.writeFileSync(dest, Buffer.from(arrayBuffer));
      console.log(`  ✓ Saved ${screen.key}.png (${Buffer.from(arrayBuffer).length} bytes)`);
    } catch (err) {
      console.error(`  ✗ Failed downloading ${screen.key}:`, err.message);
    }
  }
}

async function captureAppScreenshots() {
  console.log('\nStarting Vite dev server...');
  const server = await createServer({
    root: projectRoot,
    server: { port: 5173, host: '127.0.0.1' },
    logLevel: 'error',
  });
  await server.listen();
  const address = server.httpServer?.address();
  const baseUrl = `http://127.0.0.1:${address?.port || 5173}`;
  console.log(`Dev server listening at ${baseUrl}`);

  console.log('\nLaunching Playwright Chromium...');
  const browser = await chromium.launch({ headless: true });

  try {
    // 1. Capture 1440px Desktop screenshots
    const desktopContext = await browser.newContext({
      viewport: { width: 1440, height: 900 },
      deviceScaleFactor: 1,
    });
    const desktopPage = await desktopContext.newPage();

    for (const route of APP_ROUTES) {
      const targetUrl = `${baseUrl}${route.path}`;
      console.log(`Capturing Desktop (1440px): ${route.name} (${route.path})`);
      await desktopPage.goto(targetUrl, { waitUntil: 'networkidle', timeout: 30000 });
      // wait extra time for charts / animations / fonts to render
      await desktopPage.waitForTimeout(1000);

      const dest = path.join(appDir, `${route.name}-1440px.png`);
      await desktopPage.screenshot({ path: dest, fullPage: true });
      console.log(`  ✓ Saved ${route.name}-1440px.png`);
    }
    await desktopContext.close();

    // 2. Capture 390px Mobile screenshots
    const mobileContext = await browser.newContext({
      viewport: { width: 390, height: 844 },
      deviceScaleFactor: 2,
      isMobile: true,
      hasTouch: true,
    });
    const mobilePage = await mobileContext.newPage();

    for (const route of APP_ROUTES) {
      const targetUrl = `${baseUrl}${route.path}`;
      console.log(`Capturing Mobile (390px): ${route.name} (${route.path})`);
      await mobilePage.goto(targetUrl, { waitUntil: 'networkidle', timeout: 30000 });
      await mobilePage.waitForTimeout(1000);

      const dest = path.join(appDir, `${route.name}-390px.png`);
      await mobilePage.screenshot({ path: dest, fullPage: true });
      console.log(`  ✓ Saved ${route.name}-390px.png`);

      // If drawer screen needed on dashboard
      if (route.name === 'dashboard') {
        const hamburger = mobilePage.locator('button[aria-label="Open navigation menu"]');
        if (await hamburger.isVisible()) {
          console.log('Capturing Mobile Drawer Open...');
          await hamburger.click();
          await mobilePage.waitForTimeout(400);
          const drawerDest = path.join(appDir, `drawer-mobile-390px.png`);
          await mobilePage.screenshot({ path: drawerDest, fullPage: false });
          console.log(`  ✓ Saved drawer-mobile-390px.png`);
        }
      }
    }
    await mobileContext.close();
  } finally {
    await browser.close();
    await server.close();
  }
}

async function run() {
  await downloadStitchScreenshots();
  await captureAppScreenshots();
  console.log('\nAll fidelity screenshots captured successfully!');
}

run().catch((err) => {
  console.error('Fatal error capturing fidelity:', err);
  process.exit(1);
});
