import os
import uuid
from django.db import models
from django.contrib.auth.models import AbstractUser, UserManager
from django.utils import timezone


class ActiveUserManager(UserManager):
    def get_queryset(self):
        return super().get_queryset().filter(is_deleted=False)


def user_avatar_path(instance, filename):
    ext = filename.split(".")[-1]
    filename = f"{uuid.uuid4().hex}.{ext}"
    return os.path.join("avatars", filename)


class User(AbstractUser):
    class SubscriptionPlan(models.TextChoices):
        FREE = "FREE", "Free Plan"
        PRO = "PRO", "Pro Plan"

    email = models.EmailField(unique=True)
    bio = models.TextField(blank=True, null=True)
    avatar = models.ImageField(upload_to=user_avatar_path, blank=True, null=True)

    is_deleted = models.BooleanField(default=False)

    plan = models.CharField(
        max_length=10,
        choices=SubscriptionPlan.choices,
        default=SubscriptionPlan.FREE,
    )
    pro_expires_at = models.DateTimeField(null=True, blank=True)

    @property
    def is_pro(self):
        if self.plan != self.SubscriptionPlan.PRO:
            return False
        if self.pro_expires_at and self.pro_expires_at < timezone.now():
            return False
        return True

    def __str__(self):
        return self.username