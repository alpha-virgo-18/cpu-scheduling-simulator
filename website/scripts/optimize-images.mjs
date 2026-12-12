// Turns the app screenshots into WebP and PNG at 1x and 2x, and builds the favicon,
// the Apple touch icon and the Open Graph image from the app's real logo files.
//
//   npm run images                 (reads scripts/.captures, see capture_app_screenshots.py)
//   npm run images -- <folder>     (any folder of 2160 x 1350 PNG screenshots)
import { copyFile, mkdir, readdir, readFile } from 'node:fs/promises';
import { existsSync } from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import sharp from 'sharp';

const here = path.dirname(fileURLToPath(import.meta.url));
const site = path.resolve(here, '..');
const project = path.resolve(site, '..');
const input = path.resolve(process.argv[2] ?? path.join(here, '.captures'));
const out = path.join(site, 'public', 'screenshots');
const WIDTH_1X = 1080;
const WIDTH_2X = 2160;

async function screenshots() {
  if (!existsSync(input)) {
    console.warn(`No screenshots in ${input}; run capture_app_screenshots.py first.`);
    return 0;
  }
  await mkdir(out, { recursive: true });
  const files = (await readdir(input)).filter((f) => f.endsWith('.png'));
  for (const file of files) {
    const name = path.basename(file, '.png');
    const src = sharp(path.join(input, file));
    for (const [suffix, width] of [
      ['1x', WIDTH_1X],
      ['2x', WIDTH_2X],
    ]) {
      const resized = src.clone().resize({ width, withoutEnlargement: true });
      await resized
        .clone()
        .webp({ quality: suffix === '1x' ? 82 : 76, effort: 6 })
        .toFile(path.join(out, `${name}-${suffix}.webp`));
      await resized
        .clone()
        .png({ palette: true, quality: 90, compressionLevel: 9, effort: 8 })
        .toFile(path.join(out, `${name}-${suffix}.png`));
    }
  }
  return files.length;
}

async function icons() {
  const pub = path.join(site, 'public');
  await copyFile(path.join(project, 'assets', 'logo-small.svg'), path.join(pub, 'favicon.svg'));
  const logo = await readFile(path.join(project, 'assets', 'logo.svg'));
  await sharp(logo, { density: 300 })
    .resize(180, 180)
    .flatten({ background: '#ffffff' })
    .png()
    .toFile(path.join(pub, 'apple-touch-icon.png'));
  await sharp(path.join(project, 'assets', 'app.ico'))
    .png()
    .toFile(path.join(pub, 'favicon-48.png'))
    .catch(() =>
      sharp(logo, { density: 300 }).resize(48, 48).png().toFile(path.join(pub, 'favicon-48.png')),
    );
}

async function ogImage() {
  const W = 1200;
  const H = 630;
  const shotPath = path.join(input, 'light_simulation.png');
  if (!existsSync(shotPath)) return false;
  const logo = await sharp(await readFile(path.join(project, 'assets', 'logo.svg')), {
    density: 400,
  })
    .resize(132, 132)
    .png()
    .toBuffer();

  // Screenshot in a rounded window frame, bleeding off the right edge.
  const shotW = 680;
  const shotH = Math.round((shotW * 1350) / 2160);
  const radius = 14;
  const mask = Buffer.from(
    `<svg width="${shotW}" height="${shotH}"><rect width="${shotW}" height="${shotH}" rx="${radius}" ry="${radius}"/></svg>`,
  );
  const shot = await sharp(shotPath)
    .resize(shotW, shotH)
    .composite([{ input: mask, blend: 'dest-in' }])
    .png()
    .toBuffer();

  const text = Buffer.from(`
<svg width="${W}" height="${H}" xmlns="http://www.w3.org/2000/svg">
  <rect width="${W}" height="${H}" fill="#14213d"/>
  <rect x="0" y="${H - 8}" width="${W}" height="8" fill="#257de0"/>
  <rect x="${W - shotW - 10}" y="160" width="${shotW + 20}" height="${shotH + 20}" rx="20" fill="#0b1328" opacity="0.6"/>
  <g font-family="Segoe UI, Arial, sans-serif">
    <text x="64" y="268" font-size="50" font-weight="700" fill="#ffffff">CPU Scheduling</text>
    <text x="64" y="328" font-size="50" font-weight="700" fill="#ffffff">Simulator</text>
    <text x="64" y="384" font-size="23" fill="#c8d2e6">Learn and compare 7 CPU scheduling</text>
    <text x="64" y="414" font-size="23" fill="#c8d2e6">algorithms on Windows 10 and 11.</text>
    <rect x="64" y="452" width="292" height="46" rx="10" fill="#257de0"/>
    <text x="210" y="482" font-size="20" font-weight="600" fill="#ffffff" text-anchor="middle">Free · Open source · MIT</text>
  </g>
</svg>`);

  await sharp(text)
    .composite([
      { input: logo, left: 58, top: 64 },
      { input: shot, left: W - shotW, top: 170 },
    ])
    .png({ compressionLevel: 9 })
    .toFile(path.join(site, 'public', 'og-image.png'));
  return true;
}

const count = await screenshots();
await icons();
const og = await ogImage();
console.log(`Screenshots: ${count} source images -> ${out}`);
console.log(`Icons written; Open Graph image ${og ? 'written' : 'skipped (no screenshot)'}.`);
