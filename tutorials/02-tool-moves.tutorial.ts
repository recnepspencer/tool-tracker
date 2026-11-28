import { test } from '../e2e/support';
import { studio } from './kit';
import { world } from './world';

test('2. How a tool moves', async ({ browser }) => {
  const demo = await world(browser);
  const { maria, jordan, dana } = demo.people;
  const s = await studio(browser, '02-how-a-tool-moves', 'Tool Tracker · Overview', 'How a tool moves');
  const { app } = s;
  const button = (name: string) => app.getByRole('button', { name, exact: true });
  const tab = (name: string) => app.getByRole('navigation', { name: 'Main' }).getByRole('link', { name, exact: true });
  const accept = async () => {
    await s.tap(app.getByRole('article', { name: 'Rotary laser level pending handoff' }).getByRole('button', { name: 'Review and accept' }));
    const review = app.getByRole('dialog', { name: 'Rotary laser level transfer review', exact: true });
    await s.tap(review.getByRole('checkbox', { name: 'I have inspected this tool' }));
    await s.tap(review.getByRole('button', { name: 'Accept — take custody', exact: true }));
    await review.waitFor({ state: 'hidden' });
  };

  await s.as(maria, 'phone', '/app/mine');
  await app.getByRole('heading', { name: 'My tools', exact: true }).waitFor();
  await s.say('Every tool in Tool Tracker is always with someone: a warehouse or a person. This video follows one laser level from the warehouse to two foremen, and shows what each person does.');
  await s.say('Maria is a foreman. She needs a laser level for the library job, so she opens Checkout.');
  await s.tap(tab('Checkout'));
  const filters = app.getByRole('dialog', { name: 'Catalog filters', exact: true });
  await s.tap(filters.getByRole('button', { name: 'Done', exact: true }));
  await s.type(app.getByLabel('Search tools', { exact: true }), 'laser');
  await s.tap(button('Open Rotary laser level').first());
  const request = button('Request from Main warehouse');
  await request.waitFor();
  await s.say('She adds a note so the office knows why, and sends the request.');
  await s.type(app.getByRole('form', { name: 'Action details', exact: true }).getByLabel('Note'), 'Layout at the library on Monday');
  await s.tap(request);
  await app.getByText('Requested from Main warehouse. Waiting for review.').first().waitFor();
  await s.say('The tool has not moved. The request is waiting for the office.');

  await s.as(dana, 'desk', '/app/operations', 'Manager, at the office');
  const waiting = button('Review request for Rotary laser level');
  await waiting.waitFor();
  await s.say('Dana is a manager. Requests land in her Queue, under Needs you.');
  await s.tap(waiting);
  const review = app.getByRole('dialog', { name: 'Review Rotary laser level', exact: true });
  await s.say('She can see who wants it and why. Releasing it sends the tool on its way to Maria.');
  await s.tap(review.getByRole('button', { name: 'Release', exact: true }));
  await review.waitFor({ state: 'hidden' });

  await s.as(maria, 'phone', '/app/mine', 'Foreman, picking it up');
  await app.getByRole('article', { name: 'Rotary laser level pending handoff' }).waitFor();
  await s.say('When Maria picks it up, the tool is waiting under Needs your response. She looks it over, confirms that she has, and takes custody.');
  await accept();
  await s.say('From this moment the laser level is hers, and the record says so.');
  await s.point(button('Open details for Rotary laser level'), 1300);

  await s.say('Later, Jordan needs it on another job. Maria does not take it back to the warehouse. She transfers it straight to him.');
  await s.tap(button('Transfer Rotary laser level'));
  await s.choose('Send to', /To a person/);
  await s.choose('Person', /Jordan Kim/);
  await s.tap(button('Send to Jordan Kim'));
  await s.say('It stays with Maria until Jordan accepts. A tool never changes hands on one person’s word.');

  await s.as(jordan, 'phone', '/app/mine', 'Foreman, on site');
  await app.getByRole('article', { name: 'Rotary laser level pending handoff' }).waitFor();
  await s.say('Jordan sees the transfer on his phone, inspects the tool, and accepts it.');
  await accept();

  await s.as(dana, 'desk', '/app/tools', 'Manager, at the office');
  await app.getByRole('heading', { name: 'Inventory', exact: true }).waitFor();
  await s.say('Back at the office, Dana can look up any tool in Inventory.');
  await s.type(app.getByLabel('Search inventory'), 'laser');
  await s.tap(app.getByRole('button', { name: /^Expand Rotary laser level/ }));
  await s.tap(app.getByRole('button', { name: /^Open Rotary laser level/ }).filter({ hasText: 'Jordan Kim' }));
  await app.getByRole('dialog', { name: 'Rotary laser level details', exact: true }).waitFor();
  await s.say('The timeline shows the whole trip: registered at the warehouse, checked out to Maria, passed on to Jordan. Who had it, and when.');
  await s.point(app.getByRole('region', { name: 'Timeline', exact: true }), 2000);
  await s.say('That is the whole idea. Tools move by request and handoff, both people confirm, and the record keeps itself.');
  await s.finish();
});
