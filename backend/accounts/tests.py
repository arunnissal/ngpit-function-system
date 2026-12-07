from django.test import TestCase, Client
from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.core.cache import cache
from rest_framework_simplejwt.tokens import RefreshToken
import json

User = get_user_model()


class SecurityAndAuthTests(TestCase):
    def setUp(self):
        cache.clear()
        self.client = Client()
        self.mgmt = User.objects.create_user(
            username='mgmt@drngpit.ac.in',
            email='mgmt@drngpit.ac.in',
            password='StrongPassword!99',
            role='MANAGEMENT',
        )
        self.faculty = User.objects.create_user(
            username='fac_sec@drngpit.ac.in',
            email='fac_sec@drngpit.ac.in',
            password='StrongPassword!99',
            role='FACULTY',
        )

    def test_seed_data_does_not_overwrite_existing_passwords(self):
        principal = User.objects.create_user(
            username='principal@drngpit.ac.in',
            email='principal@drngpit.ac.in',
            password='CustomSecurePassword!2026',
            role='PRINCIPAL',
        )
        call_command('seed_data')
        principal.refresh_from_db()
        self.assertTrue(principal.check_password('CustomSecurePassword!2026'))
        self.assertFalse(principal.check_password('password123'))

    def test_change_password_validates_strength(self):
        token = str(RefreshToken.for_user(self.faculty).access_token)
        # Weak / numeric / short password rejected
        res_weak = self.client.post(
            '/api/v1/users/change_password/',
            data=json.dumps({'current_password': 'StrongPassword!99', 'new_password': '123'}),
            content_type='application/json',
            HTTP_AUTHORIZATION=f'Bearer {token}',
        )
        self.assertEqual(res_weak.status_code, 400)

        # Strong password accepted
        res_ok = self.client.post(
            '/api/v1/users/change_password/',
            data=json.dumps({'current_password': 'StrongPassword!99', 'new_password': 'NewStrongPass!2026'}),
            content_type='application/json',
            HTTP_AUTHORIZATION=f'Bearer {token}',
        )
        self.assertEqual(res_ok.status_code, 200)
        self.faculty.refresh_from_db()
        self.assertTrue(self.faculty.check_password('NewStrongPass!2026'))
        self.assertTrue(self.faculty.first_login_completed)

    def test_reset_password_does_not_expose_plaintext(self):
        token = str(RefreshToken.for_user(self.mgmt).access_token)
        res = self.client.post(
            f'/api/v1/users/{self.faculty.id}/reset_password/',
            HTTP_AUTHORIZATION=f'Bearer {token}',
        )
        self.assertEqual(res.status_code, 200)
        detail = res.json().get('detail', '')
        self.assertNotIn('fac_sec', detail)
        self.faculty.refresh_from_db()
        self.assertTrue(self.faculty.check_password('fac_sec'))
        self.assertFalse(self.faculty.first_login_completed)

    def test_login_rate_limiting(self):
        cache.clear()
        for i in range(10):
            res = self.client.post(
                '/api/v1/auth/login/',
                data=json.dumps({'username': 'fac_sec@drngpit.ac.in', 'password': 'wrong'}),
                content_type='application/json',
            )
            self.assertEqual(res.status_code, 401, f'Unexpected status on attempt {i+1}: {res.status_code}')

        res_throttled = self.client.post(
            '/api/v1/auth/login/',
            data=json.dumps({'username': 'fac_sec@drngpit.ac.in', 'password': 'wrong'}),
            content_type='application/json',
        )
        self.assertEqual(res_throttled.status_code, 429)

    def test_seed_data_if_empty_skips_when_already_initialized(self):
        from departments.models import Department
        initial_user_count = User.objects.count()
        call_command('seed_data', if_empty=True)
        self.assertEqual(User.objects.count(), initial_user_count)
        self.assertEqual(Department.objects.count(), 0)

    def test_seed_data_if_empty_seeds_when_database_empty(self):
        from departments.models import Department
        User.objects.all().delete()
        Department.objects.all().delete()
        call_command('seed_data', if_empty=True)
        self.assertTrue(User.objects.filter(username='admin').exists())
        self.assertGreater(Department.objects.count(), 0)
