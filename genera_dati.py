import json
import re
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from zoneinfo import ZoneInfo
import urllib.request

GIARRE_LAT = 37.7235
GIARRE_LON = 15.1886
TZ_ROMA = ZoneInfo("Europe/Rome")


def fetch_text(url: str, timeout: int = 15) -> str:
    req = urllib.request.Request(
        url,
        headers={"User-Agent": "Mozilla/5.0 (ESP32-Dashboard/1.0)"}
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read().decode("utf-8", errors="replace")


def pulisci_testo(testo: str, max_len: int = 110) -> str:
    testo = " ".join((testo or "").split())
    testo = re.sub(r",(?=\S)", ", ", testo)
    if len(testo) <= max_len:
        return testo
    tagliato = testo[:max_len].rsplit(" ", 1)[0].strip()
    return (tagliato or testo[:max_len].strip()) + "..."


def descrizione_meteo(code) -> str:
    mapping = {
        0: "Sereno",
        1: "Preval. sereno",
        2: "Parz. nuvoloso",
        3: "Nuvoloso",
        45: "Nebbia",
        48: "Nebbia",
        51: "Pioviggine",
        53: "Pioviggine",
        55: "Pioviggine",
        61: "Pioggia debole",
        63: "Pioggia",
        65: "Pioggia forte",
        71: "Neve debole",
        73: "Neve",
        75: "Neve forte",
        80: "Rovesci",
        81: "Rovesci",
        82: "Rovesci forti",
        95: "Temporale",
    }
    return mapping.get(code, f"Meteo ({code})")


def get_voce_meteo_giarre() -> str:
    url = (
        f"https://api.open-meteo.com/v1/forecast"
        f"?latitude={GIARRE_LAT}&longitude={GIARRE_LON}"
        f"&current=temperature_2m,weather_code,wind_speed_10m"
        f"&timezone=Europe%2FRome"
    )
    data = json.loads(fetch_text(url))
    current = data.get("current", {})
    temp = current.get("temperature_2m")
    vento = current.get("wind_speed_10m")
    desc = descrizione_meteo(current.get("weather_code"))
    return pulisci_testo(f"Giarre: {desc}, {temp} C, vento {vento} km/h", max_len=110)


def get_notizie_ansa(limit: int = 5, max_len: int = 110) -> list[str]:
    xml_raw = fetch_text("https://www.ansa.it/sito/ansait_rss.xml")
    root = ET.fromstring(xml_raw)
    notizie = []
    for item in root.findall(".//item"):
        title_el = item.find("title")
        if title_el is not None and title_el.text:
            notizie.append(pulisci_testo(title_el.text, max_len=max_len))
        if len(notizie) >= limit:
            break
    return notizie


def main() -> None:
    ora_locale = datetime.now(timezone.utc).astimezone(TZ_ROMA)

    # Valori di default carburanti (sostituisci con i dati MIMIT se gia li estrai)
    diesel = [1.789, 1.775, 1.782, 1.769]
    benzina = [1.845, 1.832, 1.839, 1.825]

    badges = ["METEO"]
    voci = [get_voce_meteo_giarre()]

    for news in get_notizie_ansa(limit=5, max_len=110):
        badges.append("NEWS")
        voci.append(news)

    payload = {
        "aggiornato_alle": ora_locale.strftime("%Y-%m-%d %H:%M"),
        "diesel": diesel,
        "benzina": benzina,
        "badge": badges,
        "voci": voci,
    }

    with open("dati.json", "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=2)


if __name__ == "__main__":
    main()
