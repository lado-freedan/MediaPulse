from django.contrib.auth import get_user_model
from rest_framework import serializers
from django.utils import timezone


User = get_user_model()

class UserSerializer(serializers.ModelSerializer):
    is_pro = serializers.BooleanField(read_only=True)
    daily_usage = serializers.SerializerMethodField()
    daily_limit = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = [
            "id",
            "username",
            "email",
            "bio",
            "avatar",
            "plan",
            "is_pro",
            "pro_expires_at",
            "daily_usage",
            "daily_limit",
            "is_deleted"
    ]
        read_only_fields = ["id", "email", "plan", "pro_expires_at", "is_deleted"]

    def get_daily_usage(self, obj):
        today = timezone.now().date()
        return obj.songs.filter(created_at__date=today).count()

    def get_daily_limit(self, obj):
        return None if obj.is_pro else 2

class RegisterSerializer(serializers.ModelSerializer):
    password = serializers.CharField(write_only=True, required=True)
    email = serializers.EmailField(required=True)
    bio = serializers.CharField(required=False, allow_blank=True)
    avatar = serializers.ImageField(required=False)

    class Meta:
        model = User
        fields = ("username", "password", "email", "bio", "avatar")

    def create(self, validated_data):
        bio = validated_data.pop("bio", "")
        avatar = validated_data.pop("avatar", None)

        user = User.objects.create_user(
            username=validated_data["username"],
            email=validated_data["email"],
            password=validated_data["password"],
            bio=bio,
            avatar=avatar
        )
        return user