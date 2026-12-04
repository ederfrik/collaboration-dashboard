# Plex med stemmen

En meget enkel skærm, der lytter hele tiden. Man siger hvad man vil se, og det starter på fjernsynet med det samme, uden spørgsmål.

> „Jeg vil gerne se Matador“ · „Vis Det forsømte forår“ · „Matador sæson 2 afsnit 3“ · „Stop“ · „Pause“ · „Fortsæt“

## Sådan virker det

- **Film** starter, hvor man slap (eller fra begyndelsen).
- **Serier** starter næste afsnit, man ikke har set. Siger man sæson og afsnit, starter netop det.
- Titlen behøver ikke være helt præcis. Appen vælger den titel, der passer bedst, og stiller ikke spørgsmål.
- Appen siger kort, hvad den starter („Starter Matador, sæson 1, afsnit 4“).
- Almindelig snak i stuen ignoreres: uden ord som „se“, „vis“ eller „afspil“ reagerer appen kun, hvis man siger en titel alene.
- Hvis fjernsynets lyd får appen til at reagere ved en fejl, kan man sætte et vækkeord (`VAEKKEORD=fjernsyn`), så man siger „Fjernsyn, vis Matador“.

## Det skal du bruge

- En Plex Media Server og en Plex-afspiller, der kan fjernstyres (fx Plex-appen på fjernsynet, en Apple TV, NVIDIA Shield eller Plex HTPC). I Plex-appen skal fjernstyring/„Advertise as player“ være slået til, hvis den har indstillingen.
- En computer på samme netværk, der kører serveren (fx en Raspberry Pi eller den maskine Plex kører på), med Python 3.10 eller nyere.
- En tablet eller skærm med **Google Chrome** og mikrofon, som brugeren taler til. Chrome bruger Googles danske talegenkendelse, og det kræver internet.

## Opsætning

```bash
cd plex-stemme
python3 -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt
cp .env.eksempel .env      # udfyld PLEX_URL og PLEX_TOKEN
python server.py --spillere  # viser navnene på afspillerne; skriv det rigtige i PLEX_PLAYER
python server.py
```

Plex-token: se Plex' egen vejledning „Finding an authentication token / X-Plex-Token“.

Åbn derefter siden i Chrome:

- På samme maskine: `http://localhost:8080`
- Fra en tablet: sæt `HTTPS=1` i `.env` og åbn `https://<serverens-ip>:8080`. Godkend advarslen om certifikatet én gang, og giv lov til mikrofonen.

Tryk én gang på skærmen første gang. Derefter lytter den af sig selv, også efter genstart, og holder skærmen tændt. Tip: læg siden på tablettens hjemmeskærm og brug fuld skærm/„skærmfastgørelse“, så den ikke kan lukkes ved en fejl.

## Test

```bash
pip install pytest && python -m pytest tests
```
