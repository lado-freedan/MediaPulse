import uuid
from celery import shared_task
from django.core.files.base import ContentFile
from django.db import transaction
from .models import Song, ChordTimeLine, MelodyNote
from .services import analyze_audio_source


@shared_task(bind=True, max_retries=2)
def process_song_audio(self, song_id):
    try:
        song = Song.objects.get(id=song_id)
    except Song.DoesNotExist:
        return f"Song {song_id} not found."

    try:
        song.status = Song.ProcessingStatus.PROCESSING
        song.error_message = None
        song.save(update_fields=["status", "error_message", "updated_at"])

        file_path = song.audio_file.path if song.audio_file else None
        result = analyze_audio_source(file_path=file_path, source_url=song.source_url)

        with transaction.atomic():
            song.chords.all().delete()
            song.melody_notes.all().delete()

            ChordTimeLine.objects.bulk_create(
                [
                    ChordTimeLine(
                        song=song,
                        start_time=item["start_time"],
                        end_time=item["end_time"],
                        chord_name=item["chord_name"],
                        confidence=item["confidence"],
                    )
                    for item in result["chords"]
                ]
            )

            MelodyNote.objects.bulk_create(
                [
                    MelodyNote(
                        song=song,
                        start_time=item["start_time"],
                        end_time=item["end_time"],
                        midi_note=item["midi_note"],
                        note_name=item["note_name"],
                        string_number=item["string_number"],
                        fret_number=item["fret_number"],
                        confidence=item["confidence"],
                    )
                    for item in result["melody_notes"]
                ]
            )

            if not song.audio_file and result.get("downloaded_audio_bytes"):
                filename = f"{uuid.uuid4()}.mp3"
                song.audio_file.save(
                    filename,
                    ContentFile(result["downloaded_audio_bytes"]),
                    save=False,
                )

            song.duration = result["duration"]
            song.bpm = result["bpm"]
            song.musical_key = result["musical_key"]
            song.status = Song.ProcessingStatus.COMPLETED
            song.save()

        return f"Successfully analyzed song: {song.title}"

    except Exception as exc:
        song.status = Song.ProcessingStatus.FAILED
        song.error_message = str(exc)
        song.save(update_fields=["status", "error_message", "updated_at"])
        if self.request.retries < self.max_retries:
            raise self.retry(exc=exc, countdown=10)
        return f"Failed processing song {song_id}: {exc}"