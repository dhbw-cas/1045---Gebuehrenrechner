import json
from typing import Any, Dict, List, Optional, TypedDict

import altair as alt
import pandas as pd
import streamlit as st

from kosten import (
    ALLE_POSTEN,
    MONATE_PRO_SEMESTER,
    POSTEN_ANMELDEGEBÜHR,
    POSTEN_LANGZEITGEBÜHREN,
    POSTEN_STUDIENGEBÜHREN,
    POSTEN_STUDIERENDENBEITRÄGE,
    STUDIERENDENBEITRAG_PRO_SEMESTER,
    eur,
    finanzierung,
    kostenübersicht,
    semesterkosten,
    studiengebühren_nach_ects,
    studiengebühren_regelstudienzeit,
)
from pdf_bericht import erstelle_pdf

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
# Eingaben über die URL teilen
# -----------------------------
# Kürzel für die Kostenposten in der URL
POSTEN_KÜRZEL: Dict[str, str] = {
    POSTEN_STUDIENGEBÜHREN: "sg",
    POSTEN_LANGZEITGEBÜHREN: "lz",
    POSTEN_ANMELDEGEBÜHR: "an",
    POSTEN_STUDIERENDENBEITRÄGE: "sb",
}
FINANZIERUNGSARTEN = ("Prozentualer Anteil", "Fester Betrag pro Monat")


def _qp_zahl(name: str, standard: float, minimum: float, maximum: float) -> float:
    """Liest eine Zahl aus der URL; ungültige Werte ergeben den Standardwert."""
    try:
        wert = float(st.query_params[name])
    except (KeyError, ValueError):
        return standard
    return wert if minimum <= wert <= maximum else standard


def eingaben_aus_url_übernehmen(studiengänge: List[str]) -> None:
    """Belegt die Eingabefelder beim ersten Aufruf mit den Werten aus der URL."""
    if "url_übernommen" in st.session_state:
        return
    st.session_state["url_übernommen"] = True

    studiengang = st.query_params.get("studiengang")
    st.session_state["studiengang"] = (
        studiengang if studiengang in studiengänge else studiengänge[0]
    )
    st.session_state["semester"] = int(_qp_zahl("semester", 4, 4, 10))
    st.session_state["fin_art"] = (
        FINANZIERUNGSARTEN[1]
        if st.query_params.get("finanzierung") == "betrag"
        else FINANZIERUNGSARTEN[0]
    )
    # Prozent und Betrag zusätzlich unter "wert_..." merken: Streamlit löscht den
    # Wert eines Eingabefelds, sobald es (je nach Finanzierungsart) nicht angezeigt wird.
    st.session_state["wert_dp_prozent"] = int(_qp_zahl("dp_prozent", 50, 0, 100))
    st.session_state["wert_dp_betrag"] = _qp_zahl("dp_betrag", 300.0, 0, 100_000)
    if "dp_posten" in st.query_params:
        kürzel = st.query_params["dp_posten"].split(",")
        st.session_state["dp_posten"] = [
            p for p in ALLE_POSTEN if POSTEN_KÜRZEL[p] in kürzel
        ]
    else:
        st.session_state["dp_posten"] = list(ALLE_POSTEN)


def eingaben_in_url_schreiben() -> None:
    """Schreibt die aktuellen Eingaben in die URL, damit man sie teilen kann."""
    st.query_params.from_dict(
        {
            "studiengang": st.session_state["studiengang"],
            "semester": str(st.session_state["semester"]),
            "finanzierung": (
                "betrag"
                if st.session_state["fin_art"] == FINANZIERUNGSARTEN[1]
                else "prozent"
            ),
            "dp_prozent": str(st.session_state["wert_dp_prozent"]),
            "dp_betrag": f"{st.session_state['wert_dp_betrag']:g}",
            "dp_posten": ",".join(
                POSTEN_KÜRZEL[p] for p in st.session_state["dp_posten"]
            ),
        }
    )


def wert_wiederherstellen(key: str) -> None:
    """Stellt den gemerkten Wert eines zuvor ausgeblendeten Eingabefelds wieder her."""
    if key not in st.session_state:
        st.session_state[key] = st.session_state[f"wert_{key}"]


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

studiengänge: List[str] = load_studiengänge(data, gebührensatzung)
eingaben_aus_url_übernehmen(studiengänge)

# Stammdaten
with st.container(border=True):
    st.header("Studiengang")
    col_studiengang, col_semester = st.columns(2)
    with col_studiengang:
        abs_studiengang: str = st.selectbox(
            "In welchem Studiengang möchten Sie studieren?",
            studiengänge,
            key="studiengang",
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
            "Wie viele Semester werden Sie am CAS studieren?",
            min_value=4,
            max_value=10,
            key="semester",
        )

# -----------------------------
# Anrechnungen
# -----------------------------
# Noch zu zahlende Studiengebühren nach Anrechnungen (None = keine Anrechnung)
zu_zahlende_studiengebühren: Optional[float] = None
# Beschreibung der Anrechnungen für den PDF-Bericht
anrechnungen_text: List[str] = []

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
            anrechnungen_text.append(
                f"{ects_extern} extern erworbene ECTS: Gebühr um {eur(rabatt)} gesenkt"
            )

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
            anrechnungen_text.append(
                f"Bisher am CAS bezahlte Gebühren angerechnet: {eur(vorher_bezahlte_gebühren)}"
            )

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
FARBE_DP = "#257de0"
FARBE_STUDIERENDE = "#f47230"

with st.container(border=True):
    st.header("Finanzierung")
    col_art, col_posten = st.columns(2)
    with col_art:
        finanzierungsart: str = st.radio(
            "Wie beteiligt sich der Duale Partner (DP)?",
            FINANZIERUNGSARTEN,
            key="fin_art",
            horizontal=True,
        )
        if finanzierungsart == FINANZIERUNGSARTEN[0]:
            wert_wiederherstellen("dp_prozent")
            dp_prozent: int = st.slider(
                "Wie viel Prozent übernimmt der DP?",
                min_value=0,
                max_value=100,
                step=5,
                format="%d %%",
                key="dp_prozent",
            )
            st.session_state["wert_dp_prozent"] = dp_prozent
        else:
            wert_wiederherstellen("dp_betrag")
            dp_betrag: float = st.number_input(
                "Wie viel übernimmt der DP höchstens pro Monat (€)?",
                min_value=0.0,
                step=50.0,
                format="%.0f",
                key="dp_betrag",
            )
            st.session_state["wert_dp_betrag"] = dp_betrag
    with col_posten:
        dp_posten: List[str] = st.multiselect(
            "Welche Kosten übernimmt der DP?",
            ALLE_POSTEN,
            key="dp_posten",
            help="Nicht ausgewählte Kosten tragen die Studierenden vollständig.",
        )

    if finanzierungsart == FINANZIERUNGSARTEN[0]:
        fin = finanzierung(
            studiengang_data, zeilen, dp_posten, dp_prozent=dp_prozent
        )
        art_text = f"Der DP übernimmt {dp_prozent} % der gewählten Kosten."
    else:
        fin = finanzierung(
            studiengang_data, zeilen, dp_posten, dp_betrag_monatlich=dp_betrag
        )
        art_text = (
            f"Der DP übernimmt höchstens {eur(dp_betrag)} pro Monat "
            f"({eur(dp_betrag * MONATE_PRO_SEMESTER)} pro Semester) der gewählten Kosten."
        )
    posten_text = (
        "Übernommene Kosten: " + ", ".join(dp_posten)
        if dp_posten
        else "Der DP übernimmt keine Kosten."
    )

    anzahl_monate: int = anzahl_semester_cas * MONATE_PRO_SEMESTER
    summe_dp: float = sum(f.dualer_partner for f in fin)
    summe_student: float = kosten.gesamt - summe_dp
    anteil_dp: float = summe_dp / kosten.gesamt * 100 if kosten.gesamt else 0.0

    st.write(
        f"Die Gesamtkosten von {eur(kosten.gesamt)} verteilen sich auf "
        f"{anzahl_monate} Monate ({anzahl_semester_cas} Semester) – "
        f"das sind {eur(kosten.gesamt / anzahl_monate)} pro Monat."
    )

    col_student, col_dp = st.columns(2)
    col_student.metric(
        "Studierende/r – durchschnittlich",
        f"{eur(summe_student / anzahl_monate)} / Monat",
    )
    col_student.caption(f"Gesamt: {eur(summe_student)} ({100 - anteil_dp:.0f} %)")
    col_dp.metric(
        "Dualer Partner – durchschnittlich",
        f"{eur(summe_dp / anzahl_monate)} / Monat",
    )
    col_dp.caption(f"Gesamt: {eur(summe_dp)} ({anteil_dp:.0f} %)")

    # Diagramm: Aufteilung pro Semester
    st.markdown("##### Aufteilung pro Semester")
    diagramm_df = pd.DataFrame(
        [
            {
                "Semester": f.semester,
                "Wer": wer,
                "Betrag": betrag,
                "Betrag (€)": eur(betrag),
                "Reihenfolge": reihenfolge,
            }
            for f in fin
            for wer, betrag, reihenfolge in (
                ("Dualer Partner", f.dualer_partner, 0),
                ("Studierende/r", f.studierende, 1),
            )
        ]
    )
    diagramm = (
        alt.Chart(diagramm_df)
        .mark_bar(size=36)
        .encode(
            x=alt.X("Semester:O", axis=alt.Axis(labelAngle=0)),
            y=alt.Y(
                "Betrag:Q",
                title="Kosten pro Semester (€)",
                axis=alt.Axis(
                    # Tausenderpunkt statt -komma
                    labelExpr="replace(format(datum.value, ',.0f'), ',', '.')",
                    grid=True,
                    gridOpacity=0.3,
                ),
            ),
            color=alt.Color(
                "Wer:N",
                title=None,
                scale=alt.Scale(
                    domain=["Dualer Partner", "Studierende/r"],
                    range=[FARBE_DP, FARBE_STUDIERENDE],
                ),
                legend=alt.Legend(orient="top"),
            ),
            order=alt.Order("Reihenfolge:Q"),
            tooltip=[
                alt.Tooltip("Semester:O"),
                alt.Tooltip("Wer:N", title="Kostenträger"),
                alt.Tooltip("Betrag (€):N", title="Betrag"),
            ],
        )
        .properties(height=300)
    )
    st.altair_chart(diagramm, use_container_width=True)

    with st.expander("Aufteilung als Tabelle"):
        tabelle_df = pd.DataFrame(
            [
                {
                    "Semester": f.semester,
                    "Gesamt": f.gesamt,
                    "Studierende/r": f.studierende,
                    "Dualer Partner": f.dualer_partner,
                }
                for f in fin
            ]
        )
        st.dataframe(
            tabelle_df.style.format(
                eur, subset=["Gesamt", "Studierende/r", "Dualer Partner"]
            ),
            use_container_width=True,
            hide_index=True,
        )
        st.caption(
            "Die einmalige Anmeldegebühr ist dem 1. Semester zugerechnet. "
            "Beim festen Monatsbetrag verfällt, was der DP in einem Semester nicht ausschöpft."
        )

# -----------------------------
# Ergebnis teilen
# -----------------------------
eingaben_in_url_schreiben()

with st.container(border=True):
    st.header("Ergebnis teilen")
    col_pdf, col_link = st.columns(2)
    with col_pdf:
        st.download_button(
            ":material/download: Berechnung als PDF herunterladen",
            data=erstelle_pdf(
                studiengang=abs_studiengang,
                anzahl_semester=anzahl_semester_cas,
                anrechnungen=anrechnungen_text,
                zeilen=zeilen,
                kosten=kosten,
                finanzierung=fin,
                finanzierungsbeschreibung=[art_text, posten_text],
                anzahl_monate=anzahl_monate,
            ),
            file_name=f"Gebuehrenrechner_{abs_studiengang.replace(' ', '_')}.pdf",
            mime="application/pdf",
        )
    with col_link:
        st.write(
            "Die Adresse dieser Seite enthält Studiengang, Semesteranzahl und "
            "Finanzierung. Kopieren Sie sie aus der Adresszeile des Browsers, "
            "um die Berechnung zu teilen. Anrechnungen werden nicht übernommen."
        )

st.caption(
    "DISCLAIMER: Dies ist ein Prototyp und die Berechnungen sind ohne Gewähr. Für verbindliche Auskünfte wenden Sie sich bitte an das Studiengangsmanagement."
)
