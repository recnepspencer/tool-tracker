import type { Browser } from '@playwright/test';
import { spawnSync } from 'node:child_process';
import { mkdir } from 'node:fs/promises';
import { resolve } from 'node:path';
import { command, test } from '../e2e/support';
import { studio } from './kit';
import { camera } from './camera';
import { signIn, upload, world, type Person } from './world';

const props = resolve('artifacts/tutorials/camera');
const ffmpeg = (...args: string[]) => {
  const made = spawnSync('ffmpeg', ['-y', '-loglevel', 'error', ...args], { encoding: 'utf8' });
  if (made.status !== 0) throw new Error(`ffmpeg failed: ${made.stderr}`);
};

/** The printed labels for these codes, photographed off the app's own label sheet. */
async function printLabels(browser: Browser, who: Person, model: string, codes: string[]) {
  await mkdir(props, { recursive: true });
  const context = await browser.newContext({
    baseURL: 'http://127.0.0.1:4173',
    viewport: { width: 1400, height: 900 },
    deviceScaleFactor: 3,
    extraHTTPHeaders: { 'X-Real-IP': `tutorial-${crypto.randomUUID()}` },
  });
  try {
    await signIn(context.request, who);
    const page = await context.newPage();
    await page.goto(`/app/labels?model=${model}`);
    const files: string[] = [];
    for (const code of codes) {
      files.push(resolve(props, `label-${code}.png`));
      await page
        .locator('li.tool-label')
        .filter({ hasText: code })
        .screenshot({ path: files.at(-1) });
    }
    return files;
  } finally {
    await context.close();
  }
}

/** A picture of the tool with its label stuck on, as a phone camera would see it. */
function labelled(label: string, file: string, width: number, height: number) {
  ffmpeg(
    ...['-i', 'tutorials/photos/laser-level.jpg', '-i', label, '-filter_complex'],
    `[0]scale=${width}:${height}:force_original_aspect_ratio=increase,crop=${width}:${height}[tool];` +
      `[1]scale=${Math.round(width * 0.8)}:-2:flags=lanczos[label];[tool][label]overlay=(W-w)/2:H*0.45-h/2`,
    ...['-frames:v', '1', '-update', '1', file],
  );
  return file;
}

test('5. Unit codes', async ({ browser }) => {
  const demo = await world(browser);
  const { sam, dana, maria } = demo.people;
  const { base } = demo;
  const name = 'Rotary laser level';
  const units = demo.assets[name];
  const model = (await (await sam.request!.get(`${base}/tools/${units[0].id}`)).json()).tool_model_id as string;
  // A third laser level, so each way of confirming a code gets a unit of its own.
  units.push(
    await command(sam.request!, `${base}/tools`, {
      request_key: crypto.randomUUID(),
      tool_model_id: model,
      warehouse_id: demo.warehouses.main.id,
      serial_number: 'DW074-003',
      photo_id: (await upload(sam.request!, base, 'laser-level')).id,
    }),
  );
  /** Maria asks for a unit and the office releases it, leaving a pickup for her to accept. */
  const release = async (unit: { id: string }) => {
    await command(maria.request!, `${base}/tools/${unit.id}/requests`, { request_key: crypto.randomUUID(), note: '' });
    const open = (await (await dana.request!.get(`${base}/tool-requests?pending=true`)).json()).items;
    const request = open.find((item: { asset_id: string }) => item.asset_id === unit.id);
    await command(dana.request!, `${base}/tool-requests/${request.id}/approve`, {
      expected_revision: request.revision,
      note: '',
    });
  };

  const s = await studio(browser, '05-unit-codes', 'Tool Tracker · For managers and foremen', 'Unit codes');
  const { app } = s;
  const button = (label: string) => app.getByRole('button', { name: label, exact: true });
  const dialog = (label: string) => app.getByRole('dialog', { name: label, exact: true });
  const nav = (label: string) =>
    app.getByRole('navigation', { name: 'Main navigation' }).getByRole('link', { name: label, exact: true });
  const pickup = app.getByRole('article', { name: `${name} pending handoff`, exact: true });
  const review = dialog(`${name} transfer review`);
  const typed = review.getByLabel('Code on the tool', { exact: true });
  const accept = button('Accept — take custody');
  const openReview = async () => {
    await s.open('/app/mine');
    await pickup.waitFor();
    await s.tap(pickup.getByRole('button', { name: 'Review and accept', exact: true }));
    await review.waitFor();
  };

  await s.as(dana, 'desk', '/app/catalog', 'Manager, at the office');
  await button(`Edit ${name}`).waitFor();
  await s.say('Every tool has its own four-character code. For most tools it is only a line on the record.');
  await s.say(
    'Where a mix-up matters, you can require the code, so whoever receives the tool has to confirm they have the right one.',
  );
  await s.say('That is set per model. Dana opens the laser level in the catalog.');
  await s.tap(button(`Edit ${name}`));
  const edit = dialog('Edit model');
  await s.tap(edit.getByRole('switch', { name: 'Require the code to accept' }));
  await s.say(
    'With the switch on, nobody can accept a laser level without its code. Models you leave off, like drill batteries, are accepted the way they always have been.',
  );
  await s.tap(edit.getByRole('button', { name: 'Save model', exact: true }));
  await edit.waitFor({ state: 'hidden' });

  const codes: string[] = [];
  for (const unit of units) codes.push((await (await sam.request!.get(`${base}/tools/${unit.id}`)).json()).unit_code);
  const labels = printLabels(browser, sam, model, codes);

  await s.say('Next, the labels. Open the model again and choose Print labels.');
  await s.tap(button(`Edit ${name}`));
  await s.tap(edit.getByRole('link', { name: 'Print labels for this model', exact: true }));
  await app.getByRole('heading', { name: 'Labels', exact: true }).waitFor();
  await s.say(
    'Each label has the code and a QR code for it. Print them on sticker paper, or on plain paper and tape them on, and put one on each tool.',
  );
  await s.point(app.getByRole('img', { name: `QR code for ${codes[0]}`, exact: true }), 1200);
  await s.point(button('Print'), 1200);

  await s.tap(nav('Inventory'));
  await app.getByRole('heading', { name: 'Inventory', exact: true }).waitFor();
  await s.tap(app.getByRole('button', { name: new RegExp(`^Expand ${name}`) }));
  await s.tap(app.getByRole('button', { name: new RegExp(`^Open ${name}`) }).first());
  const details = dialog(`${name} details`);
  await details.waitFor();
  await s.say(
    'The label is also on the tool’s record, for managers and for whoever is holding the tool. If you already number your tools, edit the tool and type your own code in its place.',
  );
  await s.point(details.locator('.unit-code-card'), 1600);

  const [, second, third] = await labels;
  labelled(second, resolve(props, 'scan.png'), 480, 854);
  // The camera takes a moment to focus before the label is sharp enough to read.
  ffmpeg(
    ...['-loop', '1', '-t', '1.6', '-i', resolve(props, 'scan.png')],
    ...['-loop', '1', '-t', '6', '-i', resolve(props, 'scan.png')],
    ...['-filter_complex', '[0]boxblur=12[soft];[soft][1]concat=n=2:v=1', '-r', '10', '-pix_fmt', 'yuv420p', camera],
  );
  const photo = labelled(third, resolve(props, 'photo.jpg'), 1200, 900);

  await release(units[0]);
  await s.as(maria, 'phone', '/app/mine', 'Foreman, picking up');
  await pickup.waitFor();
  await s.say(
    'Maria is picking up a laser level. Accepting it asks her for the code, and the app does not show it to her. She has to read it off the tool in her hands.',
  );
  await s.tap(pickup.getByRole('button', { name: 'Review and accept', exact: true }));
  await review.waitFor();
  await s.point(review.getByText('Confirm the code on this tool', { exact: true }), 1300);
  await s.say('Suppose she grabbed the wrong laser level. She types the code she sees.');
  await s.type(typed, codes[1]);
  await s.tap(accept);
  await review.getByRole('alert').waitFor();
  await s.say('That code belongs to a different tool, so the transfer is refused and nothing changes hands.');
  await s.say('With the right tool, the code matches and she takes custody.');
  await s.type(typed, codes[0], { replace: true });
  await s.tap(accept);
  await review.waitFor({ state: 'hidden' });

  await release(units[1]);
  await openReview();
  await s.say('Typing is one way. The quicker way is Scan label, which opens the camera to read the QR code.');
  await s.tap(review.getByRole('button', { name: 'Scan label', exact: true }));
  await dialog("Scan the tool's label").waitFor({ state: 'hidden', timeout: 15_000 });
  await s.rest(600);
  await s.say('The scan fills in the code, and she accepts.');
  await s.tap(accept);
  await review.waitFor({ state: 'hidden' });

  await release(units[2]);
  await openReview();
  await s.say('If she cannot scan or type, she can attach a photo that shows the code instead.');
  await s.attach(review.getByText('Photo of the code', { exact: true }), review.locator('input[type="file"]'), photo);
  await review.getByText('A manager will check this photo', { exact: false }).waitFor();
  await s.say('The app does not read the photo. It accepts the tool and leaves the photo for a manager to check.');
  await s.tap(accept);
  await review.waitFor({ state: 'hidden' });

  await s.as(dana, 'desk', '/app/operations', 'Manager, at the office');
  await app.getByRole('heading', { name: 'Queue', exact: true }).waitFor();
  await s.tap(button('Show history'));
  const byPhoto = app.getByText('Accepted by photo', { exact: true });
  await byPhoto.waitFor();
  // The history opens at the foot of the page; bring the new entry up where it can be read.
  await byPhoto.evaluate((row) => row.scrollIntoView({ block: 'center', behavior: 'smooth' }));
  await s.rest(700);
  await s.say(
    'Back at the office, the history marks that pickup as accepted by photo. Dana opens the photo and checks it against the tool’s code.',
  );
  await s.point(byPhoto, 1200);
  await s.point(app.getByRole('link', { name: 'View photo', exact: true }), 1600);
  await s.say(
    'That is unit codes: require them for the models where a mix-up matters, label those tools, and every handoff confirms the exact tool.',
  );
  await s.finish();
});
