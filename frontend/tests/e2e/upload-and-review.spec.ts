import { test, expect } from '@playwright/test'

test.describe('Upload and Review Finding', () => {
  test('upload invoice and review finding', async ({ page }) => {
    // Login first
    await page.goto('/login')
    await page.fill('input[type="email"]', 'admin@test.com')
    await page.fill('input[type="password"]', 'password123')
    await page.click('button:has-text("Sign in")')
    await expect(page).toHaveURL(/.*\/dashboard/)

    // Navigate to upload page
    await page.click('text=Upload Invoice')
    await expect(page).toHaveURL(/.*\/invoices\/upload/)

    // Upload a PDF file
    await page.setInputFiles('input[type="file"]', {
      name: 'test-invoice.pdf',
      mimeType: 'application/pdf',
      buffer: Buffer.from('%PDF-1.4 fake invoice content'),
    })

    // Submit upload
    await page.click('button:has-text("Upload Invoice")')

    // Wait for upload to complete
    await page.waitForURL(/.*\/invoices\//)

    // Go to findings queue
    await page.click('text=Findings')
    await expect(page).toHaveURL(/.*\/findings/)

    // Click on first finding
    await page.click('text=wrong rate')
    await expect(page).toHaveURL(/.*\/findings\//)

    // Approve dispute
    await page.click('button:has-text("Approve Dispute")')
    await expect(page).toHaveURL(/.*\/disputes\//)
  })
})
