import librosa
from rest_framework import serializers
from urllib.parse import urlparse
from .models import Song, ChordTimeLine, MelodyNote
from .services import transpose_chord_or_key, map_midi_to_guitar_tab



class ChordTimelineSerializer(serializers.ModelSerializer):
    chord_name = serializers.SerializerMethodField()

    class Meta:
        model = ChordTimeLine
        fields = ("id", "start_time", "end_time", "chord_name", "confidence")

    def get_chord_name(self, obj):
        transpose = self.context.get("transpose", 0)
        return transpose_chord_or_key(obj.chord_name, transpose)

class MelodyNoteSerializer(serializers.ModelSerializer):
    midi_note = serializers.SerializerMethodField()
    note_name = serializers.SerializerMethodField()
    string_number = serializers.SerializerMethodField()
    fret_number = serializers.SerializerMethodField()

    class Meta:
        model = MelodyNote
        fields = [
            "id",
            "start_time",
            "end_time",
            "midi_note",
            "note_name",
            "string_number",
            "fret_number",
            "confidence",
        ]

    def get_midi_note(self, obj):
        transpose = self.context.get("transpose", 0)
        return obj.midi_note + transpose

    def get_note_name(self, obj):
        transpose = self.context.get("transpose", 0)
        if transpose == 0:
            return obj.note_name
        return librosa.midi_to_note(obj.midi_note + transpose, unicode=False)

    def get_string_number(self, obj):
        transpose = self.context.get("transpose", 0)
        if transpose == 0:
            return obj.string_number
        string_num, _ = map_midi_to_guitar_tab(obj.midi_note + transpose)
        return string_num

    def get_fret_number(self, obj):
        transpose = self.context.get("transpose", 0)
        if transpose == 0:
            return obj.fret_number
        _, fret_num = map_midi_to_guitar_tab(obj.midi_note + transpose)
        return fret_num

class SongListSerializer(serializers.ModelSerializer):
    class Meta:
        model = Song
        fields = (
            "id",
            "title",
            "artist",
            "duration",
            "bpm",
            "musical_key",
            "status",
            "created_at",
        )

class SongDetailSerializer(serializers.ModelSerializer):
    chords = ChordTimelineSerializer(many=True, read_only=True)
    melody_notes = serializers.SerializerMethodField()
    musical_key = serializers.SerializerMethodField()

    class Meta:
        model = Song
        fields = (
            "id",
            "user",
            "title",
            "artist",
            "audio_file",
            "source_url",
            "duration",
            "bpm",
            "musical_key",
            "status",
            "error_message",
            "chords",
            "melody_notes",
            "created_at",
            "updated_at",
        )
        read_only_fields = (
            "id",
            "user",
            "duration",
            "bpm",
            "musical_key",
            "status",
            "error_message",
            "created_at",
            "updated_at",
        )

    ALLOWED_YOUTUBE_HOSTS = {
        "youtube.com", "www.youtube.com", "m.youtube.com",
        "music.youtube.com", "youtu.be",
    }

    def validate_source_url(self, value):
        if value:
            parsed = urlparse(value)
            host = (parsed.hostname or "").lower()
            if parsed.scheme not in ("http", "https") or host not in self.ALLOWED_YOUTUBE_HOSTS:
                raise serializers.ValidationError("Only YouTube links are supported.")
            return value

    def validate(self, attrs):
        if self.instance is None:
            audio_file = attrs.get("audio_file")
            source_url = attrs.get("source_url")
            if not audio_file and not source_url:
                raise serializers.ValidationError(
                    "Either 'audio_file' or 'source_url' must be provided."
                )
        return attrs

    def get_musical_key(self, obj):
        transpose = self.context.get("transpose", 0)
        return transpose_chord_or_key(obj.musical_key, transpose)

    def get_melody_notes(self, obj):
        request = self.context.get("request")
        if request and request.user.is_authenticated and getattr(request.user, "is_pro", False):
            serializers = MelodyNoteSerializer(
                obj.melody_notes.all(), many=True, context=self.context
            )
            return serializers.data
        return []