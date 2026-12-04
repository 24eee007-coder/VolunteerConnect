
from django.contrib import admin, messages
from .models import (
    Shift,
    Registration,
    Notification,
    Feedback,
    AuditLog,
    UserProfile
)


@admin.register(Shift)
class ShiftAdmin(admin.ModelAdmin):
    list_display = (
        'title',
        'date',
        'start_time',
        'end_time',
        'capacity',
        'organizer'
    )
    search_fields = ('title', 'location')
    list_filter = ('date',)

    def save_model(self, request, obj, form, change):
        if change:
            registered_count = Registration.objects.filter(
                shift=obj
            ).count()

            if obj.capacity < registered_count:
                messages.error(
                    request,
                    f"Capacity cannot be less than "
                    f"{registered_count} existing registrations."
                )
                return

        super().save_model(request, obj, form, change)


@admin.register(Registration)
class RegistrationAdmin(admin.ModelAdmin):
    list_display = ('id', 'shift', 'attendance_marked')
    list_filter = ('attendance_marked',)
    search_fields = ('shift__title',)


@admin.register(Notification)
class NotificationAdmin(admin.ModelAdmin):
    list_display = (
        'user',
        'message',
        'created_at',
        'is_read'
    )
    list_filter = ('is_read',)


@admin.register(Feedback)
class FeedbackAdmin(admin.ModelAdmin):
    list_display = ('registration', 'rating', 'comment')


@admin.register(AuditLog)
class AuditLogAdmin(admin.ModelAdmin):
    list_display = (
        'actor',
        'action',
        'model_name',
        'object_id',
        'timestamp'
    )
    list_filter = ('action', 'model_name')
    search_fields = (
        'action',
        'model_name',
        'object_id',
        'details'
    )
    readonly_fields = (
        'actor',
        'action',
        'model_name',
        'object_id',
        'details',
        'timestamp'
    )


@admin.register(UserProfile)
class UserProfileAdmin(admin.ModelAdmin):
    list_display = ('user', 'role', 'zone')
    list_filter = ('role', 'zone')
    search_fields = ('user__username',)
