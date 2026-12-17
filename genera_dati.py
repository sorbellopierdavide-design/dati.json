import csv
import io
import json
import urllib.request

# URL ufficiali Open Data MIMIT (Prezzi alle 8 di mattina e Anagrafica impianti)
URL_PREZZI = "https://www.mimit.gov.it/images/stories/OpenData/csv/prezzo_alle_8.csv"
URL_IMPIANTI = "https://www.mimit.gov.it/images/stories/OpenData/csv/anagrafica_impianti_attivi.csv"

COMPAGNIE = ["ENI", "IP", "Q8", "TAMOIL"]

# Valori di riserva se il download CSV non va a buon fine
DIESEL_DEFAULT = [1.789, 1.775, 1.782, 1.769]
BENZINA_DEFAULT = [1.845, 1.832, 1.839, 1.825]

# Avvisi stradali (puoi modificarli qui o aggiornarli da una fonte tua)
STRADE = ["A18", "A20", "SS113"]
DETTAGLI = [
    "Monitoraggio traffico attivo",
    "Controlla viabilita prima uscita",
    "Aggiornamento avvisi strada",
]


def scarica_testo(url: str) -> str:
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=30) as resp:
        return resp.read().decode("utf-8", errors="replace")


def calcola_prezzi_mimit():
    try:
        anagrafica_txt = scarica_testo(URL_IMPIANTI)
        prezzi_txt = scarica_testo(URL_PREZZI)

        # Mappa idImpianto -> bandiera/nome normalizzato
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
        print("Errore lettura MIMIT, uso valori di riserva:", e)
        return DIESEL_DEFAULT, BENZINA_DEFAULT


def main():
    diesel, benzina = calcola_prezzi_mimit()

    dati = {
        "diesel": diesel[:4],
        "benzina": benzina[:4],
        "strade": STRADE[:3],
        "dettagli": DETTAGLI[:3],
    }

    with open("dati.json", "w", encoding="utf-8") as f:
        json.dump(dati, f, indent=2, ensure_ascii=False)

    print("dati.json aggiornato con successo.")


if __name__ == "__main__":
    main()
