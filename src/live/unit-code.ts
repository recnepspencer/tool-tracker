import qrcode from 'qrcode-generator';

/** The address a label's QR code opens: the tool carrying this code. */
export const unitCodeUrl = (code: string, origin = window.location.origin) =>
  `${origin}/app/code/${encodeURIComponent(code)}`;

/** The stored form of a typed code: trimmed, upper case, at most twelve characters. */
export const normalizeUnitCode = (value: string) => value.trim().toUpperCase().slice(0, 12);

/**
 * The unit code in whatever a scanner read: one of our label addresses, or the
 * bare code for a label printed somewhere else.
 */
export function codeFromScan(scanned: string) {
  const value = scanned.trim();
  const match = /\/app\/code\/([^/?#]+)/.exec(value);
  if (!match) return normalizeUnitCode(value);
  try {
    return normalizeUnitCode(decodeURIComponent(match[1]!));
  } catch {
    return normalizeUnitCode(match[1]!);
  }
}

/** The QR symbol for a text as rows of dark (true) and light modules, without a quiet zone. */
export function qrModules(value: string): boolean[][] {
  const code = qrcode(0, 'M');
  code.addData(value);
  code.make();
  const size = code.getModuleCount();
  return Array.from({ length: size }, (_, row) =>
    Array.from({ length: size }, (_, column) => code.isDark(row, column)),
  );
}
