import { expect, type Page } from '@playwright/test';
import { chooseOption, command, invitedMember, workspace, test } from './support';

type Fixture = Awaited<ReturnType<typeof workspace>>;

// The foreman asks for the unit and the owner approves it, which hands it over.
async function handOver(owner: Page, worker: Page, fixture: Fixture) {
  await command(worker.request, `${fixture.base}/tools/${fixture.asset.id}/requests`, {
    request_key: crypto.randomUUID(),
  });
  const open = (await (await owner.request.get(`${fixture.base}/tool-requests?pending=true`)).json()).items;
  await command(owner.request, `${fixture.base}/tool-requests/${open[0].id}/approve`, {
    expected_revision: open[0].revision,
  });
}
async function reportLost(page: Page, fixture: Fixture) {
  const tool = await (await page.request.get(`${fixture.base}/tools/${fixture.asset.id}`)).json();
  await command(page.request, `${fixture.base}/tools/${fixture.asset.id}/incidents`, {
    expected_revision: tool.revision,
    kind: 'missing',
    description: 'Not on the truck',
  });
}

test('a warehouse takes a tool back, settles a lost one with whoever has it, and writes one off', async ({
  page,
  browser,
}) => {
  const fixture = await workspace(page);
  const tool = async () => await (await page.request.get(`${fixture.base}/tools/${fixture.asset.id}`)).json();
  const workerContext = await browser.newContext({ baseURL: 'http://127.0.0.1:4173' });
  try {
    const worker = await workerContext.newPage();
    await invitedMember(page, worker, fixture.base, 'foreman', 'Field operator');

    // Take back: the tool returns to its warehouse at once, with nothing for the holder to accept.
    await handOver(page, worker, fixture);
    await page.goto(`/app/tools/${fixture.asset.id}`);
    await page.getByRole('button', { name: 'Take back into warehouse', exact: true }).click();
    const back = page.getByRole('dialog', { name: 'Take back into warehouse: Hammer drill', exact: true });
    await back.getByRole('button', { name: 'Take it back', exact: true }).click();
    await expect(back).toHaveCount(0);
    expect((await tool()).warehouse_id).toBe(fixture.warehouse.id);

    // Lost, then found with someone: it moves to them and the loss closes.
    await handOver(page, worker, fixture);
    await reportLost(page, fixture);
    await page.goto(`/app/tools/${fixture.asset.id}`);
    const lost = page.getByRole('region', { name: 'Lost tool', exact: true });
    await expect(lost).toContainText('Still on Field operator’s record');
    await lost.getByRole('button', { name: 'Found with someone', exact: true }).click();
    const found = page.getByRole('dialog', { name: 'Found with someone: Hammer drill', exact: true });
    await chooseOption(found, 'Who has it?', { label: 'Workspace Owner' });
    await found.getByLabel('Where was it found?').fill('In the office');
    await found.getByRole('button', { name: 'Give it to them', exact: true }).click();
    await expect(found).toHaveCount(0);
    expect(await tool()).toMatchObject({ missing: false, holder_name: 'Workspace Owner' });

    // Lost again, and gone: written off, out of inventory.
    await reportLost(page, fixture);
    await page.goto(`/app/tools/${fixture.asset.id}`);
    await page
      .getByRole('region', { name: 'Lost tool', exact: true })
      .getByRole('button', { name: 'Write off' })
      .click();
    const off = page.getByRole('dialog', { name: 'Write off: Hammer drill', exact: true });
    await off.getByLabel('Why is it being written off?').fill('Stolen from the job trailer');
    await off.getByRole('button', { name: 'Write it off', exact: true }).click();
    await expect(off).toHaveCount(0);
    expect((await tool()).lifecycle).toBe('disposed');
  } finally {
    await workerContext.close();
  }
});
