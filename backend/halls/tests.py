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
