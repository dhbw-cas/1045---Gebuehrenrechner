"""
Erstellt eine PDF-Zusammenfassung der Berechnung zum Herunterladen.
"""

from datetime import date
from typing import List, Sequence

from fpdf import FPDF

from kosten import Finanzierungszeile, Kostenübersicht, Semesterzeile, eur

DISCLAIMER = (
    "Dies ist ein Prototyp und die Berechnungen sind ohne Gewähr. Für verbindliche "
    "Auskünfte wenden Sie sich bitte an das Studiengangsmanagement."
)


def _text(text: str) -> str:
    # Die PDF-Standardschriften kennen nur Latin-1 (kein "€", keine Gedankenstriche)
    for zeichen, ersatz in (("€", "EUR"), ("–", "-"), ("—", "-"), ("„", '"'), ("“", '"')):
        text = text.replace(zeichen, ersatz)
    return text.encode("latin-1", "replace").decode("latin-1")


def _eur(betrag: float) -> str:
    return _text(eur(betrag))


def erstelle_pdf(
    studiengang: str,
    anzahl_semester: int,
    anrechnungen: Sequence[str],
    zeilen: List[Semesterzeile],
    kosten: Kostenübersicht,
    finanzierung: List[Finanzierungszeile],
    finanzierungsbeschreibung: Sequence[str],
    anzahl_monate: int,
) -> bytes:
    pdf = FPDF(format="A4")
    pdf.set_auto_page_break(auto=True, margin=15)
    pdf.add_page()
    breite = pdf.epw  # nutzbare Seitenbreite

    def überschrift(text: str) -> None:
        pdf.ln(4)
        pdf.set_font("Helvetica", "B", 13)
        pdf.cell(breite, 8, _text(text), new_x="LMARGIN", new_y="NEXT")
        pdf.set_font("Helvetica", size=10)

    def zeile(text: str) -> None:
        pdf.multi_cell(breite, 5.5, _text(text), new_x="LMARGIN", new_y="NEXT")

    def tabelle(kopf: Sequence[str], daten: Sequence[Sequence[str]]) -> None:
        spalte = breite / len(kopf)
        pdf.set_font("Helvetica", "B", 10)
        for i, titel in enumerate(kopf):
            pdf.cell(spalte, 7, _text(titel), border="B", align="L" if i == 0 else "R")
        pdf.ln()
        pdf.set_font("Helvetica", size=10)
        for reihe in daten:
            for i, wert in enumerate(reihe):
                pdf.cell(spalte, 6, _text(wert), align="L" if i == 0 else "R")
            pdf.ln()

    # Kopf
    pdf.set_font("Helvetica", "B", 18)
    pdf.cell(breite, 10, "Gebührenrechner DHBW CAS", new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", size=10)
    zeile(f"Berechnung vom {date.today():%d.%m.%Y}")

    überschrift("Studiengang")
    zeile(f"Studiengang: {studiengang}")
    zeile(f"Studiendauer: {anzahl_semester} Semester ({anzahl_monate} Monate)")

    überschrift("Anrechnungen")
    for text in anrechnungen or ["Keine Anrechnungen"]:
        zeile(text)

    überschrift("Kosten pro Semester")
    tabelle(
        ["Semester", "Studiengebühren", "Langzeitgebühren"],
        [
            [str(z.semester), _eur(z.studiengebühr), _eur(z.langzeitgebühr)]
            for z in zeilen
        ],
    )
    pdf.ln(2)
    zeile(f"Einmalige Anmeldegebühr: {_eur(kosten.anmeldegebühr)}")
    zeile(f"Studierendenschafts- und Studierendenwerksbeiträge: {_eur(kosten.studierendenbeiträge)}")
    pdf.set_font("Helvetica", "B", 11)
    zeile(f"Gesamtkosten: {_eur(kosten.gesamt)}")
    pdf.set_font("Helvetica", size=10)

    überschrift("Finanzierung")
    for text in finanzierungsbeschreibung:
        zeile(text)
    pdf.ln(2)
    tabelle(
        ["Semester", "Gesamt", "Studierende/r", "Dualer Partner"],
        [
            [str(f.semester), _eur(f.gesamt), _eur(f.studierende), _eur(f.dualer_partner)]
            for f in finanzierung
        ],
    )
    summe_student = sum(f.studierende for f in finanzierung)
    summe_dp = sum(f.dualer_partner for f in finanzierung)
    pdf.set_font("Helvetica", "B", 10)
    tabelle(
        ["", "", "", ""],
        [
            ["Summe", _eur(kosten.gesamt), _eur(summe_student), _eur(summe_dp)],
            [
                "pro Monat",
                _eur(kosten.gesamt / anzahl_monate),
                _eur(summe_student / anzahl_monate),
                _eur(summe_dp / anzahl_monate),
            ],
        ],
    )

    pdf.ln(6)
    pdf.set_font("Helvetica", "I", 8)
    zeile(DISCLAIMER)

    return bytes(pdf.output())
