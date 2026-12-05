# Plex med stemmen

Et fjernsyn, man kun styrer med stemmen. Man siger hvad man vil se, og det starter med det samme, uden spørgsmål.

> „Jeg vil gerne se Matador“ · „Vis Det forsømte forår“ · „Matador sæson 2 afsnit 3“ · „Pause“ · „Fortsæt“ · „Stop“

## Hardware hos din mor

```
                       internet
   [ Din Plex-server ] ─────────────── [ Router hos mor ]
     (hjemme hos dig)                          │ (kabel eller wifi)
                                               │
                    ┌──────────────────────────┴───┐
                    │  Mini-PC med Windows          │──── HDMI ────▶ [ Mors fjernsyn ]
                    │  (Chrome i fuld skærm         │                 (lyden kommer
                    │   + denne app)                │                  fra fjernsynet)
                    └──────────────┬───────────────┘
                                   │ USB
                         [ USB-mikrofon ved mors stol ]
```

| Del | Hvad | Ca. pris |
|---|---|---|
| **Mini-PC** | En lille Windows 11-computer med Intel N100/N150, 8 GB RAM eller mere og HDMI-udgang (fx Beelink, GMKtec eller Minisforum). Den kører alt: appen, Chrome og afspilningen. | 1.200–2.000 kr |
| **USB-mikrofon** | En mikrofon der hører hele rummet, fx en konferencehøjttaler (Jabra Speak 410/510 eller lignende) eller en USB-„grænseflademikrofon“. Placér den **ved din mors stol, væk fra fjernsynets højttalere**. | 300–900 kr |
| **HDMI-kabel** | Følger som regel med mini-PC'en. | – |
| **Fjernsyn** | Ethvert fjernsyn med en HDMI-indgang. Det behøver ikke at være et smart-tv. | – |
| **Internet hos mor** | Mindst 15 Mbit/s download, og helst kabel til mini-PC'en. | – |

Til selve opsætningen skal du også bruge et tastatur og en mus. Du kan tage dem med igen bagefter.

**Hvorfor ikke en Google TV-boks, en Chromecast eller Plex-appen på fjernsynet?** Plex' apps på Android TV og Google TV, og Plex' nye app, kan ikke fjernstyres af andre programmer. Derfor afspiller denne løsning selv videoen. **Hvorfor ikke en Raspberry Pi?** Talegenkendelsen kræver Google Chrome, og det findes ikke til Raspberry Pi (kun Chromium, som ikke kan genkende tale).

### Krav på din side
- **Upload-hastighed hjemme hos dig:** mindst 10 Mbit/s pr. film, der ses samtidig. Hvis billedet hakker, så sæt `MAKS_KBPS` lavere.
- **Fjernadgang** skal være slået til på Plex-serveren (Indstillinger → Remote Access).
- **Plex Pass:** Plex kræver nu Plex Pass eller „Remote Watch Pass“ for at streame uden for hjemmet. Et Plex Pass på din konto er det sikre valg. Tjek Plex' aktuelle regler, de har ændret sig flere gange.

### Hvad oplever din mor?
1. Hun tænder fjernsynet med sin almindelige fjernbetjening. Fjernsynet skal stå på den HDMI-indgang, mini-PC'en sidder i. De fleste fjernsyn husker den sidste indgang.
2. Skærmen viser en stor mikrofon og „Jeg lytter …“.
3. Hun siger „Jeg vil gerne se Matador“. Appen siger „Starter Matador, sæson 1, afsnit 4“, og så spiller det.
4. „Pause“, „Fortsæt“ og „Stop“ virker undervejs. Efter „stop“, eller når filmen er slut, er hun tilbage ved mikrofonen.

Mini-PC'en er tændt hele tiden. Hvis den genstarter, fx ved strømsvigt eller Windows-opdatering, starter alt af sig selv igen.

## Opsætning (gøres én gang, af dig)

### 1. Windows på mini-PC'en
1. Opret en lokal bruger, fx „Mor“.
2. **Automatisk login:** Tryk Win+R, skriv `netplwiz`, og fjern fluebenet „Brugerne skal angive et brugernavn …“.
3. **Aldrig dvale:** Indstillinger → System → Strøm → Skærm og dvale: sæt alt til „Aldrig“.
4. **Start efter strømsvigt:** I BIOS skal „Restore on AC power loss“ sættes til „Power On“, hvis indstillingen findes.
5. **Windows-opdateringer:** Indstillinger → Windows Update → Avancerede indstillinger → „Aktive timer“, fx 8–24.
6. **Lyd:** Højreklik på højttaler-ikonet og vælg fjernsynet (HDMI) som afspilningsenhed og USB-mikrofonen som optageenhed.

### 2. Installér programmerne
1. Installér [Google Chrome](https://www.google.com/chrome/).
2. Installér [Python 3.12+](https://www.python.org/downloads/). Sæt flueben i „Add python.exe to PATH“.
3. Hent denne mappe (`plex-stemme`) til fx `C:\plex-stemme`, og åbn en kommandoprompt dér:

```bat
cd C:\plex-stemme
python -m venv .venv
.venv\Scripts\pip install -r requirements.txt
copy .env.eksempel .env
notepad .env
```

### 3. Find din Plex-token og indstil `.env`
- **PLEX_TOKEN:** Åbn app.plex.tv i en browser, og log ind. Åbn en vilkårlig film → „…“ → *Get Info* → *View XML*. Adressen, der åbner, slutter med `X-Plex-Token=…`. Kopiér værdien.
- **PLEX_SERVER:** Navnet på din server, som det står i Plex.

Tjek at forbindelsen virker:

```bat
.venv\Scripts\python server.py --tjek
```

Det skal skrive `OK: forbundet til '…' med … film og serier`.

### 4. Automatisk start
1. Dobbeltklik på `start-fjernsyn.bat`. Chrome åbner i fuld skærm med mikrofonen.
2. Sig „vis“ og en titel. Den spiller nu.
3. Tryk Win+R, skriv `shell:startup`, og læg en **genvej** til `start-fjernsyn.bat` i den mappe, der åbner.
4. Genstart, og tjek at det hele kommer op af sig selv.

Fuld skærm afsluttes med Alt+F4, hvis du skal ind og rette noget.

### Bruge en gammel Intel MacBook Air i stedet for en mini-PC
Det virker fint. Forskellen fra Windows-opsætningen:

- **Kabel til fjernsynet:** MacBook Air 2010–2017 bruger et *Mini DisplayPort/Thunderbolt → HDMI*-kabel, og 2018–2020 bruger *USB-C → HDMI*. Lyden går også gennem kablet.
- **macOS-version:** Helst macOS 12 Monterey eller nyere, så Chrome stadig får opdateringer. Det kan MacBook Air fra 2015 og senere.
- **Låget:** En Mac går i dvale, når låget lukkes, medmindre der er tilsluttet strøm, tastatur og mus. Det nemmeste er at lade låget stå åbent med skærmens lysstyrke helt nede og sætte Mac'en væk.
- **Mikrofon:** Den indbyggede mikrofon sidder ved fjernsynet, og det er for langt væk fra din mor. Brug stadig en USB-mikrofon ved hendes stol (USB-C-modeller skal bruge en adapter).
- **Strøm og batteri:** Mac'en er altid på strøm. Slå „Optimeret batteriopladning“ til, så batteriet ikke slides unødigt.

Opsætning:
1. Installér Google Chrome og [Python 3.12+](https://www.python.org/downloads/macos/).
2. Læg mappen i fx `~/plex-stemme`, og åbn Terminal:
   ```bash
   cd ~/plex-stemme
   python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
   cp .env.eksempel .env && open -e .env      # udfyld som beskrevet i trin 3
   .venv/bin/python server.py --tjek
   ```
3. **Automatisk login:** Systemindstillinger → Brugere og grupper → „Log automatisk ind som“. Det kræver, at FileVault er slået fra.
4. **Aldrig dvale og start efter strømsvigt:** Systemindstillinger → Batteri/Energi → „Undgå automatisk dvale, når skærmen er slukket“ og „Start automatisk efter strømsvigt“. Navnene varierer lidt mellem macOS-versioner.
5. Dobbeltklik på `start-fjernsyn-mac.command`. Giv Chrome lov til at bruge mikrofonen, når macOS spørger.
6. Læg `start-fjernsyn-mac.command` ind under Systemindstillinger → Generelt → Log ind-emner.

Fuld skærm afsluttes med Cmd+Q.

### Fejlfinding
- **Den reagerer på fjernsynets lyd.** Flyt mikrofonen tættere på din mor og væk fra fjernsynet. Hjælper det ikke, så sæt `VAEKKEORD=fjernsyn` i `.env`. Så siger hun „Fjernsyn, vis Matador“.
- **Den hører ikke din mor.** Tjek at USB-mikrofonen er valgt som standard-optageenhed i Windows.
- **Billedet hakker.** Sæt `MAKS_KBPS=4000` i `.env`.
- **Den finder den forkerte titel.** Titlen matches mod navnene i Plex. Ret evt. titlen i Plex, eller sig den lidt mere præcist.
- **Logbog:** Kør `.venv\Scripts\python server.py` i en kommandoprompt i stedet for bat-filen. Så kan du se, hvad den hører, og hvad den finder.

## Avanceret: fjernstyr en Plex-app i stedet
Har man en Plex-afspiller, der kan fjernstyres (fx Plex HTPC eller en ældre Plex-app med „Advertise as player“), kan man sætte `PLEX_PLAYER=<navn>` i `.env`. Så starter appen afspilningen dér i stedet for på sin egen skærm. `python server.py --tjek` viser, hvilke afspillere Plex kan fjernstyre.

## Test

```bash
pip install pytest && python -m pytest tests
```
