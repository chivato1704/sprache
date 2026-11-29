from datetime import datetime
import json
from pathlib import Path
import uuid
import streamlit as st

st.set_page_config(page_title="Sprachnotizen", page_icon="🎙️", layout="centered")

STORAGE_DIR = Path("saved_voice_notes")
INDEX_FILE = STORAGE_DIR / "notes.json"


def init_storage() -> None:
    STORAGE_DIR.mkdir(parents=True, exist_ok=True)
    if not INDEX_FILE.exists():
        INDEX_FILE.write_text("[]", encoding="utf-8")


def load_notes() -> list[dict]:
    init_storage()
    try:
        data = json.loads(INDEX_FILE.read_text(encoding="utf-8"))
        return data if isinstance(data, list) else []
    except Exception:
        return []


def save_notes(notes: list[dict]) -> None:
    init_storage()
    INDEX_FILE.write_text(json.dumps(notes, ensure_ascii=False, indent=2), encoding="utf-8")


def format_display_date(iso_str: str) -> str:
    try:
        dt = datetime.fromisoformat(iso_str)
        return dt.strftime("%d.%m.%Y – %H:%M Uhr")
    except Exception:
        return iso_str


init_storage()

if "view" not in st.session_state:
    st.session_state.view = "record"  # "record" oder "overview"

st.title("🎙️ Sprachnotizen")

# Navigation oben (Aufnahme vs. Übersicht)
col_nav1, col_nav2 = st.columns(2)
with col_nav1:
    if st.button("🎤 Aufnahme", use_container_width=True):
        st.session_state.view = "record"
        st.rerun()
with col_nav2:
    notes_count = len(load_notes())
    if st.button(f"📋 Übersicht ({notes_count})", use_container_width=True):
        st.session_state.view = "overview"
        st.rerun()

st.divider()

# --- ANSICHT 1: AUFNAHME & SPEICHERN ---
if st.session_state.view == "record":
    st.subheader("Neue Spracheingabe")

    default_title = f"Notiz vom {datetime.now().strftime('%d.%m.%Y')}"
    title = st.text_input("Bezeichnung", value=default_title, placeholder="z. B. Idee für heute Abend")

    date_input = st.date_input("Datum", value=datetime.now().date())
    time_str = datetime.now().strftime("%H:%M")

    audio_file = st.audio_input("Spracheingabe aufnehmen")

    if audio_file is not None:
        st.caption("Vorschau:")
        st.audio(audio_file)

    save_clicked = st.button("💾 Speichern", type="primary", use_container_width=True)

    if save_clicked:
        clean_title = title.strip() or f"Sprachnotiz {datetime.now().strftime('%d.%m.%Y %H:%M')}"
        if audio_file is None:
            st.warning("Bitte zuerst eine Spracheingabe aufnehmen.")
        else:
            note_id = uuid.uuid4().hex[:8]
            ext = Path(audio_file.name).suffix.lower() if getattr(audio_file, "name", None) else ".wav"
            if ext not in {".wav", ".mp3", ".m4a", ".ogg", ".webm"}:
                ext = ".wav"

            audio_filename = f"{note_id}{ext}"
            audio_path = STORAGE_DIR / audio_filename
            audio_path.write_bytes(audio_file.getvalue())

            created_iso = f"{date_input.isoformat()}T{time_str}:00"
            notes = load_notes()
            notes.insert(
                0,
                {
                    "id": note_id,
                    "title": clean_title,
                    "date": date_input.isoformat(),
                    "created_at": created_iso,
                    "filename": audio_filename,
                },
            )
            save_notes(notes)
            st.success(f"„{clean_title}“ wurde gespeichert.")

# --- ANSICHT 2: ÜBERSICHT ---
else:
    st.subheader("Gespeicherte Spracheingaben")
    notes = load_notes()

    if not notes:
        st.info("Es sind noch keine Spracheingaben gespeichert.")
    else:
        search = st.text_input("Suche nach Bezeichnung oder Datum", placeholder="z. B. 29.11.2026 oder Idee")
        filtered = [
            n
            for n in notes
            if not search.strip()
            or search.strip().lower() in n.get("title", "").lower()
            or search.strip().lower() in format_display_date(n.get("created_at", "")).lower()
            or search.strip().lower() in n.get("date", "").lower()
        ]

        if not filtered:
            st.warning("Keine passenden Einträge gefunden.")

        for note in filtered:
            audio_path = STORAGE_DIR / note["filename"]
            display_date = format_display_date(note.get("created_at", note.get("date", "")))

            with st.container(border=True):
                st.markdown(f"**{note['title']}**")
                st.caption(f"📅 {display_date}")

                if audio_path.exists():
                    st.audio(str(audio_path))
                else:
                    st.error("Audiodatei nicht gefunden.")

                if st.button("🗑️ Löschen", key=f"del_{note['id']}"):
                    if audio_path.exists():
                        audio_path.unlink()
                    updated = [n for n in notes if n["id"] != note["id"]]
                    save_notes(updated)
                    st.rerun()
