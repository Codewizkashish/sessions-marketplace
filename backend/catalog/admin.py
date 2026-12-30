from django.contrib import admin

from .models import Session


@admin.register(Session)
class SessionAdmin(admin.ModelAdmin):
    list_display = ["title", "creator", "category", "starts_at", "price", "capacity", "status"]
    list_filter = ["status", "category"]
    search_fields = ["title", "creator__email"]
    autocomplete_fields = ["creator"]
