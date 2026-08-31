/** Kontrastný pomer podľa WCAG 2.1. Drží dizajnový systém úprimný — čísla
 *  v /styleguide sa počítajú z tokenov, nie sú prepísané ručne. */

function linear(channel: number): number {
  return channel <= 0.03928 ? channel / 12.92 : ((channel + 0.055) / 1.055) ** 2.4;
}

function luminance(hex: string): number {
  const h = hex.replace('#', '');
  const r = linear(Number.parseInt(h.slice(0, 2), 16) / 255);
  const g = linear(Number.parseInt(h.slice(2, 4), 16) / 255);
  const b = linear(Number.parseInt(h.slice(4, 6), 16) / 255);
  return 0.2126 * r + 0.7152 * g + 0.0722 * b;
}

export function contrast(foreground: string, background: string): number {
  const a = luminance(foreground);
  const b = luminance(background);
  return (Math.max(a, b) + 0.05) / (Math.min(a, b) + 0.05);
}

export function ratio(value: number): string {
  return `${value.toFixed(2)} : 1`;
}
