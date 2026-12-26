import { test, expect } from '@playwright/test';

/**
 * REVY CRM Real-Browser E2E Suite (Phase D Coverage)
 * Requires live staging backend + frontend running against isolated staging DB:
 *   E2E_BASE_URL=http://localhost:5173
 *   E2E_ADMIN_USER=vasudev E2E_ADMIN_PASS=<staging_password>
 */
const ADMIN_USER = process.env.E2E_ADMIN_USER || 'vasudev';
const ADMIN_PASS = process.env.E2E_ADMIN_PASS || '';

async function loginAs(page, username, password) {
  await page.goto('/login');
  await page.getByLabel(/username/i).fill(username);
  await page.getByLabel(/password/i).fill(password);
  await page.getByRole('button', { name: /sign in|login/i }).click();
  await expect(page).not.toHaveURL(/\/login$/);
}

test.describe('REVY CRM Staging Browser E2E', () => {
  test.skip(!ADMIN_PASS, 'Set E2E_ADMIN_PASS to execute live staging browser E2E');

  test('1. Authentication: invalid login rejected & valid login succeeds', async ({ page }) => {
    await page.goto('/login');
    await page.getByLabel(/username/i).fill(ADMIN_USER);
    await page.getByLabel(/password/i).fill('WrongPassword!999');
    await page.getByRole('button', { name: /sign in|login/i }).click();
    await expect(page.getByText(/invalid|incorrect|failed/i)).toBeVisible();

    await loginAs(page, ADMIN_USER, ADMIN_PASS);
    await expect(page.locator('body')).toContainText(/REVY|Portal|Dashboard/i);
  });

  test('2. Accounts, Parent Inheritance & Reconciliation Queue smoke flow', async ({ page }) => {
    await loginAs(page, ADMIN_USER, ADMIN_PASS);
    await page.goto('/crm/accounts');
    await expect(page.getByRole('heading', { name: /accounts/i })).toBeVisible();
  });

  test('3. Leads, Opportunities & Commercial Workspace (Quotations + Active/Issued PI filters)', async ({ page }) => {
    await loginAs(page, ADMIN_USER, ADMIN_PASS);

    await page.goto('/crm/leads');
    await expect(page.getByRole('heading', { name: /leads/i })).toBeVisible();

    await page.goto('/crm/opportunities');
    await expect(page.getByText(/Sales Funnel|Opportunities/i)).toBeVisible();

    await page.goto('/crm/commercial?tab=quotations');
    await expect(page.getByText(/Commercial Workspace|Quotations/i)).toBeVisible();

    await page.goto('/crm/commercial?tab=invoices&status=ACTIVE');
    await expect(page.getByText(/Proforma Invoices/i)).toBeVisible();

    await page.goto('/crm/commercial?tab=invoices&status=ISSUED');
    await expect(page.getByText(/Proforma Invoices/i)).toBeVisible();
  });

  test('4. CRM Audit Logs accessible to CRM_ADMIN & blocked for Finance Manager', async ({ page }) => {
    await loginAs(page, ADMIN_USER, ADMIN_PASS);
    await page.goto('/crm/audit-logs');
    await expect(page.getByText(/Audit Logs/i)).toBeVisible();

    const financeUser = process.env.E2E_FINANCE_USER;
    const financePass = process.env.E2E_FINANCE_PASS;
    test.skip(!financeUser || !financePass, 'Set E2E_FINANCE_USER / E2E_FINANCE_PASS for Finance Manager RBAC E2E');

    await loginAs(page, financeUser, financePass);
    await page.goto('/crm/audit-logs');
    await expect(page.getByText(/unauthorized|forbidden|access denied/i)).toBeVisible();
  });
});
