import { expect, test } from '@playwright/test'

test('displays the RouteX frontend verification page', async ({ page }) => {
  await page.goto('/')

  await expect(page.getByRole('heading', { name: 'RouteX' })).toBeVisible()
  await expect(
    page.getByText('Logistics and Fleet Management System'),
  ).toBeVisible()
  await expect(
    page.getByText('Frontend is running successfully'),
  ).toBeVisible()

  for (const technology of ['React', 'TypeScript', 'Vite', 'Tailwind CSS']) {
    await expect(page.getByText(technology, { exact: true })).toBeVisible()
  }
})
