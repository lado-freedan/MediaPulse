import time
from celery import shared_task
from django.db import transaction
from .models import Song, ChordTimeLine


@shared_task(bind=True, max_retries=3)
def process_song_audio(self, song_id):
    try:
        song = Song.objects.get(id=song_id)
    except Song.DoesNotExist:
        return f"Song {song_id} not found."

    try:
        song.status = Song.ProcessingStatus.PROCESSING
        song.error_message = None
        song.save(update_fields=["status", "error_message", "updated_at"])

        time.sleep(5)

        sample_chords = [
            {"start_time": 0.0, "end_time": 4.0, "chord_name": "Am", "confidence": 0.94},
            {"start_time": 4.0, "end_time": 8.0, "chord_name": "F", "confidence": 0.91},
            {"start_time": 8.0, "end_time": 12.0, "chord_name": "C", "confidence": 0.96},
            {"start_time": 12.0, "end_time": 16.0, "chord_name": "G", "confidence": 0.93},
        ]

        with transaction.atomic():
            song.chords.all().delete()

            chord_objects = [
                ChordTimeLine(
                    song=song,
                    start_time=item["start_time"],
                    end_time=item["end_time"],
                    chord_name=item["chord_name"],
                    confidence=item["confidence"],
                )
                for item in sample_chords
            ]
            ChordTimeLine.objects.bulk_create(chord_objects)

            song.duration = 16.0
            song.bpm = 120.0
            song.musical_key = "Am"
            song.status = Song.ProcessingStatus.COMPLETED
            song.save()

        return f"Successfully processed song: {song.title}"

    except Exception as exc:
        song.status = Song.ProcessingStatus.FAILED
        song.error_message = str(exc)
        song.save(update_fields=["status", "error_message", "updated_at"])
        raise self.retry(exc=exc, countdown=10)