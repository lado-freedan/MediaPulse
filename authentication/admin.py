from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from .models import User


@admin.register(User)
class CustomUserAdmin(UserAdmin):
    model = User
    list_display = ["username", "email", "plan", "is_pro", "pro_expires_at", "is_staff", "is_deleted"]
    list_filter = ["plan", "is_staff", "is_active", "is_deleted"]
    search_fields = ["username", "email"]

    fieldsets = UserAdmin.fieldsets + (
        (
            "Subscription & Profile",
            {
                "fields": ("bio", "avatar", "plan", "pro_expires_at", "is_deleted"),
            },
        ),
    )
    add_fieldsets = UserAdmin.add_fieldsets + (
        ("Custom Profile Info", {"fields": ("email", "bio", "avatar", "is_deleted")}),
    )