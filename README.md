# Gebührenrechner DHBW CAS

Streamlit-App zur Berechnung der Studiengebühren am DHBW CAS inkl. Anrechnungen
und Aufteilung der Kosten zwischen Studierenden und Dualem Partner.

## Aufbau

- `streamlit_app.py` – Oberfläche
- `kosten.py` – Rechenlogik (ohne Streamlit, getestet)
- `studiengänge.json` – Gebührensatzungen und Studiengänge
- `tests/` – Tests für die Rechenlogik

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
