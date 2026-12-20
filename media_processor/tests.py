from datetime import timedelta
from unittest.mock import patch
from django.contrib.auth import get_user_model
from django.urls import reverse
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APITestCase
from .models import Song, MelodyNote

User = get_user_model()


class SubscriptionTierTests(APITestCase):
    def setUp(self):
        self.free_user = User.objects.create_user(
            username="free_guitarist",
            email="free@example.com",
            password="StrongPassword123!",
            plan=User.SubscriptionPlan.FREE,
        )
        self.pro_user = User.objects.create_user(
            username="pro_guitarist",
            email="pro@example.com",
            password="StrongPassword123!",
            plan=User.SubscriptionPlan.PRO,
            pro_expires_at=timezone.now() + timedelta(days=30),
        )
        self.songs_url = "/api/media/songs/"

    @patch("media_processor.views.process_song_audio.delay")
    def test_free_user_daily_quota_limit(self, mock_delay):
        self.client.force_authenticate(user=self.free_user)

        for i in range(2):
            res = self.client.post(
                self.songs_url,
                {
                    "title": f"Song {i+1}",
                    "artist": "Test Band",
                    "source_url": f"https://www.youtube.com/watch?v=test000000{i}",
                },
                format="json",
            )
            self.assertEqual(res.status_code, status.HTTP_201_CREATED)

        res_third = self.client.post(
            self.songs_url,
            {
                "title": "Song 3",
                "artist": "Test Band",
                "source_url": "https://www.youtube.com/watch?v=test0000003",
            },
            format="json",
        )
        self.assertEqual(res_third.status_code, status.HTTP_403_FORBIDDEN)
        self.assertIn("Daily limit reached", res_third.data["detail"])

    @patch("media_processor.views.process_song_audio.delay")
    def test_pro_user_unlimited_songs(self, mock_delay):
        self.client.force_authenticate(user=self.pro_user)

        for i in range(3):
            res = self.client.post(
                self.songs_url,
                {
                    "title": f"Pro Song {i+1}",
                    "artist": "RATM",
                    "source_url": f"https://www.youtube.com/watch?v=pro000000{i}",
                },
                format="json",
            )
            self.assertEqual(res.status_code, status.HTTP_201_CREATED)

    def test_melody_notes_gated_for_free_and_unlocked_for_pro(self):
        free_song = Song.objects.create(
            user=self.free_user,
            title="Master of Puppets",
            artist="Metallica",
            source_url="https://www.youtube.com/watch?v=xnKhsTXoKCI",
            status=Song.ProcessingStatus.COMPLETED,
        )
        MelodyNote.objects.create(
            song=free_song,
            start_time=1.0,
            end_time=1.5,
            midi_note=40,
            note_name="E2",
            string_number=6,
            fret_number=0,
            confidence=0.85,
        )

        self.client.force_authenticate(user=self.free_user)
        free_res = self.client.get(f"{self.songs_url}{free_song.id}/")
        self.assertEqual(free_res.status_code, status.HTTP_200_OK)
        self.assertEqual(free_res.data["melody_notes"], [])

        self.free_user.plan = User.SubscriptionPlan.PRO
        self.free_user.save()

        pro_res = self.client.get(f"{self.songs_url}{free_song.id}/")
        self.assertEqual(pro_res.status_code, status.HTTP_200_OK)
        self.assertEqual(len(pro_res.data["melody_notes"]), 1)
        self.assertEqual(pro_res.data["melody_notes"][0]["note_name"], "E2")

    def test_reprocess_restricted_to_pro_users(self):
        song = Song.objects.create(
            user=self.free_user,
            title="Aerials",
            artist="SOAD",
            source_url="https://www.youtube.com/watch?v=L-iepu3EtyE",
            status=Song.ProcessingStatus.COMPLETED,
        )
        self.client.force_authenticate(user=self.free_user)
        res = self.client.post(f"{self.songs_url}{song.id}/reprocess/")
        self.assertEqual(res.status_code, status.HTTP_403_FORBIDDEN)

class SourceUrlValidationTests(APITestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            username="url_tester",
            email="url@example.com",
            password="StrongPassword123!",
            plan=User.SubscriptionPlan.PRO,
            pro_expires_at=timezone.now() + timedelta(days=30),
        )
        self.client.force_authenticate(user=self.user)
        self.songs_url = "/api/media/songs/"

    def _post(self, url):
        return self.client.post(
            self.songs_url,
            {"title": "Test", "artist": "Band", "source_url": url},
            format="json",
        )

    @patch("media_processor.views.process_song_audio.delay")
    def test_youtube_links_are_accepted(self, mock_delay):
        for url in (
            "https://www.youtube.com/watch?v=abc123",
            "https://youtu.be/abc123",
            "https://music.youtube.com/watch?v=abc123",
        ):
            res = self._post(url)
            self.assertEqual(res.status_code, status.HTTP_201_CREATED, url)

    @patch("media_processor.views.process_song_audio.delay")
    def test_non_youtube_links_are_rejected(self, mock_delay):
        for url in (
            "http://127.0.0.1:8000/admin/",
            "http://169.254.169.254/latest/meta-data/",
            "https://evil.com/video.mp4",
            "https://youtube.com.evil.com/watch?v=abc123",
            "ftp://www.youtube.com/watch?v=abc123",
        ):
            res = self._post(url)
            self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST, url)
            self.assertIn("source_url", res.data)

        mock_delay.assert_not_called()