# Korrigierter Streamlit Code
import json
from multiprocessing import Manager
from typing import Any, Dict, List, TypedDict, Mapping

import pandas as pd
import streamlit as st

from kosten import eur, nackte_semesterkosten

st.set_page_config(
    page_title="Gebührenrechner DHBW CAS",
    page_icon=":material/payments:",
    layout="wide",
    initial_sidebar_state="collapsed",
)

## Gebührensatzung ausblenden für externe Nutzung
## Wording anpassen
## ERLEDIGT - Langzeitgebühren in Spalte 2 einrechnen
## ERLEDIGT - Alphabetische Sortierung der Studiengänge
## ERLEDIGT für intern: Kommentarspalte mit Infos einbauen, zb. bei Nacherhebung bei kürzerem Studium.


# -----------------------------
# Typen
# -----------------------------
class StudiengangEintrag(TypedDict, total=False):
    Studiengang: str
    Fachbereich: str

    # Gebühren-/Kostenfelder (je nach JSON ggf. optional)
    Studiengebühren: float
    Anmeldegebühr: float

    DB1: float
    DB2: float
    DB3: float


DataType = Dict[str, List[StudiengangEintrag]]  # gebührensatzung -> liste von einträgen


# -----------------------------
# Load data
# -----------------------------
@st.cache_data
def load_data() -> DataType:
    """
    lädt die JSON-Datei
    """
    with open("studiengänge.json", "r", encoding="utf-8") as file:
        data: DataType = json.load(file)
    return data


@st.cache_data
def load_studiengänge(data: DataType, gebührensatzung: str) -> List[str]:
    """
    Lädt die Studiengänge aus der JSON-Datei und gibt sie als Liste zurück.
    Vorher muss load_data() aufgerufen werden, um die Daten zu laden, damit diese Funktion darauf zugreifen kann.
    """
    return sorted(
        eintrag["Studiengang"]
        for eintrag in data[gebührensatzung]
        if "Studiengang" in eintrag
    )


@st.cache_data
def load_gebührensatzung(data: DataType) -> List[str]:
    """
    Lädt die Gebührensatzung aus der JSON-Datei und gibt sie als Liste zurück.
    Vorher muss load_data() aufgerufen werden, um die Daten zu laden, damit diese Funktion darauf zugreifen kann.
    """
    return list(data.keys())
# -----------------------------
# wichtige Parameter und Flags
# -----------------------------
data: DataType = load_data()
flag_rabatt: bool = False  # Flag, ob Rabatt durch externe ECTS gewährt wurde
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

    # Studiengang-Daten gleich abspeichern
    studiengang_data: StudiengangEintrag | None = next(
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

    # Initialwert
    geschätzte_gesamtgebühr: float = (
        float(studiengang_data.get("Studiengebühren", 0.0)) * 4
    )

    fachbereich: str | None = studiengang_data.get("Fachbereich")

    with col_semester:
        # Wie viele Semester werden am CAS studiert?
        anzahl_semester_cas: int = st.number_input(
            f"Anzahl durchlaufener Semester am CAS im Studiengang {abs_studiengang}",
            min_value=4,
            max_value=10,
            value=4,
        )

with st.container(border=True):
    st.header("Anrechnungen")
    st.subheader("Anrechnung externer Leistungen")
    if fachbereich in {"Sozialwesen", "Gesundheit"}:
        st.write(
            "Bei Studiengängen im Fachbereich Sozialwesen/Gesundheit können keine Gebühren von externen Leistungen erstattet werden."
        )
    else:
        st.write("Wurden ECTS außerhalb des DHBW CAS erworben?")
        v1: str = st.radio(
            "Wurden an einer anderen Hochschule Semester studiert oder Leistungen erbracht, die angerechnet werden können?",
            ("Ja", "Nein"),
            index=1,
        )
        if v1 == "Ja":
            ects_extern: int = st.number_input(
                "Wie viele extern erworbene ECTS sollen angerechnet werden?",
                min_value=15,
                max_value=90,
                step=1,
            )

            db3: float = float(studiengang_data.get("DB3", 0.0))
            db1: float = float(studiengang_data.get("DB1", 0.0))
            db2: float = float(studiengang_data.get("DB2", 0.0))
            studiengebuehren: float = float(
                studiengang_data.get("Studiengebühren", 0.0)
            )

            geschätzte_gesamtgebühr = db3 * 4 + (
                (((db1 + db2) * 4) / 90.0) * (90 - ects_extern)
            )
            rabatt: float = studiengebuehren * 4 - geschätzte_gesamtgebühr

            if ects_extern > 0:
                st.write(
                    f"Für die externen ECTS wird die Gebühr um {eur(rabatt)} gesenkt."
                )
                flag_rabatt = True
            else:
                st.write("Es werden keine Gebühren reduziert.")
                rabatt = 0.0

    st.subheader("Anrechnung von Zeit am CAS")
    v2: str = st.radio(
        "Wurde vorher schon etwas am CAS erbracht, was angerechnet werden kann (z. B. Semester in anderen Studiengängen oder Zertifikate)?",
        ("Ja", "Nein"),
        index=1,
    )

    if v2 == "Ja":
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
            geschätzte_gesamtgebühr -= vorher_bezahlte_gebühren
            flag_rabatt = True

with st.container(border=True):
    st.header("Kosten")
    st.write(
        'Aktuell werden nur die reinen Studiengebühren berechnet, keine weiteren Kosten (z. B. Modulgebühren).'
    )

    gesamtzeit: int = anzahl_semester_cas  # braucht es evtl. nicht
    st.markdown(f"##### Gesamtzeit: {anzahl_semester_cas} Semester")
    
    # Anmeldegebühr
    anmeldegebühr: float = float(studiengang_data.get("Anmeldegebühr", 0.0))
    
    # Verfasste Studierendenschafts- und Studierendenwerksbeiträge pro Semester
    STUDIERENDENBEITRAG_PRO_SEMESTER: float = 64.0
    GESAMTKOSTEN: float = (
        anmeldegebühr + anzahl_semester_cas * STUDIERENDENBEITRAG_PRO_SEMESTER
    )
    
    #-----------------------------
    #  Semestertabelle erzeugen
    # -----------------------------
    semester_rows: List[Dict[str, Any]] = []
    semester: int = 0
    langzeitkosten_gesamt: float = 0.0
    
    for _ in range(anzahl_semester_cas):
        semester += 1
        hinweis: str = ""
    
        basiskosten_semester, langzeitkosten_semester = nackte_semesterkosten(
            semester,
            studiengang_data,
        )
        basiskosten_semester = float(basiskosten_semester)
        langzeitkosten_semester = float(langzeitkosten_semester)
    
        if flag_rabatt:
            if geschätzte_gesamtgebühr > 0:
                if geschätzte_gesamtgebühr > basiskosten_semester:
                    geschätzte_gesamtgebühr -= basiskosten_semester
                else:
                    hinweis = "durch Anrechnungen (teilweise) gedeckt"
                    basiskosten_semester = float(geschätzte_gesamtgebühr)
                    geschätzte_gesamtgebühr = 0.0
            else:
                hinweis = "durch Anrechnungen vollständig gedeckt"
                basiskosten_semester = 0.0
        # Reihe basteln, die hinzugefügt wird       
        row = {
            "Semester": semester,
            "Semestergebühren (€)": basiskosten_semester,
            "Langzeitkosten (€)": langzeitkosten_semester,
        }
        if modus == "intern":
            row["Hinweis"] = hinweis
        
        semester_rows.append(row)
    
        langzeitkosten_gesamt += langzeitkosten_semester
        GESAMTKOSTEN += basiskosten_semester + langzeitkosten_semester
    
    
    semester_df: pd.DataFrame = pd.DataFrame(semester_rows)
    
    # Beträge im deutschen Format anzeigen
    betragsspalten: List[str] = ["Semestergebühren (€)", "Langzeitkosten (€)"]
    semester_styler = semester_df.style.format(
        lambda betrag: eur(betrag), subset=betragsspalten
    )
    # Tabelle anzeigen ("Hinweis"-Spalte gibt es nur im internen Modus)
    st.dataframe(
        semester_styler,
        use_container_width=True,
        hide_index=True,
    )
    
    # -----------------------------
    # Container für Gesamtkosten
    # -----------------------------
    
    container_gesamtkosten = st.container(border=True)
    container_gesamtkosten.write(f"➕ Einmalige Anmeldegebühr: {eur(anmeldegebühr)}")
    container_gesamtkosten.write(
        f"➕ Verfasste Studierendenschafts- und Studierendenwerksbeiträge ({eur(STUDIERENDENBEITRAG_PRO_SEMESTER, 0)} pro Semester): {eur(anzahl_semester_cas * STUDIERENDENBEITRAG_PRO_SEMESTER)}"
    )
    container_gesamtkosten.write("")
    container_gesamtkosten.markdown(f"##### 🟰 Gesamtkosten: {eur(GESAMTKOSTEN)}")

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

    anzahl_monate: int = anzahl_semester_cas * 6  # ein Semester = 6 Monate
    kosten_monatlich: float = GESAMTKOSTEN / anzahl_monate if anzahl_monate else 0.0
    kosten_monatlich_dp: float = kosten_monatlich * anteil_dp_prozent / 100
    kosten_monatlich_student: float = kosten_monatlich * anteil_student_prozent / 100

    st.write(
        f"Die Gesamtkosten von {eur(GESAMTKOSTEN)} verteilen sich auf "
        f"{anzahl_monate} Monate ({anzahl_semester_cas} Semester) – "
        f"das sind {eur(kosten_monatlich)} pro Monat."
    )

    col_student, col_dp = st.columns(2)
    col_student.metric(
        f"Studierende/r ({anteil_student_prozent} %)",
        f"{eur(kosten_monatlich_student)} / Monat",
    )
    col_student.caption(
        f"Gesamt: {eur(GESAMTKOSTEN * anteil_student_prozent / 100)}"
    )
    col_dp.metric(
        f"Dualer Partner ({anteil_dp_prozent} %)",
        f"{eur(kosten_monatlich_dp)} / Monat",
    )
    col_dp.caption(f"Gesamt: {eur(GESAMTKOSTEN * anteil_dp_prozent / 100)}")

st.caption(
    "DISCLAIMER: Dies ist ein Prototyp und die Berechnungen sind ohne Gewähr. Für verbindliche Auskünfte wenden Sie sich bitte an das Studiengangsmanagement."
)
