import { test } from '../e2e/support';
import { studio } from './kit';
import { world } from './world';

test('4. A foreman’s guide', async ({ browser }) => {
  const demo = await world(browser);
  const { alex, maria } = demo.people;
  const s = await studio(browser, '04-a-foremans-guide', 'Tool Tracker · For foremen', 'A foreman’s guide');
  const { app } = s;
  const button = (name: string) => app.getByRole('button', { name, exact: true });
  const tab = (name: string) => app.getByRole('navigation', { name: 'Main' }).getByRole('link', { name, exact: true });

  await s.as(null, 'phone', await demo.invitationLink(alex));
  await app.getByLabel('Work email', { exact: true }).waitFor();
  await s.say('Your company emails you an invitation. Open the link on your phone.');
  await s.say('Check your name, choose a password, and enter it twice.');
  await s.point(app.getByLabel('Your name', { exact: true }), 900);
  await s.type(app.getByLabel('New password', { exact: true }), alex.password);
  await s.type(app.getByLabel('Confirm password', { exact: true }), alex.password);
  await s.tap(button('Create account and join'));
  await app.getByRole('heading', { name: 'Invitation accepted' }).waitFor();
  await s.tap(button('Open workspace'));
  await app.getByRole('heading', { name: 'My tools', exact: true }).waitFor();

  // Behind the scenes the office puts Alex on a job and Maria sends him a drill.
  await demo.joined(alex);
  await demo.assign('Library wiring', alex);
  await demo.offer(maria, demo.assets['Hammer drill'][0], alex, 'For the panel room');

  await s.say('You are in. My tools lists everything you are holding. The bar along the bottom takes you everywhere else.');
  await s.say('Checkout is the company’s catalog. It opens with filters. Tap Done to see everything.');
  await s.tap(tab('Checkout'));
  await s.tap(app.getByRole('dialog', { name: 'Catalog filters', exact: true }).getByRole('button', { name: 'Done', exact: true }));
  await s.say('To ask for a tool, search for it, open it, and send a request to the warehouse.');
  await s.type(app.getByLabel('Search tools', { exact: true }), 'tracer');
  await s.tap(button('Open Circuit tracer').first());
  const request = button('Request from Main warehouse');
  await request.waitFor();
  await s.tap(request);
  await app.getByText('Requested from Main warehouse. Waiting for review.').first().waitFor();
  await s.say('The office reviews it. When they release it, it shows up in My tools for you to accept.');
  await s.tap(button('Close tool details'));

  await s.say('My jobs shows the jobs you are on.');
  await s.tap(tab('My jobs'));
  await app.getByRole('heading', { name: 'My jobs', exact: true }).waitFor();
  await s.rest(1200);
  await s.say('Foremen shows who else is in the field and what they are carrying, so you know who to ask.');
  await s.tap(tab('Foremen'));
  await s.rest(1500);

  await s.say('When someone sends you a tool, it appears in My tools under Needs your response. Maria has sent a hammer drill.');
  await s.tap(tab('My tools'));
  await s.tap(app.getByRole('article', { name: 'Hammer drill pending handoff' }).getByRole('button', { name: 'Review and accept' }));
  const review = app.getByRole('dialog', { name: 'Hammer drill transfer review', exact: true });
  await s.say('Look the tool over first. If something is wrong, write it in the note, or decline. If it is fine, confirm and accept.');
  await s.tap(review.getByRole('checkbox', { name: 'I have inspected this tool' }));
  await s.tap(review.getByRole('button', { name: 'Accept — take custody', exact: true }));
  await review.waitFor({ state: 'hidden' });
  await s.say('The drill is now yours. You are responsible for it until someone else accepts it.');

  await s.say('If a tool breaks or goes missing, open it and report it right away.');
  await s.tap(button('Open details for Hammer drill'));
  await s.point(button('Report damaged'), 1000);
  await s.point(button('Report lost'), 1000);
  await s.tap(button('Close tool details'));

  await s.say('To pass a tool on, tap Start transfer and choose where it is going: another person, or back to a warehouse.');
  await s.tap(button('Transfer Hammer drill'));
  await s.choose('Send to', /Back to a warehouse/);
  await s.choose('Warehouse', /Main warehouse/);
  await s.tap(button('Send to Main warehouse'));
  await s.say('It stays yours until the other side accepts it.');
  await s.rest(600);
  if (await button('Close tool details').isVisible()) await s.tap(button('Close tool details'));

  await s.say('Last, the Menu. Switch between dark and light, change your password, or sign out.');
  await s.tap(app.getByRole('navigation', { name: 'Main' }).getByRole('button', { name: 'Menu', exact: true }));
  await s.point(app.getByRole('switch', { name: /Appearance/ }), 1000);
  await s.point(button('Change password'), 1000);
  await s.say('If you ever forget your password, tap Forgot password on the sign-in page and a reset link is emailed to you.');
  await s.tap(button('Done'));
  await s.finish();
});
