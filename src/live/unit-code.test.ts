import jsQR from 'jsqr';
import { describe, expect, it } from 'vitest';
import { codeFromScan, normalizeUnitCode, qrModules, unitCodeUrl } from './unit-code';

describe('unit codes', () => {
  it('reads the code from a label address or a bare code', () => {
    expect(codeFromScan('https://tools.example/app/code/F8NE')).toBe('F8NE');
    expect(codeFromScan('https://tools.example/app/code/f8ne?x=1#top')).toBe('F8NE');
    expect(codeFromScan('  saw-12 ')).toBe('SAW-12');
  });

  it('normalizes typed codes', () => {
    expect(normalizeUnitCode(' f8ne ')).toBe('F8NE');
    expect(normalizeUnitCode('abcdefghijklmnop')).toHaveLength(12);
  });

  it('draws a label the scanner reads back as the same code', () => {
    const modules = qrModules(unitCodeUrl('F8NE', 'https://tools.example'));
    const scale = 4;
    const quiet = 4;
    const size = (modules.length + quiet * 2) * scale;
    const pixels = new Uint8ClampedArray(size * size * 4).fill(255);
    modules.forEach((row, y) =>
      row.forEach((dark, x) => {
        if (!dark) return;
        for (let dy = 0; dy < scale; dy += 1)
          for (let dx = 0; dx < scale; dx += 1) {
            const at = (((y + quiet) * scale + dy) * size + (x + quiet) * scale + dx) * 4;
            pixels[at] = pixels[at + 1] = pixels[at + 2] = 0;
          }
      }),
    );
    const found = jsQR(pixels, size, size);
    expect(found?.data).toBe('https://tools.example/app/code/F8NE');
    expect(codeFromScan(found!.data)).toBe('F8NE');
  });
});
