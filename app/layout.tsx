import type { Metadata, Viewport } from 'next';
import { Analytics } from '@vercel/analytics/next';
import { abexSerif } from './fonts';
import { abex } from '@/content/abex';
import './globals.css';

export const metadata: Metadata = {
  title: {
    default: `${abex.identita.obchodneMeno} — ${abex.identita.odvetvie}, ${abex.miesto.mesto}`,
    template: `%s — ${abex.identita.obchodneMeno}`,
  },
  description: `${abex.identita.obchodneMeno}, ${abex.identita.odvetvie} v meste ${abex.miesto.mesto}.`,
};

export const viewport: Viewport = {
  themeColor: '#e6e3dc',
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="sk" className={abexSerif.variable}>
      <body>
        {children}
        {/* Skript Vercel Analytics existuje len na Verceli; lokálne by 404-oval. */}
        {process.env.VERCEL_ENV ? <Analytics /> : null}
      </body>
    </html>
  );
}
