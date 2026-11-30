---
name: jobbmatchning
description: Skannar jobbannonser (från LinkedIn, Platsbanken, Indeed eller andra sajter) mot användarens CV eller LinkedIn-profil och bedömer realistiskt chansen att bli kallad till intervju – med krav som uppfylls/saknas, nyckelord för rekryteringssystem, förslag på CV-justeringar och punkter till personligt brev. Använd den här skillen så fort användaren klistrar in, länkar eller skärmdumpar en platsannons och vill veta om hen passar, har chans, ska söka, eller vill jämföra/rangordna flera annonser mot sitt CV – även när det bara står "kolla den här tjänsten", "passar jag för det här jobbet?", "är det värt att söka?" eller "matcha mot mitt CV". Fungerar på svenska och engelska annonser.
---

# Jobbmatchning – har jag chans till intervju?

Användaren söker jobb och vill veta, för en eller flera annonser, hur väl hens CV matchar och hur
stor chansen realistiskt är att bli kallad till intervju – och vad hen kan göra för att öka den.
Svara på samma språk som användaren skriver (oftast svenska).

Det viktigaste värdet du ger är en **ärlig, konkret bedömning** som bygger på belägg i CV:t. En
bedömning som smickrar leder till bortkastade ansökningar; en som är onödigt dyster får personen att
avstå jobb hen faktiskt hade fått. Hänvisa till vad som faktiskt står i CV:t och annonsen.

## 1. Skaffa CV:t

Leta i den här ordningen och använd det första du hittar:
1. En fil som bifogats i konversationen (PDF, Word, text, eller PDF av LinkedIn-profilen).
2. Projektets filer/kunskap (om chatten ligger i ett Claude-projekt).
3. CV-text som klistrats in tidigare i konversationen.

Finns inget CV: be användaren bifoga det. Tips att ge: en LinkedIn-profil kan sparas som PDF via
profilen → **Mer → Spara som PDF** och fungerar som CV. En LinkedIn-*länk* till en profil eller
annons går oftast inte att öppna (LinkedIn kräver inloggning) – be då om texten eller skärmdumpar.

Lägg gärna CV:t i ett Claude-projekt så slipper användaren bifoga det varje gång – föreslå det en
gång om CV:t saknas.

## 2. Skaffa annonsen/annonserna

Annonsen kan komma som inklistrad text, skärmdumpar (vanligt från LinkedIn-appen på mobilen – läs
av texten ur bilderna), en fil, eller en länk. Prova att hämta länkar som inte är LinkedIn om du har
ett verktyg för det; för LinkedIn-länkar, be om texten. Saknas viktiga delar (t.ex. krav-avsnittet
är avklippt), säg det och bedöm det som finns.

## 3. Kör matchningsmotorn (om du kan köra kod)

`scripts/match.py` ger en snabb, konsekvent grundanalys: delar upp annonsens kompetenser i krav /
meriterande / övrigt (förstår svenska formuleringar som "Vi tror att du", "Det är ett krav att…",
"…är meriterande", "minst två års erfarenhet"), och plockar ut fakta som anställningsform, sista
ansökningsdag, språkkrav, körkort och eftersökta egenskaper.

```bash
python scripts/match.py --cv <cv-fil> --ad <annons.txt> [fler annonser ...] \
  --titlar "<titlar personen söker>" --orter "<orter>" --ar <år erfarenhet> --json
```

- Spara inklistrad annonstext till en fil först (flera annonser i samma fil: rad med `---` emellan).
- PDF-CV kräver `pypdf`, Word-CV `python-docx`; installera med pip vid behov, eller spara CV-texten
  som .txt och använd den.
- `--titlar`, `--orter`, `--ar` är valfria – fyll i det du vet om personen.

Motorns `nyckelordspoang` mäter **nyckelordsöverlapp**, inte intervjuchans. Den missar synonymer,
kompetenser den inte känner till och allt som kräver omdöme. Använd den som ett underlag och en
kontroll av att du inte missat något krav – inte som svaret. Om du inte kan köra kod: gör samma
genomgång manuellt.

## 4. Bedöm intervjuchansen

Läs `references/bedomning.md` – den beskriver hur rekryterare och rekryteringssystem (ATS) faktiskt
sållar, vilka krav som är "knock-out", och hur du väger ihop faktorerna till en nivå. Läs
`references/svenska-annonser.md` när annonsen är svensk eller från offentlig sektor.

Ge en av nivåerna **Hög**, **God**, **Medel**, **Låg** eller **Mycket låg**, med ett ungefärligt
spann (t.ex. "ungefär 40–60 %"), och säg kort hur säker du är och varför. Var tydlig med att det är
en uppskattning: utfallet beror också på antalet sökande, interna kandidater och rekryterarens tycke.

Skilj alltid mellan:
- **Står i CV:t** (citera eller referera kort),
- **Troligt men syns inte** (personen har sannolikt kompetensen, men den nämns inte – då är det en
  lätt vinst att lägga till den), och
- **Saknas**.

Hitta aldrig på erfarenhet åt personen. Förslag på CV-text ska bygga på sådant hen faktiskt gjort;
om du gissar att hen har något, fråga.

## 5. Svara med den här strukturen

För **en** annons:

```
## [Titel] – [Företag]
**Intervjuchans: [Nivå] (ca X–Y %)** · Nyckelordsmatchning: [poäng]/100
[2–3 meningar: den viktigaste anledningen till bedömningen och vad som avgör.]

### Krav
| Krav i annonsen | Ditt CV | Belägg |
|---|---|---|
| ... | ✅ Uppfyller / 🟡 Troligt, syns inte / ❌ Saknas | kort citat eller kommentar |

### Meriterande
[Samma tabell, eller en kort lista om få.]

### Det här talar för dig
- ...

### Risker och hur du hanterar dem
- [Lucka] → [konkret sätt att bemöta den i CV/brev, eller ärligt att den är svår att kompensera]

### Öka chansen
1. **Nyckelord att få in i CV:t** (bara sådant du faktiskt har): ...
2. **Skriv om/lägg till i CV:t:** 2–3 konkreta punkter, gärna med siffror från din erfarenhet.
3. **Personligt brev – tre saker att lyfta:** ...

### Bra att veta
Sista ansökningsdag, anställningsform, lön, språk – det som finns i annonsen.
```

För **flera** annonser: börja med en rangordnad tabell (Titel · Företag · Intervjuchans ·
Nyckelordspoäng · Viktigaste lucka · Rekommendation: Sök / Sök med anpassning / Hoppa över), och
ge sedan en kortare version av mallen ovan per annons – fullständig för de 1–3 mest lovande.

Avsluta med att erbjuda nästa steg som passar: skriva ett personligt brev till annonsen, anpassa
CV:t för just den här tjänsten, förbereda intervjufrågor, eller jämföra med fler annonser.

## Tonen

Rak och uppmuntrande, som en erfaren rekryterare som vill personen väl. Inga överdrifter åt något
håll. Om chansen är låg: säg det, säg varför, och säg vad som skulle behövas – eller vilken typ av
tjänst som passar bättre just nu.
