import { useMemo } from 'react';
import { qrModules, unitCodeUrl } from './unit-code';

const QUIET_ZONE = 4;

/** A tool's label QR code. Always dark on white so it scans and prints in either theme. */
export function UnitCodeQr({ code, className }: { code: string; className?: string }) {
  const { path, size } = useMemo(() => {
    const modules = qrModules(unitCodeUrl(code));
    let d = '';
    modules.forEach((row, y) =>
      row.forEach((dark, x) => {
        if (dark) d += `M${x + QUIET_ZONE} ${y + QUIET_ZONE}h1v1h-1z`;
      }),
    );
    return { path: d, size: modules.length + QUIET_ZONE * 2 };
  }, [code]);
  return (
    <svg
      className={className}
      viewBox={`0 0 ${size} ${size}`}
      role="img"
      aria-label={`QR code for ${code}`}
      shapeRendering="crispEdges"
    >
      <rect width={size} height={size} fill="#fff" />
      <path d={path} fill="#000" />
    </svg>
  );
}
