# jobbmatchning

Skannar jobbannonser från LinkedIn (och Arbetsförmedlingen), matchar dem mot din profil/CV
och rangordnar dem så att du ser vilka jobb som är värda att söka – och varför.

```
Poäng  Status     Titel                                      Företag                  Ort
------------------------------------------------------------------------------------------------
   97  Ny         Dataanalytiker till växande e-handelsbolag Nordisk Handel AB        Stockholm
   95  Ny         BI-utvecklare                              Region Uppsala           Uppsala
   81  Ny         Data Analyst                               Spotify                  Stockholm
   25  Ny         Senior Data Engineer                       Fintech Partners         Göteborg
```

För varje annons får du:

* **Poäng 0–100** – kompetensmatchning (50 %), textlikhet med ditt CV (20 %), titel (20 %), ort/distans (10 %)
* **Matchade kompetenser** och **saknade krav** (krav och meriterande skiljs åt)
* **Varningar** – t.ex. "Kräver 8 års erfarenhet (du har 5)" eller uteslutna ord som "provision"
* En **HTML-rapport** med filter, statusval och knappen **Öppna & sök**

## Inne i Claude (skill)

Mappen `claude-skill/jobbmatchning/` är en Claude-skill: klistra in eller skärmdumpa en annons i
en chatt med Claude och fråga "har jag chans till intervju?", så matchar Claude annonsen mot ditt
CV och bedömer chansen, med krav som uppfylls/saknas, nyckelord, förslag på CV-ändringar och
punkter till personligt brev. Skillen kör samma matchningsmotor som verktyget i övrigt.

Bygg uppladdningsfilen med `python tools/build_skill.py --zip` och ladda upp
`dist/jobbmatchning.zip` i claude.ai under **Inställningar → Funktioner → Skills**
(kräver att "Kodkörning och filskapande" är påslaget).

## Webbläsartillägg (Chrome, Edge, Brave) – enklaste sättet

Mappen `extension/` är ett webbläsartillägg som gör allt direkt i webbläsaren, utan
kommandotolk: öppna ett jobb på **LinkedIn** eller **Platsbanken** så visas poäng,
annonsanalys och tips i en sidopanel, och poängen syns på tilläggets ikon.

**Installera (en gång):**
1. Ladda ner repot (Code → Download ZIP) och packa upp.
2. Öppna `chrome://extensions` (Edge: `edge://extensions`).
3. Slå på **Utvecklarläge** uppe till höger.
4. Klicka **Läs in okomprimerat** och välj mappen `extension`.
5. Fäst tillägget (pusselbiten → nålen) och klicka på ikonen. Fyll i fliken **Profil**
   och ladda upp ditt CV (PDF eller text).

**Använda:** öppna jobb på LinkedIn – panelen uppdateras när du klickar mellan jobben.
**Spara jobbet** lägger det i fliken *Sparade* (sorterat efter poäng, med status
Sparad/Sökt/Intervju/Ej aktuell). Fliken *Marknad* visar vilka kompetenser som
efterfrågas mest i dina sparade jobb och var du har luckor. På andra jobbsajter:
markera annonstexten och tryck **Läs sidan**, eller **Klistra in**.

Allt körs lokalt i webbläsaren – ditt CV och dina jobb lämnar aldrig datorn.
Tillägget läser bara den annons du själv har öppen; det hämtar inga sidor automatiskt.

**Safari (Mac):** Safari-tillägg måste paketeras med Xcode:
`xcrun safari-web-extension-converter extension/ --app-name Jobbmatchning`, öppna
projektet i Xcode, kör det, och aktivera tillägget i Safari → Inställningar → Tillägg
(slå först på "Tillåt osignerade tillägg" under Utvecklare). I Safari öppnas appen som
en popup i stället för sidopanel. Safari-versionen är inte testad.

**Mobil:** mobilwebbläsare stöder inte tillägg. Använd webbversionen (samma app, där
du klistrar in annonser) – bygg den med `python tools/build_web.py` och lägg `dist/web`
på valfri webbserver, eller använd den publicerade versionen.

**Utveckling:** tilläggets motor (`extension/engine/engine.js`) är en översättning av
Python-motorn. Ordlistor och mönster genereras från Python med
`python tools/export_engine_data.py`, och `pytest` kontrollerar att JS- och
Python-versionerna ger samma resultat (kräver Node.js).

## Svenska annonser och annonsanalys

Verktyget läser både svenska och engelska annonser – från LinkedIn, Platsbanken eller
andra jobbsajter (kopiera texten till en `.txt`-fil). För varje annons tas fram:

| Analys | Exempel |
|---|---|
| Krav vs meriterande | Svenska rubriker som *Vi tror att du*, *Din profil*, *Meriterande*, och meningar som *"Det är ett krav att du har B-körkort"* |
| Erfarenhetskrav | *"minst två års erfarenhet"*, *"3–5 års"*, *"ett par års"* |
| Anställning & omfattning | Tillsvidare, visstid/vikariat, konsultuppdrag, heltid/deltid |
| Lön, tillträde, sista ansökningsdag | *"Fast månadslön"*, *"Tillträde enligt överenskommelse"*, *"Löpande urval"* |
| Utbildning | Högskola/eftergymnasial, YH, civilingenjör, legitimation … |
| Språk- och körkortskrav | Svenska i tal och skrift (krav), tyska (meriterande), B-körkort |
| Personliga egenskaper | Noggrann, självgående, strukturerad, kommunikativ … jämförs med dina egenskaper |
| Arbetsuppgifter | Sammanfattade punkter |
| Tips inför ansökan | Vad du ska lyfta fram, hur du bemöter saknade krav, ansökningsspråk |

Svenska och engelska titlar matchas mot varandra (*Data Analyst* ↔ *Dataanalytiker*),
och textlikheten använder svensk ordstamning (*utvecklar*, *utveckling*, *utvecklingen*).

**Marknadsanalys** över alla annonser visar vilka kompetenser som efterfrågas mest,
vilka du oftast saknar, vilka egenskaper som efterfrågas och median för erfarenhetskrav:

```bash
jobbmatch analys -a annonser/
jobbmatch skanna -a annonser/ --analys      # tabell + marknadsanalys
jobbmatch visa <Id> -a annonser/            # full annonsanalys och tips för ett jobb
```

## Varför inte direkt från LinkedIn-appen?

LinkedIn har inget öppet API för jobbannonser, och deras villkor förbjuder automatisk
skrapning (risk att kontot stängs av). Verktyget läser därför in annonser som **du själv sparar**,
vilket går snabbt:

| Sätt | Gör så här | Ger |
|---|---|---|
| **Kopiera annonsen** | Öppna annonsen i LinkedIn, markera allt (Ctrl+A / "Dela → Kopiera" i appen + text), klistra in i en `.txt`-fil i `annonser/`. Flera annonser per fil separeras med en rad `---`. | Full matchning |
| **Jobbmejl** | Aktivera jobbaviseringar i LinkedIn och spara mejlen som `.eml` i `annonser/`. | Titel, företag, ort och länk |
| **Spara sida** | "Spara sida som…" i webbläsaren → `.html` | Full matchning |
| **CSV** | Kolumner `titel;foretag;ort;url;beskrivning` | Valfritt |
| **Arbetsförmedlingen** | `--af "sökord"` hämtar automatiskt via deras öppna API (ingen nyckel krävs) | Full matchning |

Du kan även skriva metadata överst i en textannons: `Titel:`, `Företag:`, `Ort:`, `URL:`, `Typ:` (Distans/Hybrid/På plats).

## Kom igång

```bash
pip install -e ".[pdf,docx]"           # PDF- och Word-CV stöds

cp exempel/profil.toml profil.toml      # fyll i din profil
# lägg ditt CV bredvid, t.ex. cv.pdf, och sätt cv = "cv.pdf" i profil.toml

jobbmatch profil                        # kontrollera vilka kompetenser som hittas i ditt CV
jobbmatch skanna -a annonser/ --oppna   # skanna och öppna rapporten
jobbmatch skanna -a annonser/ --af "dataanalytiker" --ort Stockholm --min 50
```

Prova direkt med exemplen:

```bash
jobbmatch skanna -p exempel/profil.toml -a exempel/annonser --oppna
```

## Söka jobben

```bash
jobbmatch visa li-4022233344 -a annonser/    # detaljerad matchning: krav, meriterande, saknas
jobbmatch ansok li-4022233344                # öppnar annonsen i webbläsaren och markerar som Sökt
jobbmatch status li-3912345678 sparad        # statusar: ny, sparad, sokt, intervju, nej
jobbmatch status                             # lista allt du sparat/sökt
```

Annonser du redan sökt eller markerat som "nej" döljs vid nästa skanning (visa dem med `--visa-alla`).
Status sparas i `.jobbmatchning/status.json`.

## Profilfilen

```toml
[profil]
namn = "Ditt namn"
cv = "cv.pdf"
erfarenhet_ar = 5
onskade_titlar = ["Dataanalytiker", "Data Analyst", "BI-utvecklare"]
orter = ["Stockholm", "Uppsala"]
distans_ok = true
egenskaper = ["noggrann", "strukturerad", "kommunikativ"]   # utelämna = läses från CV:t

[kompetenser]
extra = ["Tableau"]                # räknas även om de inte står i CV:t
viktiga = ["Python", "SQL"]        # väger 1,5× tyngre
ignorera = []                      # hittas i CV:t men ska inte matchas

[kompetenser.synonymer]            # egna kompetenser som saknas i lexikonet
"Looker" = ["looker", "looker studio"]

[filter]
uteslut = ["provision"]            # kraftigt avdrag om annonsen innehåller orden
min_poang = 40
```

Kompetenslexikonet (svenska + engelska, ca 115 kompetenser inom IT, data, ekonomi, sälj,
HR, vård, bygg m.m. – inklusive svenska system och certifikat som Visma, Fortnox, ID06 och truckkort) finns i `jobbmatchning/skills.py` och är lätt att utöka.

## Utveckling

```bash
pip install -e ".[dev,pdf,docx]"
pytest
```
