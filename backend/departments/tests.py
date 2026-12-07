from django.test import TestCase, Client
from django.contrib.auth import get_user_model
from django.db.models import ProtectedError
from rest_framework_simplejwt.tokens import RefreshToken
from departments.models import Department, HOD, Faculty
from requests.models import FunctionRequest
from approvals.models import ApprovalLog
import json

User = get_user_model()


class DataIntegrityAndUserManagementTests(TestCase):
    def setUp(self):
        self.client = Client()
        self.dept_cse = Department.objects.create(department_code='CSE', department_name='Computer Science')
        self.dept_ece = Department.objects.create(department_code='ECE', department_name='Electronics')
        self.dept_mech = Department.objects.create(department_code='MECH', department_name='Mechanical')

        self.mgmt = User.objects.create_user(
            username='ao@drngpit.ac.in', email='ao@drngpit.ac.in', password='pw', role='MANAGEMENT'
        )
        self.hod_cse_user = User.objects.create_user(
            username='hod_cse@drngpit.ac.in', email='hod_cse@drngpit.ac.in', password='pw', role='HOD'
        )
        HOD.objects.create(user=self.hod_cse_user, department=self.dept_cse)

        self.fac_user = User.objects.create_user(
            username='fac1@drngpit.ac.in', email='fac1@drngpit.ac.in', password='pw', role='FACULTY'
        )
        self.fac = Faculty.objects.create(
            user=self.fac_user, department=self.dept_cse, designation='Assistant Professor', contact_number='9876543210'
        )

        self.req = FunctionRequest.objects.create(
            faculty=self.fac,
            department=self.dept_cse,
            function_name='Preserved Seminar',
            function_type='Seminar',
            time_from='09:00:00',
            time_to='12:00:00',
            status='APPROVED',
        )
        ApprovalLog.objects.create(
            function_request=self.req, approver=self.hod_cse_user, stage='HOD', status='APPROVED', remarks='OK'
        )

        self.mgmt_tok = str(RefreshToken.for_user(self.mgmt).access_token)
        self.hod_tok = str(RefreshToken.for_user(self.hod_cse_user).access_token)

    def test_faculty_protect_prevents_direct_cascade_delete(self):
        with self.assertRaises(ProtectedError):
            self.fac.delete()
        self.assertTrue(FunctionRequest.objects.filter(id=self.req.id).exists())

    def test_reassigning_faculty_department_preserves_historical_requests(self):
        res = self.client.put(
            f'/api/v1/users/{self.fac_user.id}/',
            data=json.dumps({'position': 'Staff', 'department': self.dept_ece.id}),
            content_type='application/json',
            HTTP_AUTHORIZATION=f'Bearer {self.mgmt_tok}',
        )
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.json().get('department_id'), self.dept_ece.id)
        self.assertTrue(FunctionRequest.objects.filter(id=self.req.id).exists())
        self.assertEqual(ApprovalLog.objects.filter(function_request=self.req).count(), 1)

    def test_promoting_faculty_with_requests_to_hod_preserves_requests_and_blocks_conflict(self):
        # Conflict: CSE already has an HOD -> 400 Bad Request, not 500
        res_conflict = self.client.put(
            f'/api/v1/users/{self.fac_user.id}/',
            data=json.dumps({'position': 'HOD', 'department': self.dept_cse.id}),
            content_type='application/json',
            HTTP_AUTHORIZATION=f'Bearer {self.mgmt_tok}',
        )
        self.assertEqual(res_conflict.status_code, 400)

        # Valid promotion to MECH HOD -> succeeds and preserves historical FunctionRequests
        res_ok = self.client.put(
            f'/api/v1/users/{self.fac_user.id}/',
            data=json.dumps({'position': 'HOD', 'department': self.dept_mech.id}),
            content_type='application/json',
            HTTP_AUTHORIZATION=f'Bearer {self.mgmt_tok}',
        )
        self.assertEqual(res_ok.status_code, 200)
        self.assertTrue(FunctionRequest.objects.filter(id=self.req.id).exists())

    def test_deleting_user_with_requests_soft_deactivates(self):
        res = self.client.delete(
            f'/api/v1/users/{self.fac_user.id}/',
            HTTP_AUTHORIZATION=f'Bearer {self.mgmt_tok}',
        )
        self.assertEqual(res.status_code, 200)
        self.assertTrue(res.json().get('deactivated'))
        self.fac_user.refresh_from_db()
        self.assertFalse(self.fac_user.is_active)
        self.assertTrue(FunctionRequest.objects.filter(id=self.req.id).exists())

    def test_hod_without_profile_safe_and_hod_cannot_create_request(self):
        orphan_hod = User.objects.create_user(
            username='orphan_hod@drngpit.ac.in', email='orphan_hod@drngpit.ac.in', password='pw', role='HOD'
        )
        orphan_tok = str(RefreshToken.for_user(orphan_hod).access_token)
        res_users = self.client.get('/api/v1/users/', HTTP_AUTHORIZATION=f'Bearer {orphan_tok}')
        self.assertEqual(res_users.status_code, 200)
        payload = res_users.json()
        users_list = payload.get('results', payload) if isinstance(payload, dict) else payload
        self.assertEqual(users_list, [])

        # Neither HOD nor orphan HOD can create FunctionRequests
        for tok in (self.hod_tok, orphan_tok):
            res_create = self.client.post(
                '/api/v1/requests/',
                data=json.dumps({'function_name': 'Blocked'}),
                content_type='application/json',
                HTTP_AUTHORIZATION=f'Bearer {tok}',
            )
            self.assertEqual(res_create.status_code, 403)

    def test_bulk_add_openpyxl_and_validation(self):
        import io
        import openpyxl
        from django.core.files.uploadedfile import SimpleUploadedFile

        wb = openpyxl.Workbook()
        ws = wb.active
        ws.append(['Full Name', 'Email', 'Department Code', 'Position'])
        ws.append(['Dr. New Faculty', 'newfac@drngpit.ac.in', 'ECE', 'Staff'])
        ws.append(['Bad Domain', 'bad@gmail.com', 'ECE', 'Staff'])
        buf = io.BytesIO()
        wb.save(buf)
        buf.seek(0)

        xlsx = SimpleUploadedFile(
            'staff.xlsx',
            buf.read(),
            content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
        )
        res = self.client.post(
            '/api/v1/users/bulk_add/',
            {'excel_file': xlsx},
            HTTP_AUTHORIZATION=f'Bearer {self.mgmt_tok}',
        )
        self.assertEqual(res.status_code, 200)
        self.assertIn('Successfully imported 1 users', res.json()['detail'])
        self.assertTrue(User.objects.filter(username='newfac@drngpit.ac.in', role='FACULTY').exists())
        self.assertFalse(User.objects.filter(username='bad@gmail.com').exists())

