// Run against a freshly built standalone demo served at DASHBOARD_URL.
const assert = require('node:assert/strict')
const { test } = require('node:test')
const { chromium } = require('playwright')

test('report filters, navigation, keyboard search and failure recovery', async () => {
  const browser = await chromium.launch({ channel: 'chrome', headless: true })
  try {
    for (const width of [1440, 768, 320]) {
      const page = await browser.newPage({ viewport: { width, height: 900 } })
      page.setDefaultTimeout(7000)
      await page.route('https://fonts.googleapis.com/**', route => route.abort())
      const requests = []
      page.on('request', r => requests.push(new URL(r.url()).pathname))
      await page.goto(process.env.DASHBOARD_URL, { waitUntil: 'domcontentloaded' })
      await page.getByText('Financial position', { exact: true }).waitFor()
      const period = page.getByLabel('Reporting period', { exact: true })
      await period.selectOption('1')
      await page.getByText('1 Apr 2023 – 30 Jun 2023', { exact: true }).waitFor()
      await page.getByText('Retail demo · 2023-04-01 to 2023-06-30').waitFor()
      assert.equal(requests.filter(path => path.endsWith('dashboard-2023-0.json')).length, 1)
      assert.equal(requests.filter(path => path.endsWith('intelligence-2023-1.json')).length, 1)
      assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth))
      await page.keyboard.press('Control+k')
      await page.getByRole('searchbox').fill('Analytics')
      await page.getByRole('dialog').getByRole('link', { name: 'Analytics' }).click()
      assert.ok(page.url().endsWith('#performance'))
      await page.getByRole('button', { name: 'Toggle sidebar' }).click()
      if (width <= 900) {
        await page.getByRole('dialog', { name: 'Workspace navigation' }).waitFor()
        await page.keyboard.press('Escape')
        assert.equal(await page.getByRole('dialog', { name: 'Workspace navigation' }).count(), 0)
      } else {
        assert.equal(await page.locator('.desktop-sidebar.compact').count(), 1)
      }
      await page.route('**/dashboard-2023-2.json', route => route.fulfill({ status: 503, body: '' }))
      await period.selectOption('2')
      await page.getByRole('alert').waitFor()
      await page.unroute('**/dashboard-2023-2.json')
      await page.getByRole('button', { name: 'Try again' }).click()
      await page.getByText('1 Jul 2023 – 30 Sept 2023', { exact: true }).or(page.getByText('1 Jul 2023 – 30 Sep 2023', { exact:true })).waitFor()
      assert.equal(requests.filter(path => path.includes('/intelligence/ask')).length, 0)
      await page.close()
    }
  } finally {
    await browser.close()
  }
})
