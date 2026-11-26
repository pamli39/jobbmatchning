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

Kompetenslexikonet (svenska + engelska, ca 100 kompetenser inom IT, data, ekonomi, sälj,
HR, vård, bygg m.m.) finns i `jobbmatchning/skills.py` och är lätt att utöka.

## Utveckling

```bash
pip install -e ".[dev,pdf,docx]"
pytest
```
