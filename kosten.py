"""
Rechenlogik des Gebührenrechners – ohne Streamlit, damit sie testbar ist.
"""

from dataclasses import dataclass
from typing import List, Mapping, Optional, Tuple

# Verfasste Studierendenschafts- und Studierendenwerksbeiträge pro Semester
STUDIERENDENBEITRAG_PRO_SEMESTER: float = 64.0
# Regelstudienzeit in Semestern; ab dem Semester danach fällt die Langzeitgebühr an
REGELSTUDIENZEIT: int = 4
MONATE_PRO_SEMESTER: int = 6
# Umfang des Studiums in ECTS, die über Studiengebühren abgerechnet werden
ECTS_GESAMT: int = 90

HINWEIS_TEILWEISE = "durch Anrechnungen (teilweise) gedeckt"
HINWEIS_VOLLSTAENDIG = "durch Anrechnungen vollständig gedeckt"


def eur(betrag: float, nachkommastellen: int = 2) -> str:
    """
    Formatiert einen Betrag im deutschen Format, z. B. 4750.5 -> "4.750,50 €".
    """
    text = f"{betrag:,.{nachkommastellen}f}"
    # Tausender- und Dezimaltrennzeichen tauschen (englisch -> deutsch)
    text = text.replace(",", "_").replace(".", ",").replace("_", ".")
    return f"{text} €"


def nackte_semesterkosten(semester: int, studiengang: Mapping) -> Tuple[float, float]:
    """
    Kosten für ein einzelnes Semester ohne Anrechnungen.

    Bis zur Regelstudienzeit fallen die Studiengebühren an, danach nur noch
    die Langzeitgebühr.

    return: (Studiengebühr, Langzeitgebühr)
    """
    if semester <= REGELSTUDIENZEIT:
        return float(studiengang["Studiengebühren"]), 0.0
    return 0.0, float(studiengang["Langzeitgebühr"])


def studiengebühren_regelstudienzeit(studiengang: Mapping) -> float:
    """Studiengebühren für die gesamte Regelstudienzeit ohne Anrechnungen."""
    return float(studiengang.get("Studiengebühren", 0.0)) * REGELSTUDIENZEIT


def studiengebühren_nach_ects(studiengang: Mapping, ects_extern: int) -> float:
    """
    Studiengebühren für die Regelstudienzeit, wenn extern erworbene ECTS
    angerechnet werden.

    Der Anteil DB3 bleibt immer bestehen, die Anteile DB1 und DB2 werden
    anteilig für die angerechneten ECTS erlassen.
    """
    db1 = float(studiengang.get("DB1", 0.0))
    db2 = float(studiengang.get("DB2", 0.0))
    db3 = float(studiengang.get("DB3", 0.0))
    anteil_restlich = (ECTS_GESAMT - ects_extern) / ECTS_GESAMT
    return db3 * REGELSTUDIENZEIT + (db1 + db2) * REGELSTUDIENZEIT * anteil_restlich


@dataclass
class Semesterzeile:
    semester: int
    studiengebühr: float
    langzeitgebühr: float
    hinweis: str = ""


def semesterkosten(
    studiengang: Mapping,
    anzahl_semester: int,
    zu_zahlende_studiengebühren: Optional[float] = None,
) -> List[Semesterzeile]:
    """
    Kosten pro Semester.

    zu_zahlende_studiengebühren: Gesamtbetrag an Studiengebühren, der nach
        Anrechnungen noch zu zahlen ist. None bedeutet: keine Anrechnung.
        Die Semester werden der Reihe nach voll berechnet, bis der Betrag
        aufgebraucht ist; die übrigen Semester sind durch Anrechnungen gedeckt.
    """
    zeilen: List[Semesterzeile] = []
    rest = zu_zahlende_studiengebühren

    for semester in range(1, anzahl_semester + 1):
        studiengebühr, langzeitgebühr = nackte_semesterkosten(semester, studiengang)
        hinweis = ""

        if rest is not None and studiengebühr > 0:
            if rest >= studiengebühr:
                rest -= studiengebühr
            elif rest > 0:
                studiengebühr = rest
                rest = 0.0
                hinweis = HINWEIS_TEILWEISE
            else:
                studiengebühr = 0.0
                hinweis = HINWEIS_VOLLSTAENDIG

        zeilen.append(Semesterzeile(semester, studiengebühr, langzeitgebühr, hinweis))

    return zeilen


@dataclass
class Kostenübersicht:
    anmeldegebühr: float
    studierendenbeiträge: float
    studiengebühren: float
    langzeitgebühren: float

    @property
    def gesamt(self) -> float:
        return (
            self.anmeldegebühr
            + self.studierendenbeiträge
            + self.studiengebühren
            + self.langzeitgebühren
        )


def kostenübersicht(
    studiengang: Mapping, zeilen: List[Semesterzeile]
) -> Kostenübersicht:
    """Fasst die Kosten aller Semester inkl. einmaliger Gebühren zusammen."""
    return Kostenübersicht(
        anmeldegebühr=float(studiengang.get("Anmeldegebühr", 0.0)),
        studierendenbeiträge=len(zeilen) * STUDIERENDENBEITRAG_PRO_SEMESTER,
        studiengebühren=sum(z.studiengebühr for z in zeilen),
        langzeitgebühren=sum(z.langzeitgebühr for z in zeilen),
    )
