import { test, expect } from '@playwright/test'

test.describe('Dispute Email Approval', () => {
  test('approve dispute email', async ({ page }) => {
    // Login first
    await page.goto('/login')
    await page.fill('input[type="email"]', 'admin@test.com')
    await page.fill('input[type="password"]', 'password123')
    await page.click('button:has-text("Sign in")')
    await expect(page).toHaveURL(/.*\/dashboard/)

    // Navigate to disputes
    await page.click('text=Disputes')
    await expect(page).toHaveURL(/.*\/disputes/)

    // Click on first dispute to approve
    await page.click('text=Approve')
    await expect(page).toHaveURL(/.*\/disputes\//)

    // Confirm approval
    await page.click('button:has-text("Confirm Approve")')
    await expect(page).toHaveURL(/.*\/disputes/)
  })

  test('reject dispute email', async ({ page }) => {
    // Login first
    await page.goto('/login')
    await page.fill('input[type="email"]', 'admin@test.com')
    await page.fill('input[type="password"]', 'password123')
    await page.click('button:has-text("Sign in")')
    await expect(page).toHaveURL(/.*\/dashboard/)

    // Navigate to disputes
    await page.click('text=Disputes')
    await expect(page).toHaveURL(/.*\/disputes/)

    // Click on first dispute to reject
    await page.click('text=Reject')
    await expect(page).toHaveURL(/.*\/disputes\//)

    // Confirm rejection
    await page.click('button:has-text("Confirm Reject")')
    await expect(page).toHaveURL(/.*\/disputes/)
  })
})
