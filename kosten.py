"""
Rechenlogik des Gebührenrechners – ohne Streamlit, damit sie testbar ist.
"""

from dataclasses import dataclass
from typing import Iterable, List, Mapping, Optional, Tuple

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


# -----------------------------
# Finanzierung durch den Dualen Partner (DP)
# -----------------------------
POSTEN_STUDIENGEBÜHREN = "Studiengebühren"
POSTEN_LANGZEITGEBÜHREN = "Langzeitgebühren"
POSTEN_ANMELDEGEBÜHR = "Anmeldegebühr"
POSTEN_STUDIERENDENBEITRÄGE = "Studierendenbeiträge"
ALLE_POSTEN: Tuple[str, ...] = (
    POSTEN_STUDIENGEBÜHREN,
    POSTEN_LANGZEITGEBÜHREN,
    POSTEN_ANMELDEGEBÜHR,
    POSTEN_STUDIERENDENBEITRÄGE,
)


@dataclass
class Finanzierungszeile:
    semester: int
    gesamt: float
    dualer_partner: float

    @property
    def studierende(self) -> float:
        return self.gesamt - self.dualer_partner


def finanzierung(
    studiengang: Mapping,
    zeilen: List[Semesterzeile],
    dp_posten: Iterable[str] = ALLE_POSTEN,
    dp_prozent: Optional[float] = None,
    dp_betrag_monatlich: Optional[float] = None,
) -> List[Finanzierungszeile]:
    """
    Teilt die Kosten jedes Semesters zwischen Studierenden und DP auf.

    dp_posten: Kostenposten, an denen sich der DP beteiligt (siehe ALLE_POSTEN).
        Die übrigen Posten tragen die Studierenden vollständig.
    dp_prozent: Der DP übernimmt diesen Anteil (0–100) der gewählten Posten.
    dp_betrag_monatlich: Der DP übernimmt höchstens diesen Betrag pro Monat,
        also höchstens 6 Monatsbeträge pro Semester. Was in einem Semester
        nicht gebraucht wird, verfällt.
    Genau einer der beiden Werte dp_prozent / dp_betrag_monatlich ist anzugeben.
    Die einmalige Anmeldegebühr wird dem 1. Semester zugerechnet.
    """
    if (dp_prozent is None) == (dp_betrag_monatlich is None):
        raise ValueError("Genau eines von dp_prozent und dp_betrag_monatlich angeben.")

    posten = set(dp_posten)
    anmeldegebühr = float(studiengang.get("Anmeldegebühr", 0.0))
    ergebnis: List[Finanzierungszeile] = []

    for zeile in zeilen:
        beträge = {
            POSTEN_STUDIENGEBÜHREN: zeile.studiengebühr,
            POSTEN_LANGZEITGEBÜHREN: zeile.langzeitgebühr,
            POSTEN_ANMELDEGEBÜHR: anmeldegebühr if zeile.semester == 1 else 0.0,
            POSTEN_STUDIERENDENBEITRÄGE: STUDIERENDENBEITRAG_PRO_SEMESTER,
        }
        gesamt = sum(beträge.values())
        übernehmbar = sum(b for p, b in beträge.items() if p in posten)

        if dp_prozent is not None:
            dp = übernehmbar * dp_prozent / 100
        else:
            dp = min(übernehmbar, dp_betrag_monatlich * MONATE_PRO_SEMESTER)

        ergebnis.append(Finanzierungszeile(zeile.semester, gesamt, dp))

    return ergebnis
