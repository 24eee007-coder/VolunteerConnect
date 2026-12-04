
from datetime import date, timedelta, time

from django.test import TestCase
from django.urls import reverse
from django.contrib.auth.models import User

from .models import (
    Shift,
    Registration,
    Notification,
    AuditLog,
    UserProfile
)


class VolunteerConnectTests(TestCase):

    def setUp(self):
        self.volunteer = User.objects.create_user(
            username='testvolunteer',
            password='TestPass123!'
        )

        UserProfile.objects.create(
            user=self.volunteer,
            role='VOLUNTEER'
        )

        self.shift = Shift.objects.create(
            title='Test Volunteer Shift',
            description='Testing shift',
            location='Salem',
            zone='Zone A',
            date=date.today() + timedelta(days=5),
            start_time=time(9, 0),
            end_time=time(12, 0),
            capacity=5
        )

    # TEST 1: Signup
    def test_user_signup(self):
        response = self.client.post(
            reverse('signup'),
            {
                'username': 'newvolunteer',
                'password1': 'StrongPass123!',
                'password2': 'StrongPass123!'
            }
        )

        self.assertEqual(response.status_code, 302)
        self.assertTrue(
            User.objects.filter(username='newvolunteer').exists()
        )
        self.assertTrue(
            UserProfile.objects.filter(
                user__username='newvolunteer',
                role='VOLUNTEER'
            ).exists()
        )

    # TEST 2: Login
    def test_user_login(self):
        response = self.client.post(
            reverse('login'),
            {
                'username': 'testvolunteer',
                'password': 'TestPass123!'
            }
        )

        self.assertEqual(response.status_code, 302)

    # TEST 3: Dashboard requires login
    def test_dashboard_requires_login(self):
        response = self.client.get(
            reverse('dashboard')
        )

        self.assertEqual(response.status_code, 302)

    # TEST 4: Live shift updates
    def test_shift_updates(self):
        self.client.login(
            username='testvolunteer',
            password='TestPass123!'
        )

        response = self.client.get(
            reverse('shift_updates')
        )

        self.assertEqual(response.status_code, 200)
        self.assertIn('shifts', response.json())

    # TEST 5: Join shift successfully
    def test_join_shift_success(self):
        self.client.login(
            username='testvolunteer',
            password='TestPass123!'
        )

        response = self.client.post(
            reverse(
                'join_shift',
                args=[self.shift.id]
            )
        )

        self.assertEqual(response.status_code, 302)

        self.assertTrue(
            Registration.objects.filter(
                volunteer=self.volunteer,
                shift=self.shift
            ).exists()
        )

        self.assertTrue(
            Notification.objects.filter(
                user=self.volunteer
            ).exists()
        )

        self.assertTrue(
            AuditLog.objects.filter(
                action='JOIN'
            ).exists()
        )
    # TEST 6: Prevent duplicate registration
    def test_duplicate_registration(self):
        self.client.login(
            username='testvolunteer',
            password='TestPass123!'
        )

        # First registration
        self.client.post(
            reverse('join_shift', args=[self.shift.id])
        )

        # Try registering again
        self.client.post(
            reverse('join_shift', args=[self.shift.id])
        )

        # Only one registration should exist
        self.assertEqual(
            Registration.objects.filter(
                volunteer=self.volunteer,
                shift=self.shift
            ).count(),
            1
        )

    # TEST 7: Prevent overlapping shift registration
    def test_overlapping_shift_registration(self):
        self.client.login(
            username='testvolunteer',
            password='TestPass123!'
        )

        another_shift = Shift.objects.create(
            title='Overlapping Shift',
            description='Testing overlap',
            location='Salem',
            zone='Zone A',
            date=self.shift.date,
            start_time=time(10, 0),
            end_time=time(13, 0),
            capacity=5
        )

        self.client.post(
            reverse('join_shift', args=[self.shift.id])
        )

        self.client.post(
            reverse('join_shift', args=[another_shift.id])
        )

        self.assertFalse(
            Registration.objects.filter(
                volunteer=self.volunteer,
                shift=another_shift
            ).exists()
        )

    # TEST 8: Initial registered count
    def test_initial_registered_count(self):
        self.assertEqual(
            self.shift.registered_count,
            0
        )

    # TEST 9: Initial available spots
    def test_initial_spots_remaining(self):
        self.assertEqual(
            self.shift.spots_remaining,
            5
        )

    # TEST 10: Registered count increases after joining
    def test_registered_count_after_join(self):
        self.client.login(
            username='testvolunteer',
            password='TestPass123!'
        )

        self.client.post(
            reverse('join_shift', args=[self.shift.id])
        )

        self.shift.refresh_from_db()

        self.assertEqual(
            self.shift.registered_count,
            1
        )

    # TEST 11: Available spots decrease after joining
    def test_spots_remaining_after_join(self):
        self.client.login(
            username='testvolunteer',
            password='TestPass123!'
        )

        self.client.post(
            reverse('join_shift', args=[self.shift.id])
        )

        self.shift.refresh_from_db()

        self.assertEqual(
            self.shift.spots_remaining,
            4
        )

    # TEST 12: Anonymous user cannot join
    def test_anonymous_user_cannot_join(self):
        response = self.client.post(
            reverse('join_shift', args=[self.shift.id])
        )

        self.assertEqual(
            response.status_code,
            302
        )

        self.assertEqual(
            Registration.objects.count(),
            0
        )

    # TEST 13: Join creates successful audit log
    def test_join_audit_result(self):
        self.client.login(
            username='testvolunteer',
            password='TestPass123!'
        )

        self.client.post(
            reverse('join_shift', args=[self.shift.id])
        )

        self.assertTrue(
            AuditLog.objects.filter(
                action='JOIN',
                result='SUCCESS'
            ).exists()
        )

    # TEST 14: Registration shift hours
    def test_registration_shift_hours(self):
        self.client.login(
            username='testvolunteer',
            password='TestPass123!'
        )

        self.client.post(
            reverse('join_shift', args=[self.shift.id])
        )

        registration = Registration.objects.get(
            volunteer=self.volunteer,
            shift=self.shift
        )

        self.assertEqual(
            registration.shift_hours,
            3.0
        )

    # TEST 15: Unverified hours before attendance
    def test_verified_hours_before_attendance(self):
        self.client.login(
            username='testvolunteer',
            password='TestPass123!'
        )

        self.client.post(
            reverse('join_shift', args=[self.shift.id])
        )

        registration = Registration.objects.get(
            volunteer=self.volunteer,
            shift=self.shift
        )

        self.assertEqual(
            registration.verified_hours,
            0
        )
