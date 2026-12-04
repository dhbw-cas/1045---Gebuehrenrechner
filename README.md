# Gebührenrechner DHBW CAS

Streamlit-App zur Berechnung der Studiengebühren am DHBW CAS inkl. Anrechnungen
und Aufteilung der Kosten zwischen Studierenden und Dualem Partner.

## Aufbau

- `streamlit_app.py` – Oberfläche
- `kosten.py` – Rechenlogik (ohne Streamlit, getestet)
- `pdf_bericht.py` – PDF-Zusammenfassung zum Herunterladen
- `studiengänge.json` – Gebührensatzungen und Studiengänge
- `tests/` – Tests für die Rechenlogik

## URL-Parameter

Studiengang, Semesteranzahl und Finanzierung stehen in der Adresse und können
geteilt werden, z. B.
`?studiengang=Wirtschaftsinformatik&semester=6&finanzierung=betrag&dp_betrag=500&dp_posten=sg,an`

- `finanzierung`: `prozent` oder `betrag`
- `dp_prozent`: 0–100, `dp_betrag`: Euro pro Monat
- `dp_posten`: vom DP übernommene Kosten – `sg` Studiengebühren, `lz` Langzeitgebühren,
  `an` Anmeldegebühr, `sb` Studierendenbeiträge

## Lokal starten

```bash
uv run streamlit run streamlit_app.py
```

## Tests ausführen

```bash
uv run --with pytest pytest
```

## Deployment

Die App läuft auf Sliplane und wird aus dem `Dockerfile` gebaut. Jeder Push auf
`master` löst ein neues Deployment aus.
