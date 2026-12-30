from rest_framework import serializers

from core.images import clean_image

from .models import User


class PublicUserSerializer(serializers.ModelSerializer):
    """What other people may see. Must never include the email address."""

    name = serializers.CharField(source="display_name", read_only=True)

    class Meta:
        model = User
        fields = ["id", "name", "avatar_url"]


class MeSerializer(serializers.ModelSerializer):
    name = serializers.CharField(max_length=120)
    avatar = serializers.ImageField(write_only=True, required=False)

    class Meta:
        model = User
        fields = ["id", "email", "name", "role", "avatar", "avatar_url", "date_joined"]
        # Role changes go through the become-creator endpoint, never a PATCH.
        read_only_fields = ["email", "role", "date_joined"]

    def validate_avatar(self, upload):
        return clean_image(upload, (512, 512))

    def update(self, instance, validated_data):
        old = instance.avatar.name if "avatar" in validated_data else None
        instance = super().update(instance, validated_data)
        if old:
            instance.avatar.storage.delete(old)
        return instance
