#!/usr/bin/env python3
"""Raport: na co idą Twoje tokeny w Claude Code.

Czyta lokalne logi sesji z ~/.claude/projects (albo $CLAUDE_CONFIG_DIR/projects)
i pokazuje, gdzie realnie znika limit. Niczego nie wysyła i niczego nie zmienia.

Użycie:
    python3 tokeny.py            # ostatnie 30 dni
    python3 tokeny.py --dni 7    # ostatnie 7 dni
"""

import argparse
import collections
import datetime as dt
import json
import os
import re
import sys
from pathlib import Path

# Wagi z proporcji cennika API Anthropic (wejście = 1).
# Abonament nie publikuje swoich wag, więc to przybliżenie, nie rachunek.
WAGA_WEJSCIE = 1.0
WAGA_ZAPIS_CACHE = 1.25
WAGA_ODCZYT_CACHE = 0.1
WAGA_WYJSCIE = 5.0

ZNAKI_NA_TOKEN = 4  # zgrubny przelicznik do opisów skilli
PRZERWA_MIN = 5  # po tylu minutach ciszy cache zwykle wygasa
DLUGI_KONTEKST = 100_000


def katalog_projektow() -> Path:
    """Zwraca katalog z logami sesji Claude Code."""
    baza = os.environ.get("CLAUDE_CONFIG_DIR")
    root = Path(baza) if baza else Path.home() / ".claude"
    return root / "projects"


def czas(ts: str):
    """Parsuje znacznik czasu z logu."""
    try:
        return dt.datetime.fromisoformat(ts.replace("Z", "+00:00"))
    except (AttributeError, ValueError):
        return None


def tys(n: float) -> str:
    """Formatuje liczbę tokenów po polsku."""
    n = float(n)
    if n >= 1_000_000_000:
        return f"{n / 1_000_000_000:.1f}".replace(".", ",") + " mld"
    if n >= 1_000_000:
        return f"{n / 1_000_000:.1f}".replace(".", ",") + " mln"
    if n >= 1_000:
        return f"{n / 1_000:.1f}".replace(".", ",").replace(",0", "") + " tys."
    return str(int(n))


def tekst_wiadomosci(msg) -> str:
    """Wyciąga tekst z wiadomości użytkownika."""
    tresc = (msg or {}).get("content")
    if isinstance(tresc, str):
        return tresc
    if isinstance(tresc, list):
        return " ".join(c.get("text", "") for c in tresc if isinstance(c, dict) and c.get("type") == "text")
    return ""


def pierwsze_polecenie(tekst: str) -> str:
    """Normalizuje pierwsze polecenie sesji, żeby wyłapać powtórki."""
    komenda = re.search(r"<command-name>\s*(/?[\w:.-]+)", tekst)
    if komenda:
        argumenty = re.search(r"<command-args>(.*?)</command-args>", tekst, re.S)
        reszta = (argumenty.group(1) if argumenty else "").strip()
        return (komenda.group(1) + " " + reszta).strip()[:80]
    tekst = re.sub(r"<[^>]+>.*?</[^>]+>", " ", tekst, flags=re.S)
    tekst = re.sub(r"\s+", " ", tekst).strip()
    return tekst[:80]


def zbierz(od: dt.datetime):
    """Przechodzi przez wszystkie logi i zbiera tury, sesje oraz skille."""
    tury = {}  # (sesja, id zapytania) -> dane tury
    sesje = collections.defaultdict(lambda: {"projekt": "?", "start": None, "polecenie": None, "wejscie": set()})
    uzyte_skille = collections.Counter()
    listy_skilli = []  # (czas, czy pełna lista, treść)

    pliki = list(katalog_projektow().rglob("*.jsonl"))
    if not pliki:
        sys.exit("Nie znalazłem logów Claude Code w " + str(katalog_projektow()))

    for plik in pliki:
        try:
            linie = open(plik, encoding="utf-8", errors="ignore")
        except OSError:
            continue
        with linie:
            for linia in linie:
                if '"timestamp"' not in linia:
                    continue
                try:
                    o = json.loads(linia)
                except ValueError:
                    continue
                kiedy = czas(o.get("timestamp"))
                if kiedy is None or kiedy < od:
                    continue
                sid = o.get("sessionId") or plik.stem
                s = sesje[sid]
                if o.get("cwd") and (s["start"] is None or kiedy < s["start"]):
                    s["projekt"] = Path(o["cwd"]).name or o["cwd"]
                if o.get("entrypoint"):
                    s["wejscie"].add(o["entrypoint"])
                if s["start"] is None or kiedy < s["start"]:
                    s["start"] = kiedy

                typ = o.get("type")
                if typ == "assistant":
                    msg = o.get("message") or {}
                    u = msg.get("usage")
                    for c in msg.get("content") or []:
                        if isinstance(c, dict) and c.get("type") == "tool_use" and c.get("name") == "Skill":
                            nazwa = str((c.get("input") or {}).get("skill", ""))
                            if nazwa:
                                uzyte_skille[nazwa.lstrip("/")] += 1
                    if not u:
                        continue
                    klucz = (sid, o.get("requestId") or msg.get("id") or o.get("uuid"))
                    tury[klucz] = {
                        "sesja": sid,
                        "czas": kiedy,
                        "boczna": bool(o.get("isSidechain")) or "subagents" in plik.parts,
                        "wejscie": u.get("input_tokens", 0) or 0,
                        "zapis": u.get("cache_creation_input_tokens", 0) or 0,
                        "odczyt": u.get("cache_read_input_tokens", 0) or 0,
                        "wyjscie": u.get("output_tokens", 0) or 0,
                    }
                elif typ == "user" and not o.get("isSidechain"):
                    tekst = tekst_wiadomosci(o.get("message"))
                    for cmd in re.findall(r"<command-name>\s*/?([\w:.-]+)", tekst):
                        uzyte_skille[cmd] += 1
                    if s["polecenie"] is None and tekst.strip() and not tekst.lstrip().startswith(("Caveat:", "<local-command")):
                        polecenie = pierwsze_polecenie(tekst)
                        if polecenie:
                            s["polecenie"] = polecenie
                elif typ == "attachment":
                    zal = o.get("attachment") or {}
                    if zal.get("type") == "skill_listing" and zal.get("content"):
                        listy_skilli.append((kiedy, bool(zal.get("isInitial")), zal["content"]))

    # Najnowsza pełna lista skilli plus późniejsze dopiski (nowo dodane skille).
    listy_skilli.sort(key=lambda x: x[0])
    pelne = [i for i, (_, pelna, _) in enumerate(listy_skilli) if pelna]
    start = pelne[-1] if pelne else 0
    lista_skilli = "\n".join(tresc for _, _, tresc in listy_skilli[start:])
    return tury, sesje, uzyte_skille, lista_skilli


def wlasne_skille() -> set:
    """Nazwy skilli i wtyczek, które użytkownik sam doinstalował (da się je usunąć)."""
    root = katalog_projektow().parent
    nazwy = set()
    katalog = root / "skills"
    if katalog.is_dir():
        nazwy |= {p.name for p in katalog.iterdir() if p.is_dir()}
    try:
        wtyczki = json.loads((root / "plugins" / "installed_plugins.json").read_text(encoding="utf-8"))
        for klucz in (wtyczki.get("plugins") or {}):
            nazwy.add(klucz.split("@")[0])
    except (OSError, ValueError, AttributeError):
        pass
    return nazwy


def waga(t) -> float:
    """Koszt tury przeliczony na równowartość tokenów wejściowych."""
    return (
        t["wejscie"] * WAGA_WEJSCIE
        + t["zapis"] * WAGA_ZAPIS_CACHE
        + t["odczyt"] * WAGA_ODCZYT_CACHE
        + t["wyjscie"] * WAGA_WYJSCIE
    )


def kontekst(t) -> int:
    """Ile tokenów Claude przeczytał w danej turze."""
    return t["wejscie"] + t["zapis"] + t["odczyt"]


def raport(dni: int) -> str:
    """Składa raport w markdownie."""
    od = dt.datetime.now(dt.timezone.utc) - dt.timedelta(days=dni)
    tury, sesje, uzyte_skille, lista_skilli = zbierz(od)
    if not tury:
        return f"Brak sesji z ostatnich {dni} dni."

    po_sesji = collections.defaultdict(list)
    for t in tury.values():
        po_sesji[t["sesja"]].append(t)
    for lista in po_sesji.values():
        lista.sort(key=lambda t: t["czas"])

    razem = sum(waga(t) for t in tury.values())
    out = [f"# Na co idą Twoje tokeny (ostatnie {dni} dni)", ""]
    out.append(
        f"Sesje: {len(po_sesji)} · odpowiedzi Claude'a: {len(tury)}. "
        f"Koszt ważony: {tys(razem)} (szacunek, wagi z cennika API: odczyt z pamięci podręcznej 0,1, "
        "zapis 1,25, nowe wejście 1, odpowiedź 5)."
    )
    sumy = {k: sum(t[k] for t in tury.values()) for k in ("wejscie", "zapis", "odczyt", "wyjscie")}
    out.append(
        f"Przeczytane z pamięci podręcznej: {tys(sumy['odczyt'])} · zapisane do niej: {tys(sumy['zapis'])} · "
        f"nowe wejście: {tys(sumy['wejscie'])} · napisane przez Claude'a: {tys(sumy['wyjscie'])}."
    )
    boczne = sum(waga(t) for t in tury.values() if t["boczna"])
    if boczne / razem >= 0.01:
        out.append(f"Subagenci (osobni pomocnicy Claude'a): {boczne / razem:.0%} kosztu.")

    projekty = collections.Counter()
    for sid, lista in po_sesji.items():
        projekty[sesje[sid]["projekt"]] += sum(waga(t) for t in lista)
    out += ["", "## Projekty", ""]
    for nazwa, koszt in projekty.most_common(5):
        if nazwa == "?" or koszt / razem < 0.01:
            continue
        out.append(f"- **{nazwa}**: {koszt / razem:.0%}")

    # 1. Długie sesje
    out += ["", "## 1. Długie sesje", ""]
    dlugie = sum(waga(t) for t in tury.values() if kontekst(t) > DLUGI_KONTEKST)
    out.append(
        f"Claude przy każdej wiadomości czyta całą rozmowę od nowa. "
        f"{dlugie / razem:.0%} kosztu poszło na odpowiedzi, przy których rozmowa miała ponad {tys(DLUGI_KONTEKST)} tokenów."
    )
    ranking = sorted(po_sesji.items(), key=lambda kv: -sum(waga(t) for t in kv[1]))[:5]
    out.append("")
    for sid, lista in ranking:
        s = sesje[sid]
        out.append(
            f"- {s['start']:%d.%m} · {s['projekt']} · „{(s['polecenie'] or '?')[:50]}”: "
            f"{len(lista)} odpowiedzi, rozmowa urosła do {tys(max(kontekst(t) for t in lista))}, "
            f"{sum(waga(t) for t in lista) / razem:.0%} kosztu"
        )
    out.append("")
    out.append("Co zrobić: jedno zadanie = jedna sesja. Kończysz temat, prosisz o krótkie podsumowanie, wpisujesz /clear i wklejasz je do czystej rozmowy.")

    # 2. Powroty po przerwie
    powroty, koszt_powrotow = 0, 0.0
    for lista in po_sesji.values():
        for poprzednia, t in zip(lista, lista[1:]):
            cisza = (t["czas"] - poprzednia["czas"]).total_seconds() / 60
            if cisza >= PRZERWA_MIN and t["zapis"] > 20_000 and t["zapis"] >= 0.5 * kontekst(t):
                powroty += 1
                koszt_powrotow += t["zapis"] * WAGA_ZAPIS_CACHE
    out += ["", "## 2. Powroty do długiej rozmowy po przerwie", ""]
    if powroty:
        out.append(
            f"{powroty} razy wróciłeś do rozmowy po przerwie i Claude musiał wczytać ją od zera. "
            f"Kosztowało to {koszt_powrotow / razem:.0%} całości."
        )
        out.append("Co zrobić: po dłuższej przerwie zacznij nową sesję z podsumowaniem zamiast pisać „ok, dalej” w starej.")
    else:
        out.append("Tu czysto.")

    # 3. Skille, których nie używasz
    out += ["", "## 3. Skille, których nie używasz", ""]
    linie_skilli = re.findall(r"^- ([^\s:]+(?::[^\s:]+)?): (.*)$", lista_skilli, re.M)
    if not linie_skilli:
        out.append("Nie znalazłem w logach listy skilli.")
    else:
        uzyte = {n.split(":")[-1] for n in uzyte_skille} | set(uzyte_skille)
        wlasne = wlasne_skille()
        martwe = [
            (n, opis)
            for n, opis in linie_skilli
            if n not in uzyte and n.split(":")[-1] not in uzyte and (n in wlasne or n.split(":")[0] in wlasne)
        ]
        na_wiadomosc = sum(len(n) + len(o) + 4 for n, o in martwe) // ZNAKI_NA_TOKEN
        out.append(
            f"Masz {len(linie_skilli)} skilli, z czego {len(martwe)} doinstalowanych przez Ciebie nie odpaliłeś ani razu przez {dni} dni. "
            f"Ich opisy dokładają około {tys(na_wiadomosc)} tokenów do każdej wiadomości."
        )
        grupy = collections.Counter(n.split(":")[0] if ":" in n else n.split("-")[0] for n, _ in martwe)
        out.append("")
        out.append("Najwięcej martwych: " + ", ".join(f"{g} ({k})" for g, k in grupy.most_common(6)) + ".")
        out.append("")
        out.append("Pełna lista: " + ", ".join(n for n, _ in martwe) + ".")
        out.append("")
        out.append("Co zrobić: usuń albo przenieś skille, których nie potrzebujesz (folder ~/.claude/skills albo /plugin, żeby wyłączyć wtyczkę). Zrób to z głową, brak użycia w logach nie znaczy, że nigdy go nie potrzebujesz.")

    # 4. Zadania, które same się powtarzają
    out += ["", "## 4. Zadania, które się powtarzają", ""]
    grupy_polecen = collections.defaultdict(list)
    for sid, lista in po_sesji.items():
        s = sesje[sid]
        if s["polecenie"]:
            grupy_polecen[s["polecenie"].lower()].append(sid)
    automaty = []
    for polecenie, sids in grupy_polecen.items():
        dni_set = {sesje[sid]["start"].date() for sid in sids}
        if len(sids) >= 3 and len(dni_set) >= 3:
            koszt = sum(waga(t) for sid in sids for t in po_sesji[sid])
            automat = any(any(e.startswith("sdk") for e in sesje[sid]["wejscie"]) for sid in sids)
            automaty.append((koszt, polecenie, len(sids), min(dni_set), max(dni_set), automat))
    jest_automat = any(a[5] for a in automaty)
    nieinteraktywne = [sid for sid in po_sesji if any(e.startswith("sdk") for e in sesje[sid]["wejscie"])]
    if automaty:
        for koszt, polecenie, ile, pierwszy, ostatni, automat in sorted(automaty, reverse=True)[:5]:
            znacznik = " (odpalane automatycznie)" if automat else ""
            out.append(
                f"- „{polecenie[:60]}”{znacznik}: sesje: {ile}, od {pierwszy:%d.%m} do {ostatni:%d.%m}, {koszt / razem:.0%} kosztu"
            )
        out.append("")
        if jest_automat:
            out.append("Co zrobić: sprawdź, czy dalej korzystasz z tego, co robią zadania odpalane automatycznie. Jeśli nie, wyłącz harmonogram.")
        else:
            out.append("To polecenia, które odpalasz regularnie. Sprawdź, czy każde z nich wciąż jest Ci potrzebne i czy nie da się go odpalać rzadziej.")
    else:
        out.append("Nie widzę powtarzających się zadań.")
    if nieinteraktywne:
        koszt = sum(waga(t) for sid in nieinteraktywne for t in po_sesji[sid])
        out.append(f"Sesje odpalone bez Ciebie (skrypty, harmonogramy): {len(nieinteraktywne)}, {koszt / razem:.0%} kosztu.")

    out += ["", "_Liczby to szacunki z Twoich lokalnych logów, nie rachunek. Raport niczego nie wysyła._"]
    return "\n".join(out)


def main() -> None:
    """Punkt wejścia."""
    parser = argparse.ArgumentParser(description="Na co idą Twoje tokeny w Claude Code.")
    parser.add_argument("--dni", type=int, default=30, help="ile dni wstecz (domyślnie 30)")
    args = parser.parse_args()
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    print(raport(args.dni))


if __name__ == "__main__":
    main()
