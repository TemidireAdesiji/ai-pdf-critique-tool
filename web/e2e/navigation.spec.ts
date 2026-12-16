import { expect, test } from '@playwright/test'
import AxeBuilder from '@axe-core/playwright'

const views = [
  ['overview', 'System overview'],
  ['map', 'Territory map'],
  ['assets', 'Asset inventory'],
  ['inspections', 'Inspection queue'],
  ['forecast', 'Stress forecast'],
  ['reports', 'Maintenance reports'],
  ['methodology', 'Methodology'],
] as const

test('every workspace view opens directly with accessible controls', async ({ page }) => {
  test.setTimeout(120_000)
  const errors: string[] = []
  page.on('pageerror', (error) => errors.push(error.message))
  for (const [route, title] of views) {
    await test.step(title, async () => {
      await page.goto('/#' + route)
      await expect(page.getByRole('heading', { level: 1 })).toHaveText(title)
      const audit = await new AxeBuilder({ page })
        .withTags(['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa'])
        .analyze()
      const findings = audit.violations.map((rule) => ({
        rule: rule.id,
        targets: rule.nodes.map((node) => node.target),
      }))
      expect.soft(findings, title).toEqual([])
    })
  }
  expect(errors).toEqual([])
})

for (const width of [390, 768]) {
  test('workspace views fit a ' + width + 'px viewport', async ({ page }) => {
    await page.setViewportSize({ width, height: 844 })
    for (const [route, title] of views) {
      await test.step(title, async () => {
        await page.goto('/#' + route)
        await expect(page.getByRole('heading', { level: 1 })).toHaveText(title)
        await page.evaluate(() => document.fonts.ready)
        const contentWidth = await page.evaluate(() => document.documentElement.scrollWidth)
        expect.soft(contentWidth, title).toBeLessThanOrEqual(width)
      })
    }
  })
}

test('methodology offers sanitized feedback and pilot email drafts', async ({ page }) => {
  await page.goto('/#methodology')
  await expect(page.getByText(/do not represent actual utility infrastructure/)).toBeVisible()
  for (const [name, subject, guidance] of [
    ['Email feedback', 'ClimaGrid engineering feedback', 'Exclude all utility data.'],
    ['Request a pilot', 'ClimaGrid controlled pilot', 'without sensitive data.'],
  ]) {
    const href = await page.getByRole('link', { name, exact: true }).getAttribute('href')
    const draft = new URL(href!)
    expect(draft.protocol).toBe('mailto:')
    expect(draft.pathname).toBe('temidire_adesiji@brown.edu')
    expect(draft.searchParams.get('subject')).toBe(subject)
    expect(draft.searchParams.get('body')).toContain(guidance)
  }
})
