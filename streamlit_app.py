import json
from typing import Any, Dict, List, Optional, TypedDict

import pandas as pd
import streamlit as st

from kosten import (
    MONATE_PRO_SEMESTER,
    STUDIERENDENBEITRAG_PRO_SEMESTER,
    eur,
    kostenübersicht,
    semesterkosten,
    studiengebühren_nach_ects,
    studiengebühren_regelstudienzeit,
)

st.set_page_config(
    page_title="Gebührenrechner DHBW CAS",
    page_icon=":material/payments:",
    layout="wide",
    initial_sidebar_state="collapsed",
)


# -----------------------------
# Typen
# -----------------------------
class StudiengangEintrag(TypedDict, total=False):
    Studiengang: str
    Fachbereich: str

    # Gebühren-/Kostenfelder (je nach JSON ggf. optional)
    Studiengebühren: float
    Anmeldegebühr: float
    Langzeitgebühr: float

    DB1: float
    DB2: float
    DB3: float


DataType = Dict[str, List[StudiengangEintrag]]  # gebührensatzung -> liste von einträgen


# -----------------------------
# Daten laden
# -----------------------------
@st.cache_data
def load_data() -> DataType:
    """Lädt die JSON-Datei mit allen Gebührensatzungen und Studiengängen."""
    with open("studiengänge.json", "r", encoding="utf-8") as file:
        data: DataType = json.load(file)
    return data


@st.cache_data
def load_studiengänge(data: DataType, gebührensatzung: str) -> List[str]:
    """Alphabetisch sortierte Studiengänge einer Gebührensatzung."""
    return sorted(
        eintrag["Studiengang"]
        for eintrag in data[gebührensatzung]
        if "Studiengang" in eintrag
    )


@st.cache_data
def load_gebührensatzung(data: DataType) -> List[str]:
    """Namen aller Gebührensatzungen."""
    return list(data.keys())


data: DataType = load_data()

# -----------------------------
# App
# -----------------------------
st.markdown("# :material/payments: Gebührenrechner")
with st.sidebar:
    modus = st.selectbox(
        "Modus",
        ("extern", "intern"),
        index=0,
    )
    gebührensatzung: str = st.selectbox(
        "Welche Gebührensatzung soll verwendet werden?",
        load_gebührensatzung(data),
        index=2,
        disabled=True,
    )

# Stammdaten
with st.container(border=True):
    st.header("Studiengang")
    col_studiengang, col_semester = st.columns(2)
    with col_studiengang:
        abs_studiengang: str = st.selectbox(
            "In welchem Studiengang möchten Sie studieren?",
            load_studiengänge(data, gebührensatzung),
            index=0,
        )

    studiengang_data: Optional[StudiengangEintrag] = next(
        (
            eintrag
            for eintrag in data[gebührensatzung]
            if eintrag.get("Studiengang") == abs_studiengang
        ),
        None,
    )

    if studiengang_data is None:
        st.error("Für den ausgewählten Studiengang wurden keine Stammdaten gefunden.")
        st.stop()

    fachbereich: Optional[str] = studiengang_data.get("Fachbereich")

    with col_semester:
        anzahl_semester_cas: int = st.number_input(
            f"Anzahl durchlaufener Semester am CAS im Studiengang {abs_studiengang}",
            min_value=4,
            max_value=10,
            value=4,
        )

# -----------------------------
# Anrechnungen
# -----------------------------
# Noch zu zahlende Studiengebühren nach Anrechnungen (None = keine Anrechnung)
zu_zahlende_studiengebühren: Optional[float] = None

with st.container(border=True):
    st.header("Anrechnungen")
    st.subheader("Anrechnung externer Leistungen")
    if fachbereich in {"Sozialwesen", "Gesundheit"}:
        st.write(
            "Bei Studiengängen im Fachbereich Sozialwesen/Gesundheit können keine Gebühren von externen Leistungen erstattet werden."
        )
    else:
        st.write("Wurden ECTS außerhalb des DHBW CAS erworben?")
        externe_leistungen: str = st.radio(
            "Wurden an einer anderen Hochschule Semester studiert oder Leistungen erbracht, die angerechnet werden können?",
            ("Ja", "Nein"),
            index=1,
        )
        if externe_leistungen == "Ja":
            ects_extern: int = st.number_input(
                "Wie viele extern erworbene ECTS sollen angerechnet werden?",
                min_value=15,
                max_value=90,
                step=1,
            )
            zu_zahlende_studiengebühren = studiengebühren_nach_ects(
                studiengang_data, ects_extern
            )
            rabatt = (
                studiengebühren_regelstudienzeit(studiengang_data)
                - zu_zahlende_studiengebühren
            )
            st.write(f"Für die externen ECTS wird die Gebühr um {eur(rabatt)} gesenkt.")

    st.subheader("Anrechnung von Zeit am CAS")
    cas_leistungen: str = st.radio(
        "Wurde vorher schon etwas am CAS erbracht, was angerechnet werden kann (z. B. Semester in anderen Studiengängen oder Zertifikate)?",
        ("Ja", "Nein"),
        index=1,
    )

    if cas_leistungen == "Ja":
        st.write("#### Anrechnung von Gebühren, die bisher am CAS bezahlt wurden")
        st.write(
            "Wenn Sie Module oder Zertifikate am CAS absolviert haben, die in Ihrem aktuellen Studiengang angerechnet werden können, geben Sie bitte die bisher bezahlten Gebühren an."
        )
        vorher_bezahlte_gebühren: float = st.number_input(
            "Gebühren für anrechenbare Leistungen",
            value=0.0,
            min_value=0.0,
            step=1.0,
        )

        if vorher_bezahlte_gebühren > 0:
            st.write(
                f"Die bisher bezahlten Gebühren von {eur(vorher_bezahlte_gebühren)} werden angerechnet."
            )
            if zu_zahlende_studiengebühren is None:
                zu_zahlende_studiengebühren = studiengebühren_regelstudienzeit(
                    studiengang_data
                )
            zu_zahlende_studiengebühren -= vorher_bezahlte_gebühren

# -----------------------------
# Kosten
# -----------------------------
zeilen = semesterkosten(studiengang_data, anzahl_semester_cas, zu_zahlende_studiengebühren)
kosten = kostenübersicht(studiengang_data, zeilen)

with st.container(border=True):
    st.header("Kosten")
    st.write(
        "Aktuell werden nur die reinen Studiengebühren berechnet, keine weiteren Kosten (z. B. Modulgebühren)."
    )
    st.markdown(f"##### Gesamtzeit: {anzahl_semester_cas} Semester")

    semester_rows: List[Dict[str, Any]] = []
    for zeile in zeilen:
        row: Dict[str, Any] = {
            "Semester": zeile.semester,
            "Semestergebühren (€)": zeile.studiengebühr,
            "Langzeitkosten (€)": zeile.langzeitgebühr,
        }
        if modus == "intern":
            row["Hinweis"] = zeile.hinweis
        semester_rows.append(row)

    semester_df = pd.DataFrame(semester_rows)
    # Beträge im deutschen Format anzeigen ("Hinweis" gibt es nur im internen Modus)
    st.dataframe(
        semester_df.style.format(
            eur, subset=["Semestergebühren (€)", "Langzeitkosten (€)"]
        ),
        use_container_width=True,
        hide_index=True,
    )

    with st.container(border=True):
        st.write(f"➕ Einmalige Anmeldegebühr: {eur(kosten.anmeldegebühr)}")
        st.write(
            f"➕ Verfasste Studierendenschafts- und Studierendenwerksbeiträge "
            f"({eur(STUDIERENDENBEITRAG_PRO_SEMESTER, 0)} pro Semester): "
            f"{eur(kosten.studierendenbeiträge)}"
        )
        st.write("")
        st.markdown(f"##### 🟰 Gesamtkosten: {eur(kosten.gesamt)}")

# -----------------------------
# Finanzierung
# -----------------------------
with st.container(border=True):
    st.header("Finanzierung")
    anteil_dp_prozent: int = st.slider(
        "Wie viel Prozent der Kosten übernimmt der Duale Partner (DP)?",
        min_value=0,
        max_value=100,
        value=50,
        step=5,
        format="%d %%",
    )
    anteil_student_prozent: int = 100 - anteil_dp_prozent

    anzahl_monate: int = anzahl_semester_cas * MONATE_PRO_SEMESTER
    kosten_monatlich: float = kosten.gesamt / anzahl_monate
    kosten_monatlich_dp: float = kosten_monatlich * anteil_dp_prozent / 100
    kosten_monatlich_student: float = kosten_monatlich * anteil_student_prozent / 100

    st.write(
        f"Die Gesamtkosten von {eur(kosten.gesamt)} verteilen sich auf "
        f"{anzahl_monate} Monate ({anzahl_semester_cas} Semester) – "
        f"das sind {eur(kosten_monatlich)} pro Monat."
    )

    col_student, col_dp = st.columns(2)
    col_student.metric(
        f"Studierende/r ({anteil_student_prozent} %)",
        f"{eur(kosten_monatlich_student)} / Monat",
    )
    col_student.caption(f"Gesamt: {eur(kosten.gesamt * anteil_student_prozent / 100)}")
    col_dp.metric(
        f"Dualer Partner ({anteil_dp_prozent} %)",
        f"{eur(kosten_monatlich_dp)} / Monat",
    )
    col_dp.caption(f"Gesamt: {eur(kosten.gesamt * anteil_dp_prozent / 100)}")

st.caption(
    "DISCLAIMER: Dies ist ein Prototyp und die Berechnungen sind ohne Gewähr. Für verbindliche Auskünfte wenden Sie sich bitte an das Studiengangsmanagement."
)
