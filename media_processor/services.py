import os
import tempfile
import numpy as np
import librosa
import yt_dlp


PITCH_CLASSES = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]

MAJOR_PROFILE = np.array([6.35, 2.23, 3.84, 2.33, 4.38, 4.09, 2.52, 5.19, 2.39, 3.66, 2.29, 2.88])
MINOR_PROFILE = np.array([6.33, 2.68, 3.52, 5.38, 2.60, 3.53, 2.54, 4.75, 3.98, 2.69, 3.34, 3.17])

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

    return templates

CHORD_TEMPLATES = _build_chord_templates()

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
                "preferredcodec": "wav",
                "preferredquality": "192",
            }
        ],
    }
    with yt_dlp.YoutubeDL(ydl_opts) as ydl:
        ydl.download([url])

    wav_path = os.path.join(output_dir, "downloaded_audio.wav")
    if not os.path.exists(wav_path):
        raise FileNotFoundError("Failed to extract audio file from the provided URL.")
    return wav_path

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

def extract_chords_timeline(y, sr, beat_frames, duration):
    chroma = librosa.feature.chroma_cqt(y=y, sr=sr)

    if len(beat_frames) < 2:
        beat_frames = np.arange(0, chroma.shape[1], max(1, int(sr / 512)))

    beat_chroma = librosa.util.sync(chroma, beat_frames, aggregate=np.median)
    beat_times = librosa.frames_to_time(beat_frames, sr=sr)

    raw_segments = []
    num_segments = min(beat_chroma.shape[1], len(beat_times) - 1)

    for idx in range(num_segments):
        vec = beat_chroma[:, idx]
        norm = np.linalg.norm(vec)
        if norm == 0:
            chord_name = "N"
            confidence = 0.0
        else:
            vec_norm = vec / norm
            best_chord = "N"
            best_sim = -1.0
            for name, template in CHORD_TEMPLATES.items():
                sim = float(np.dot(vec_norm, template))
                if sim > best_sim:
                    best_sim = sim
                    best_chord = name
            chord_name = best_chord
            confidence = round(max(0.0, min(1.0, best_sim)), 2)

        start_t = round(float(beat_times[idx]), 2)
        end_t = round(float(beat_times[idx + 1]), 2)

        if end_t > start_t:
            raw_segments.append(
                {
                    "start_time": start_t,
                    "end_time": end_t,
                    "chord_name": chord_name,
                    "confidence": confidence,
                }
            )

    merged_chords = []
    for seg in raw_segments:
        if merged_chords and merged_chords[-1]["chord_name"] == seg["chord_name"]:
            prev = merged_chords[-1]
            prev["end_time"] = seg["end_time"]
            prev["confidence"] = round((prev["confidence"] + seg["confidence"]) / 2, 2)
        else:
            merged_chords.append(seg)

    if merged_chords and duration > merged_chords[-1]["end_time"]:
        merged_chords[-1]["end_time"] = round(float(duration), 2)

    return merged_chords

def analyze_audio_source(file_path=None, source_url=None):
    with tempfile.TemporaryDirectory() as temp_dir:
        target_path = file_path
        if not target_path and source_url:
            target_path = download_audio_from_url(source_url, temp_dir)

        if not target_path or not os.path.exists(target_path):
            raise ValueError("No valid audio file or souce URL provided for analysis.")

        y, sr = librosa.load(target_path, sr=22050, mono=True)
        duration = round(float(librosa.get_duration(y=y, sr=sr)), 2)

        tempo, beat_frames = librosa.beat.beat_track(y=y, sr=sr)
        bpm_val = float(tempo[0]) if isinstance(tempo, (np.ndarray, list)) else float(tempo)
        bpm = round(bpm_val, 1)

        chroma_full = librosa.feature.chroma_cqt(y=y, sr=sr)
        chroma_mean = np.mean(chroma_full, axis=1)
        musical_key = detect_musical_key(chroma_mean)

        chords = extract_chords_timeline(y, sr, beat_frames, duration)

        return {
            "duration": duration,
            "bpm": bpm,
            "musical_key": musical_key,
            "chords": chords,
        }