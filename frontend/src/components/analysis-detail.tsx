"use client";

import { ExternalLink, Info, ShieldQuestion, Wrench } from "lucide-react";

import { CostBreakdown } from "@/components/charts/cost-breakdown";
import { RiskTimeline } from "@/components/charts/risk-timeline";
import { Badge } from "@/components/ui/badge";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { Meter, Separator } from "@/components/ui/misc";
import {
  CONFIDENCE_COPY,
  counted,
  DIFFICULTY_COPY,
  EVIDENCE_LEVEL_COPY,
  money,
  moneyOrUnknown,
  ORIGIN_COPY,
  ORIGIN_SHORT,
  percent,
  percentOrUnknown,
  qualityLabel,
  relativeDate,
  RISK_COPY,
  SEVERITY_COPY,
  CRITICALITY_COPY,
  SOURCE_TYPE_COPY,
  SOURCES,
  WEBSITES,
} from "@/lib/format";
import type { AnalysisResult, ComponentView } from "@/lib/types";

export function AnalysisDetail({ result }: { result: AnalysisResult }) {
  const hasModes = result.failure_modes.length > 0;

  return (
    <div className="space-y-6">
      <ProductCard result={result} />

      {hasModes && (
        <div className="grid gap-6 lg:grid-cols-2">
          <Card>
            <CardHeader>
              <CardTitle>Ako riziko narastá</CardTitle>
              <CardDescription>
                Šanca, že po skončení výrobcovej záruky bude potrebná aspoň jedna
                oprava.
              </CardDescription>
            </CardHeader>
            <CardContent>
              <RiskTimeline
                points={result.timeline}
                currency={result.economics.currency}
              />
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle>Z čoho vznikajú náklady</CardTitle>
              <CardDescription>
                Očakávané výdavky rozdelené podľa typu poruchy.
              </CardDescription>
            </CardHeader>
            <CardContent>
              <CostBreakdown
                modes={result.failure_modes}
                currency={result.economics.currency}
              />
            </CardContent>
          </Card>
        </div>
      )}

      {result.components.length > 0 && <ComponentsCard result={result} />}

      <div className="grid gap-6 lg:grid-cols-2">
        <RiskCard result={result} />
        <ConfidenceCard result={result} />
      </div>

      <SourcesCard result={result} />

      {result.assumptions.length > 0 && (
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <Info className="size-4 text-muted-foreground" aria-hidden />
              Predpoklady za týmito číslami
            </CardTitle>
          </CardHeader>
          <CardContent>
            <ul className="space-y-2">
              {result.assumptions.map((assumption) => (
                <li key={assumption} className="text-sm text-muted-foreground">
                  {assumption}
                </li>
              ))}
            </ul>
          </CardContent>
        </Card>
      )}
    </div>
  );
}

function ComponentsCard({ result }: { result: AnalysisResult }) {
  const known = result.components.filter((component) => component.risk_score !== null);
  const unknown = result.components.filter((component) => component.risk_score === null);

  return (
    <Card>
      <CardHeader>
        <CardTitle className="flex items-center gap-2">
          <Wrench className="size-4 text-muted-foreground" aria-hidden />
          Rozbor po dieloch
        </CardTitle>
        <CardDescription>
          {known.length} z {result.components.length} dielov má konkrétne údaje.
          Diely bez údajov sú uvedené tiež — ich neznalosť je informácia.
        </CardDescription>
      </CardHeader>
      <CardContent className="space-y-5">
        {known.map((component, index) => (
          <div key={component.slug}>
            {index > 0 && <Separator className="mb-5" />}
            <ComponentRow component={component} currency={result.economics.currency} />
          </div>
        ))}

        {unknown.length > 0 && (
          <div className="rounded-md border border-border bg-muted/30 p-4">
            <p className="text-sm font-medium">Diely, o ktorých nemáme údaje</p>
            <p className="mt-1 text-xs text-muted-foreground">
              Nič sme o nich nenašli. Neznamená to, že sú spoľahlivé — len to, že
              o nich nevieme.
            </p>
            <ul className="mt-3 flex flex-wrap gap-1.5">
              {unknown.map((component) => (
                <li key={component.slug}>
                  <Badge variant="outline" title={component.notes ?? undefined}>
                    {component.name}
                  </Badge>
                </li>
              ))}
            </ul>
          </div>
        )}
      </CardContent>
    </Card>
  );
}

function ComponentRow({
  component,
  currency,
}: {
  component: ComponentView;
  currency: string;
}) {
  const tone =
    component.risk_score === null
      ? "data"
      : component.risk_score >= 50
        ? "negative"
        : component.risk_score >= 25
          ? "caution"
          : "positive";

  return (
    <article className="space-y-3">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="min-w-0">
          <h3 className="font-medium">{component.name}</h3>
          <p className="mt-0.5 text-xs text-muted-foreground">{component.role}</p>
        </div>
        <div className="text-right">
          <p className="text-lg font-semibold tabular-nums">
            {component.risk_score === null
              ? "—"
              : `${component.risk_score.toFixed(0)}/100`}
          </p>
          <p className="text-xs text-muted-foreground">
            {CRITICALITY_COPY[component.criticality] ?? component.criticality}
          </p>
        </div>
      </div>

      {component.risk_score !== null && (
        <Meter
          value={component.risk_score / 100}
          label={`Riziko: ${component.name}`}
          tone={tone}
        />
      )}

      <dl className="grid gap-3 text-xs sm:grid-cols-3">
        <div>
          <dt className="text-muted-foreground">Šanca za obdobie</dt>
          <dd className="font-medium tabular-nums">
            {percentOrUnknown(component.failure_probability)}
          </dd>
        </div>
        <div>
          <dt className="text-muted-foreground">Zvyčajná oprava</dt>
          <dd className="font-medium tabular-nums">
            {component.cost ? moneyOrUnknown(component.cost.typical, currency) : "—"}
          </dd>
        </div>
        <div>
          <dt className="text-muted-foreground">Spoľahlivosť údajov</dt>
          <dd className="font-medium tabular-nums">{percent(component.confidence)}</dd>
        </div>
      </dl>

      {component.failures.length > 0 && (
        <ul className="space-y-2">
          {component.failures.map((failure) => (
            <li
              key={failure.name}
              className="rounded-md border border-border/60 px-3 py-2 text-sm"
            >
              <div className="flex flex-wrap items-baseline justify-between gap-2">
                <span className="font-medium">{failure.name}</span>
                <span className="tabular-nums text-muted-foreground">
                  {failure.cost
                    ? `${money(failure.cost.minimum, currency)}–${money(failure.cost.maximum, currency)}`
                    : "cena neznáma"}
                </span>
              </div>
              {failure.description && (
                <p className="mt-1 text-xs text-muted-foreground">{failure.description}</p>
              )}
              <div className="mt-2 flex flex-wrap items-center gap-1.5">
                <Badge variant="outline">
                  {SEVERITY_COPY[failure.severity] ?? failure.severity}
                </Badge>
                <Badge
                  variant={
                    failure.window_probability === null
                      ? "outline"
                      : failure.probability_origin === "sourced"
                        ? "data"
                        : "caution"
                  }
                  title={ORIGIN_COPY[failure.probability_origin]}
                >
                  {failure.window_probability === null
                    ? "pravdepodobnosť neznáma"
                    : `${percent(failure.window_probability)} · ${ORIGIN_SHORT[failure.probability_origin]}`}
                </Badge>
                {failure.repair_difficulty && (
                  <Badge variant="outline">
                    {DIFFICULTY_COPY[failure.repair_difficulty] ?? failure.repair_difficulty}
                  </Badge>
                )}
              </div>
              {failure.citations.length > 0 && (
                <ul className="mt-2 flex flex-wrap gap-1.5">
                  {failure.citations.map((citation) => (
                    <li key={citation.url}>
                      <a
                        href={citation.url}
                        target="_blank"
                        rel="noopener noreferrer nofollow"
                        className="inline-flex items-center gap-1 rounded border border-border px-1.5 py-0.5 text-[11px] text-muted-foreground transition-colors hover:text-foreground"
                      >
                        {citation.domain}
                        <ExternalLink className="size-2.5" aria-hidden />
                      </a>
                    </li>
                  ))}
                </ul>
              )}
            </li>
          ))}
        </ul>
      )}

      {component.notes && (
        <p className="text-xs text-muted-foreground">{component.notes}</p>
      )}
    </article>
  );
}


function ProductCard({ result }: { result: AnalysisResult }) {
  const { product } = result;
  const specs = Object.entries(product.specifications).slice(0, 6);

  return (
    <Card>
      <CardHeader>
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div>
            <CardTitle className="text-lg">{product.display_name}</CardTitle>
            <CardDescription>
              {[product.manufacturer, product.category, product.release_year]
                .filter(Boolean)
                .join(" · ") || "Podrobnosti o produkte nie sú dostupné"}
            </CardDescription>
          </div>
          <Badge variant={product.identification_confidence >= 0.7 ? "data" : "outline"}>
            istota určenia {percent(product.identification_confidence)}
          </Badge>
        </div>
      </CardHeader>
      {(specs.length > 0 || product.alternatives.length > 0) && (
        <CardContent className="space-y-4">
          {specs.length > 0 && (
            <dl className="grid gap-x-6 gap-y-2 text-sm sm:grid-cols-2">
              {specs.map(([key, value]) => (
                <div key={key} className="flex justify-between gap-4 border-b border-border/60 pb-1.5">
                  <dt className="text-muted-foreground">{humanise(key)}</dt>
                  <dd className="text-right">{value}</dd>
                </div>
              ))}
            </dl>
          )}
          {product.alternatives.length > 0 && (
            <p className="text-sm text-muted-foreground">
              Ďalšie možné zhody: {product.alternatives.join(", ")}
            </p>
          )}
        </CardContent>
      )}
    </Card>
  );
}

function RiskCard({ result }: { result: AnalysisResult }) {
  const { risk, economics } = result;
  const tone =
    risk.band === "low"
      ? "positive"
      : risk.band === "moderate"
        ? "caution"
        : "negative";

  return (
    <Card>
      <CardHeader>
        <CardTitle>Riziko vlastníctva</CardTitle>
        <CardDescription>
          Ako pravdepodobné a ako drahé sú problémy, na škále 0–100.
        </CardDescription>
      </CardHeader>
      <CardContent className="space-y-4">
        <div className="flex items-end justify-between">
          <p className="text-4xl font-semibold tabular-nums">
            {risk.score === null ? (
              <span className="text-2xl text-muted-foreground">Nevieme určiť</span>
            ) : (
              <>
                {risk.score.toFixed(0)}
                <span className="ml-1 text-base font-normal text-muted-foreground">
                  /100
                </span>
              </>
            )}
          </p>
          {risk.band !== null && (
            <Badge
              variant={
                tone === "positive" ? "positive" : tone === "caution" ? "caution" : "negative"
              }
            >
              {RISK_COPY[risk.band]}
            </Badge>
          )}
        </div>
        {/* No meter when the score is unknown: a bar at zero would read as
            "no risk", which is the opposite of "we do not know". */}
        {risk.score !== null && (
          <Meter value={risk.score / 100} label="Riziko vlastníctva" tone={tone} />
        )}
        {risk.score === null && (
          <p className="rounded-md border border-caution/40 bg-caution/[0.06] p-3 text-sm text-caution">
            Nemáme dosť údajov o dieloch, aby sme riziko vyčíslili. Nižšie je
            vidieť, čo o jednotlivých dieloch vieme a čo nie.
          </p>
        )}
        {risk.score !== null && risk.coverage < 1 && (
          <p className="text-xs text-muted-foreground">
            Skóre vychádza z {percent(risk.coverage)} dielov (vážené dôležitosťou).
            Zvyšné diely sú neznáme.
          </p>
        )}

        <dl className="grid gap-3 pt-2 text-sm sm:grid-cols-2">
          <div>
            <dt className="text-muted-foreground">Priemerná oprava, keď nastane</dt>
            <dd className="font-medium tabular-nums">
              {moneyOrUnknown(economics.average_repair_cost, economics.currency)}
            </dd>
          </div>
          <div>
            <dt className="text-muted-foreground">Najdrahšia jednotlivá oprava</dt>
            <dd className="font-medium tabular-nums">
              {moneyOrUnknown(economics.worst_case_repair_cost, economics.currency)}
            </dd>
          </div>
          {economics.break_even_probability != null && (
            <div className="sm:col-span-2">
              <dt className="text-muted-foreground">Bod zvratu</dt>
              <dd className="font-medium">
                Predĺženie sa oplatí nad {percent(economics.break_even_probability)}{" "}
                šance na opravu.
              </dd>
            </div>
          )}
        </dl>

        {risk.drivers.length > 0 && (
          <ul className="space-y-1.5 border-t border-border pt-4 text-sm text-muted-foreground">
            {risk.drivers.map((driver) => (
              <li key={driver}>{driver}</li>
            ))}
          </ul>
        )}
      </CardContent>
    </Card>
  );
}

function ConfidenceCard({ result }: { result: AnalysisResult }) {
  const { confidence } = result;
  const tone =
    confidence.band === "high"
      ? "positive"
      : confidence.band === "medium"
        ? "caution"
        : "negative";

  return (
    <Card>
      <CardHeader>
        <CardTitle className="flex items-center gap-2">
          <ShieldQuestion className="size-4 text-muted-foreground" aria-hidden />
          Aký spoľahlivý je tento odhad?
        </CardTitle>
        <CardDescription>
          Podľa toho, koľko nezávislých a kvalitných zdrojov sa zhodlo.
        </CardDescription>
      </CardHeader>
      <CardContent className="space-y-4">
        <div className="flex items-end justify-between">
          <p className="text-4xl font-semibold tabular-nums">
            {percent(confidence.score)}
          </p>
          <Badge
            variant={tone === "positive" ? "positive" : tone === "caution" ? "caution" : "negative"}
          >
            {CONFIDENCE_COPY[confidence.band]}
          </Badge>
        </div>
        <Meter value={confidence.score} label="Spoľahlivosť" tone={tone} />

        <p className="text-sm text-muted-foreground">
          {counted(confidence.source_count, ...SOURCES)} na{" "}
          {counted(confidence.independent_domains, ...WEBSITES)} ·{" "}
          {EVIDENCE_LEVEL_COPY[confidence.evidence_level] ?? confidence.evidence_level}{" "}
          podklady
        </p>

        {confidence.drivers.length > 0 && (
          <ul className="space-y-1.5 border-t border-border pt-4 text-sm text-muted-foreground">
            {confidence.drivers.map((driver) => (
              <li key={driver}>{driver}</li>
            ))}
          </ul>
        )}
        {confidence.uncertainties.length > 0 && (
          <ul className="space-y-1.5 border-t border-border pt-4 text-sm text-caution">
            {confidence.uncertainties.map((item) => (
              <li key={item}>{item}</li>
            ))}
          </ul>
        )}
      </CardContent>
    </Card>
  );
}

function SourcesCard({ result }: { result: AnalysisResult }) {
  // The card must not claim the numbers trace to these pages when the numbers
  // are estimates, or when there are no numbers at all.
  const isEstimate = result.confidence.evidence_level === "modelled";
  const hasNumbers = result.components.some((component) => component.risk_score !== null);

  if (result.sources.length === 0) {
    return (
      <Card>
        <CardHeader>
          <CardTitle>Zdroje</CardTitle>
          <CardDescription>
            Pre tento produkt neprešiel kontrolou kvality žiadny verejný zdroj.
          </CardDescription>
        </CardHeader>
      </Card>
    );
  }

  return (
    <Card>
      <CardHeader>
        <CardTitle>Zdroje</CardTitle>
        <CardDescription>
          {!hasNumbers
            ? "Tieto stránky sme našli, ale nebolo v nich nič, z čoho by sa dala vyčísliť oprava."
            : isEstimate
              ? "Tieto stránky sme našli, ale nebola v nich cena opravy, ktorú by sme mohli použiť. Čísla vyššie sú odhad."
              : "Každé číslo vyššie sa dá dohľadať na jednej z týchto stránok."}
        </CardDescription>
      </CardHeader>
      <CardContent>
        <ul className="divide-y divide-border">
          {result.sources.map((source) => (
            <li
              key={source.url}
              className="flex flex-wrap items-center justify-between gap-3 py-3 first:pt-0 last:pb-0"
            >
              <div className="min-w-0 flex-1">
                <a
                  href={source.url}
                  target="_blank"
                  rel="noopener noreferrer nofollow"
                  className="inline-flex items-center gap-1.5 text-sm font-medium transition-colors hover:text-data"
                >
                  <span className="truncate">{source.title || source.domain}</span>
                  <ExternalLink className="size-3.5 shrink-0" aria-hidden />
                </a>
                <p className="text-xs text-muted-foreground">
                  {source.domain} · načítané {relativeDate(source.retrieved_at)}
                </p>
              </div>
              <div className="flex shrink-0 items-center gap-2">
                <Badge variant="outline">
                  {SOURCE_TYPE_COPY[source.source_type]}
                </Badge>
                <Badge variant={source.quality_score >= 0.65 ? "data" : "outline"}>
                  {qualityLabel(source.quality_score)}
                </Badge>
              </div>
            </li>
          ))}
        </ul>
      </CardContent>
    </Card>
  );
}

function humanise(key: string): string {
  return key.replace(/[_-]/g, " ").replace(/\b\w/g, (char) => char.toUpperCase());
}
