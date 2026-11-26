from django.db import transaction
from django.utils import timezone
from rest_framework import viewsets, permissions, status
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.exceptions import PermissionDenied
from .models import Song
from .serializers import SongListSerializer, SongDetailSerializer
from .tasks import process_song_audio


class SongViewSet(viewsets.ModelViewSet):
    permission_classes = [permissions.IsAuthenticated]

    def _check_subscription_quota(self, user):
        if getattr(user, "is_pro", False):
            return
        today = timezone.now().date()
        today_count = Song.objects.filter(user=user, created_at__date=today).count()
        if today_count >= 2:
            raise PermissionDenied(
                detail="Daily limit reached (2 songs/day on Free plan). Upgrade to Pro for unlimited analysis."
            )

    def get_queryset(self):
        return Song.objects.filter(user=self.request.user).prefetch_related("chords", "melody_notes")

    def get_serializer_class(self):
        if self.action == "list":
            return SongListSerializer
        return SongDetailSerializer

    def perform_create(self, serializer):
        self._check_subscription_quota(self.request.user)
        song = serializer.save(user=self.request.user)
        transaction.on_commit(lambda: process_song_audio.delay(str(song.id)))

    @action(detail=True, methods=["post"], url_path="reprocess")
    def reprocess(self, request, pk=None):
        if not getattr(request.user, "is_pro", False):
            raise PermissionDenied(
                detail="Reprocessing audio is a Pro feature. Upgrade to Pro to re-analyze songs."
            )
        song = self.get_object()
        song.status = Song.ProcessingStatus.PENDING
        song.error_message = None
        song.save(update_fields=["status", "error_message", "updated_at"])
        transaction.on_commit(lambda: process_song_audio.delay(str(song.id)))
        return Response(
            {"message": "Song queued for reprocessing.", "status": song.status},
            status=status.HTTP_202_ACCEPTED,
        )

    def get_serializer_context(self):
        context = super().get_serializer_context()
        try:
            transpose = int(self.request.query_params.get("transpose", 0))
            context["transpose"] = max(-12, min(12, transpose))
        except (ValueError, TypeError):
            context["transpose"] = 0
        return context