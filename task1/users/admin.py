from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin

from .models import User

# Register your models here.
@admin.register(User)
class UserAdmin(BaseUserAdmin):
    ordering = ("phone",)
    list_display = ("phone", "first_name", "last_name", "role")

    # Edit user page
    fieldsets = (
        (None, {"fields": (
            "phone", "password", "first_name", "last_name", "photo",
            "role", "is_active", "is_staff", "is_superuser",
        )}),
    )

    # Add user page (password1 and password2 make sure the password is hashed)
    add_fieldsets = (
        (None, {"fields": (
            "phone", "first_name", "last_name", "role", "password1", "password2",
        )}),
    )