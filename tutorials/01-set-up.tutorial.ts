import { test } from '../e2e/support';
import { studio } from './kit';
import { fresh } from './world';

test('1. Set up your company', async ({ browser }) => {
  const { owner } = await fresh(browser);
  const s = await studio(browser, '01-set-up-your-company', 'Tool Tracker · For admins', 'Set up your company');
  const { app } = s;
  const button = (name: string) => app.getByRole('button', { name, exact: true });
  const nav = (name: string) =>
    app.getByRole('navigation', { name: 'Main navigation' }).getByRole('link', { name, exact: true });
  const dialog = (name: string) => app.getByRole('dialog', { name, exact: true });

  await s.as(owner, 'desk', '/app/tools');
  await app.getByRole('heading', { name: 'Inventory', exact: true }).waitFor();
  await s.say('This is a brand-new company. Before anyone else can use it, an admin sets up the company, its warehouses, the tool catalog, the tools, the jobs and the people.');

  await s.say('Start with Settings. It is in the account menu at the top right.');
  await s.tap(button('Open account menu'));
  await s.tap(app.getByRole('link', { name: 'Open settings' }));
  await app.getByRole('heading', { name: 'Settings', exact: true }).waitFor();
  await s.say('Check the company name and add your address, then save.');
  await s.type(app.getByLabel('Address', { exact: true }), '412 Garfield Avenue, Denver');
  await s.tap(button('Save company'));
  await s.say('Field inventory collection lets foremen submit tools they already have in their trucks, for a manager to review. Turn it on while you are getting started.');
  await s.tap(app.getByRole('switch', { name: 'Collect existing field equipment' }));
  await s.say('Job participation decides whether people can put themselves on a job, or whether managers assign them. Managers assign is the default.');
  await s.point(app.getByRole('combobox', { name: 'Employees joining jobs', exact: true }), 1500);

  await s.say('Next, warehouses. A warehouse is anywhere tools are kept when nobody is holding them.');
  await s.tap(nav('Warehouses'));
  await s.tap(button('Add warehouse'));
  await s.type(dialog('Create warehouse').getByLabel('Name', { exact: true }), 'Main warehouse');
  await s.tap(button('Save warehouse'));
  await button('Open Main warehouse').waitFor();

  await s.say('Now the catalog. Categories group your tools, so start with one of those.');
  await s.tap(nav('Catalog'));
  await s.tap(app.getByRole('tab', { name: 'Categories', exact: true }));
  await s.tap(button('Add category'));
  await s.type(dialog('Add category').getByLabel('Category name', { exact: true }), 'Drills');
  await s.tap(dialog('Add category').getByRole('button', { name: 'Add category', exact: true }));
  await button('Edit Drills').waitFor();
  await s.say('A model describes one kind of tool you own. Add it once, however many of them you have.');
  await s.tap(app.getByRole('tab', { name: 'Models', exact: true }));
  await s.tap(button('Add model'));
  const model = dialog('Create model');
  await s.choose('Category', 'Drills', model);
  await s.type(model.getByLabel('Tool name', { exact: true }), 'Hammer drill');
  await s.type(model.getByLabel('Manufacturer', { exact: true }), 'Makita');
  await s.type(model.getByLabel('Model number', { exact: true }), 'XPH14');
  await s.tap(button('Save model'));
  await model.waitFor({ state: 'hidden' });

  await s.say('With the model in the catalog, register each physical tool. Go to Inventory and choose Add tool.');
  await s.tap(nav('Inventory'));
  await s.tap(app.getByRole('link', { name: 'Add tool', exact: true }));
  const add = dialog('Add a tool');
  await add.waitFor();
  await s.say('Add a photo, pick the model, and choose the warehouse where the tool lives.');
  await s.attach(add.getByRole('button', { name: 'Tool photo' }), add.getByLabel('Tool photo', { exact: true }), 'tutorials/photos/hammer-drill.jpg');
  await s.choose('Tool model', /Hammer drill/, add);
  await s.choose('Home warehouse', 'Main warehouse', add);
  await s.say('The serial number is under More details. It is what tells two identical drills apart.');
  await s.tap(add.getByRole('button', { name: 'More details', exact: true }));
  await s.type(add.getByLabel('Serial number', { exact: true }), 'XPH14-001');
  await s.tap(add.getByRole('button', { name: 'Add tool', exact: true }));
  await dialog('Hammer drill details').waitFor();
  await s.say('The tool now has its own record. Its timeline starts here, and every move from now on is added to it.');
  await s.point(app.getByRole('region', { name: 'Timeline', exact: true }), 1400);
  await s.tap(button('Close tool details'));

  await s.say('Add your jobs, so people and tools can be tied to the work.');
  await s.tap(nav('Jobs'));
  await s.tap(button('Add job'));
  await s.type(dialog('Add job').getByLabel('Job name', { exact: true }), 'Library wiring');
  await s.tap(dialog('Add job').getByRole('button', { name: 'Add job', exact: true }));
  await button('Open Library wiring').waitFor();

  await s.say('Last, your people. There are three roles.');
  await s.tap(nav('People'));
  await s.tap(button('What each role can do'));
  await s.say('Foremen hold, request and hand off tools. Managers also run the tools, catalog, warehouses and jobs. Admins also manage people and company settings.');
  await s.tap(dialog('Roles').getByRole('button', { name: 'Close dialog', exact: true }));
  await s.say('Invite each person by email and choose their role.');
  await s.tap(button('Invite person'));
  const invite = dialog('Invite a person');
  await s.type(invite.getByLabel('Name', { exact: true }), 'Ben Walker');
  await s.type(invite.getByLabel('Email address', { exact: true }), 'ben.walker@example.com');
  await s.point(invite.getByRole('combobox', { name: 'Role', exact: true }), 900);
  await s.tap(invite.getByRole('button', { name: 'Create invitation', exact: true }));
  await invite.getByText('We emailed the invitation.', { exact: false }).waitFor();
  await s.say('They get an email with a link to join. Until they do, they show up under Invited.');
  await s.tap(invite.getByRole('button', { name: 'Done', exact: true }));
  await s.say('That is the setup. Add the rest of your warehouses, tools and people the same way, and the company is ready to use.');
  await s.finish();
});
