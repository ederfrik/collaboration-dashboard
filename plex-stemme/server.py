"""Stemmestyring af Plex: en lille webserver, der modtager det sagte og starter afspilning.

Standard: videoen afspilles direkte på skærmen, hvor siden vises (en mini-PC i fjernsynets HDMI).
Valgfrit: sæt PLEX_PLAYER for i stedet at fjernstyre en Plex-app, der kan fjernstyres.

Indstillinger (miljøvariabler eller filen .env ved siden af denne fil):
  PLEX_TOKEN    din Plex-token (påkrævet)
  PLEX_SERVER   navnet på Plex-serveren, som den hedder i Plex (findes via plex.tv, virker over internettet)
  PLEX_URL      alternativt en direkte adresse, fx http://192.168.1.10:32400
  PLEX_PLAYER   valgfrit: fjernstyr denne Plex-afspiller i stedet for at afspille på skærmen
  MAKS_KBPS     højeste bitrate ved afspilning på skærmen (standard 8000)
  VAEKKEORD     valgfrit ord, der skal siges først, fx "fjernsyn" (tomt = intet)
  PORT          standard 8080
  HTTPS         sæt til 1 for selvsigneret https (kun nødvendigt hvis siden åbnes fra en anden maskine)

  python server.py --tjek       tjekker forbindelsen og viser hvilke afspillere Plex kan se
"""
from __future__ import annotations

import logging
import os
import sys
import threading
import time
import uuid
from pathlib import Path

from flask import Flask, Response, jsonify, request, send_from_directory

from matcher import Fund, Titel, find_titel, fortolk, kerne, normaliser, sikker_nok

MAPPE = Path(__file__).resolve().parent
log = logging.getLogger("plex-stemme")
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s")


def laes_env() -> None:
    fil = MAPPE / ".env"
    if not fil.exists():
        return
    for linje in fil.read_text(encoding="utf-8").splitlines():
        linje = linje.strip()
        if linje and not linje.startswith("#") and "=" in linje:
            k, v = linje.split("=", 1)
            os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


laes_env()
PLEX_TOKEN = os.environ.get("PLEX_TOKEN", "")
PLEX_SERVER = os.environ.get("PLEX_SERVER", "")
PLEX_URL = os.environ.get("PLEX_URL", "").rstrip("/")
PLEX_PLAYER = os.environ.get("PLEX_PLAYER", "")
MAKS_KBPS = int(os.environ.get("MAKS_KBPS", "8000") or 8000)
VAEKKEORD = os.environ.get("VAEKKEORD", "")
OPDATER_MINUTTER = 15
KLIENT_ID = "plex-stemme-" + uuid.uuid5(uuid.NAMESPACE_DNS, PLEX_TOKEN or "x").hex[:12]


def forbind():
    from plexapi.server import PlexServer

    if PLEX_URL:
        return PlexServer(PLEX_URL, PLEX_TOKEN, timeout=20)
    from plexapi.myplex import MyPlexAccount

    konto = MyPlexAccount(token=PLEX_TOKEN)
    if PLEX_SERVER:
        return konto.resource(PLEX_SERVER).connect(timeout=20)
    servere = [r for r in konto.resources() if "server" in (r.provides or "")]
    if len(servere) == 1:
        return servere[0].connect(timeout=20)
    navne = ", ".join(r.name for r in servere) or "ingen"
    raise RuntimeError(f"Sæt PLEX_SERVER til en af disse servere: {navne}")


class Plex:
    def __init__(self) -> None:
        self.server = forbind()
        log.info("Forbundet til Plex-serveren %s (%s)", self.server.friendlyName, self.server._baseurl)
        self.titler: list[Titel] = []
        self._laas = threading.Lock()
        self._klient = None
        self.opdater()
        threading.Thread(target=self._opdater_loop, daemon=True).start()

    # --- bibliotek ---------------------------------------------------------
    def opdater(self) -> None:
        titler = []
        for sektion in self.server.library.sections():
            if sektion.type not in ("movie", "show"):
                continue
            for el in sektion.all():
                navne = {normaliser(el.title)}
                for ekstra in (getattr(el, "originalTitle", None), getattr(el, "titleSort", None)):
                    if ekstra:
                        navne.add(normaliser(ekstra))
                titler.append(Titel(str(el.ratingKey), el.title, el.type, el.year, sorted(navne)))
        with self._laas:
            self.titler = titler
        log.info("Bibliotek indlæst: %d film og serier", len(titler))

    def _opdater_loop(self) -> None:
        while True:
            time.sleep(OPDATER_MINUTTER * 60)
            try:
                self.opdater()
            except Exception:
                log.exception("Kunne ikke opdatere biblioteket")

    def find(self, tekst: str) -> Fund | None:
        with self._laas:
            titler = list(self.titler)
        return find_titel(tekst, titler)

    def vaelg(self, fund: Fund, saeson: int | None, afsnit: int | None):
        el = self.server.fetchItem(int(fund.titel.noegle))
        if el.type == "show":
            return vaelg_afsnit(el, saeson, afsnit)
        return el, el.title

    # --- afspilning på skærmen ---------------------------------------------
    def stream_info(self, el) -> dict:
        session = uuid.uuid4().hex
        offset_ms = getattr(el, "viewOffset", 0) or 0
        # Start et par sekunder før, så man kan nå at følge med igen
        offset_s = max(0, offset_ms // 1000 - 5) if offset_ms > 60_000 else 0
        url = el.getStreamURL(
            protocol="hls", offset=offset_s, maxVideoBitrate=MAKS_KBPS,
            videoResolution="1920x1080", directPlay=0, directStream=1, session=session,
            **{"X-Plex-Client-Identifier": KLIENT_ID, "X-Plex-Session-Identifier": session,
               "X-Plex-Product": "Plex Stemme"},
        )
        sti = url.split(self.server._baseurl, 1)[1]
        sti = "&".join(d for d in sti.split("&") if not d.startswith("X-Plex-Token="))
        return {"url": "plex" + sti, "start": offset_s, "noegle": el.ratingKey,
                "varighed": el.duration or 0, "session": session}

    # --- fjernstyring af en Plex-app (kun hvis PLEX_PLAYER er sat) -------------
    def klient(self):
        if self._klient is not None:
            return self._klient
        from plexapi.exceptions import NotFound

        try:
            self._klient = self.server.client(PLEX_PLAYER)
        except NotFound:
            self._klient = self.server.myPlexAccount().resource(PLEX_PLAYER).connect()
        return self._klient

    def _med_klient(self, fn):
        try:
            return fn(self.klient())
        except Exception:
            log.warning("Afspilleren svarede ikke, prøver at forbinde igen", exc_info=True)
            self._klient = None
            return fn(self.klient())

    def afspil_paa_klient(self, el) -> None:
        offset = getattr(el, "viewOffset", 0) or 0
        self._med_klient(lambda k: k.playMedia(el, offset=offset))

    def styr_klient(self, handling: str) -> None:
        metode = {"stop": "stop", "pause": "pause", "fortsæt": "play"}[handling]
        self._med_klient(lambda k: getattr(k, metode)())

    def spillere(self) -> list[str]:
        navne = [c.title for c in self.server.clients()]
        try:
            for r in self.server.myPlexAccount().resources():
                if "player" in (r.provides or "") and r.name not in navne:
                    navne.append(r.name)
        except Exception:
            pass
        return navne


def vaelg_afsnit(serie, saeson: int | None, afsnit: int | None):
    """Bestemt afsnit hvis det blev sagt, ellers næste afsnit man mangler at se."""
    ep = None
    if saeson is not None or afsnit is not None:
        try:
            ep = serie.episode(season=saeson or 1, episode=afsnit or 1)
        except Exception:
            ep = None
    if ep is None:
        ep = serie.onDeck()
    if ep is None:
        uset = serie.unwatched()
        ep = uset[0] if uset else None
    if ep is None:
        ep = serie.episodes()[0]
    return ep, f"{serie.title}, sæson {ep.parentIndex}, afsnit {ep.index}"


# --- web ---------------------------------------------------------------------
app = Flask(__name__, static_folder=None)
_plex: Plex | None = None
_plex_laas = threading.Lock()


def plex() -> Plex:
    global _plex
    with _plex_laas:
        if _plex is None:
            _plex = Plex()
    return _plex


@app.get("/")
def forside():
    return send_from_directory(MAPPE / "static", "index.html")


@app.get("/static/<path:navn>")
def statisk(navn):
    return send_from_directory(MAPPE / "static", navn)


@app.get("/api/status")
def status():
    try:
        p = plex()
        return jsonify(ok=True, titler=len(p.titler), tilstand="spiller" if PLEX_PLAYER else "skaerm",
                       vaekkeord=VAEKKEORD)
    except Exception as e:
        log.exception("Ingen forbindelse til Plex")
        return jsonify(ok=False, besked="Der er ingen forbindelse til Plex.", fejl=str(e)), 503


@app.post("/api/kommando")
def kommando():
    saetning = (request.get_json(silent=True) or {}).get("tekst", "")
    k = fortolk(saetning, VAEKKEORD)
    log.info("Hørt: %r -> %s %r", saetning, k.handling, k.tekst)
    if k.handling == "ingen":
        return jsonify(ok=True, handling="ingen")
    try:
        p = plex()
        if k.handling in ("stop", "pause", "fortsæt"):
            if PLEX_PLAYER:
                p.styr_klient(k.handling)
            besked = {"stop": "Stoppet", "pause": "Pause", "fortsæt": "Fortsætter"}[k.handling]
            return jsonify(ok=True, handling=k.handling, besked=besked)

        fund = p.find(k.tekst)
        if fund is None:
            # Biblioteket kan være ændret siden sidst
            p.opdater()
            fund = p.find(k.tekst)
        if not sikker_nok(k, fund):
            if not k.verbum:
                return jsonify(ok=True, handling="ingen")  # nok bare snak i stuen
            sagt = kerne(k.tekst) or k.tekst
            return jsonify(ok=False, handling="ikke_fundet", besked=f"Jeg kan ikke finde {sagt}")
        log.info("Fundet: %s (%.0f)", fund.titel.titel, fund.score)
        el, beskrivelse = p.vaelg(fund, k.saeson, k.afsnit)
        svar = {"ok": True, "handling": "afspil", "besked": f"Starter {beskrivelse}"}
        if PLEX_PLAYER:
            p.afspil_paa_klient(el)
        else:
            svar["stream"] = p.stream_info(el)
        return jsonify(svar)
    except Exception:
        log.exception("Fejl under kommando")
        return jsonify(ok=False, handling="fejl", besked="Fjernsynet svarer ikke lige nu"), 502


@app.post("/api/fremdrift")
def fremdrift():
    """Skærmen melder hvor langt man er, så Plex husker det (fortsæt hvor man slap / set)."""
    d = request.get_json(silent=True) or {}
    try:
        p = plex()
        el = p.server.fetchItem(int(d["noegle"]))
        tid = int(d.get("tid_ms", 0))
        tilstand = d.get("tilstand", "playing")
        varighed = el.duration or 0
        if varighed and tid >= varighed * 0.92:
            el.markPlayed()
        elif tid > 0:
            el.updateTimeline(tid, state=tilstand, duration=varighed)
        if tilstand == "stopped" and d.get("session"):
            p.server.query(f"/video/:/transcode/universal/stop?session={d['session']}")
    except Exception:
        log.warning("Kunne ikke gemme fremdrift", exc_info=True)
    return jsonify(ok=True)


_UDELADTE = {"content-encoding", "transfer-encoding", "connection", "content-length"}


@app.get("/plex/<path:sti>")
def plex_proxy(sti):
    """Videresender videostrømmen fra Plex, så tokenet bliver på serveren."""
    p = plex()
    url = f"{p.server._baseurl}/{sti}"
    hoveder = {"X-Plex-Token": p.server._token, "X-Plex-Client-Identifier": KLIENT_ID,
               "X-Plex-Product": "Plex Stemme", "X-Plex-Platform": "Chrome"}
    if "Range" in request.headers:
        hoveder["Range"] = request.headers["Range"]
    svar = p.server._session.get(url, params=request.args, headers=hoveder, stream=True, timeout=60)
    return Response(
        svar.iter_content(chunk_size=64 * 1024),
        status=svar.status_code,
        headers={k: v for k, v in svar.headers.items() if k.lower() not in _UDELADTE},
    )


def main() -> None:
    if not PLEX_TOKEN:
        sys.exit("Sæt PLEX_TOKEN (se .env.eksempel).")
    if "--tjek" in sys.argv:
        p = plex()
        print(f"OK: forbundet til '{p.server.friendlyName}' med {len(p.titler)} film og serier.")
        print("Afspillere Plex kan fjernstyre (kun relevant hvis du bruger PLEX_PLAYER):")
        for navn in p.spillere() or ["(ingen)"]:
            print("  -", navn)
        return
    port = int(os.environ.get("PORT", "8080"))
    ssl = "adhoc" if os.environ.get("HTTPS") == "1" else None
    threading.Thread(target=lambda: _forsoeg_forbind(), daemon=True).start()
    app.run(host="0.0.0.0", port=port, ssl_context=ssl, threaded=True)


def _forsoeg_forbind() -> None:
    """Forbind ved opstart, og bliv ved med at prøve (fx hvis internettet kommer sent op)."""
    while True:
        try:
            plex()
            return
        except Exception as e:
            log.warning("Kan ikke nå Plex endnu (%s). Prøver igen om 30 sekunder.", e)
            time.sleep(30)


if __name__ == "__main__":
    main()
