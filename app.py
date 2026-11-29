from datetime import datetime
import json
from pathlib import Path
import re
import uuid
import streamlit as st

st.set_page_config(page_title="Sprachnotizen", page_icon="🎙️", layout="centered")

BASE_STORAGE_DIR = Path("saved_voice_notes")
INDEX_FILE = BASE_STORAGE_DIR / "notes.json"
DEFAULT_FOLDER = "Sprachnotizen"


def sanitize_folder(folder_name: str) -> str:
    if not isinstance(folder_name, str) or not folder_name.strip():
        return DEFAULT_FOLDER
    parts = []
    for raw_part in folder_name.replace("\\", "/").split("/"):
        cleaned = re.sub(r"[^a-zA-Z0-9äöüÄÖÜß _-]", "", raw_part).strip()
        if cleaned and cleaned not in {".", ".."}:
            parts.append(cleaned)
    return "/".join(parts) if parts else DEFAULT_FOLDER


def ensure_dir(path: Path) -> bool:
    try:
        path.mkdir(parents=True, exist_ok=True)
        return True
    except OSError as exc:
        st.error(f"Speicherverzeichnis '{path}' konnte nicht angelegt werden: {exc}")
        return False


def init_storage() -> bool:
    if not ensure_dir(BASE_STORAGE_DIR):
        return False
    try:
        if not INDEX_FILE.exists():
            INDEX_FILE.write_text("[]", encoding="utf-8")
        return True
    except OSError as exc:
        st.error(f"Indexdatei konnte nicht initialisiert werden: {exc}")
        return False


def load_notes() -> list[dict]:
    if not init_storage():
        return []
    try:
        data = json.loads(INDEX_FILE.read_text(encoding="utf-8"))
        return data if isinstance(data, list) else []
    except Exception:
        return []


def save_notes(notes: list[dict]) -> bool:
    if not init_storage():
        return False
    try:
        INDEX_FILE.write_text(json.dumps(notes, ensure_ascii=False, indent=2), encoding="utf-8")
        return True
    except OSError as exc:
        st.error(f"Notizen konnten nicht gespeichert werden: {exc}")
        return False


def format_display_date(iso_str: str) -> str:
    try:
        dt = datetime.fromisoformat(iso_str)
        return dt.strftime("%d.%m.%Y – %H:%M Uhr")
    except Exception:
        return iso_str or "Unbekanntes Datum"


def build_export_filename(note: dict) -> str:
    folder_slug = re.sub(r"[^a-zA-Z0-9_-]+", "_", note.get("target_folder", DEFAULT_FOLDER)).strip("_") or DEFAULT_FOLDER
    title_slug = re.sub(r"[^a-zA-Z0-9äöüÄÖÜß_-]+", "_", note.get("title", "Notiz")).strip("_") or "Notiz"
    ext = Path(note.get("filename", "audio.wav")).suffix or ".wav"
    date_part = note.get("date", datetime.now().strftime("%Y-%m-%d"))
    return f"{folder_slug}_{date_part}_{title_slug}{ext}"


if not init_storage():
    st.stop()

if "view" not in st.session_state:
    st.session_state.view = "record"

if "target_folder" not in st.session_state:
    st.session_state.target_folder = DEFAULT_FOLDER

st.title("🎙️ Sprachnotizen")

# Navigation oben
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

# --- ANSICHT 1: AUFNAHME, SPEICHERORT & SPEICHERN ---
if st.session_state.view == "record":
    st.subheader("Neue Spracheingabe")

    with st.expander("📁 Speicherort festlegen", expanded=True):
        folder_input = st.text_input(
            "Zielordner / Bereich definieren",
            value=st.session_state.target_folder,
            placeholder="z. B. Sprachnotizen oder Sprachnotizen/Ideen",
        )
        normalized_folder = sanitize_folder(folder_input)
        st.session_state.target_folder = normalized_folder
        st.caption(f"Aktiver Speicherort: `{normalized_folder}`")

    default_title = f"Notiz vom {datetime.now().strftime('%d.%m.%Y')}"
    title = st.text_input("Bezeichnung", value=default_title, placeholder="z. B. Einkauf oder Idee")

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
            folder_path = BASE_STORAGE_DIR / st.session_state.target_folder
            if ensure_dir(folder_path):
                note_id = uuid.uuid4().hex[:8]
                ext = Path(audio_file.name).suffix.lower() if getattr(audio_file, "name", None) else ".wav"
                if ext not in {".wav", ".mp3", ".m4a", ".ogg", ".webm"}:
                    ext = ".wav"

                stored_rel_filename = f"{st.session_state.target_folder}/{note_id}{ext}"
                audio_path = BASE_STORAGE_DIR / stored_rel_filename

                try:
                    audio_path.write_bytes(audio_file.getvalue())
                except OSError as exc:
                    st.error(f"Audiodatei konnte nicht geschrieben werden: {exc}")
                    st.stop()

                created_iso = f"{date_input.isoformat()}T{time_str}:00"
                notes = load_notes()
                notes.insert(
                    0,
                    {
                        "id": note_id,
                        "title": clean_title,
                        "date": date_input.isoformat(),
                        "created_at": created_iso,
                        "target_folder": st.session_state.target_folder,
                        "filename": stored_rel_filename,
                    },
                )
                if save_notes(notes):
                    st.success(f"„{clean_title}“ unter `{st.session_state.target_folder}` gespeichert.")

# --- ANSICHT 2: ÜBERSICHT & EXPORT IN DIE DATEIEN-APP ---
else:
    st.subheader("Gespeicherte Spracheingaben")
    notes = load_notes()

    if not notes:
        st.info("Es sind noch keine Spracheingaben gespeichert.")
    else:
        available_folders = ["Alle"] + sorted({n.get("target_folder", DEFAULT_FOLDER) for n in notes})
        selected_folder = st.selectbox("Nach Speicherort filtern", options=available_folders)
        search = st.text_input("Suche nach Bezeichnung oder Datum", placeholder="z. B. 29.11.2026 oder Idee")

        filtered = [
            n
            for n in notes
            if (selected_folder == "Alle" or n.get("target_folder", DEFAULT_FOLDER) == selected_folder)
            and (
                not search.strip()
                or search.strip().lower() in n.get("title", "").lower()
                or search.strip().lower() in format_display_date(n.get("created_at", "")).lower()
                or search.strip().lower() in n.get("date", "").lower()
                or search.strip().lower() in n.get("target_folder", "").lower()
            )
        ]

        if not filtered:
            st.warning("Keine passenden Einträge gefunden.")

        for note in filtered:
            rel_name = note.get("filename", "")
            audio_path = BASE_STORAGE_DIR / rel_name if rel_name else None
            display_date = format_display_date(note.get("created_at", note.get("date", "")))
            folder_label = note.get("target_folder", DEFAULT_FOLDER)

            with st.container(border=True):
                st.markdown(f"**{note.get('title', 'Ohne Titel')}**")
                st.caption(f"📅 {display_date}  |  📁 `{folder_label}`")

                if audio_path and audio_path.exists():
                    audio_bytes = audio_path.read_bytes()
                    st.audio(audio_bytes)

                    col_dl, col_del = st.columns(2)
                    with col_dl:
                        st.download_button(
                            label="📥 In Dateien sichern",
                            data=audio_bytes,
                            file_name=build_export_filename(note),
                            use_container_width=True,
                            key=f"dl_{note['id']}",
                        )
                    with col_del:
                        if st.button("🗑️ Löschen", use_container_width=True, key=f"del_{note['id']}"):
                            try:
                                audio_path.unlink(missing_ok=True)
                            except OSError:
                                pass
                            updated = [n for n in notes if n.get("id") != note.get("id")]
                            save_notes(updated)
                            st.rerun()
                else:
                    st.error("Audiodatei nicht gefunden.")
