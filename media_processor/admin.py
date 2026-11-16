from django.contrib import admin

from .models import Song, ChordTimeLine


class ChordTimelineInline(admin.TabularInline):
    model = ChordTimeLine
    extra = 0
    readonly_fields = ("start_time", "end_time", "chord_name", "confidence")

@admin.register(Song)
class SongAdmin(admin.ModelAdmin):
    list_display = ("title", "artist", "user", "bpm", "musical_key", "status", "created_at")
    list_filter = ("status", "musical_key", "created_at")
    search_fields = ("title", "artist", "user__username")
    readonly_fields = ("id", "created_at", "updated_at")
    inlines = [ChordTimelineInline]