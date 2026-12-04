import { expect } from '@playwright/test';
import { command, fillReturnDate, invitedMember, workspace, test } from './support';

test('a checkout names its return date, and the holder asks a manager for more time', async ({ page, browser }) => {
  const fixture = await workspace(page);
  const workerContext = await browser.newContext({
    baseURL: 'http://127.0.0.1:4173',
    viewport: { width: 390, height: 844 },
  });
  try {
    const worker = await workerContext.newPage();
    await invitedMember(page, worker, fixture.base, 'foreman', 'Field operator');
    await worker.goto(`/app/checkout/${fixture.asset.id}?action=request`);
    const due = await fillReturnDate(worker, 2);
    await worker.getByRole('button', { name: 'Request from Main warehouse', exact: true }).click();
    await expect(worker.getByRole('form', { name: 'Action details', exact: true })).toHaveCount(0);
    const open = (await (await page.request.get(`${fixture.base}/tool-requests?pending=true`)).json()).items;
    expect(open[0].expected_return_on).toBe(due);
    await command(page.request, `${fixture.base}/tool-requests/${open[0].id}/approve`, {
      expected_revision: open[0].revision,
    });
    expect((await (await page.request.get(`${fixture.base}/tools/${fixture.asset.id}`)).json()).due_on).toBe(due);

    // The holder sees when it's due and asks to keep it longer.
    await worker.goto(`/app/mine/${fixture.asset.id}`);
    await expect(worker.getByRole('status').filter({ hasText: 'Due back' })).toBeVisible();
    await worker.getByRole('button', { name: 'Ask for more time', exact: true }).click();
    const later = new Date();
    later.setDate(later.getDate() + 9);
    const until = [later.getFullYear(), later.getMonth() + 1, later.getDate()]
      .map((part) => String(part).padStart(2, '0'))
      .join('-');
    const form = worker.getByRole('form', { name: 'Action details', exact: true });
    await form.getByLabel('Keep it until').fill(until);
    await form.getByLabel('Why?').fill('The job ran long');
    await form.getByRole('button', { name: 'Ask for more time', exact: true }).click();
    await expect(form).toHaveCount(0);
    await expect(worker.getByText('waiting for a manager', { exact: false })).toBeVisible();
    await worker.screenshot({ path: 'artifacts/browser-results/returns-asked.png' });

    // The manager decides on the Queue.
    await page.goto('/app/operations');
    const asking = page.getByRole('region', { name: 'Asking for more time', exact: true });
    await expect(asking).toContainText('The job ran long');
    await asking.getByRole('button', { name: 'Approve more time for Hammer drill', exact: true }).click();
    await expect(asking).toHaveCount(0);
    expect((await (await page.request.get(`${fixture.base}/tools/${fixture.asset.id}`)).json()).due_on).toBe(until);
  } finally {
    await workerContext.close();
  }
});
