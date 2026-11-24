import os
import uuid
from django.db import models
from django.conf import settings


def song_audio_path(instance, filename):
    ext = filename.split(".")[-1]
    filename = f"{uuid.uuid4().hex}.{ext}"
    return os.path.join("songs", filename)

class Song(models.Model):
    class ProcessingStatus(models.TextChoices):
        PENDING = "PENDING", "Pending"
        PROCESSING = "PROCESSING", "Processing"
        COMPLETED = "COMPLETED", "Completed"
        FAILED = "FAILED", "Failed"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="songs"
    )
    title = models.CharField(max_length=255)
    artist = models.CharField(max_length=255, blank=True, null=True)
    audio_file = models.FileField(upload_to=song_audio_path, blank=True, null=True)
    source_url = models.URLField(max_length=500, blank=True, null=True)

    duration = models.FloatField(blank=True, null=True, help_text="Duration in seconds")
    bpm = models.FloatField(blank=True, null=True)
    musical_key = models.CharField(max_length=20, blank=True, null=True)

    status = models.CharField(
        max_length=20,
        choices=ProcessingStatus.choices,
        default=ProcessingStatus.PENDING,
    )
    error_message = models.TextField(blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.title} ({self.status})"

class ChordTimeLine(models.Model):
    song = models.ForeignKey(
        Song,
        on_delete=models.CASCADE,
        related_name="chords",
    )
    start_time = models.FloatField(help_text="Start time in seconds")
    end_time = models.FloatField(help_text="End time in seconds")
    chord_name = models.CharField(max_length=30)
    confidence = models.FloatField(blank=True, null=True)

    class Meta:
        ordering = ["start_time"]
        indexes = [
            models.Index(fields=["song", "start_time"]),
        ]

    def __str__(self):
        return f"{self.song.title} | {self.start_time}s - {self.end_time}s : {self.chord_name}"

class MelodyNote(models.Model):
    song = models.ForeignKey(
        Song,
        on_delete=models.CASCADE,
        related_name="melody_notes",
    )
    start_time = models.FloatField()
    end_time = models.FloatField()
    midi_note = models.PositiveSmallIntegerField()
    note_name = models.CharField(max_length=10)
    string_number = models.PositiveSmallIntegerField(null=True, blank=True)
    fret_number = models.PositiveSmallIntegerField(null=True, blank=True)
    confidence = models.FloatField(null=True, blank=True)

    class Meta:
        ordering = ["start_time"]
        indexes = [
            models.Index(fields=["song", "start_time"]),
        ]

    def str(self):
        return f"{self.song.title} - {self.note_name} ({self.start_time}s)"