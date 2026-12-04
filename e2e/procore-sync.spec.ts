import { expect } from '@playwright/test';
import { createServer, type Server } from 'node:http';
import { ownedCompany, test } from './support';

// The browser suite points the API at this stand-in for Procore (scripts/browser-suite.mjs).
// It answers the token and List Projects calls; everything on Tool Tracker's side is real.
const stub = process.env.PROCORE_API_URL;
const procoreCompany = String(4_000_000_000 + Math.floor(Math.random() * 1_000_000));
let server: Server | undefined;

test.beforeAll(async () => {
  if (!stub) return;
  server = createServer((request, response) => {
    response.setHeader('Content-Type', 'application/json');
    if (request.method === 'POST' && request.url === '/oauth/token') {
      response.end(JSON.stringify({ access_token: 'stub-token', token_type: 'bearer', expires_in: 5400 }));
      return;
    }
    if (request.url?.startsWith('/rest/v1.1/projects') && request.headers['procore-company-id'] === procoreCompany) {
      response.end(JSON.stringify([{ id: 7_100_200_300, name: 'Harbor substation', active: true }]));
      return;
    }
    // Any other company ID is one the app was never installed in.
    response.statusCode = 403;
    response.end(JSON.stringify({ error: 'Forbidden' }));
  });
  await new Promise<void>((resolve) => server!.listen(Number(new URL(stub).port), '127.0.0.1', resolve));
});
test.afterAll(() => new Promise<void>((resolve) => (server ? server.close(() => resolve()) : resolve())));

test('an admin connects Procore, syncs its projects into jobs, and sees which jobs Procore owns', async ({ page }) => {
  test.skip(!stub, 'Needs the browser suite’s Procore stand-in.');
  await ownedCompany(page);
  await page.goto('/app/settings');
  const card = page.getByRole('region', { name: 'Procore', exact: true });
  const companyId = card.getByLabel('Procore company ID', { exact: true });
  const save = card.getByRole('button', { name: 'Save company ID', exact: true });

  // A company ID the app can't reach says so in the card.
  await companyId.fill('1234');
  await save.click();
  await expect(save).toHaveCount(0);
  await card.getByRole('button', { name: 'Sync now', exact: true }).click();
  await expect(card.getByRole('alert')).toContainText('Procore refused access to company 1234');

  await companyId.fill(procoreCompany);
  await save.click();
  await expect(save).toHaveCount(0);
  await expect(card.getByRole('alert')).toHaveCount(0);
  await card.getByRole('button', { name: 'Sync now', exact: true }).click();
  await expect(card.getByText('1 active project · 1 added', { exact: true })).toBeVisible();

  await page.goto('/app/jobs');
  const row = page.getByRole('button', { name: 'Open Harbor substation', exact: true });
  await expect(row).toContainText('From Procore');
  await row.click();
  const sheet = page.getByRole('dialog', { name: 'Harbor substation' });
  await expect(sheet.getByText('From Procore', { exact: true })).toBeVisible();
  await sheet.getByRole('tab', { name: 'Details', exact: true }).click();
  await expect(sheet.getByText(/This job comes from Procore/)).toBeVisible();
  await expect(sheet.getByLabel('Job name', { exact: true })).toHaveCount(0);
  await expect(sheet.getByRole('button', { name: 'Archive job', exact: true })).toHaveCount(0);
});
