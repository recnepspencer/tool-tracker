import { expect, type Page } from '@playwright/test';
import { command, invitedMember, workspace, test } from './support';

type Fixture = Awaited<ReturnType<typeof workspace>>;
const shots = process.env.NELSON_BROWSER_RESULTS ?? 'artifacts/browser-results';

// The foreman asks for a unit and the owner releases it, leaving a pickup for the foreman to accept.
async function releaseTo(owner: Page, worker: Page, fixture: Fixture, assetId: string) {
  await worker.goto(`/app/checkout/${assetId}?action=request`);
  await worker.getByRole('button', { name: 'Request from Main warehouse', exact: true }).click();
  await expect(worker.getByRole('form', { name: 'Action details', exact: true })).toHaveCount(0);
  const open = (await (await owner.request.get(`${fixture.base}/tool-requests?pending=true`)).json()).items;
  const request = open.find((item: { asset_id: string }) => item.asset_id === assetId);
  await command(owner.request, `${fixture.base}/tool-requests/${request.id}/approve`, {
    expected_revision: request.revision,
    note: '',
  });
}
async function openReview(worker: Page) {
  await worker.goto('/app/mine');
  await worker
    .getByRole('article', { name: 'Hammer drill pending handoff', exact: true })
    .getByRole('button', { name: 'Review and accept', exact: true })
    .click();
  return worker.getByRole('dialog', { name: 'Hammer drill transfer review', exact: true });
}

test('a coded tool is accepted with its code or a photo, and labels print from the app', async ({ page, browser }) => {
  const fixture = await workspace(page);
  const model = (await (await page.request.get(`${fixture.base}/tool-models`)).json()).items[0];

  // Turning codes on for the model labels the units it already has.
  await page.goto(`/app/catalog?model=${model.id}`);
  const edit = page.getByRole('dialog', { name: 'Edit model', exact: true });
  await edit.getByRole('switch', { name: 'Each unit carries a code' }).click();
  await edit.getByRole('button', { name: 'Save model', exact: true }).click();
  await expect(edit).toHaveCount(0);
  const tool = async (id: string) =>
    (await (await page.request.get(`${fixture.base}/tools/${id}`)).json()) as {
      unit_code: string;
      holder_name: string | null;
    };
  const first = (await tool(fixture.asset.id)).unit_code;
  const second = (await tool(fixture.second.id)).unit_code;
  expect(first).toMatch(/^[A-Z0-9]{4}$/);
  expect(second).not.toBe(first);

  await page.goto(`/app/labels?model=${model.id}`);
  await expect(page.getByRole('img', { name: `QR code for ${first}`, exact: true })).toBeVisible();
  await expect(page.getByRole('img', { name: `QR code for ${second}`, exact: true })).toBeVisible();
  await page.screenshot({ path: `${shots}/unit-codes-labels.png` });

  // A scanned label opens the tool that carries it.
  await page.goto(`/app/code/${first}`);
  await expect(page).toHaveURL(new RegExp(`/app/tools/${fixture.asset.id}$`));
  await expect(page.getByText(first, { exact: true }).first()).toBeVisible();
  await page.locator('.unit-code-card').scrollIntoViewIfNeeded();
  await page.waitForTimeout(400);
  await page.screenshot({ path: `${shots}/unit-codes-tool.png` });

  const workerContext = await browser.newContext({
    baseURL: 'http://127.0.0.1:4173',
    viewport: { width: 390, height: 844 },
  });
  try {
    const worker = await workerContext.newPage();
    await invitedMember(page, worker, fixture.base, 'foreman', 'Field operator');

    // The code: a wrong one is refused, the right one takes custody.
    await releaseTo(page, worker, fixture, fixture.asset.id);
    let sheet = await openReview(worker);
    const accept = worker.getByRole('button', { name: 'Accept — take custody', exact: true });
    await expect(sheet.getByText(first, { exact: true })).toHaveCount(0);
    await expect(accept).toBeDisabled();
    await worker.screenshot({ path: `${shots}/unit-codes-accept.png` });
    await sheet.getByLabel('Code on the tool', { exact: true }).fill(second);
    await accept.click();
    await expect(sheet.getByRole('alert')).toContainText('That code belongs to a different tool');
    await sheet.getByLabel('Code on the tool', { exact: true }).fill(first.toLowerCase());
    await accept.click();
    await expect(sheet).toHaveCount(0);
    expect((await tool(fixture.asset.id)).holder_name).toBe('Field operator');

    // The scanner says so when there is no camera to use.
    await releaseTo(page, worker, fixture, fixture.second.id);
    sheet = await openReview(worker);
    await sheet.getByRole('button', { name: 'Scan label', exact: true }).click();
    const scanner = worker.getByRole('dialog', { name: "Scan the tool's label", exact: true });
    await expect(scanner.getByRole('alert')).toContainText('The camera is not available here');
    await scanner.getByRole('button', { name: 'Close scanner', exact: true }).click();

    // A photo in place of the code is accepted and left for a manager to check.
    await sheet.locator('input[type="file"]').setInputFiles('e2e/fixtures/hammer-drill.jpg');
    await expect(sheet.getByText('A manager will check this photo', { exact: false })).toBeVisible();
    await sheet.getByText('A manager will check this photo', { exact: false }).scrollIntoViewIfNeeded();
    await worker.screenshot({ path: `${shots}/unit-codes-accept-photo.png` });
    await accept.click();
    await expect(sheet).toHaveCount(0);
    expect((await tool(fixture.second.id)).holder_name).toBe('Field operator');

    await page.goto('/app/operations?history=true');
    await expect(page.getByText('Accepted by photo', { exact: true })).toBeVisible();
    await expect(page.getByRole('link', { name: 'View photo', exact: true })).toBeVisible();
    await page.screenshot({ path: `${shots}/unit-codes-history.png` });
  } finally {
    await workerContext.close();
  }
});
