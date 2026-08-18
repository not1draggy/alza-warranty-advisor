"""What a product of a given kind is actually made of.

This is an architecture map, not a data source. Saying that a television has a
panel, a power supply and a main board is a statement about how televisions are
built — it carries no claim about how often any of them fails or what a repair
costs. Those numbers only ever come from evidence or from an explicitly labelled
estimate; nothing in this module supplies them.

The map exists because a single generic component list would be wrong for every
product: a washing machine has bearings and a drain pump, a laptop has hinges and
a battery, and asking about "the panel" of a washing machine produces nonsense.

Technology matters as well as category. An OLED television has a panel whose
failure profile is not an LCD's, so the technology layer adds and replaces entries
rather than the category list trying to cover every variant.
"""

from dataclasses import dataclass

from app.schemas.common import Criticality, ProductCategory


@dataclass(frozen=True, slots=True)
class ComponentSpec:
    """One part of a product, described so a customer would recognise it."""

    slug: str
    name: str
    role: str
    criticality: Criticality


def _spec(slug: str, name: str, role: str, criticality: Criticality) -> ComponentSpec:
    return ComponentSpec(slug=slug, name=name, role=role, criticality=criticality)


C = Criticality

_TELEVISION = (
    _spec("display-panel", "Zobrazovací panel", "Samotná obrazovka.", C.CRITICAL),
    _spec("power-supply", "Napájací zdroj", "Napája celý televízor.", C.CRITICAL),
    _spec("main-board", "Základná doska", "Riadi obraz, zvuk a vstupy.", C.CRITICAL),
    _spec("backlight", "Podsvietenie", "Presvetľuje obraz na LCD paneloch.", C.MAJOR),
    _spec("display-electronics", "Elektronika panela", "Budiče a časovanie obrazu.", C.MAJOR),
    _spec("speakers", "Reproduktory", "Zabudovaný zvuk.", C.MINOR),
    _spec("io-ports", "HDMI a vstupy", "Pripojenie externých zariadení.", C.MAJOR),
    _spec("wireless", "Wi-Fi a Bluetooth", "Sieť a bezdrôtové príslušenstvo.", C.MINOR),
    _spec("remote-control", "Diaľkové ovládanie", "Ovládanie televízora.", C.MINOR),
)

# Panel technology changes what the panel is and how it fails, so it replaces the
# generic entry rather than sitting beside it.
_OLED_PANEL = _spec(
    "display-panel",
    "OLED panel",
    "Samosvietiaca obrazovka bez podsvietenia.",
    C.CRITICAL,
)
_QLED_PANEL = _spec(
    "display-panel",
    "QLED panel",
    "LCD panel s kvantovými bodkami a podsvietením.",
    C.CRITICAL,
)

_WASHING_MACHINE = (
    _spec("motor", "Motor", "Otáča bubnom.", C.CRITICAL),
    _spec("drum-bearings", "Ložiská bubna", "Držia bubon v chode.", C.CRITICAL),
    _spec("control-board", "Riadiaca doska", "Riadi programy a celý chod.", C.CRITICAL),
    _spec("inverter", "Invertor", "Reguluje otáčky motora.", C.MAJOR),
    _spec("drain-pump", "Čerpadlo", "Odčerpáva vodu.", C.MAJOR),
    _spec("heating-element", "Ohrievacie teleso", "Ohrieva vodu.", C.MAJOR),
    _spec("door-lock", "Zámok dvierok", "Blokuje dvierka počas prania.", C.MAJOR),
    _spec("inlet-valve", "Napúšťací ventil", "Púšťa vodu do práčky.", C.MAJOR),
    _spec("door-seal", "Tesnenie dvierok", "Bráni úniku vody.", C.MAJOR),
    _spec("sensors", "Snímače", "Merajú hladinu, teplotu a otáčky.", C.MINOR),
    _spec("shock-absorbers", "Tlmiče", "Tlmia vibrácie pri odstreďovaní.", C.MINOR),
)

_LAPTOP = (
    _spec("mainboard", "Základná doska", "Nosí procesor a celú elektroniku.", C.CRITICAL),
    _spec("display", "Displej", "Obrazovka vrátane podsvietenia.", C.CRITICAL),
    _spec("battery", "Batéria", "Napája notebook bez adaptéra.", C.MAJOR),
    _spec("power-circuitry", "Napájacie obvody", "Nabíjanie a rozvod napätia.", C.CRITICAL),
    _spec("storage", "Disk SSD", "Uchováva systém a dáta.", C.MAJOR),
    _spec("memory", "Operačná pamäť", "Pracovná pamäť počítača.", C.MAJOR),
    _spec("cooling", "Chladenie", "Ventilátor a odvod tepla.", C.MAJOR),
    _spec("keyboard", "Klávesnica", "Vstup z klávesnice.", C.MINOR),
    _spec("trackpad", "Touchpad", "Ukazovacie zariadenie.", C.MINOR),
    _spec("hinges", "Pánty", "Držia veko a vedú kabeláž.", C.MAJOR),
    _spec("io-ports", "Porty", "USB, napájanie a obrazové výstupy.", C.MINOR),
    _spec("wireless", "Wi-Fi a Bluetooth", "Bezdrôtové pripojenie.", C.MINOR),
)

_SMARTPHONE = (
    _spec("display", "Displej", "Obrazovka a dotyková vrstva.", C.CRITICAL),
    _spec("battery", "Batéria", "Napája telefón.", C.MAJOR),
    _spec("mainboard", "Základná doska", "Procesor a hlavná elektronika.", C.CRITICAL),
    _spec("charging-port", "Nabíjací konektor", "Nabíjanie a prenos dát.", C.MAJOR),
    _spec("cameras", "Fotoaparáty", "Predný a zadný fotoaparát.", C.MINOR),
    _spec("speakers", "Reproduktor a mikrofón", "Zvuk a hovory.", C.MINOR),
    _spec("buttons", "Tlačidlá", "Zapínanie a hlasitosť.", C.MINOR),
    _spec("wireless", "Modem a Wi-Fi", "Mobilná sieť a Wi-Fi.", C.MAJOR),
)

_DISHWASHER = (
    _spec("circulation-pump", "Obehové čerpadlo", "Ženie vodu na riad.", C.CRITICAL),
    _spec("control-board", "Riadiaca doska", "Riadi programy.", C.CRITICAL),
    _spec("drain-pump", "Vypúšťacie čerpadlo", "Odčerpáva vodu.", C.MAJOR),
    _spec("heating-element", "Ohrev", "Ohrieva vodu a suší riad.", C.MAJOR),
    _spec("spray-arms", "Ostrekovacie ramená", "Rozvádzajú vodu.", C.MINOR),
    _spec("door-seal", "Tesnenie dvierok", "Bráni úniku vody.", C.MAJOR),
    _spec("inlet-valve", "Napúšťací ventil", "Púšťa vodu dnu.", C.MAJOR),
    _spec("sensors", "Snímače", "Merajú teplotu a čistotu vody.", C.MINOR),
)

_REFRIGERATOR = (
    _spec("compressor", "Kompresor", "Srdce chladenia.", C.CRITICAL),
    _spec("sealed-system", "Chladiaci okruh", "Rozvod chladiva.", C.CRITICAL),
    _spec("control-board", "Riadiaca doska", "Riadi teplotu a odmrazovanie.", C.CRITICAL),
    _spec("fans", "Ventilátory", "Rozvádzajú chlad.", C.MAJOR),
    _spec("defrost-system", "Odmrazovanie", "Bráni tvorbe námrazy.", C.MAJOR),
    _spec("thermostat", "Termostat a snímače", "Merajú teplotu.", C.MAJOR),
    _spec("door-seal", "Tesnenie dverí", "Drží chlad vnútri.", C.MINOR),
    _spec("water-system", "Výrobník ľadu a voda", "Dávkovanie vody a ľadu.", C.MINOR),
)

_OVEN = (
    _spec("heating-element", "Ohrevné telesá", "Hrejú rúru.", C.CRITICAL),
    _spec("control-board", "Riadiaca elektronika", "Riadi teplotu a programy.", C.CRITICAL),
    _spec("thermostat", "Termostat", "Udržiava teplotu.", C.MAJOR),
    _spec("fan", "Ventilátor", "Rozvádza teplo pri teplovzdušnom režime.", C.MAJOR),
    _spec("door-seal", "Tesnenie a sklo dvierok", "Drží teplo vnútri.", C.MINOR),
    _spec("hinges", "Pánty dvierok", "Držia dvierka.", C.MINOR),
)

_VACUUM = (
    _spec("motor", "Motor", "Vytvára sanie.", C.CRITICAL),
    _spec("battery", "Batéria", "Napája bezdrôtový vysávač.", C.MAJOR),
    _spec("brush-head", "Kefová hlava", "Zbiera nečistoty.", C.MAJOR),
    _spec("filters", "Filtre", "Zachytávajú prach.", C.MINOR),
    _spec("control-board", "Elektronika", "Riadi výkon a nabíjanie.", C.MAJOR),
)

_COFFEE_MACHINE = (
    _spec("pump", "Čerpadlo", "Tlačí vodu cez kávu.", C.CRITICAL),
    _spec("brew-group", "Sparovacia jednotka", "Pripravuje kávu.", C.CRITICAL),
    _spec("grinder", "Mlynček", "Melie zrnká.", C.MAJOR),
    _spec("heating-element", "Ohrev", "Ohrieva vodu a naparuje mlieko.", C.MAJOR),
    _spec("control-board", "Riadiaca doska", "Riadi programy.", C.MAJOR),
    _spec("seals", "Tesnenia", "Držia tlak v okruhu.", C.MINOR),
)

_MONITOR = (
    _spec("display-panel", "Panel", "Samotná obrazovka.", C.CRITICAL),
    _spec("power-supply", "Napájanie", "Napája monitor.", C.CRITICAL),
    _spec("main-board", "Riadiaca doska", "Spracúva obraz.", C.CRITICAL),
    _spec("backlight", "Podsvietenie", "Presvetľuje panel.", C.MAJOR),
    _spec("io-ports", "Vstupy", "HDMI, DisplayPort a USB.", C.MAJOR),
    _spec("stand", "Stojan", "Drží a nastavuje monitor.", C.MINOR),
)

_HEADPHONES = (
    _spec("drivers", "Meniče", "Vytvárajú zvuk.", C.CRITICAL),
    _spec("battery", "Batéria", "Napája bezdrôtové slúchadlá.", C.MAJOR),
    _spec("wireless", "Bluetooth", "Bezdrôtové pripojenie.", C.MAJOR),
    _spec("charging-port", "Nabíjací konektor", "Nabíjanie.", C.MAJOR),
    _spec("headband", "Konštrukcia a pánty", "Mechanické časti.", C.MINOR),
    _spec("microphones", "Mikrofóny", "Hovory a potlačenie hluku.", C.MINOR),
)

_GAME_CONSOLE = (
    _spec("mainboard", "Základná doska", "Procesor a hlavná elektronika.", C.CRITICAL),
    _spec("cooling", "Chladenie", "Ventilátor a odvod tepla.", C.MAJOR),
    _spec("power-supply", "Napájanie", "Napája konzolu.", C.CRITICAL),
    _spec("storage", "Disk", "Uchováva hry a systém.", C.MAJOR),
    _spec("optical-drive", "Mechanika", "Číta disky.", C.MINOR),
    _spec("controllers", "Ovládače", "Ovládanie hier.", C.MINOR),
    _spec("io-ports", "Porty", "HDMI a USB.", C.MAJOR),
)

# A product we cannot place still has an architecture worth asking about, so the
# generic set stays deliberately shallow rather than pretending to be specific.
_GENERIC = (
    _spec("power-supply", "Napájanie", "Napája zariadenie.", C.CRITICAL),
    _spec("control-electronics", "Riadiaca elektronika", "Riadi chod.", C.CRITICAL),
    _spec("mechanical-parts", "Mechanické časti", "Pohyblivé a namáhané diely.", C.MAJOR),
    _spec("housing", "Konštrukcia a telo", "Kryt a nosné časti.", C.MINOR),
)

CATEGORY_COMPONENTS: dict[ProductCategory, tuple[ComponentSpec, ...]] = {
    ProductCategory.TELEVISION: _TELEVISION,
    ProductCategory.LAPTOP: _LAPTOP,
    ProductCategory.SMARTPHONE: _SMARTPHONE,
    ProductCategory.WASHING_MACHINE: _WASHING_MACHINE,
    ProductCategory.DISHWASHER: _DISHWASHER,
    ProductCategory.REFRIGERATOR: _REFRIGERATOR,
    ProductCategory.OVEN: _OVEN,
    ProductCategory.VACUUM_CLEANER: _VACUUM,
    ProductCategory.COFFEE_MACHINE: _COFFEE_MACHINE,
    ProductCategory.MONITOR: _MONITOR,
    ProductCategory.HEADPHONES: _HEADPHONES,
    ProductCategory.GAME_CONSOLE: _GAME_CONSOLE,
    ProductCategory.OTHER: _GENERIC,
}

# Technologies that change the parts list. Keys are matched case-insensitively
# against the detected technology string.
_TECHNOLOGY_OVERRIDES: dict[str, tuple[ComponentSpec, ...]] = {
    "oled": (_OLED_PANEL,),
    "qd-oled": (_OLED_PANEL,),
    "woled": (_OLED_PANEL,),
    "qled": (_QLED_PANEL,),
    "neo qled": (_QLED_PANEL,),
    "mini-led": (_QLED_PANEL,),
}

# Components a technology makes irrelevant: an OLED panel is its own light source.
_TECHNOLOGY_REMOVALS: dict[str, frozenset[str]] = {
    "oled": frozenset({"backlight"}),
    "qd-oled": frozenset({"backlight"}),
    "woled": frozenset({"backlight"}),
}


def components_for(category: ProductCategory, technology: str | None = None) -> list[ComponentSpec]:
    """The parts a product of this kind has, adjusted for its technology.

    Overrides replace the entry with the same slug so a list never ends up with
    two panels, and removals drop parts the technology does away with entirely.
    """
    specs = {spec.slug: spec for spec in CATEGORY_COMPONENTS.get(category, _GENERIC)}

    key = (technology or "").strip().lower()
    if key:
        for removal_key, slugs in _TECHNOLOGY_REMOVALS.items():
            if removal_key in key:
                for slug in slugs:
                    specs.pop(slug, None)
        for override_key, overrides in _TECHNOLOGY_OVERRIDES.items():
            if override_key in key:
                for spec in overrides:
                    specs[spec.slug] = spec

    # Ordered by how much of the product the part takes with it when it fails.
    order = {Criticality.CRITICAL: 0, Criticality.MAJOR: 1, Criticality.MINOR: 2}
    return sorted(specs.values(), key=lambda spec: (order[spec.criticality], spec.slug))


def criticality_weight(criticality: Criticality) -> float:
    """How much a component's own risk counts towards the product's."""
    return {
        Criticality.CRITICAL: 1.0,
        Criticality.MAJOR: 0.6,
        Criticality.MINOR: 0.25,
    }[criticality]
