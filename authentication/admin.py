from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from .models import User


@admin.register(User)
class CustomUserAdmin(UserAdmin):
    model = User
    list_display = ["username", "email", "is_staff", "is_deleted"]
    fieldsets = UserAdmin.fieldsets + (
        ("Custom Profile Info", {"fields": ("bio", "avatar", "is_deleted")}),
    )
    add_fieldsets = UserAdmin.add_fieldsets + (
        ("Custom Profile Info", {"fields": ("email", "bio", "avatar", "is_deleted")}),
    )