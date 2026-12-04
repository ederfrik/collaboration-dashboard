"""Stemmestyring af Plex: en lille webserver, der modtager det sagte og starter afspilning.

Indstillinger (miljøvariabler eller filen .env ved siden af denne fil):
  PLEX_URL     fx http://192.168.1.10:32400
  PLEX_TOKEN   din Plex-token
  PLEX_PLAYER  navnet på fjernsynet/afspilleren i Plex, fx "Stue TV"
  VAEKKEORD    valgfrit ord, der skal siges først, fx "fjernsyn" (tomt = intet)
  PORT         standard 8080
  HTTPS        sæt til 1 for selvsigneret https (kræves af browseren uden for localhost)

  python server.py --spillere   viser hvilke afspillere Plex kan se
"""
from __future__ import annotations

import logging
import os
import sys
import threading
import time
from pathlib import Path

from flask import Flask, jsonify, request, send_from_directory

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
PLEX_URL = os.environ.get("PLEX_URL", "").rstrip("/")
PLEX_TOKEN = os.environ.get("PLEX_TOKEN", "")
PLEX_PLAYER = os.environ.get("PLEX_PLAYER", "")
VAEKKEORD = os.environ.get("VAEKKEORD", "")
OPDATER_MINUTTER = 15


class Plex:
    def __init__(self) -> None:
        from plexapi.server import PlexServer

        self.server = PlexServer(PLEX_URL, PLEX_TOKEN, timeout=15)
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

    # --- afspiller -----------------------------------------------------------
    def klient(self):
        if self._klient is not None:
            return self._klient
        from plexapi.exceptions import NotFound

        try:
            self._klient = self.server.client(PLEX_PLAYER)
        except NotFound:
            # Mange nyere Plex-apps findes kun via plex.tv
            konto = self.server.myPlexAccount()
            self._klient = konto.resource(PLEX_PLAYER).connect()
        return self._klient

    def _med_klient(self, fn):
        try:
            return fn(self.klient())
        except Exception:
            log.warning("Afspilleren svarede ikke, prøver at forbinde igen", exc_info=True)
            self._klient = None
            return fn(self.klient())

    def afspil(self, fund: Fund, saeson: int | None, afsnit: int | None) -> str:
        el = self.server.fetchItem(int(fund.titel.noegle))
        if el.type == "show":
            el, beskrivelse = vaelg_afsnit(el, saeson, afsnit)
        else:
            beskrivelse = el.title
        offset = getattr(el, "viewOffset", 0) or 0
        self._med_klient(lambda k: k.playMedia(el, offset=offset))
        return beskrivelse

    def styr(self, handling: str) -> None:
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


def plex() -> Plex:
    global _plex
    if _plex is None:
        _plex = Plex()
    return _plex


@app.get("/")
def forside():
    return send_from_directory(MAPPE / "static", "index.html")


@app.get("/api/status")
def status():
    try:
        p = plex()
        return jsonify(ok=True, titler=len(p.titler), spiller=PLEX_PLAYER, vaekkeord=VAEKKEORD)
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
            p.styr(k.handling)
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
        beskrivelse = p.afspil(fund, k.saeson, k.afsnit)
        return jsonify(ok=True, handling="afspil", besked=f"Starter {beskrivelse}")
    except Exception:
        log.exception("Fejl under kommando")
        return jsonify(ok=False, handling="fejl", besked="Fjernsynet svarer ikke lige nu"), 502


def main() -> None:
    if not PLEX_URL or not PLEX_TOKEN:
        sys.exit("Sæt PLEX_URL og PLEX_TOKEN (se .env.eksempel).")
    if "--spillere" in sys.argv:
        print("Afspillere Plex kan se:")
        for navn in plex().spillere():
            print("  -", navn)
        return
    if not PLEX_PLAYER:
        sys.exit("Sæt PLEX_PLAYER. Kør 'python server.py --spillere' for at se navnene.")
    port = int(os.environ.get("PORT", "8080"))
    ssl = "adhoc" if os.environ.get("HTTPS") == "1" else None
    app.run(host="0.0.0.0", port=port, ssl_context=ssl, threaded=True)


if __name__ == "__main__":
    main()
