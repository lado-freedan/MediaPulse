import os
import re
import tempfile
import numpy as np
import librosa
import yt_dlp


HOP = 512  # hop_length مشترک برای chroma و beat_track و تبدیل فریم به زمان

PITCH_CLASSES = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]

STANDARD_GUITAR_TUNING = {
    1: 64,  # E4
    2: 59,  # B3
    3: 55,  # G3
    4: 50,  # D3
    5: 45,  # A2
    6: 40,  # E2
}

MAJOR_PROFILE = np.array([6.35, 2.23, 3.48, 2.33, 4.38, 4.09, 2.52, 5.19, 2.39, 3.66, 2.29, 2.88])
MINOR_PROFILE = np.array([6.33, 2.68, 3.52, 5.38, 2.60, 3.53, 2.54, 4.75, 3.98, 2.69, 3.34, 3.17])

_CHORD_RE = re.compile(r"^([A-G]#?)(.*)$")


def transpose_chord_or_key(symbol, semitones):
    """ریشه را جدا می‌کند و پسوند (m, 5, ...) را سالم نگه می‌دارد."""
    if not symbol or symbol == "N" or semitones == 0:
        return symbol

    match = _CHORD_RE.match(symbol)
    if not match:
        return symbol

    root, suffix = match.groups()
    if root not in PITCH_CLASSES:
        return symbol

    new_root = PITCH_CLASSES[(PITCH_CLASSES.index(root) + semitones) % 12]
    return f"{new_root}{suffix}"


def map_midi_to_guitar_tab(midi_note):
    best_string = None
    best_fret = None
    min_fret = 99

    for string_num, open_midi in STANDARD_GUITAR_TUNING.items():
        fret = midi_note - open_midi
        if 0 <= fret <= 22 and fret < min_fret:
            min_fret = fret
            best_string = string_num
            best_fret = fret

    return best_string, best_fret


def _build_chord_templates():
    templates = {}
    for i, root in enumerate(PITCH_CLASSES):
        major_vec = np.zeros(12)
        major_vec[i] = 1.0
        major_vec[(i + 4) % 12] = 0.8
        major_vec[(i + 7) % 12] = 0.8
        templates[root] = major_vec / np.linalg.norm(major_vec)

        minor_vec = np.zeros(12)
        minor_vec[i] = 1.0
        minor_vec[(i + 3) % 12] = 0.8
        minor_vec[(i + 7) % 12] = 0.8
        templates[f"{root}m"] = minor_vec / np.linalg.norm(minor_vec)

        # power chord: ریشه + پنجم، بدون سوم (برای گیتار دیستورشن)
        power_vec = np.zeros(12)
        power_vec[i] = 1.0
        power_vec[(i + 7) % 12] = 0.8
        templates[f"{root}5"] = power_vec / np.linalg.norm(power_vec)

    return templates


CHORD_TEMPLATES = _build_chord_templates()
POWER_CHORD_PENALTY = 0.95


def download_audio_from_url(url, output_dir):
    output_template = os.path.join(output_dir, "downloaded_audio.%(ext)s")
    ydl_opts = {
        "format": "bestaudio/best",
        "outtmpl": output_template,
        "noplaylist": True,
        "quiet": True,
        "no_warnings": True,
        "postprocessors": [
            {
                "key": "FFmpegExtractAudio",
                "preferredcodec": "mp3",
                "preferredquality": "192",
            }
        ],
    }
    with yt_dlp.YoutubeDL(ydl_opts) as ydl:
        ydl.download([url])

    mp3_path = os.path.join(output_dir, "downloaded_audio.mp3")
    if not os.path.exists(mp3_path):
        raise FileNotFoundError("Failed to extract audio file from the provided URL.")
    return mp3_path


def detect_musical_key(chroma_mean):
    best_score = -1.0
    best_key = "C"

    for i, root in enumerate(PITCH_CLASSES):
        maj_rotated = np.roll(MAJOR_PROFILE, i)
        maj_corr = np.corrcoef(chroma_mean, maj_rotated)[0, 1]
        if maj_corr > best_score:
            best_score = maj_corr
            best_key = root

        min_rotated = np.roll(MINOR_PROFILE, i)
        min_corr = np.corrcoef(chroma_mean, min_rotated)[0, 1]
        if min_corr > best_score:
            best_score = min_corr
            best_key = f"{root}m"

    return best_key


def extract_chords_timeline(chroma, beat_frames, sr, duration):
    """
    chroma: خروجی chroma_cqt با hop_length=HOP (قبلاً با tuning جبران‌شده)
    هر ستون بعد از sync(pad=False) دقیقاً بازهٔ [beat[i], beat[i+1]) است.
    """
    n_frames = chroma.shape[1]
    beat_frames = np.asarray(beat_frames)
    beat_frames = beat_frames[beat_frames < n_frames]

    if len(beat_frames) < 2:
        beat_frames = np.arange(0, n_frames, max(1, int(sr / HOP)))
        if len(beat_frames) < 2:
            return []

    beat_chroma = librosa.util.sync(chroma, beat_frames, aggregate=np.median, pad=False)
    beat_times = librosa.frames_to_time(beat_frames, sr=sr, hop_length=HOP)
    n_beats = beat_chroma.shape[1]

    names = list(CHORD_TEMPLATES)
    templates = np.stack([CHORD_TEMPLATES[n] for n in names])  # (chords, 12)

    norms = np.linalg.norm(beat_chroma, axis=0, keepdims=True)
    X = beat_chroma / (norms + 1e-9)
    sim = templates @ X  # (chords, beats) شباهت کسینوسی

    for i, n in enumerate(names):
        if n.endswith("5"):
            sim[i] *= POWER_CHORD_PENALTY

    # شباهت -> احتمال، سپس Viterbi با تمایل به ماندن روی همان آکورد
    prob = np.exp(sim * 8.0)
    prob /= prob.sum(axis=0, keepdims=True)
    transition = librosa.sequence.transition_loop(len(names), 0.85)
    path = librosa.sequence.viterbi_discriminative(prob, transition)

    segments = []
    for i in range(n_beats):
        chord = names[int(path[i])]
        start = float(beat_times[i])
        end = float(beat_times[i + 1])
        conf = float(max(0.0, min(1.0, sim[int(path[i]), i])))

        if segments and segments[-1]["chord_name"] == chord:
            segments[-1]["end_time"] = end
            segments[-1]["_confs"].append(conf)
        else:
            segments.append(
                {
                    "start_time": start,
                    "end_time": end,
                    "chord_name": chord,
                    "_confs": [conf],
                }
            )

    result = []
    for seg in segments:
        confs = seg.pop("_confs")
        seg["start_time"] = round(seg["start_time"], 2)
        seg["end_time"] = round(seg["end_time"], 2)
        seg["confidence"] = round(float(np.mean(confs)), 2)
        result.append(seg)

    if result:
        result[0]["start_time"] = 0.0
        result[-1]["end_time"] = round(float(duration), 2)

    return result


def extract_melody_notes(y, sr):
    y_harmonic = librosa.effects.harmonic(y, margin=3.0)

    f0, voiced_flag, voiced_probs = librosa.pyin(
        y_harmonic,
        fmin=librosa.note_to_hz("E2"),
        fmax=librosa.note_to_hz("E6"),
        sr=sr,
        hop_length=1024,
    )
    times = librosa.times_like(f0, sr=sr, hop_length=1024)

    raw_notes = []
    for i in range(len(f0) - 1):
        if np.isnan(f0[i]) or voiced_probs[i] < 0.35:
            continue

        midi_val = int(round(librosa.hz_to_midi(f0[i])))
        note_str = librosa.midi_to_note(midi_val, unicode=False)
        string_num, fret_num = map_midi_to_guitar_tab(midi_val)

        raw_notes.append(
            {
                "start_time": round(float(times[i]), 2),
                "end_time": round(float(times[i + 1]), 2),
                "midi_note": midi_val,
                "note_name": note_str,
                "string_number": string_num,
                "fret_number": fret_num,
                "confidence": round(float(voiced_probs[i]), 2),
            }
        )

    merged_notes = []
    for note in raw_notes:
        if (
            merged_notes
            and merged_notes[-1]["midi_note"] == note["midi_note"]
            and note["start_time"] - merged_notes[-1]["end_time"] <= 0.10
        ):
            prev = merged_notes[-1]
            prev["end_time"] = note["end_time"]
            prev["confidence"] = round((prev["confidence"] + note["confidence"]) / 2, 2)
        else:
            merged_notes.append(note)

    clean_notes = [n for n in merged_notes if (n["end_time"] - n["start_time"]) >= 0.08]
    return clean_notes


def _normalize_bpm(bpm, low=80.0, high=160.0):
    """فقط برای نمایش: نصف/دو برابر شدن رایج beat_track را به بازهٔ معمول می‌آورد."""
    if bpm <= 0:
        return bpm
    while bpm < low:
        bpm *= 2
    while bpm > high:
        bpm /= 2
    return bpm


def analyze_audio_source(file_path=None, source_url=None):
    with tempfile.TemporaryDirectory() as temp_dir:
        target_path = file_path
        downloaded_bytes = None

        if not target_path and source_url:
            target_path = download_audio_from_url(source_url, temp_dir)
            with open(target_path, "rb") as f:
                downloaded_bytes = f.read()

        if not target_path or not os.path.exists(target_path):
            raise ValueError("No valid audio file or source URL provided for analysis.")

        y, sr = librosa.load(target_path, sr=22050, mono=True)
        duration = round(float(librosa.get_duration(y=y, sr=sr)), 2)

        tempo, beat_frames = librosa.beat.beat_track(
            y=y, sr=sr, hop_length=HOP, start_bpm=120
        )
        bpm_val = float(np.atleast_1d(tempo)[0])
        bpm = round(_normalize_bpm(bpm_val), 1)

        # تخمین تیونینگ (کسری از نیم‌پرده) و chroma یک‌بار محاسبه‌شده برای کلید و آکورد
        tuning = float(librosa.estimate_tuning(y=y, sr=sr))
        y_harm = librosa.effects.harmonic(y, margin=4.0)
        chroma = librosa.feature.chroma_cqt(y=y_harm, sr=sr, hop_length=HOP, tuning=tuning)

        chroma_mean = np.mean(chroma, axis=1)
        musical_key = detect_musical_key(chroma_mean)

        chords = extract_chords_timeline(chroma, beat_frames, sr, duration)
        melody_notes = extract_melody_notes(y, sr)

        return {
            "duration": duration,
            "bpm": bpm,
            "musical_key": musical_key,
            "chords": chords,
            "melody_notes": melody_notes,
            "downloaded_audio_bytes": downloaded_bytes,
        }