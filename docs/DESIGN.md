# Dizajnový systém — rozhodnutia a odchýlky

Záznam rozhodnutí, nie príručka. Špecifikácia je nadradená; tu je zapísané len
to, kde sa implementácia od nej líši a prečo.

## Farby

Deväť hodnôt. Desiata hodnota vyžaduje záznam v tomto súbore.

| token                  | hodnota                    | účel                             |
| ---------------------- | -------------------------- | -------------------------------- |
| `--color-ink`          | `#191713`                  | text, nadpisy, tmavé plochy      |
| `--color-ink-soft`     | `#3A362F`                  | sekundárny text na svetlom       |
| `--color-stone`        | `#67625A`                  | terciárny text, popisky          |
| `--color-paper`        | `#E6E3DC`                  | základné pozadie                 |
| `--color-bone`         | `#F1EFE9`                  | vystúpené panely, striedané pásy |
| `--color-evergreen`    | `#2C3B31`                  | hlavná akcia, tmavé pásy         |
| `--color-evergreen-hi` | `#3A4E40`                  | iba hover                        |
| `--color-rule`         | `rgba(25, 23, 19, 0.14)`   | linka na svetlom                 |
| `--color-rule-dark`    | `rgba(230, 227, 220, 0.16)`| linka na tmavom                  |

### Odchýlka 1 — `--stone` posunutý z `#746F66` na `#67625A`

Špecifikácia predpisuje `#746F66` a zároveň v §8 žiada overiť kontrast tejto
farby na `--paper` a opraviť ho, ak neprejde. Neprejde:

- `#746F66` na `#E6E3DC` = **3.89 : 1** — pod hranicou 4.5 : 1 pre bežný text.
  Stupeň `small` (15/14 px) má podľa §3.2 práve túto farbu, takže ide o bežný,
  nie veľký text.
- `#67625A` na `#E6E3DC` = **4.72 : 1** — prejde s rezervou.
- `#67625A` na `#F1EFE9` = **5.26 : 1**.

Odtieň zostáva ten istý kameň, len tmavší. Počet hodnôt sa nezmenil.

Kontrasty sa nepíšu ručne — `/styleguide` ich počíta z tokenov
(`app/styleguide/contrast.ts`), takže sa nemôžu rozísť s implementáciou.

### Na tmavom páse

`--color-stone` na `--color-evergreen` je 1.95 : 1, teda nepoužiteľný. Text na
tmavom páse je vždy `--color-paper` alebo `--color-bone` (9.22 : 1 a 10.28 : 1).
Terciárna úroveň sa na tmavom páse nahrádza menším stupňom, nie svetlejšou sivou.

## Písmo

Jedna rodina: **Source Serif 4**, variabilný rez, osi `wght` 400–600 a
`opsz` 8–60. Hostované lokálne cez `next/font/local`.

Podmnožina: latin + latin-ext (plná slovenská diakritika vrátane ľ ť ď ĺ ŕ ô ä),
os `wght` orezaná na 400–600, pretože iné rezy systém nepoužíva. Výsledok je
**64 kB** v jedinom WOFF2 súbore, ktorý sa preloaduje.

`font-optical-sizing: auto` znamená, že display v 76 px si sám vezme `opsz` 60
podľa §3.2. Optická os sa nikde nenastavuje ručne.

### Odchýlka 2 — druhá rodina (Inter Tight) vypustená

Špecifikácia ju pripúšťa ako voliteľnú s podmienkou „ak si zjavne nezaslúži
miesto, zahoď ju". Nezaslúžila si ho: Source Serif 4 má lining aj tabuľkové
číslice, takže telefónne číslo v lište je čitateľné aj bez nej. Jedna rodina
znamená o jeden sieťový prenos menej a súdržnejšiu stránku.

## Pomenovanie tokenov

Špecifikácia píše `--ink`, `--paper`. V Tailwinde 4 sa tokeny deklarujú v
`@theme` v menných priestoroch, takže farba je `--color-ink` a generuje
utilitu `bg-ink` / `text-ink`. **Hodnoty sú presne podľa §3.1**, líši sa len
predpona mena. Jedno pomenovanie namiesto dvoch aliasov na tú istú hodnotu.

Predvolené palety Tailwindu sú v `@theme` vypnuté cez `--color-*: initial`
(rovnako `--text-*`, `--shadow-*`, `--radius-*`, `--font-*`). Farba, tieň
alebo veľkosť písma mimo tohto systému sa tak nedá použiť ani omylom.

## Typografická škála

Škála z §3.2 je implementovaná ako triedy `.t-display` … `.t-micro`,
mobile-first, s prepínačom na `48rem`. Dôvod: hodnoty sú dané v dvoch presných
sadách px, nie ako plynulá funkcia — `clamp()` by medzi ne vymyslel hodnoty,
ktoré špecifikácia nedáva.

## Nepotvrdené údaje

`content/abex.ts` je jediný zdroj faktov. Nepotvrdený údaj má hodnotu `MISSING`
typu `Missing`.

### Odchýlka 3 — `Missing` namiesto `never`

Špecifikácia žiada typovať chýbajúce polia ako `never`, „aby build zlyhal, ak
sa niektoré vykreslí". `never` robí presný opak: je priraditeľný ku všetkému
vrátane `ReactNode`, takže `{abex.identita.ico}` by prešlo bez chyby.

`Missing` je preto značkovaný objektový typ s unikátnym symbolom. Ten
priraditeľný k `ReactNode` nie je, takže pokus vykresliť nepotvrdený údaj padne
už pri `next build`:

```
Type 'Fact<string>' is not assignable to type 'ReactNode'.
  Type 'Missing' is not assignable to type 'ReactNode'.
```

Zámer §1 zostáva zachovaný, mechanizmus je iný, lebo ten pôvodný nefunguje.

## Ikona

`app/icon.svg` je písmeno „A" z ABEX, obtiahnuté priamo z krivky Source Serif 4
(`wght` 600, `opsz` 60) na `--color-evergreen`. **Provizórne** — §1 má pole
`Logo: TODO`. Keď klient dodá logo, ikona sa nahradí.

Dôvod, prečo vôbec existuje: bez nej prehliadač hlási 404 na `/favicon.ico`,
čo je konzolová chyba a §8 ich pripúšťa nula.

## Motion

Tokeny `--ease-brand`, `--dur-fast`, `--dur`, `--dur-slow` sú deklarované.
Implementované je iba `:focus-visible`, hover na interaktívnych prvkoch a
globálne rešpektovanie `prefers-reduced-motion`. Žiadne scroll animácie.

Hooky pre neskorší priechod: `data-section="<slug>"` na obaloch sekcií,
`data-anim="<name>"` na animovateľných blokoch.
