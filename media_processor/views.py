from django.db import transaction
from rest_framework import viewsets, permissions, status
from rest_framework.decorators import action
from rest_framework.response import Response
from .models import Song
from .serializers import SongListSerializer, SongDetailSerializer
from .tasks import process_song_audio


class SongViewSet(viewsets.ModelViewSet):
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        return Song.objects.filter(user=self.request.user).prefetch_related("chords")

    def get_serializer_class(self):
        if self.action == "list":
            return SongListSerializer
        return SongDetailSerializer

    def perform_create(self, serializer):
        song = serializer.save(user=self.request.user)
        transaction.on_commit(lambda: process_song_audio.delay(str(song.id)))

    @action(detail=True, methods=["post"], url_path="reprocess")
    def reprocess(self, request, pk=None):
        song = self.get_object()
        song.status = Song.ProcessingStatus.PENDING
        song.error_message = None
        song.save(update_fields=["status", "error_message", "updated_at"])
        transaction.on_commit(lambda: process_song_audio.delay(str(song.id)))
        return Response(
            {"message": "Song queued for reprocessing.", "status": song.status},
            status=status.HTTP_202_ACCEPTED,
        )