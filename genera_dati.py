import csv
import html
import io
import json
import re
import unicodedata
import urllib.request
import xml.etree.ElementTree as ET

URL_PREZZI = "https://www.mimit.gov.it/images/stories/OpenData/csv/prezzo_alle_8.csv"
URL_IMPIANTI = "https://www.mimit.gov.it/images/stories/OpenData/csv/anagrafica_impianti_attivi.csv"

# Cambia coordinate e nome citta se vuoi un altro comune
LATITUDINE = 38.1938
LONGITUDINE = 15.5540
NOME_CITTA = "Messina"
URL_METEO = (
    f"https://api.open-meteo.com/v1/forecast"
    f"?latitude={LATITUDINE}&longitude={LONGITUDINE}"
    f"&current=temperature_2m,wind_speed_10m&timezone=Europe/Rome"
)

URL_RSS = "https://www.ansa.it/sito/notizie/topnews/topnews_rss.xml"

COMPAGNIE = ["ENI", "IP", "Q8", "TAMOIL"]
DIESEL_DEFAULT = [1.789, 1.775, 1.782, 1.769]
BENZINA_DEFAULT = [1.845, 1.832, 1.839, 1.825]


def pulisci_testo(testo: str, max_len: int = 40) -> str:
    testo = html.unescape(testo or "")
    testo = unicodedata.normalize("NFKD", testo)
    testo = "".join(ch for ch in testo if not unicodedata.combining(ch))
    testo = re.sub(r"\s+", " ", testo).strip()
    if len(testo) > max_len:
        testo = testo[: max_len - 3].rstrip() + "..."
    return testo


def scarica_testo(url: str) -> str:
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=30) as resp:
        return resp.read().decode("utf-8", errors="replace")


def calcola_prezzi_mimit():
    try:
        anagrafica_txt = scarica_testo(URL_IMPIANTI)
        prezzi_txt = scarica_testo(URL_PREZZI)

        impianti_compagnia = {}
        reader_imp = csv.DictReader(io.StringIO(anagrafica_txt), delimiter=";")
        for row in reader_imp:
            imp_id = (row.get("idImpianto") or "").strip()
            bandiera = (row.get("Bandiera") or "").upper()
            for comp in COMPAGNIE:
                if comp in bandiera:
                    impianti_compagnia[imp_id] = comp
                    break

        somma_diesel = {c: 0.0 for c in COMPAGNIE}
        cont_diesel = {c: 0 for c in COMPAGNIE}
        somma_benzina = {c: 0.0 for c in COMPAGNIE}
        cont_benzina = {c: 0 for c in COMPAGNIE}

        reader_prz = csv.DictReader(io.StringIO(prezzi_txt), delimiter=";")
        for row in reader_prz:
            imp_id = (row.get("idImpianto") or "").strip()
            comp = impianti_compagnia.get(imp_id)
            if not comp:
                continue

            desc = (row.get("descCarburante") or "").upper()
            try:
                prezzo = float((row.get("prezzo") or "").replace(",", "."))
            except ValueError:
                continue

            if prezzo <= 0.5 or prezzo > 4.0:
                continue

            if "GASOLIO" in desc or "DIESEL" in desc:
                somma_diesel[comp] += prezzo
                cont_diesel[comp] += 1
            elif "BENZINA" in desc:
                somma_benzina[comp] += prezzo
                cont_benzina[comp] += 1

        diesel_out = []
        benzina_out = []

        for idx, comp in enumerate(COMPAGNIE):
            if cont_diesel[comp] > 0:
                diesel_out.append(round(somma_diesel[comp] / cont_diesel[comp], 3))
            else:
                diesel_out.append(DIESEL_DEFAULT[idx])

            if cont_benzina[comp] > 0:
                benzina_out.append(round(somma_benzina[comp] / cont_benzina[comp], 3))
            else:
                benzina_out.append(BENZINA_DEFAULT[idx])

        return diesel_out, benzina_out

    except Exception as e:
        print("Errore lettura MIMIT:", e)
        return DIESEL_DEFAULT, BENZINA_DEFAULT


def leggi_meteo():
    try:
        raw = scarica_testo(URL_METEO)
        data = json.loads(raw)
        curr = data.get("current", {})
        temp = curr.get("temperature_2m")
        vento = curr.get("wind_speed_10m")

        if temp is not None and vento is not None:
            riga = f"{NOME_CITTA}: {temp:.1f}C | Vento {vento:.0f} km/h"
        elif temp is not None:
            riga = f"{NOME_CITTA}: {temp:.1f}C"
        else:
            riga = f"{NOME_CITTA}: dato meteo non disponibile"

        return "METEO", pulisci_testo(riga, 40)
    except Exception as e:
        print("Errore lettura meteo:", e)
        return "METEO", pulisci_testo(f"{NOME_CITTA}: meteo non disponibile", 40)


def leggi_notizie_rss(max_notizie: int = 6):
    voci_badge = []
    voci_testo = []
    try:
        xml_txt = scarica_testo(URL_RSS)
        root = ET.fromstring(xml_txt)
        items = root.findall(".//item")

        for item in items[:max_notizie]:
            titolo_el = item.find("title")
            if titolo_el is not None and titolo_el.text:
                titolo_pulito = pulisci_testo(titolo_el.text, 40)
                if titolo_pulito:
                    voci_badge.append("NEWS")
                    voci_testo.append(titolo_pulito)
    except Exception as e:
        print("Errore lettura RSS:", e)

    if not voci_testo:
        voci_badge.append("AVVISO")
        voci_testo.append("Nessuna news disponibile")

    return voci_badge, voci_testo


def main():
    diesel, benzina = calcola_prezzi_mimit()
    badge_meteo, testo_meteo = leggi_meteo()
    badge_news, testo_news = leggi_notizie_rss(max_notizie=6)

    dati = {
        "diesel": diesel[:4],
        "benzina": benzina[:4],
        "badge": [badge_meteo] + badge_news,
        "voci": [testo_meteo] + testo_news,
    }

    print("Meteo:", badge_meteo, "-", testo_meteo)
    print("Voci caricate:", len(dati["voci"]))
    for idx, (b, v) in enumerate(zip(dati["badge"], dati["voci"])):
        print(f"  [{idx}] {b}: {v}")

    with open("dati.json", "w", encoding="utf-8") as f:
        json.dump(dati, f, indent=2, ensure_ascii=False)

    print("dati.json aggiornato.")


if __name__ == "__main__":
    main()
