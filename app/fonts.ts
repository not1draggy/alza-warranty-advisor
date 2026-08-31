import localFont from 'next/font/local';

/**
 * Source Serif 4, variabilný rez (wght 400–600, opsz 8–60), podmnožina latin
 * + latin-ext, teda plná slovenská diakritika. 64 kB, hostované lokálne.
 */
export const abexSerif = localFont({
  src: './fonts/SourceSerif4Var-latin.woff2',
  variable: '--font-abex',
  display: 'swap',
  weight: '400 600',
  style: 'normal',
  preload: true,
  fallback: ['Georgia', 'Times New Roman', 'serif'],
});
