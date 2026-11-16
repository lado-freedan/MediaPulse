from rest_framework import serializers

from .models import Song, ChordTimeLine


class ChordTimelineSerializer(serializers.ModelSerializer):
    class Meta:
        model = ChordTimeLine
        fields = ("id", "start_time", "end_time", "chord_name", "confidence")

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
            "status",
            "error_message",
            "created_at",
            "updated_at",
        )

    def validate(self, attrs):
        if self.instance is None:
            audio_file = attrs.get("audio_file")
            source_url = attrs.get("source_url")
            if not audio_file and not source_url:
                raise serializers.ValidationError(
                    "Either 'audio_file' or 'source_url' must be provided."
                )
        return attrs