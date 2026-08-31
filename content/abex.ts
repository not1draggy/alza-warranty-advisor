/**
 * JEDINÝ ZDROJ PRAVDY o firme ABEX s. r. o.
 *
 * Žiadny komponent nesmie mať údaj o firme napevno v kóde. Každý fakt žije tu.
 *
 * Údaje, ktoré klient zatiaľ nepotvrdil, majú hodnotu `MISSING`. Typ `Missing`
 * je zámerne nepriraditeľný k `ReactNode`, takže pokus vykresliť nepotvrdený
 * údaj zlyhá už pri `next build`, nie až pred návštevníkom stránky.
 */

declare const factBrand: unique symbol;

/** Údaj, ktorý klient ešte nepotvrdil. Nedá sa vykresliť — build zlyhá. */
export type Missing = { readonly [factBrand]: 'ABEX_FACT_MISSING' };

/** Údaj, ktorý je buď potvrdený (`T`), alebo chýba (`Missing`). */
export type Fact<T> = T | Missing;

const SENTINEL = { abexFactMissing: true } as const;

/** Zástupná hodnota pre nepotvrdený údaj. */
export const MISSING = Object.freeze(SENTINEL) as unknown as Missing;

/** Je údaj nepotvrdený? Zužuje typ, takže vetva `else` je už `T`. */
export function isMissing<T>(value: Fact<T>): value is Missing {
  return value === (MISSING as unknown);
}

/** Potvrdená hodnota, alebo `null`. Jediný povolený spôsob čítania faktu v UI. */
export function fact<T>(value: Fact<T>): T | null {
  return isMissing(value) ? null : value;
}

export type Den = 'pondelok' | 'utorok' | 'streda' | 'štvrtok' | 'piatok' | 'sobota' | 'nedeľa';

export type OtvaracieHodiny = ReadonlyArray<{
  readonly den: Den;
  /** napr. '08:00 – 16:00', alebo `null` ak je zatvorené */
  readonly hodiny: string | null;
}>;

export type Sluzba = {
  readonly slug: string;
  readonly nazov: string;
  readonly popis: string;
};

export type Adresa = {
  readonly ulica: string;
  readonly psc: string;
  readonly mesto: string;
};

export type AbexContent = {
  readonly identita: {
    readonly obchodneMeno: string;
    readonly odvetvie: string;
    readonly ico: Fact<string>;
    readonly dic: Fact<string>;
    /** `null` = firma nie je platiteľom DPH */
    readonly icDph: Fact<string | null>;
    readonly zapisORSR: Fact<string>;
    readonly konatel: Fact<{ readonly meno: string; readonly zverejnit: boolean }>;
    readonly rokVzniku: Fact<number>;
  };
  readonly miesto: {
    readonly sidlo: Fact<Adresa>;
    /** `null` = prevádzka je totožná so sídlom */
    readonly prevadzka: Fact<Adresa | null>;
    readonly spadovaOblast: Fact<string>;
    readonly mesto: string;
  };
  readonly kontakt: {
    readonly telefon: Fact<string>;
    /** `null` = firma nemá non-stop linku */
    readonly nonstopLinka: Fact<string | null>;
    readonly email: Fact<string>;
    readonly otvaracieHodiny: Fact<OtvaracieHodiny>;
    readonly nonstopPrevoz: Fact<boolean>;
  };
  readonly online: {
    readonly googleBusinessProfile: Fact<string | null>;
    readonly domena: Fact<string>;
    readonly logo: Fact<string | null>;
    readonly fotografie: Fact<ReadonlyArray<string>>;
  };
  readonly sluzby: Fact<ReadonlyArray<Sluzba>>;
  readonly cennik: Fact<null | { readonly poznamka: string; readonly polozky: ReadonlyArray<{ readonly nazov: string; readonly cena: string }> }>;
  readonly dozor: {
    readonly nazov: string;
    readonly adresa: string;
    readonly web: string;
  };
};

function deepFreeze<T>(value: T): T {
  if (value !== null && typeof value === 'object' && !Object.isFrozen(value)) {
    Object.freeze(value);
    for (const key of Object.getOwnPropertyNames(value)) {
      deepFreeze((value as Record<string, unknown>)[key]);
    }
  }
  return value;
}

/**
 * Potvrdené sú len tie údaje, ktoré zadal klient v zadaní:
 * obchodné meno, odvetvie a mesto. Všetko ostatné čaká na potvrdenie.
 * Orgán dozoru vyplýva zo zákona podľa sídla v Košickom kraji.
 */
export const abex: AbexContent = deepFreeze({
  identita: {
    obchodneMeno: 'ABEX s. r. o.',
    odvetvie: 'pohrebná a súvisiaca služba',
    ico: MISSING,
    dic: MISSING,
    icDph: MISSING,
    zapisORSR: MISSING,
    konatel: MISSING,
    rokVzniku: MISSING,
  },
  miesto: {
    sidlo: MISSING,
    prevadzka: MISSING,
    spadovaOblast: MISSING,
    mesto: 'Košice',
  },
  kontakt: {
    telefon: MISSING,
    nonstopLinka: MISSING,
    email: MISSING,
    otvaracieHodiny: MISSING,
    nonstopPrevoz: MISSING,
  },
  online: {
    googleBusinessProfile: MISSING,
    domena: MISSING,
    logo: MISSING,
    fotografie: MISSING,
  },
  sluzby: MISSING,
  cennik: MISSING,
  dozor: {
    nazov: 'Slovenská obchodná inšpekcia, Inšpektorát SOI pre Košický kraj',
    adresa: 'Vrátna 3, P. O. BOX A-35, 040 65 Košice 1',
    web: 'https://www.soi.sk',
  },
});
