
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth import login, logout
from django.contrib.auth.forms import UserCreationForm, AuthenticationForm
from django.contrib.auth.decorators import login_required
from django.contrib.admin.views.decorators import staff_member_required
from django.contrib import messages
from django.http import HttpResponse,JsonResponse
from django.utils import timezone
from django.core.mail import send_mail
from django.db.models import Count
from django.db import transaction
from datetime import date
import calendar
import csv

from .models import Shift, Registration, Notification, Feedback, AuditLog,UserProfile


# =========================
# AUDIT LOG
# =========================

def record_audit(
    actor, action, model_name, object_id,
    details="", old_value="", new_value="",
    result="SUCCESS"
):
    AuditLog.objects.create(
        actor=actor,
        action=action,
        model_name=model_name,
        object_id=str(object_id),
        details=details,
        old_value=old_value,
        new_value=new_value,
        result=result
    )


def get_user_role(user):
    if user.is_superuser:
        return 'ADMIN'

    try:
        return user.profile.role
    except UserProfile.DoesNotExist:
        return 'VOLUNTEER'


def can_manage_shift(user, shift):

    if not user.is_authenticated:
        return False

    role = get_user_role(user)

    if role == 'ADMIN':
        return True

    if role == 'ORGANIZER':
        return shift.organizer == user

    if role == 'ZONE_LEAD':
        try:
            return (
                user.profile.zone
                and shift.zone
                and user.profile.zone == shift.zone
            )
        except UserProfile.DoesNotExist:
            return False

    return False
# =========================
# DASHBOARD
# =========================

@login_required
def dashboard(request):
    today = date.today()

    shifts = Shift.objects.filter(
        date__gte=today
    ).order_by('date', 'start_time')

    my_registrations = Registration.objects.filter(
        volunteer=request.user
    )

    completed = my_registrations.filter(
        attendance_marked=True
    )

    volunteer_hours = 0

    for registration in completed.select_related('shift'):
        start = registration.shift.start_time
        end = registration.shift.end_time

        start_minutes = start.hour * 60 + start.minute
        end_minutes = end.hour * 60 + end.minute

        if end_minutes < start_minutes:
            end_minutes += 24 * 60

        volunteer_hours += (end_minutes - start_minutes) / 60

    role = get_user_role(request.user)

    if role == 'ADMIN':
        managed_shifts = Shift.objects.all()

    elif role == 'ORGANIZER':
        managed_shifts = Shift.objects.filter(
            organizer=request.user
        )

    elif role == 'ZONE_LEAD':
        managed_shifts = Shift.objects.filter(
            zone=request.user.profile.zone
        )

    else:
        managed_shifts = Shift.objects.none()

    context = {
        'shifts': shifts,
        'managed_shifts': managed_shifts,
        'role': role,
        'total_shifts': shifts.count(),
        'my_registrations': my_registrations.count(),
        'registration_count': my_registrations.count(),
        'completed': completed.count(),
        'completed_count': completed.count(),
        'volunteer_hours': round(volunteer_hours, 2),
        'unread_count': Notification.objects.filter(
            user=request.user,
            is_read=False
        ).count(),
        'today': today,
        'user': request.user,
    }

    return render(request, 'core/home.html', context)
# =========================
# LIVE SHIFT UPDATES
# =========================

@login_required
def shift_updates(request):
    today = date.today()

    shifts = Shift.objects.filter(
        date__gte=today
    ).order_by('date', 'start_time')

    data = []

    for shift in shifts:
        registered_count = Registration.objects.filter(
            shift=shift
        ).count()

        data.append({
            'id': shift.id,
            'registered_count': registered_count,
            'capacity': shift.capacity,
            'spots_remaining': max(
                0, shift.capacity - registered_count
            ),
        })

    return JsonResponse({'shifts': data})
# =========================
# JOIN SHIFT
# =========================

@login_required
def join_shift(request, shift_id):

    if request.method != "POST":
        return redirect('dashboard')

    try:
        with transaction.atomic():

            shift = get_object_or_404(
                Shift.objects.select_for_update(),
                id=shift_id
            )

            existing = Registration.objects.filter(
                volunteer=request.user,
                shift=shift
            ).exists()

            if existing:
                messages.warning(
                    request,
                    "You already joined this shift."
                )
                return redirect('dashboard')

            conflict = Registration.objects.filter(
                volunteer=request.user,
                shift__date=shift.date,
                shift__start_time__lt=shift.end_time,
                shift__end_time__gt=shift.start_time
            ).exists()

            if conflict:
                messages.error(
                    request,
                    "You have another shift at this time."
                )
                return redirect('dashboard')

            registered_count = Registration.objects.filter(
                shift=shift
            ).count()

            if registered_count >= shift.capacity:
                messages.error(
                    request,
                    "This shift is full."
                )
                return redirect('dashboard')

            registration = Registration.objects.create(
                volunteer=request.user,
                shift=shift
            )

            Notification.objects.create(
                user=request.user,
                message=f"Successfully joined {shift.title}."
            )

            record_audit(
                request.user,
                "JOIN",
                "Registration",
                registration.id,
                f"Joined shift: {shift.title}"
            )

        messages.success(
            request,
            "Successfully joined the shift!"
        )

    except Exception:
        messages.error(
            request,
            "Unable to join this shift. Please try again."
        )

    return redirect('dashboard')


# =========================
# LOGOUT
# =========================

@login_required
def user_logout(request):

    if request.method == 'POST':

        record_audit(
            request.user,
            "LOGOUT",
            "User",
            request.user.id,
            "User logged out"
        )

        logout(request)

    return redirect('login')

# =========================
# MY SHIFTS
# =========================

@login_required
def my_shifts(request):

    registrations = Registration.objects.filter(
        volunteer=request.user
    ).select_related(
        'shift'
    ).order_by(
        'shift__date',
        'shift__start_time'
    )

    today = date.today()

    upcoming_count = registrations.filter(
        shift__date__gte=today
    ).count()

    completed_count = registrations.filter(
        attendance_marked=True
    ).count()

    total_hours = 0

    for registration in registrations.filter(
        attendance_marked=True
    ):

        start = registration.shift.start_time
        end = registration.shift.end_time

        start_minutes = start.hour * 60 + start.minute
        end_minutes = end.hour * 60 + end.minute

        if end_minutes < start_minutes:
            end_minutes += 24 * 60

        total_hours += (end_minutes - start_minutes) / 60

    context = {
        'registrations': registrations,
        'total_registrations': registrations.count(),
        'upcoming_count': upcoming_count,
        'completed_count': completed_count,
        'total_hours': round(total_hours, 2),
        'today': today,
    }

    return render(
        request,
        'core/my_shifts.html',
        context
    )


# =========================
# CANCEL SHIFT
# =========================

@login_required
def cancel_shift(request, registration_id):

    registration = get_object_or_404(
        Registration,
        id=registration_id,
        volunteer=request.user
    )

    if request.method == 'POST':

        shift_title = registration.shift.title

        record_audit(
            request.user,
            "CANCEL",
            "Registration",
            registration.id,
            f"Cancelled shift: {shift_title}"
        )

        registration.delete()

        Notification.objects.create(
            user=request.user,
            message=f"Your registration for {shift_title} was cancelled."
        )

        messages.success(
            request,
            "Registration cancelled."
        )

    return redirect('my_shifts')


# =========================
# PROFILE
# =========================

@login_required
def profile(request):

    return render(
        request,
        'core/profile.html',
        {
            'user': request.user,
            'username': request.user.username,
            'email': request.user.email,
        }
    )
# =========================
# EDIT PROFILE
# =========================


@login_required
def edit_profile(request):

    if request.method == 'POST':

        user = request.user

        # Store old values before updating
        old_values = (
            f"First name: {user.first_name}, "
            f"Last name: {user.last_name}, "
            f"Email: {user.email}"
        )

        user.first_name = request.POST.get(
            'first_name',
            user.first_name
        )

        user.last_name = request.POST.get(
            'last_name',
            user.last_name
        )

        user.email = request.POST.get(
            'email',
            user.email
        )

        user.save()

        # Store updated values
        new_values = (
            f"First name: {user.first_name}, "
            f"Last name: {user.last_name}, "
            f"Email: {user.email}"
        )

        record_audit(
            user,
            "PROFILE_UPDATE",
            "User",
            user.id,
            "Profile updated",
            old_value=old_values,
            new_value=new_values,
            result="SUCCESS"
        )

        messages.success(
            request,
            "Profile updated."
        )

        return redirect('profile')

    return render(
        request,
        'core/edit_profile.html',
        {'user': request.user}
    )

# =========================
# NOTIFICATIONS
# =========================

@login_required
def notifications(request):

    notification_list = Notification.objects.filter(
        user=request.user
    ).order_by('-created_at')

    notification_list.update(
        is_read=True
    )

    return render(
        request,
        'core/notifications.html',
        {
            'notifications': notification_list
        }
    )


# =========================
# SHIFT CALENDAR
# =========================

@login_required
def shift_calendar(request):

    today = date.today()

    try:
        year = int(request.GET.get('year', today.year))
        month = int(request.GET.get('month', today.month))
    except (ValueError, TypeError):
        year = today.year
        month = today.month

    if month < 1 or month > 12 or year < 1 or year > 9999:
        year = today.year
        month = today.month

    # Previous month navigation
    if month == 1:
        previous_month = 12
        previous_year = year - 1
    else:
        previous_month = month - 1
        previous_year = year

    # Next month navigation
    if month == 12:
        next_month = 1
        next_year = year + 1
    else:
        next_month = month + 1
        next_year = year

    # Create calendar weeks (Monday to Sunday)
    cal = calendar.Calendar(firstweekday=0)
    raw_weeks = cal.monthdatescalendar(year, month)

    # Get dates displayed in calendar grid
    first_day = raw_weeks[0][0]
    last_day = raw_weeks[-1][-1]

    # Get shifts for dates displayed in calendar grid
    shifts = Shift.objects.filter(
        date__gte=first_day,
        date__lte=last_day
    ).order_by('date', 'start_time')

    # Group shifts by date
    shift_map = {}

    for shift in shifts:
        shift_map.setdefault(shift.date, []).append(shift)

    # Prepare calendar data for template
    weeks = []

    for raw_week in raw_weeks:

        week = []

        for day_date in raw_week:

            week.append({
                'date': day_date,
                'in_month': day_date.month == month,
                'shifts': shift_map.get(day_date, [])
            })

        weeks.append(week)

    context = {
        'weeks': weeks,
        'year': year,
        'month': month,
        'month_name': calendar.month_name[month],
        'today': today,

        'previous_year': previous_year,
        'previous_month': previous_month,

        'next_year': next_year,
        'next_month': next_month,
    }

    return render(request, 'core/calendar.html', context)
# =========================
# ATTENDANCE
# =========================


@login_required
def attendance(request, shift_id):
    shift = get_object_or_404(
        Shift,
        pk=shift_id
    )

    if not can_manage_shift(request.user, shift):
        messages.error(request, "Permission denied.")
        return redirect('dashboard')

    registrations = Registration.objects.filter(
        shift=shift
    ).select_related(
        'volunteer',
        'shift',
        'attendance_marked_by'
    )

    if request.method == "POST":

        selected_ids = request.POST.getlist("attendees")

        # Capture old attendance values
        old_values = []

        for registration in registrations:
            old_values.append(
                f"{registration.volunteer.username}: "
                f"{registration.attendance_marked}"
            )

        for registration in registrations:

            if str(registration.id) in selected_ids:
                registration.attendance_marked = True
                registration.attendance_marked_at = timezone.now()
                registration.attendance_marked_by = request.user

            else:
                registration.attendance_marked = False
                registration.attendance_marked_at = None
                registration.attendance_marked_by = None

            registration.save()

        # Capture new attendance values
        new_values = []

        for registration in registrations:
            new_values.append(
                f"{registration.volunteer.username}: "
                f"{registration.attendance_marked}"
            )

        record_audit(
            request.user,
            "UPDATE",
            "Attendance",
            shift.id,
            f"Attendance updated for {shift.title}",
            old_value="; ".join(old_values),
            new_value="; ".join(new_values),
            result="SUCCESS"
        )

        messages.success(
            request,
            "Attendance saved successfully!"
        )

        return redirect(
            'attendance',
            shift_id=shift.id
        )

    return render(
        request,
        'core/attendance.html',
        {
            'shift': shift,
            'registrations': registrations,
        }
    )

# =========================
# LEADERBOARD
# =========================

@login_required
def leaderboard(request):

    registrations = Registration.objects.filter(
        attendance_marked=True
    ).values(
        'volunteer__username'
    ).annotate(
        total=Count('id')
    ).order_by(
        '-total'
    )

    return render(
        request,
        'core/leaderboard.html',
        {
            'leaderboard': registrations
        }
    )
# =========================
# FEEDBACK
# =========================

@login_required
def feedback(request, registration_id):

    registration = get_object_or_404(
        Registration,
        id=registration_id,
        volunteer=request.user
    )

    if not registration.attendance_marked:

        messages.error(
            request,
            "Feedback is available after attendance verification."
        )

        return redirect('my_shifts')

    existing_feedback = Feedback.objects.filter(
        registration=registration
    ).first()

    if request.method == 'POST':

        rating = request.POST.get('rating')
        comment = request.POST.get('comment', '')

        if not rating or int(rating) < 1 or int(rating) > 5:

            messages.error(
                request,
                "Rating must be between 1 and 5."
            )

            return redirect(
                'feedback',
                registration_id=registration.id
            )

        feedback_obj, created = Feedback.objects.update_or_create(
            registration=registration,
            defaults={
                'rating': int(rating),
                'comment': comment
            }
        )

        record_audit(
            request.user,
            "FEEDBACK",
            "Feedback",
            feedback_obj.id,
            f"Rating: {rating}"
        )

        messages.success(
            request,
            "Feedback submitted."
        )

        return redirect('my_shifts')

    return render(
        request,
        'core/feedback.html',
        {
            'registration': registration,
            'feedback': existing_feedback,
        }
    )


# =========================
# ANALYTICS
# =========================

# =========================
# ANALYTICS
# =========================

@login_required
def analytics(request):

    if get_user_role(request.user) != 'ADMIN':
        messages.error(request, "Permission denied.")
        return redirect('dashboard')

    total_shifts = Shift.objects.count()

    total_registrations = Registration.objects.count()

    attendance_count = Registration.objects.filter(
        attendance_marked=True
    ).count()

    total_volunteers = Registration.objects.values(
        'volunteer'
    ).distinct().count()

    shifts = Shift.objects.annotate(
        registered_count=Count('registrations')
    ).order_by('-date')

    context = {
        'total_shifts': total_shifts,
        'total_registrations': total_registrations,
        'attendance_count': attendance_count,
        'total_volunteers': total_volunteers,
        'shifts': shifts,
    }

    return render(request, 'core/analytics.html', context)

# =========================
# CSV REPORT
# =========================

@login_required
def export_report(request):

    if get_user_role(request.user) != 'ADMIN':
        messages.error(request, "Permission denied.")
        return redirect('dashboard')

    response = HttpResponse(
        content_type='text/csv'
    )

    response['Content-Disposition'] = (
        'attachment; filename="volunteer_report.csv"'
    )

    writer = csv.writer(response)

    writer.writerow([
        'Volunteer',
        'Shift',
        'Date',
        'Start Time',
        'End Time',
        'Attendance'
    ])

    registrations = Registration.objects.select_related(
        'volunteer',
        'shift'
    )

    for registration in registrations:

        writer.writerow([
            registration.volunteer.username,
            registration.shift.title,
            registration.shift.date,
            registration.shift.start_time,
            registration.shift.end_time,
            registration.attendance_marked
        ])

    record_audit(
        request.user,
        "CSV_EXPORT",
        "Registration",
        "all",
        "CSV report exported"
    )

    return response

# =========================
# EMAIL REMINDERS
# =========================

@login_required
def send_shift_reminders(request, shift_id):

    shift = get_object_or_404(
        Shift,
        id=shift_id
    )

    if not can_manage_shift(
        request.user,
        shift
    ):

        messages.error(
            request,
            "Permission denied."
        )

        return redirect('dashboard')

    if request.method == 'POST':

        registrations = Registration.objects.filter(
            shift=shift,
            reminder_sent=False
        ).select_related(
            'volunteer',
            'shift'
        )

        sent_count = 0

        for registration in registrations:

            volunteer = registration.volunteer

            if not volunteer.email:
                continue

            try:

                send_mail(
                    subject=f"Reminder: {shift.title}",
                    message=(
                        f"Hello {volunteer.username},\n\n"
                        f"This is a reminder for your volunteer shift.\n\n"
                        f"Shift: {shift.title}\n"
                                        f"Date: {shift.date}\n"
                        f"Start Time: {shift.start_time}\n"
                        f"End Time: {shift.end_time}\n"
                        f"Location: {shift.location}\n\n"
                        f"Thank you for volunteering!"
                    ),
                    from_email=None,
                    recipient_list=[
                        volunteer.email
                    ],
                    fail_silently=False
                )

                registration.reminder_sent = True

                registration.save()

                record_audit(
                    request.user,
                    "REMINDER",
                    "Registration",
                    registration.id,
                    f"Reminder sent for {shift.title}"
                )

                sent_count += 1

            except Exception:
                continue

        messages.success(
            request,
            f"{sent_count} reminders processed for {shift.title}."
        )

    return redirect(
        'attendance',
        shift_id=shift.id
    )


# =========================
# CERTIFICATE
# =========================

@login_required
def certificate(request, registration_id):

    registration = get_object_or_404(
        Registration,
        id=registration_id,
        volunteer=request.user
    )

    if not registration.attendance_marked:

        messages.error(
            request,
            "Certificate is available after attendance verification."
        )

        return redirect('my_shifts')

    return render(
        request,
        'core/certificate.html',
        {
            'registration': registration
        }
    )
@login_required
def create_shift(request):
    role = get_user_role(request.user)

    if role not in ['ADMIN', 'ORGANIZER']:
        messages.error(request, "Permission denied.")
        return redirect('dashboard')

    if request.method == 'POST':
        title = request.POST.get('title')
        location = request.POST.get('location')
        shift_date = request.POST.get('date')
        start_time = request.POST.get('start_time')
        end_time = request.POST.get('end_time')
        capacity = request.POST.get('capacity')
        description = request.POST.get('description')
        zone = request.POST.get('zone')

        if not title or not location or not shift_date or not start_time or not end_time or not capacity:
            messages.error(request, "Please fill all required fields.")
            return redirect('create_shift')

        created_shift = Shift.objects.create(
            title=title,
            location=location,
            date=shift_date,
            start_time=start_time,
            end_time=end_time,
            capacity=capacity,
            description=description,
            zone=zone,
            organizer=request.user
        )

        messages.success(request, "Shift created successfully!")

        record_audit(
    request.user,
    "CREATE",
    "Shift",
    created_shift.id,
    f"Created shift: {title}",
    old_value="",
    new_value=(
        f"Title: {created_shift.title}, "
        f"Location: {created_shift.location}, "
        f"Date: {created_shift.date}, "
        f"Capacity: {created_shift.capacity}, "
        f"Zone: {created_shift.zone}"
    ),
    result="SUCCESS"
)

        return redirect('dashboard')

    return render(request, 'core/create_shift.html')
# =========================
# SIGNUP
# =========================

def signup(request):

    if request.method == 'POST':

        form = UserCreationForm(request.POST)

        if form.is_valid():

            user = form.save()

            UserProfile.objects.get_or_create(
                user=user,
                defaults={'role': 'VOLUNTEER'}
            )

            messages.success(
                request,
                "Account created successfully. Please login."
            )

            return redirect('login')

    else:
        form = UserCreationForm()

    return render(
        request,
        'core/signup.html',
        {'form': form}
    )


# =========================
# LOGIN
# =========================

def user_login(request):

    if request.method == 'POST':

        form = AuthenticationForm(
            request,
            data=request.POST
        )

        if form.is_valid():

            user = form.get_user()
            login(request, user)

            messages.success(
                request,
                "Login successful!"
            )

            return redirect('dashboard')

    else:
        form = AuthenticationForm()

    return render(
        request,
        'core/login.html',
        {'form': form}
    )