from django.test import TestCase, Client
from django.contrib.auth import get_user_model
from rest_framework_simplejwt.tokens import RefreshToken
import json

User = get_user_model()


class HallManagementTests(TestCase):
    def setUp(self):
        self.client = Client()
        self.mgmt = User.objects.create_user(
            username='ao_halls@drngpit.ac.in', email='ao_halls@drngpit.ac.in', password='pw', role='MANAGEMENT'
        )
        self.fac = User.objects.create_user(
            username='fac_halls@drngpit.ac.in', email='fac_halls@drngpit.ac.in', password='pw', role='FACULTY'
        )
        self.mgmt_tok = str(RefreshToken.for_user(self.mgmt).access_token)
        self.fac_tok = str(RefreshToken.for_user(self.fac).access_token)

    def test_hall_crud_and_permissions(self):
        # Faculty cannot create a hall
        res_forbid = self.client.post(
            '/api/v1/halls/',
            data=json.dumps({'hall_name': 'Blocked Hall', 'capacity': 100, 'location': 'Block A'}),
            content_type='application/json',
            HTTP_AUTHORIZATION=f'Bearer {self.fac_tok}',
        )
        self.assertEqual(res_forbid.status_code, 403)

        # Management creates hall with location & facilities
        res_create = self.client.post(
            '/api/v1/halls/',
            data=json.dumps({
                'hall_name': 'Auditorium X',
                'capacity': 400,
                'location': 'Block X',
                'facilities': 'AC, Projector, Mic',
            }),
            content_type='application/json',
            HTTP_AUTHORIZATION=f'Bearer {self.mgmt_tok}',
        )
        self.assertEqual(res_create.status_code, 201)
        hall_id = res_create.json()['id']

        # Edit hall
        res_edit = self.client.put(
            f'/api/v1/halls/{hall_id}/',
            data=json.dumps({
                'hall_name': 'Auditorium X Updated',
                'capacity': 450,
                'location': 'Block X2',
                'facilities': 'AC, Projector',
            }),
            content_type='application/json',
            HTTP_AUTHORIZATION=f'Bearer {self.mgmt_tok}',
        )
        self.assertEqual(res_edit.status_code, 200)
        self.assertEqual(res_edit.json()['capacity'], 450)

        # Delete hall
        res_del = self.client.delete(
            f'/api/v1/halls/{hall_id}/',
            HTTP_AUTHORIZATION=f'Bearer {self.mgmt_tok}',
        )
        self.assertEqual(res_del.status_code, 204)

    def test_sync_real_halls_catalog_and_dummy_cleanup(self):
        from django.core.management import call_command
        from departments.models import Department, Faculty
        from halls.catalog import REAL_HALLS
        from halls.models import SeminarHall
        from requests.models import FunctionRequest
        from datetime import time

        self.assertEqual(len(REAL_HALLS), 40)
        names = [h['hall_name'] for h in REAL_HALLS]
        self.assertEqual(len(names), len(set(names)))
        self.assertTrue(all(h['capacity'] > 10 for h in REAL_HALLS))

        dept = Department.objects.create(department_name='CSE', department_code='CSE')
        fac = Faculty.objects.create(user=self.fac, department=dept, designation='AP')
        dummy_unused = SeminarHall.objects.create(hall_name='Mini Hall 1', capacity=100, location='B Block')
        dummy_used = SeminarHall.objects.create(hall_name='Main Auditorium', capacity=500, location='A Block')
        req = FunctionRequest.objects.create(
            faculty=fac,
            department=dept,
            function_name='Existing Event',
            function_type='Seminar',
            time_from=time(9, 0),
            time_to=time(12, 0),
            venue=dummy_used,
            organizer_name='Org',
        )

        # Without --remap-legacy: unreferenced dummy deleted, referenced dummy preserved
        call_command('sync_real_halls')
        self.assertFalse(SeminarHall.objects.filter(id=dummy_unused.id).exists())
        self.assertTrue(SeminarHall.objects.filter(id=dummy_used.id).exists())
        self.assertEqual(SeminarHall.objects.count(), 41)

        # With --remap-legacy: referenced dummy remapped onto real D205 - Seminar Hall and removed
        call_command('sync_real_halls', remap_legacy=True)
        req.refresh_from_db()
        self.assertEqual(req.venue.hall_name, 'D205 - Seminar Hall')
        self.assertFalse(SeminarHall.objects.filter(hall_name='Main Auditorium').exists())
        self.assertEqual(SeminarHall.objects.count(), 40)
