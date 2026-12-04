from django.urls import path
from . import views

urlpatterns = [

    # Dashboard
    path('', views.dashboard, name='dashboard'),
    path('shift-updates/', views.shift_updates, name='shift_updates'),

    # Authentication
    path('signup/', views.signup, name='signup'),
    path('login/', views.user_login, name='login'),
    path('logout/', views.user_logout, name='logout'),

    # Shifts
    path('join/<int:shift_id>/', views.join_shift, name='join_shift'),
    path('my-shifts/', views.my_shifts, name='my_shifts'),
    path(
        'cancel-shift/<int:registration_id>/',
        views.cancel_shift,
        name='cancel_shift'
    ),

    # Profile
    path('profile/', views.profile, name='profile'),
    path('edit-profile/', views.edit_profile, name='edit_profile'),

    # Notifications
    path('notifications/', views.notifications, name='notifications'),

    # Feature 1: Calendar
    path('calendar/', views.shift_calendar, name='calendar'),

    # Feature 2: Attendance
    path(
        'attendance/<int:shift_id>/',
        views.attendance,
        name='attendance'
    ),

    # Feature 3: Leaderboard
    path('leaderboard/', views.leaderboard, name='leaderboard'),

    # Feature 4: Feedback
    path(
        'feedback/<int:registration_id>/',
        views.feedback,
        name='feedback'
    ),

    # Feature 5: Analytics
    path('analytics/', views.analytics, name='analytics'),

    # Feature 6: Email Reminder
    path(
        'send-reminders/<int:shift_id>/',
        views.send_shift_reminders,
        name='send_shift_reminders'
    ),

    # Feature 7: Certificate
    path(
        'certificate/<int:registration_id>/',
        views.certificate,
        name='certificate'
    ),

    # Feature 8: CSV Report
    path('export-report/', views.export_report, name='export_report'),
    path('create-shift/', views.create_shift, name='create_shift'),
]