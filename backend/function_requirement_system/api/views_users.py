from rest_framework import viewsets, permissions, status
from rest_framework.decorators import action
from rest_framework.response import Response
from django.contrib.auth import get_user_model
from django.db import transaction
from django.db.models import ProtectedError
from departments.models import Department, Faculty, HOD
from requests.models import FunctionRequest
from .serializers import UserSerializer
import openpyxl

User = get_user_model()

class IsSuperuserOnly(permissions.BasePermission):
    def has_permission(self, request, view):
        return request.user.is_authenticated and (request.user.is_superuser or request.user.role == 'MANAGEMENT')

class UserViewSet(viewsets.ModelViewSet):
    serializer_class = UserSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        user = self.request.user
        base_qs = User.objects.select_related(
            'faculty_profile__department',
            'hod_profile__department',
        )
        if user.role == 'HOD':
            hod_profile = getattr(user, 'hod_profile', None)
            if not hod_profile or not hod_profile.department_id:
                return User.objects.none()
            return base_qs.filter(
                faculty_profile__department=hod_profile.department
            ).order_by('id')
        elif user.is_superuser or user.role == 'MANAGEMENT':
            return base_qs.exclude(username__in=['admin', 'admin@drngpit.ac.in']).order_by('id')
        return User.objects.none()

    @transaction.atomic
    def create(self, request, *args, **kwargs):
        if not request.user.is_superuser and request.user.role != 'MANAGEMENT':
            return Response({'detail': 'Not allowed'}, status=status.HTTP_403_FORBIDDEN)
        
        email = (request.data.get('email') or '').strip()
        position = request.data.get('position')
        dept_id = request.data.get('department')
        
        if not email or not position or not dept_id:
            return Response({'detail': 'Missing required fields'}, status=status.HTTP_400_BAD_REQUEST)
            
        if not email.endswith('@drngpit.ac.in'):
            return Response({'detail': 'Mail id must end with @drngpit.ac.in'}, status=status.HTTP_400_BAD_REQUEST)
            
        if User.objects.filter(username=email).exists():
            return Response({'detail': 'User already exists'}, status=status.HTTP_400_BAD_REQUEST)
            
        try:
            dept = Department.objects.get(id=dept_id)
        except (Department.DoesNotExist, ValueError, TypeError):
            return Response({'detail': 'Invalid department specified.'}, status=status.HTTP_400_BAD_REQUEST)

        role_map = {'Staff': 'FACULTY', 'HOD': 'HOD'}
        if position not in role_map:
            return Response({'detail': 'Invalid position specified.'}, status=status.HTTP_400_BAD_REQUEST)
        new_role = role_map[position]

        if new_role == 'HOD' and HOD.objects.filter(department=dept).exists():
            return Response(
                {'detail': f'Department {dept.department_code} already has an HOD assigned.'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        user = User.objects.create(
            username=email,
            email=email,
            role=new_role,
            is_active=True
        )
        user.set_password(email.split('@')[0])
        user.save()
        
        if new_role == 'FACULTY':
            Faculty.objects.create(user=user, department=dept, designation='Staff', contact_number='')
        elif new_role == 'HOD':
            HOD.objects.create(user=user, department=dept)
            
        serializer = self.get_serializer(user)
        return Response(serializer.data, status=status.HTTP_201_CREATED)

    @transaction.atomic
    def update(self, request, *args, **kwargs):
        if not request.user.is_superuser and request.user.role != 'MANAGEMENT':
            return Response({'detail': 'Not allowed'}, status=status.HTTP_403_FORBIDDEN)
            
        user_to_edit = self.get_object()
        position = request.data.get('position')
        dept_id = request.data.get('department')
        
        if user_to_edit.is_superuser or user_to_edit.role in ['DEAN_COMPUTING', 'PRINCIPAL']:
            return Response({'detail': 'Cannot edit high-level users'}, status=status.HTTP_403_FORBIDDEN)
            
        try:
            dept = Department.objects.get(id=dept_id)
        except (Department.DoesNotExist, ValueError, TypeError):
            return Response({'detail': 'Invalid department specified.'}, status=status.HTTP_400_BAD_REQUEST)

        role_map = {'Staff': 'FACULTY', 'HOD': 'HOD'}
        if position not in role_map:
            return Response({'detail': 'Invalid position specified.'}, status=status.HTTP_400_BAD_REQUEST)
        new_role = role_map[position]

        if new_role == 'HOD' and HOD.objects.filter(department=dept).exclude(user=user_to_edit).exists():
            return Response(
                {'detail': f'Department {dept.department_code} already has an HOD assigned.'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        user_to_edit.role = new_role
        user_to_edit.save(update_fields=['role'])
        
        if new_role == 'FACULTY':
            # Remove HOD assignment if demoted, but never delete Faculty (preserves historical FunctionRequests)
            HOD.objects.filter(user=user_to_edit).delete()
            Faculty.objects.update_or_create(
                user=user_to_edit,
                defaults={'department': dept, 'designation': 'Staff'}
            )
        elif new_role == 'HOD':
            # Preserve any existing Faculty profile so historical FunctionRequests remain intact
            HOD.objects.update_or_create(
                user=user_to_edit,
                defaults={'department': dept}
            )

        user_to_edit = self.get_queryset().get(pk=user_to_edit.pk)
        serializer = self.get_serializer(user_to_edit)
        return Response(serializer.data)

    @action(detail=False, methods=['post'], permission_classes=[IsSuperuserOnly])
    def bulk_add(self, request):
        excel_file = request.FILES.get('excel_file')
        if not excel_file:
            return Response({'detail': 'Please upload an Excel (.xlsx) file.'}, status=status.HTTP_400_BAD_REQUEST)

        filename = (excel_file.name or '').lower()
        if not filename.endswith('.xlsx'):
            return Response({'detail': 'Only .xlsx Excel files are supported.'}, status=status.HTTP_400_BAD_REQUEST)

        if excel_file.size and excel_file.size > 5 * 1024 * 1024:
            return Response({'detail': 'Excel file size must not exceed 5 MB.'}, status=status.HTTP_400_BAD_REQUEST)

        try:
            wb = openpyxl.load_workbook(excel_file, read_only=True, data_only=True)
            ws = wb.active
            rows_iter = ws.iter_rows(values_only=True)
            try:
                header_row = next(rows_iter)
            except StopIteration:
                wb.close()
                return Response({'detail': 'Uploaded Excel file is empty.'}, status=status.HTTP_400_BAD_REQUEST)

            headers = [str(cell).strip() if cell is not None else '' for cell in header_row]
            required_cols = ['Full Name', 'Email', 'Department Code', 'Position']
            if not all(col in headers for col in required_cols):
                wb.close()
                return Response({'detail': f"Excel must contain: {', '.join(required_cols)}"}, status=status.HTTP_400_BAD_REQUEST)

            col_idx = {col: headers.index(col) for col in required_cols}
            depts_by_code = {d.department_code.upper(): d for d in Department.objects.all()}
            existing_usernames = set(User.objects.values_list('username', flat=True))
            hod_dept_ids = set(HOD.objects.values_list('department_id', flat=True))

            success_count = 0
            error_count = 0

            with transaction.atomic():
                for row in rows_iter:
                    if not row or all(cell is None or str(cell).strip() == '' for cell in row):
                        continue

                    def cell_str(col_name):
                        idx = col_idx[col_name]
                        val = row[idx] if idx < len(row) else None
                        return str(val).strip() if val is not None else ''

                    full_name = cell_str('Full Name')
                    staff_email = cell_str('Email')
                    dept_code = cell_str('Department Code').upper()
                    position = cell_str('Position')

                    if not staff_email or staff_email.lower() == 'nan':
                        continue
                    if not staff_email.endswith('@drngpit.ac.in'):
                        error_count += 1
                        continue
                    if staff_email in existing_usernames:
                        error_count += 1
                        continue

                    dept = depts_by_code.get(dept_code)
                    if not dept:
                        error_count += 1
                        continue

                    role_map = {'Staff': 'FACULTY', 'HOD': 'HOD'}
                    new_role = role_map.get(position, 'FACULTY')
                    if new_role == 'HOD' and dept.id in hod_dept_ids:
                        error_count += 1
                        continue

                    first_name = full_name.split()[0] if full_name else ''
                    last_name = ' '.join(full_name.split()[1:]) if full_name and len(full_name.split()) > 1 else ''

                    user = User.objects.create(
                        username=staff_email,
                        email=staff_email,
                        first_name=first_name,
                        last_name=last_name,
                        role=new_role,
                        is_active=True
                    )
                    user.set_password(staff_email.split('@')[0])
                    user.save()
                    existing_usernames.add(staff_email)

                    if new_role == 'FACULTY':
                        Faculty.objects.create(user=user, department=dept, designation='Staff', contact_number='')
                    elif new_role == 'HOD':
                        HOD.objects.create(user=user, department=dept)
                        hod_dept_ids.add(dept.id)

                    success_count += 1

            wb.close()
            return Response({'detail': f'Successfully imported {success_count} users. Failed/Skipped: {error_count}'})
        except Exception:
            return Response({'detail': 'Failed to process Excel file. Please verify the file format and columns.'}, status=status.HTTP_400_BAD_REQUEST)

    @action(detail=False, methods=['post'], permission_classes=[permissions.IsAuthenticated])
    def change_password(self, request):
        from django.contrib.auth import update_session_auth_hash
        from django.contrib.auth.password_validation import validate_password
        from django.core.exceptions import ValidationError

        user = request.user
        current_password = request.data.get('current_password')
        new_password = request.data.get('new_password')

        if not current_password or not new_password:
            return Response({'detail': 'Both current and new passwords are required.'}, status=status.HTTP_400_BAD_REQUEST)

        if not user.check_password(current_password):
            return Response({'detail': 'Incorrect current password.'}, status=status.HTTP_400_BAD_REQUEST)

        try:
            validate_password(new_password, user=user)
        except ValidationError as exc:
            return Response({'detail': ' '.join(exc.messages)}, status=status.HTTP_400_BAD_REQUEST)

        user.set_password(new_password)
        user.first_login_completed = True
        user.save(update_fields=['password', 'first_login_completed'])

        update_session_auth_hash(request, user)

        return Response({'detail': 'Password changed successfully.'})

    @action(detail=True, methods=['post'], permission_classes=[IsSuperuserOnly])
    def reset_password(self, request, pk=None):
        user = self.get_object()
        # Reset password to the part of the email before @ without echoing secret in response
        default_password = (user.email or user.username).split('@')[0]
        user.set_password(default_password)
        user.first_login_completed = False
        user.save(update_fields=['password', 'first_login_completed'])
        return Response({'detail': 'Password has been reset to the institutional default. Ask the user to sign in and change it immediately.'})

    def destroy(self, request, *args, **kwargs):
        if not request.user.is_superuser and request.user.role != 'MANAGEMENT':
            return Response({'detail': 'Not allowed'}, status=status.HTTP_403_FORBIDDEN)
        user_to_delete = self.get_object()
        if user_to_delete.is_superuser or user_to_delete.role in ['DEAN_COMPUTING', 'PRINCIPAL']:
            return Response({'detail': 'Cannot delete high-level users'}, status=status.HTTP_403_FORBIDDEN)
        if user_to_delete == request.user:
            return Response({'detail': 'Cannot delete your own account.'}, status=status.HTTP_400_BAD_REQUEST)

        has_requests = FunctionRequest.objects.filter(faculty__user=user_to_delete).exists()
        if has_requests:
            user_to_delete.is_active = False
            user_to_delete.save(update_fields=['is_active'])
            return Response(
                {
                    'detail': 'User has historical function requests and was deactivated instead of deleted to preserve records.',
                    'deactivated': True,
                },
                status=status.HTTP_200_OK,
            )
        try:
            return super().destroy(request, *args, **kwargs)
        except ProtectedError:
            user_to_delete.is_active = False
            user_to_delete.save(update_fields=['is_active'])
            return Response(
                {
                    'detail': 'User has protected historical records and was deactivated instead.',
                    'deactivated': True,
                },
                status=status.HTTP_200_OK,
            )
