# Energy Planner pro Home Assistant

[English](README.md) | Česky

Energy Planner pomáhá uživatelům Home Assistantu odhadnout, co se bude dít s
domácí baterií během dalšího dne. Kombinuje nedávnou spotřebu domu, volitelné
řízené spotřebiče a Solcast předpověď FVE, která už existuje v Home Assistantu.

> [!WARNING]
> Energy Planner je experimentální software v aktivním vývoji. Není doporučený
> pro produkční použití. Instalaci a používání provádíte na vlastní riziko.
> Nespoléhejte se na něj pro bezpečnostní, životně důležitá, majetková,
> havarijní, provozní, finanční, fakturační, regulatorní ani compliance
> rozhodnutí.

Energy Planner **sám nic neovládá**. Vytváří senzory, binární senzory a konfigurační
přepínač planneru, které můžete použít v dashboardech nebo ve vlastních
automatizacích.

## S čím pomůže

- Porovná plánovaný průběh baterie s pasivní predikcí a predikcí se započtenou
  očekávanou řízenou spotřebou na zítřek.
- Pomůže rozhodnout, jestli má smysl baterii nabíjet v nízkém tarifu.
- U instalací bez dvoutarifu umožní okna nízkého tarifu úplně vypnout.
- Plánování nabíjení domácí baterie ze sítě lze zapnout nebo vypnout přímo na
  dashboardu pomocí `switch.energy_planner_grid_charging_enabled`. Přepínač
  sdílí volbu v nastavení integrace, zachová hodnotu po restartu a přepočítá
  plán i grafy SoC bez síťového nabíjení, pokud je vypnutý. Solární nabíjení
  a povolení sítě pro EV se nemění. Viz [příklad přepínače na dashboardu](docs/dashboard.md#battery-grid-charging-switch).
- Ukáže, jestli je podle plánu ještě povolené vybíjení baterie.
- Odhadne nevyužitý přebytek z FVE pro bojler, bazén, ohřev vody nebo EV.
- Doporučí rozdělení přímé výroby FVE nad základní spotřebou domu mezi typované
  řízené odběry ještě před nabitím baterie, aniž zvýší plánovaný odběr ze sítě.
  Obecné odběry používají historii nebo entitu s požadavkem, zásobník TUV
  aktuální teploty a fyzikální parametry a elektromobil aktuální požadavek
  energie do baterie a limit nabíjecího příkonu.
- Volitelně sestaví EV plán podle času odjezdu, dostupnosti auta, přebytku FVE,
  bezpečné energie domácí baterie a slotů GRIDu v nízkém i vysokém tarifu.
- Oddělí řízené spotřebiče od běžné spotřeby domu, aby se lépe učil běžný
  profil domácnosti.
- Ukáže řízené spotřebiče zvlášť, takže uvidíte spotřebu EV, TUV, bazénu nebo
  jiné řízené zátěže samostatně.

Například u tarifu D25d můžete v létě využít přebytek z FVE pro pružné
spotřebiče a v zimě lépe plánovat využití nízkého tarifu tak, aby baterie
překlenula vysoký tarif.

## Instalace

Je vyžadován Home Assistant 2025.3 nebo novější.

### HACS

1. Přidejte `https://github.com/ara686/ha-energy-planner` jako **Integration**
   custom repository v HACS.
2. Nainstalujte **Energy Planner**.
3. Restartujte Home Assistant.
4. Přidejte **Energy Planner** přes **Nastavení > Zařízení a služby**.

### Ruční instalace

1. Zkopírujte `custom_components/energy_planner` do adresáře
   `custom_components` ve vašem Home Assistantu.
2. Restartujte Home Assistant.
3. Přidejte integraci z UI.

YAML konfigurace není podporovaná.

## Co připravit před nastavením

Energy Planner se nastavuje v UI Home Assistantu. Během nastavení vyberete
existující HA entity.

Povinné:

- SoC baterie v `%`.
- Kapacita baterie v `kWh`.
- Minimální nebo rezervní SoC baterie v `%`; podporované jsou i obecné entity
  měniče typu `number`, například `number.inverter_battery_low_soc`.
- Kumulativní spotřeba celého domu v podporované jednotce energie, například
  `kWh` nebo `MWh`; Energy Planner ji normalizuje na `kWh`.

Volitelné:

- Řízené odběry přidané po společném nastavení jako samostatné položky. Dostupné
  typy jsou `generic`, `hot_water` a `electric_vehicle`; každý stále vyžaduje
  vlastní kumulativní elektroměr, aby šlo jeho spotřebu odečíst z profilu domu.
- Číselná entita požadované energie a volitelný jmenovitý příkon v `kW` pro
  `generic`, nebo dvě teplotní čidla a parametry zásobníku pro `hot_water`. Typ
  `electric_vehicle` potřebuje entitu
  zbývající energie na straně baterie auta a pevný maximální výkon nabíječky v
  `kW`; typickým vstupem požadavku je template senzor
  `sensor.enyaq_charge_kwh`.
- EV plán podle odjezdu navíc potřebuje `device_tracker`, `binary_sensor`
  připojeného kabelu, pracovní dny s časy odjezdu/návratu a `input_boolean`,
  který výslovně povoluje GRID mimo nízký tarif.
- Volitelné senzory celkového výkonu a příspěvku ze soláru, domácí baterie a
  sítě umožní plánu ukázat, zda se EV právě nabíjí a z jakého převažujícího
  zdroje, odděleně od poradního doporučení pro wallbox.
- Solcast předpověď FVE pro dnešek, zítřek a další dny.

Pokud máte spotřebu domu jen jako okamžitý výkon, například
`sensor.home_power` ve `W`, vytvořte nejdřív v Home Assistantu helper
**Integral** a v Energy Planneru použijte výsledný `kWh` senzor.

Podrobný seznam vstupů, jednotek a provozních možností je v
[detailní konfiguraci](docs/configuration.md).

## Solární odběr TUV a EV

Každá položka `hot_water` a `electric_vehicle` má **Minimální SoC domácí baterie
pro solární odběr** (`solar_minimum_soc_percent`), které lze nastavit při přidání
nebo úpravě spotřebiče. Výchozí hodnota je **50 %**, i pro starší položky bez
uloženého údaje. Rozsah je 0–100 % s krokem 1 %. Hodnota 0 odstraní dodatečný
práh, ale zachová ochranu minima a plánované rezervy baterie.

Solární odběr vyžaduje současně dosažený práh **na začátku intervalu** a
dostatečný přebytek FVE nad běžnou spotřebou domu a souběžnými odběry. Dosažení
prahu během intervalu povolí až pozdější interval; při následném poklesu se
odběr opět pozastaví. Pravidla platí v režimech `shadow` i `advisory`.
Doporučení, časové plány a graf SoC s řízenými odběry vycházejí z přijatých alokací.

Těleso TUV s příkonem 2,3 kW při běžné spotřebě domu 0,7 kW potřebuje alespoň
3,0 kW FVE. Běží pevným příkonem a poslední interval lze zkrátit podle zbývajícího
požadavku. Solární příkon EV se přizpůsobuje zbývajícímu přebytku mezi technickým
minimem a nastaveným maximem. Minimum se odvozuje z nastaveného minimálního
proudu, napětí a počtu solárních fází (běžně 6 A × 230 V × 1 = 1,38 kW).
Také malý zbývající požadavek EV lze dokončit kratším během. Souběžné odběry
rezervují okamžitý příkon i při krátkém běhu. Shodné priority se dělí poměrně,
pokud se vejdou jejich minimální příkony; jinak se vybere realizovatelný odběr
podle priority a následně `source_id`.

Práh se týká solárního odběru. Povolení EV ze sítě, pravidla využití domácí
baterie, záložní plynový ohřev TUV a tarifní okna si zachovávají svou funkci.
Kompaktní diagnostika `solar_block_reasons` uvádí čekání na SoC
(`waiting_for_minimum_soc`), nedostatečný příkon (`insufficient_solar_power`)
nebo neúplné pokrytí předpovědi. Energy Planner nadále pouze doporučuje a
neovládá zařízení.

## První výsledky

Energy Planner staví hodinový profil spotřeby z historie Home Assistantu.

- Pokud Home Assistant už má historii vybraných energetických senzorů, rozumné
  hodnoty se mohou objevit hned.
- U nové instalace bez historie počítejte s prvními rozumnými výsledky zhruba po
  24 hodinách.
- Přesnější hodnoty čekejte zhruba po 48 hodinách, protože planner uvidí stejné
  hodiny dne vícekrát.
- Obecná doporučení založená na historii vyžadují alespoň tři dostatečně pokryté
  ukončené dny a používají až sedm posledních dní. Doporučení TUV historii
  spotřeby nepotřebuje a totéž platí pro EV. Oba modely vyžadují platné aktuální
  vstupy a úplné solární pokrytí.

Reconfigure uloženou historii zachovává. Pokud změníte zdrojovou entitu,
výsledky chvíli sledujte. Integraci smažte jen tehdy, když chcete záměrně
smazat i uloženou historii planneru.

## Hlavní entity pro použití

Skutečná entity ID se mohou lišit, pokud Home Assistant přidá suffix nebo pokud
entity ručně přejmenujete. Zkontrolujte je v **Nastavení > Zařízení a služby >
Energy Planner > Entity**.

Nejužitečnější entity:

| Entita | Význam |
|--------|--------|
| `sensor.energy_planner_soc_forecast` | Plánované SoC na konci nastaveného horizontu. Zahrnuje cílové nabití ze sítě a během NT zachovává časově proměnnou rezervu na zbývající spotřebu ve VT do příštího souvislého pokrytí spotřeby FVE. Rezerva na již uplynulý večer se uvolní a každá další noc používá vlastní předpověď; `lock_soc` udává počáteční rezervu. |
| `sensor.energy_planner_soc_forecast_passive` | Diagnostická pasivní predikce bez plánovaného nabíjení ze sítě a bez zámku planneru v NT. Ukazuje průběh pouze s nastaveným fyzickým minimem SoC baterie. |
| `sensor.energy_planner_soc_forecast_with_managed_loads` | Plánované SoC s řízenými solárními odběry povolenými až po splnění prahu SoC na začátku intervalu a požadavku na okamžitý přebytek FVE. Mohou běžet už během nabíjení baterie, proto může být tato křivka nižší než základní a po pozdějším dobití se mohou znovu spojit. Alokace nezvýší plánovaný odběr ze sítě, neporuší minimum ani časově proměnnou rezervu v NT a nevytváří večerní či noční intervaly bez FVE. |
| `sensor.energy_planner_soc_forecast_24h` | Plánované SoC přesně za 24 hodin od posledního výpočtu. |
| `binary_sensor.energy_planner_charge_now` | Zapnuto, když povolené plánování nabíjení ze sítě říká, že teď má smysl nabíjet. |
| `binary_sensor.energy_planner_discharge_allowed` | Zapnuto, když plán povoluje vybíjení baterie. |
| `sensor.energy_planner_target_soc` | Cílové SoC použité plannerem. |
| `sensor.energy_planner_charge_to_soc` | SoC potřebné pro plánované nabíjení ze sítě. |
| `sensor.energy_planner_safe_discharge_soc` | Nejnižší SoC, které ještě zachová plán. |
| `sensor.energy_planner_unused_surplus_today` | Odhad nevyužitého přebytku z FVE pro dnešek z pasivní predikce. |
| `sensor.energy_planner_unused_surplus_tomorrow` | Odhad zítřejšího přebytku FVE před přidělením řízeným odběrům. V režimu `advisory` se při neúplné předpovědi Solcastu odhad počítá z dostupných intervalů. Atribut `solar_coverage_percent` udává pokrytí místního dne. Pokud podle předpovědi žádný přebytek nevznikne, senzor ukáže **0 kWh**. Pokud v plánovacím horizontu chybějí všechna zítřejší data Solcastu, senzor je `unavailable`. V režimu `shadow` vyžaduje číselná hodnota úplné pokrytí zítřka. |
| `sensor.energy_planner_recommended_managed_energy_today` | Celková energie doporučená pro všechny řízené odběry ve zbývajících úplných slotech dneška. Aktuální požadavek EV a TUV se kombinuje se zbývajícím historickým odhadem generických odběrů po odečtení dnešní již spotřebované energie. Při neúplném pokrytí slotů nebo solárních dat je nedostupný. |
| `sensor.energy_planner_recommended_managed_energy_tomorrow` | Celková energie doporučená pro všechny řízené odběry na zítřek. Atributy obsahují kompaktní alokace pro každý úplný budoucí místní den v horizontu. |
| `sensor.energy_planner_unallocated_surplus_tomorrow` | Zítřejší přebytek FVE zbývající po naplánovaném ohřevu bojleru a všech ostatních řízených odběrech. |
| `sensor.energy_planner_managed_<source>_suggested_today` | Energie doporučená dnes pro jeden řízený odběr. EV a TUV používají aktuální vstupy modelu, generické odběry zbývající část historického denního odhadu. Atribut `timeline` obsahuje pouze solární sloty skutečně přidělené danému zdroji. Typované alokace zveřejňují úplnost předpovědi a kompaktní podrobnosti konkrétního zdroje. |
| `sensor.energy_planner_managed_<source>_suggested_tomorrow` | Doporučená energie pro jeden odběr. Atributy TUV obsahují plánovanou cílovou teplotu a solární timeline; atributy EV požadavek, nedostatek a jeho solární timeline. |
| `sensor.energy_planner_managed_<source>_charging_mode` | Aktuální poradní EV akce, například `connect_vehicle`, `solar`, `home_battery`, `grid_low_tariff`, `shortfall` nebo `complete`. |
| `sensor.energy_planner_managed_<source>_recommended_wallbox_mode` | Volitelný enum s přesnou nakonfigurovanou možností `input_select` doporučenou právě teď. Atributy obsahují režim planneru a následující režim wallboxu s jeho časovým oknem. |
| `sensor.energy_planner_managed_<source>_next_departure` | Příští nastavený místní odjezd použitý jako deadline EV. |
| `sensor.energy_planner_managed_<source>_planned_until_departure` | Elektrický vstup nabíječky naplánovaný do odjezdu. Atributy obsahují rozpad zdrojů, shortfall, důvod, další akci, variantu se solárem při autě doma a kompaktní časovou osu. |
| `sensor.energy_planner_managed_<source>_today` | Dnešní spotřeba jedné řízené zátěže, například EV nebo TUV. |
| `sensor.energy_planner_managed_<source>_tracked_total` | Sledovaný součet Energy Planneru pro jednu řízenou zátěž. |

Kompletní seznam entit je v [přehledu entit](docs/entities.md).

Atributy alokace zachovávají kompatibilní hodnoty pasivního přetoku
`available_surplus_kwh` a `unallocated_surplus_kwh`. Oddělené hodnoty
`available_direct_solar_kwh`, `scheduled_managed_kwh`,
`unallocated_direct_solar_kwh` a `reserve_limited_kwh` ukazují energetický
prostor FVE nad základní spotřebou domu, skutečně naplánovanou energii, její
zbytek a energii zadrženou kvůli ochraně pozdějšího plánu baterie a sítě.
Generický odběr bez `nominal_power_kw` zůstává podporovaný, ale diagnostika
upozorní, že nelze ověřit jeho výkon v jednotlivých slotech.

## Dashboardy

Dobré první dashboardy:

- Graf budoucího SoC z `sensor.energy_planner_soc_forecast`.
- Porovnávací graf z `sensor.energy_planner_soc_forecast` a
  `sensor.energy_planner_soc_forecast_with_managed_loads` se souhrnným
  plánovaným výkonem řízených odběrů, aby byly vidět i při využití přebytku.
- Gauge s hodnotou SoC za 24 hodin z `sensor.energy_planner_soc_forecast_24h`.
- Graf nevyužitého přebytku FVE.
- Graf spotřeby domu proti řízené spotřebě.
- Graf řízených spotřebičů zvlášť, například EV a TUV jako samostatné řady.
- Informační karty plánů TUV a EV s lidským souhrnem, přesnými časovými okny
  a společným přehledem domácnosti.

Lovelace a ApexCharts ukázky jsou v [dashboard příkladech](docs/dashboard.md).
Screenshoty se dají později doplnit tam, bez zbytečného natahování hlavního
README.

## Nápady na automatizace

Energy Planner zařízení přímo neovládá, ale vytváří jednoduché signály pro vaše
automatizace:

- `binary_sensor.energy_planner_charge_now` pro povolení nabíjení ze sítě.
- `binary_sensor.energy_planner_discharge_allowed` pro povolení vybíjení.
- Solární `timeline` každého odběru pro spuštění v době dostupné přímé výroby
  FVE; `unused_surplus_today` zůstává diagnostikou pasivního přetoku.
- Hodnotu každého `managed_<source>_suggested_tomorrow` jako vstup vlastní
  automatizace na další den; Energy Planner zařízení stále sám nespíná.
- Hodnotu každého `managed_<source>_suggested_today` jako solární rozpočet pro
  zbývající úplné plánovací sloty dneška.
- U EV plánu podle odjezdu nastavte volitelný výběr režimu Wallboxu a nechte
  automatizaci kopírovat `managed_<source>_recommended_wallbox_mode`. Volbu fáze,
  proudu a ochranu přetížení ponechte bezpečnostní logice Wallboxu.
- Per-load managed senzory pro prioritizaci spotřebičů, například nejdřív
  dohřát TUV a teprve potom povolit nabíjení EV.

Příklady automatizací s placeholdery jsou v
[příkladech automatizací](docs/automations.md). Automatizace vždy nejdřív ručně
otestujte ve vlastním Home Assistantu.

Plánování nabíjení ze sítě lze vypnout nezávisle v možnostech integrace nebo
přepínačem `switch.energy_planner_grid_charging_enabled` na dashboardu. Po
vypnutí planner ignoruje okno plánovaného nabíjení,
`binary_sensor.energy_planner_charge_now` zůstane vypnutý a simulace plánu
nezahrne žádné nabíjení ze sítě.

## Ruční přepočet

Energy Planner se přepočítává automaticky v nastaveném intervalu, jehož výchozí
hodnota je 60 minut a který slouží k obnově předpovědi a jako bezpečnostní
záloha. Pro EV plán podle odjezdu navíc plánuje jednorázový přepočet na každý
začátek a konec plánovaného režimu, takže poradní přechody nečekají na periodický
interval. Změna EV požadavku energie, polohy, kabelu nebo povolení GRIDu vyvolá
přepočet po desetisekundovém debounce; změny SoC baterie a kumulativních zdrojů
energie řízených spotřebičů si zachovávají 60sekundový debounce. Tyto změny
sdílejí jednu frontu: nejbližší přepočet zahrne všechny čekající změny.
Pravidelný či ruční přepočet nebo přepočet na hranici EV plánu také zpracuje
čekající změny, takže jejich původní časovače neopakují už hotový výpočet.
Změny přijaté během výpočtu zůstávají ve frontě pro jeden následující přepočet.
Nastavený interval je pravidelná záloha, nikoli omezení reakcí na změny vstupů.

Simulační pokusy opakovaně využívají připravené vstupy a nezměněné části
prognózy při zachování stejných energetických omezení, rozlišení prognózy
a přesnosti hledání. Diagnostika obsahuje `last_refresh` s důvody spuštění,
celkovou délkou v sekundách a výsledkem; stejný souhrn se zapisuje do logu
na úrovni debug. Postup opakovatelného měření najdete v dokumentu
[ověření výkonu](docs/performance.md).

Deadline-aware EV akce používají povolovací okna s minimálním rozlišením 10
minut, zatímco podkladová SoC prognóza si zachovává nastavené jemnější
rozlišení. Pokud nastavený interval plánování není kompatibilní s 10 minutami,
Energy Planner použije nejmenší kompatibilní interval; například 15 minut vede
na 30minutové EV akční okno. Okno povoluje doporučený režim, ale nevyžaduje
maximální výkon nabíječky po celou dobu. Plánovaná energie proto může být nižší
než maximální kapacita okna a požadavek, který klesne na nulu, doporučení po
obnově vstupu ukončí dříve. Atributy entity `planned_until_departure` uvádějí
účinné rozlišení jako `action_window_minutes`.

Ruční přepočet spustíte přes **Developer Tools > Services**:

```text
energy_planner.recalculate
```

## Troubleshooting

- `insufficient_data` obvykle znamená, že povinná zdrojová entita chybí, je
  unavailable nebo není číselná.
- Pokud je spotřeba domu ve `W`, převeďte ji přes Integral helper na `kWh`.
- `warning` obvykle znamená, že nakonfigurovaný volitelný zdroj, například
  vybraná Solcast entita, chybí nebo nemá použitelnou předpověď.
- Nedostupné teplotní čidlo TUV zneplatní pouze doporučení daného zásobníku.
  Energy Planner u typu `hot_water` nikdy nepoužije jako náhradu historii
  spotřeby.
- Nedostupný požadavek energie EV nebo neplatný maximální výkon nabíječky
  zneplatní jen doporučení daného auta. Typ `electric_vehicle` nikdy nepoužije
  náhradní historii. `solar_only` GRID neplánuje; `deadline_aware` jej pouze
  vykazuje jako poradní rozhodnutí.
- Pokud jsou grafy prázdné, zkontrolujte v **Developer Tools > States**, že
  `sensor.energy_planner_soc_forecast` má atribut `points`.
- Pokud hodnoty po první instalaci vypadají zvláštně, počkejte alespoň 24 až 48
  hodin na historii.

Diagnostiku najdete na stránce integrace. Pomůže zkontrolovat nastavené entity,
aktivní možnosti, warnings a poslední výstup planneru.

## Odstranění

1. Otevřete **Nastavení > Zařízení a služby > Energy Planner**.
2. Smažte integrační položku.
3. Pokud jste instalovali přes HACS, odeberte Energy Planner i v HACS.
4. Restartujte Home Assistant, pokud si o to řekne.

Smazání integrační položky odstraní uloženou interní historii Energy Planneru.
Nesmaže vaše původní zdrojové entity, helpery, dashboardy ani automatizace.

## Další dokumentace

- [Detailní konfigurace](docs/configuration.md)
- [Všechny vytvořené entity](docs/entities.md)
- [Dashboard příklady](docs/dashboard.md)
- [Příklady automatizací](docs/automations.md)
- [Jak funguje historie](docs/history.md)
- [Detaily planneru](docs/planner.md)

### Alternativní zdroje při nedostatku slunce

V nastavení integrace **Konfigurovat / Možnosti** vyberte jednotlivá auta v poli
**Auta, která nesmí využívat domácí baterii** (`ev_home_battery_disabled_sources`)
a zásobníky v poli **Zásobníky vody s plynovým dohřevem**
(`hot_water_gas_sources`). Oba seznamy jsou standardně prázdné a zachovávají dosavadní chování.
Pro nabíjení EV pouze přebytky a v NT také nastavte u auta `deadline_aware`,
odjezd, přítomnost a připojení kabelu; povolení sítě mimo NT ponechte vypnuté.
Domácí baterie zůstává dostupná pro dům; volba zakazuje její přidělení pro nabíjení EV.

EV plán nejprve přidělí skutečné přebytky a zbytek naplánuje do NT před odjezdem.
`wait_for_charging` znamená čekání na budoucí nesolární nabíjecí okno;
`next_action_mode`, `next_action_start` a `next_action_end` určují zdroj a čas.
`wait_for_solar` platí pouze pro budoucí solární okno. Nedostatečná kapacita
nabíjecích oken zůstává nedostatkem. Skutečně pozorované nabíjení se zobrazuje
odděleně od doporučení, i když používá nepovolený zdroj.

U vody s plynovým dohřevem znamenají `alternative_source: gas` a
`alternative_heating_recommended: true`, že solární plán nedosáhne minimální
teploty. Plyn nedoplňuje volitelný ohřev na maximum.
`minimum_shortfall_kwh` zůstává **elektrickým ekvivalentem nedostatku**, nikoliv
spotřebou plynu. Plyn se nepřičítá k elektrickému odběru ani předpovědi teploty;
okamžik dohřevu řeší stávající regulace. Při neúplné předpovědi je doporučení
`null`, nikoliv potvrzený požadavek na plyn. Integrace zařízení neovládá.

## Společný energetický plán: sledovací porovnání

Společný plánovač nejprve rezervuje energii domácí baterie pro překlenutí VT.
Potom přiděluje energii vodě a autu. Využívá **všechna NT okna**, zachovává
sezonní minimum SoC a při nedostatečném výkonu NT upřednostní baterii domu před
požadavkem auta; chybějící energii auta vyčíslí. Používá očekávaný profil spotřeby
bez procentních přirážek původního výpočtu. Nastavená rezerva SoC zůstává.

Výchozí `joint_planning_mode: shadow` ponechává stávající doporučující entity
na původním výpočtu. Nové diagnostické senzory **Společný cílový SoC** a
**Společná předpověď odběru ze sítě** spolu s `joint_plan` a `joint_comparison`
ve stažené diagnostice ukazují nový plán. Oba výpočty čtou jeden snímek stavů HA
a historie. Diagnostika uvádí rozdíl v práci s přirážkou spotřeby; skutečný provoz
pod jiným řízením není realizací těchto plánů. Výpočet běží mimo hlavní smyčku HA
a na časových hranicích se obnovuje.

V Options Flow lze výslovně zvolit `advisory` a zveřejnit společná doporučení
přes původní ID entit. Současně se přepnou předpovědi baterie a doporučení
spotřebičů. Integrace zařízení neovládá. `charge_now` označuje nabíjení v právě
platném intervalu, `charge_to_soc` jeho bezprostřední cíl a `target_soc` potřebný
SoC na konci nejbližšího NT okna. Celý plán jednotlivých oken a platnost
aktuálního doporučení jsou v diagnostice. Ochrany a ruční zásahy zůstávají
ve stávajícím řízení zařízení.

Nastavení společného plánovače zahrnuje:

- Samostatný počet fází solárního a ostatního nabíjení auta (výchozí 1 a 3),
  předpokládané napětí fáze 230 V a rozsah proudu 6–16 A. Hodnoty musí odpovídat
  režimům externího řízení wallboxu. Plán omezuje výkon a slučuje smíšené zdroje
  do jednoho příkazu na interval; přepínání a omezení častého spínání řeší automatika.
- Volitelné **pevné výkonové limity v kW** pro společný odběr ze sítě, nabíjení
  a vybíjení baterie na AC straně, přetoky a zatížení jedné fáze. Zadejte skutečné
  limity podle smlouvy o připojení, jištění instalace a parametrů měniče a baterie.
  Neznámé limity ponechte prázdné; `0` znamená skutečný nulový limit, například
  zákaz přetoků. Proud v A vyžaduje správný převod na výkon. Hodnoty omezují pouze
  model. Účinnosti se započítávají právě jednou na rozhraní AC/DC.
  Dříve nastavené entity limitů zůstávají funkční do uložení možností integrace.
  Jejich dostupné hodnoty se nabídnou v kW; před uložením jako pevné limity je
  zkontrolujte. Uložení nahradí odkazy na entity zadanými čísly; prázdná pole
  znamenají neznámé limity, včetně nedostupných původních zdrojů.
- Průměrné teploty vody: minimum 40 °C do 17:00, běžný cíl 45 °C a maximum 65 °C.
  Průměr se počítá ze dvou nastavených čidel. Volitelný dohřev nesmí zvýšit nákup
  elektřiny ani spotřebovat rezervu domu. Při vybrané plynové záloze se plyn
  doporučí jen na zbývající komfortní deficit. Uvedené množství znamená
  **tepelnou energii**, nikoli naměřenou spotřebu plynu; nepatří do elektrické
  bilance. Teplotní předpověď předpokládá provedení doporučených akcí.
- Volitelný odhad ztrát zásobníku v kW a denního odběru vody v tepelných kWh.
  Chybějící hodnoty jsou označené jako neověřené. Aktuální deficit se přenáší
  časem, neopakuje se každý den znovu. Teplotní pravidla a elektrická nastavení
  auta zatím platí společně pro všechny příslušné nakonfigurované spotřebiče.

Neznámé technické limity a chybějící tepelné parametry jsou v diagnostice.
Rozdělení zatížení mezi fáze je zatím rovnoměrný odhad; **předpověď není ověřením
fyzické kapacity každé fáze**. Neplatná nastavená entita limitu znepřístupní
společná doporučení v režimu `advisory`. Chybějící měření řízené spotřeby se
nepovažuje za naměřenou nulu; mezery se doplňují po jednotlivých hodinách
z dostupných uložených pozorování. Před spoléháním na automatické řízení je nutné
tato omezení vyřešit nebo pokrýt externím řízením.

Oprava helperu požadavku Enyaqu zachovává ID entity: platná procenta dávají
`max(0, (target - current) * capacity / 100)` se zaokrouhlením výsledku;
neplatná procenta znamenají nedostupný helper. Účinnost nabíjení patří do
plánovače, nikoli do tohoto požadavku energie baterie. Viz
[dostupnost šablon HA](https://www.home-assistant.io/integrations/template/#common-device-configuration-options).
