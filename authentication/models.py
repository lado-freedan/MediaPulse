import os
from django.db import models
from django.contrib.auth.models import AbstractUser


def user_avatar_path(instance, filename):
    ext = filename.split(".")[-1]
    filename = f"avatar.{ext}"
    return os.path.join("avatars", f"user_{instance.id}", filename)


class User(AbstractUser):
    email = models.EmailField(unique=True)
    bio = models.TextField(blank=True, null=True)
    avatar = models.ImageField(upload_to=user_avatar_path, blank=True, null=True)

    is_deleted = models.BooleanField(default=False)

    def __str__(self):
        return self.username