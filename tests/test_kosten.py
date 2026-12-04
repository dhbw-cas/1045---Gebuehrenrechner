import pytest

from kosten import (
    HINWEIS_TEILWEISE,
    HINWEIS_VOLLSTAENDIG,
    eur,
    kostenübersicht,
    nackte_semesterkosten,
    semesterkosten,
    studiengebühren_nach_ects,
    studiengebühren_regelstudienzeit,
)

# Beispieldaten wie in studiengänge.json ("Accounting, Controlling, Taxation")
STUDIENGANG = {
    "Studiengang": "Accounting, Controlling, Taxation",
    "Fachbereich": "Wirtschaft",
    "Anmeldegebühr": 400,
    "Langzeitgebühr": 480,
    "Studiengebühren": 4750,
    "DB1": 1680,
    "DB2": 880,
    "DB3": 2240,
}


# --- eur ---------------------------------------------------------------------
@pytest.mark.parametrize(
    "betrag, nachkommastellen, erwartet",
    [
        (0, 2, "0,00 €"),
        (4750.5, 2, "4.750,50 €"),
        (1234567.891, 2, "1.234.567,89 €"),
        (64, 0, "64 €"),
        (-12.5, 2, "-12,50 €"),
    ],
)
def test_eur(betrag, nachkommastellen, erwartet):
    assert eur(betrag, nachkommastellen) == erwartet


# --- einzelnes Semester ------------------------------------------------------
def test_semester_in_regelstudienzeit_kostet_studiengebühr():
    assert nackte_semesterkosten(1, STUDIENGANG) == (4750.0, 0.0)
    assert nackte_semesterkosten(4, STUDIENGANG) == (4750.0, 0.0)


def test_semester_nach_regelstudienzeit_kostet_langzeitgebühr():
    assert nackte_semesterkosten(5, STUDIENGANG) == (0.0, 480.0)
    assert nackte_semesterkosten(10, STUDIENGANG) == (0.0, 480.0)


# --- Anrechnung externer ECTS -------------------------------------------------
def test_ohne_anrechnung_vier_semester_studiengebühren():
    assert studiengebühren_regelstudienzeit(STUDIENGANG) == 19000.0


def test_ects_anrechnung():
    # DB3 * 4 bleibt, (DB1 + DB2) * 4 wird anteilig für 90 - 45 ECTS berechnet
    assert studiengebühren_nach_ects(STUDIENGANG, 45) == pytest.approx(
        2240 * 4 + (1680 + 880) * 4 / 2
    )


def test_ects_anrechnung_alle_ects_bleibt_db3():
    assert studiengebühren_nach_ects(STUDIENGANG, 90) == pytest.approx(2240 * 4)


# --- Semestertabelle ------------------------------------------------------------
def test_semesterkosten_ohne_anrechnung():
    zeilen = semesterkosten(STUDIENGANG, 6)
    assert [z.studiengebühr for z in zeilen] == [4750] * 4 + [0, 0]
    assert [z.langzeitgebühr for z in zeilen] == [0] * 4 + [480, 480]
    assert all(z.hinweis == "" for z in zeilen)


def test_semesterkosten_mit_anrechnung_teilweise_gedeckt():
    zeilen = semesterkosten(STUDIENGANG, 4, zu_zahlende_studiengebühren=10000)
    assert [z.studiengebühr for z in zeilen] == [4750, 4750, 500, 0]
    assert [z.hinweis for z in zeilen] == [
        "",
        "",
        HINWEIS_TEILWEISE,
        HINWEIS_VOLLSTAENDIG,
    ]


def test_semesterkosten_restbetrag_genau_ein_semester():
    # Restbetrag deckt Semester 2 exakt -> voll bezahlt, kein "teilweise"
    zeilen = semesterkosten(STUDIENGANG, 4, zu_zahlende_studiengebühren=9500)
    assert [z.studiengebühr for z in zeilen] == [4750, 4750, 0, 0]
    assert [z.hinweis for z in zeilen] == [
        "",
        "",
        HINWEIS_VOLLSTAENDIG,
        HINWEIS_VOLLSTAENDIG,
    ]


def test_semesterkosten_anrechnung_höher_als_gebühren():
    zeilen = semesterkosten(STUDIENGANG, 5, zu_zahlende_studiengebühren=-500)
    assert [z.studiengebühr for z in zeilen] == [0] * 5
    # Langzeitgebühr wird nicht angerechnet, Semester 5 bekommt keinen Hinweis
    assert zeilen[4].langzeitgebühr == 480
    assert zeilen[4].hinweis == ""


# --- Gesamtkosten -------------------------------------------------------------
def test_kostenübersicht_vier_semester():
    kosten = kostenübersicht(STUDIENGANG, semesterkosten(STUDIENGANG, 4))
    assert kosten.anmeldegebühr == 400
    assert kosten.studierendenbeiträge == 4 * 64
    assert kosten.studiengebühren == 19000
    assert kosten.langzeitgebühren == 0
    assert kosten.gesamt == 19656


def test_kostenübersicht_mit_langzeitsemestern():
    kosten = kostenübersicht(STUDIENGANG, semesterkosten(STUDIENGANG, 6))
    assert kosten.gesamt == 400 + 6 * 64 + 19000 + 2 * 480
