import { abex } from '@/content/abex';

export default function Home() {
  return (
    <main className="shell band">
      <h1 className="t-h1 measure-display">{abex.identita.obchodneMeno}</h1>
      <p className="t-lead measure-lead mt-6">
        {abex.identita.odvetvie}, {abex.miesto.mesto}.
      </p>
    </main>
  );
}
