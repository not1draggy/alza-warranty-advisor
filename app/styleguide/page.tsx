import type { Metadata } from 'next';
import { contrast, ratio } from './contrast';

export const metadata: Metadata = {
  title: 'Dizajnový systém',
  robots: { index: false, follow: false },
};

const PAPER = '#e6e3dc';
const BONE = '#f1efe9';
const EVERGREEN = '#2c3b31';

type Farba = {
  token: string;
  hodnota: string;
  ucel: string;
  /** pozadie, na ktorom sa vzorka ukazuje — priehľadné linky inak nevidno */
  podklad: 'paper' | 'evergreen';
  /** zmysluplná dvojica na zmeranie; dekoratívne linky sa nemerajú */
  kontrast: { popis: string; text: string; pozadie: string } | null;
};

const farby: Farba[] = [
  {
    token: '--color-ink',
    hodnota: '#191713',
    ucel: 'text, nadpisy, tmavé plochy',
    podklad: 'paper',
    kontrast: { popis: 'text na --color-paper', text: '#191713', pozadie: PAPER },
  },
  {
    token: '--color-ink-soft',
    hodnota: '#3A362F',
    ucel: 'sekundárny text na svetlom',
    podklad: 'paper',
    kontrast: { popis: 'text na --color-paper', text: '#3a362f', pozadie: PAPER },
  },
  {
    token: '--color-stone',
    hodnota: '#67625A',
    ucel: 'terciárny text, popisky',
    podklad: 'paper',
    kontrast: { popis: 'text na --color-paper', text: '#67625a', pozadie: PAPER },
  },
  {
    token: '--color-paper',
    hodnota: '#E6E3DC',
    ucel: 'základné pozadie — vápenec',
    podklad: 'paper',
    kontrast: { popis: 'podklad pre --color-ink', text: '#191713', pozadie: PAPER },
  },
  {
    token: '--color-bone',
    hodnota: '#F1EFE9',
    ucel: 'vystúpené panely, striedané pásy',
    podklad: 'paper',
    kontrast: { popis: 'podklad pre --color-ink', text: '#191713', pozadie: BONE },
  },
  {
    token: '--color-evergreen',
    hodnota: '#2C3B31',
    ucel: 'hlavná akcia, tmavé pásy',
    podklad: 'paper',
    kontrast: { popis: 'podklad pre --color-bone', text: BONE, pozadie: EVERGREEN },
  },
  {
    token: '--color-evergreen-hi',
    hodnota: '#3A4E40',
    ucel: 'iba hover',
    podklad: 'paper',
    kontrast: { popis: 'podklad pre --color-bone', text: BONE, pozadie: '#3a4e40' },
  },
  {
    token: '--color-rule',
    hodnota: 'rgba(25, 23, 19, 0.14)',
    ucel: 'linka na svetlom',
    podklad: 'paper',
    kontrast: null,
  },
  {
    token: '--color-rule-dark',
    hodnota: 'rgba(230, 227, 220, 0.16)',
    ucel: 'linka na tmavom',
    podklad: 'evergreen',
    kontrast: null,
  },
];

const PANGRAM = 'Kŕdeľ šťastných ďatľov učí pri ústí Váhu mĺkveho koňa obhrýzať kôru a žrať čerstvé mäso.';

type Stupen = { trieda: string; nazov: string; desktop: string; mobil: string; ukazka: string };

const skala: Stupen[] = [
  { trieda: 't-display measure-display', nazov: 'display', desktop: '76 / 1.02 / −0.02em', mobil: '40 / 1.08 / −0.015em', ukazka: 'ABEX s. r. o.' },
  { trieda: 't-h1', nazov: 'h1', desktop: '56 / 1.06 / −0.015em', mobil: '34 / 1.12', ukazka: 'Čo robiť po úmrtí' },
  { trieda: 't-h2', nazov: 'h2', desktop: '40 / 1.12 / −0.01em', mobil: '27 / 1.18', ukazka: 'Prevoz zosnulých' },
  { trieda: 't-h3', nazov: 'h3', desktop: '26 / 1.25', mobil: '21 / 1.3', ukazka: 'Vybavenie dokladov' },
  { trieda: 't-lead measure-lead', nazov: 'lead', desktop: '21 / 1.6', mobil: '19 / 1.6', ukazka: PANGRAM },
  { trieda: 't-body measure-body', nazov: 'body', desktop: '18 / 1.65', mobil: '17 / 1.65', ukazka: PANGRAM },
  { trieda: 't-small measure-body', nazov: 'small', desktop: '15 / 1.55', mobil: '14 / 1.5', ukazka: PANGRAM },
  { trieda: 't-micro measure-body', nazov: 'micro', desktop: '13 / 1.4', mobil: '13 / 1.4', ukazka: PANGRAM },
];

const priestor = [4, 8, 12, 16, 24, 32, 48, 64, 96, 128, 176, 240];

function Sekcia({ nazov, children }: { nazov: string; children: React.ReactNode }) {
  return (
    <section className="border-t border-rule pt-12 mt-24 first:mt-0">
      <h2 className="t-h3 text-stone">{nazov}</h2>
      <div className="mt-12">{children}</div>
    </section>
  );
}

export default function Styleguide() {
  return (
    <main className="shell band-minor">
      <header className="mb-24">
        <p className="t-micro text-stone">Interná stránka — neindexuje sa</p>
        <h1 className="t-h1 mt-4">Dizajnový systém</h1>
        <p className="t-lead measure-lead mt-6">
          Deväť farieb, jedno písmo, dva polomery, jedna vlasová linka. Každá hodnota nad tento
          rámec potrebuje odôvodnenie v <code>docs/DESIGN.md</code>.
        </p>
      </header>

      <Sekcia nazov="Farby">
        <ul className="grid grid-cols-1 md:grid-cols-3 gap-x-8">
          {farby.map((f) => (
            <li key={f.token} className="border-t border-rule py-6">
              <div
                className="h-24 w-full border border-rule"
                style={{ backgroundColor: f.podklad === 'evergreen' ? EVERGREEN : undefined }}
                aria-hidden="true"
              >
                <div className="h-full w-full" style={{ backgroundColor: f.hodnota }} />
              </div>
              <p className="t-body mt-4">{f.token}</p>
              <p className="t-small">{f.hodnota}</p>
              <p className="t-small">{f.ucel}</p>
              <p className="t-small">
                {f.kontrast
                  ? `${f.kontrast.popis}: ${ratio(contrast(f.kontrast.text, f.kontrast.pozadie))}`
                  : 'dekoratívna linka — nemeria sa'}
              </p>
            </li>
          ))}
        </ul>
        <p className="t-small measure-body mt-8">
          Kontrast <code>--color-stone</code> na <code>--color-bone</code>:{' '}
          {ratio(contrast('#67625a', BONE))}. Na tmavom páse sa terciárna sivá nepoužíva — text
          na <code>--color-evergreen</code> je vždy <code>--color-paper</code> alebo{' '}
          <code>--color-bone</code>.
        </p>
      </Sekcia>

      <Sekcia nazov="Typografia">
        <dl>
          {skala.map((s) => (
            <div key={s.nazov} className="border-t border-rule py-10 md:grid md:grid-cols-12 md:gap-8">
              <dt className="md:col-span-3">
                <span className="t-body">{s.nazov}</span>
                <span className="t-small block">desktop {s.desktop}</span>
                <span className="t-small block">mobil {s.mobil}</span>
              </dt>
              <dd className="md:col-span-9 mt-6 md:mt-0">
                <p className={s.trieda}>{s.ukazka}</p>
              </dd>
            </div>
          ))}
        </dl>
        <p className="t-small measure-body mt-8">
          Source Serif 4, variabilný rez. Osi: <code>wght</code> 400–600, <code>opsz</code> 8–60.
          Optická veľkosť sa mapuje automaticky, takže display v 76 px sedí na <code>opsz</code> 60.
          Rezy 400 a 600, kurzíva žiadna.
        </p>
      </Sekcia>

      <Sekcia nazov="Akcie">
        <div className="flex flex-wrap items-center gap-8">
          <a className="action-primary" href="#akcie-ukazka">
            Zavolať
          </a>
          <a className="action-secondary" href="#akcie-ukazka">
            Napísať nám
          </a>
        </div>
        <div className="on-dark bg-evergreen text-paper mt-12 p-8">
          <div className="flex flex-wrap items-center gap-8">
            <a className="action-primary bg-bone text-evergreen hover:bg-paper" href="#akcie-ukazka">
              Zavolať
            </a>
            <a className="action-secondary" href="#akcie-ukazka">
              Napísať nám
            </a>
          </div>
        </div>
        <p id="akcie-ukazka" className="t-small measure-body mt-8">
          Primárna akcia je vždy skutočný odkaz <code>tel:</code>, nikdy tlačidlo otvárajúce
          dialóg. Minimálna výška 52 px, polomer 4 px — okrúhle znamená stlačiteľné. Sekundárna
          akcia je text s podčiarknutím, nie obrysové tlačidlo.
        </p>
      </Sekcia>

      <Sekcia nazov="Linky a polomery">
        <div className="border-t border-rule pt-6">
          <p className="t-small">1px linka na --color-paper</p>
        </div>
        <div className="bg-bone mt-8 p-8">
          <div className="border-t border-rule pt-6">
            <p className="t-small">1px linka na --color-bone</p>
          </div>
        </div>
        <div className="bg-evergreen mt-8 p-8">
          <div className="border-t border-rule-dark pt-6">
            <p className="t-small text-paper">1px linka na --color-evergreen</p>
          </div>
        </div>
        <div className="mt-12 flex flex-wrap items-end gap-8">
          <div>
            <div className="h-20 w-32 border border-rule bg-bone" aria-hidden="true" />
            <p className="t-small mt-3">polomer 0 — štruktúra</p>
          </div>
          <div>
            <div className="h-20 w-32 rounded-press bg-evergreen" aria-hidden="true" />
            <p className="t-small mt-3">polomer 4 px — stlačiteľné</p>
          </div>
        </div>
        <p className="t-small measure-body mt-8">
          Bez tieňov, bez prechodov, bez rozostrenia. Hĺbku robí linka a striedanie{' '}
          <code>paper</code> / <code>bone</code> / <code>evergreen</code>.
        </p>
      </Sekcia>

      <Sekcia nazov="Priestor a rozloženie">
        <ul className="flex flex-wrap items-end gap-4">
          {priestor.map((p) => (
            <li key={p}>
              <div className="bg-evergreen" style={{ width: 12, height: p }} aria-hidden="true" />
              <p className="t-micro text-stone mt-2">{p}</p>
            </li>
          ))}
        </ul>
        <div className="mt-16">
          <div className="border border-rule bg-bone p-6">
            <p className="t-small">shell — max 1240, okraje 24 / 48</p>
            <div className="column border border-rule bg-paper mt-4 p-6">
              <p className="t-small">column — 720, redakčný stĺpec</p>
            </div>
          </div>
        </div>
        <p className="t-small measure-body mt-8">
          Miera riadku: body 68ch, lead 52ch, display 16ch. Text na plnú šírku sa nepoužíva
          nikdy. Mriežka 12 stĺpcov na desktope, 4 na mobile; delenie 5/7 alebo 4/8 je vítanejšie
          ako 6/6.
        </p>
      </Sekcia>
    </main>
  );
}
