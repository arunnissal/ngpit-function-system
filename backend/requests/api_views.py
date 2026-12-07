from rest_framework import viewsets, permissions, status
from rest_framework.response import Response
from rest_framework.decorators import action
from django.db import transaction
from django.db.models import Prefetch, Count
from halls.models import SeminarHall
from .models import FunctionRequest
from .serializers import (
    FunctionRequestDetailSerializer,
    FunctionRequestListSerializer,
    PublicCalendarRequestSerializer,
)
from approvals.models import ApprovalLog
from .utils import check_double_booking
from .permissions import IsFacultyOwner, IsHODDepartment, IsDeanComputing, IsManagementAO, IsPrincipal

def check_unauthorized_edits(user_role, existing_data, incoming_data):
    """
    Returns a list of unauthorized fields that the user tried to modify,
    based on the college responsibility-based editing policy.
    """
    changed_blocked_fields = []
    
    logistics_nested = {'guest_house', 'refreshment', 'power_camera', 'memento', 'transport'}
    academic_main = {
        'function_name', 'function_type', 'start_date', 'end_date', 'number_of_days',
        'time_from', 'time_to', 'type_of_training', 'number_of_students', 'class_name',
        'student_transport_required', 'student_transport_details',
        'organizer_name', 'organizer_contact', 'chief_guest_name', 'chief_guest_designation',
        'chief_guest_organization'
    }
    
    def normalize(val, field_name=''):
        if val is None or val == 'None' or val == '':
            return ''
        if isinstance(val, bool):
            return 'true' if val else 'false'
        s = str(val).strip()
        if field_name in (
            'time_from', 'time_to', 'required_time',
            'student_required_time', 'lunch_required_time',
            'pickup_time', 'drop_time'
        ) and len(s) >= 5 and s[2] == ':':
            return s[:5]
        return s

    if user_role == 'HOD':
        # Blocked: venue, and all logistics nested models
        if 'venue' in incoming_data:
            existing_venue = existing_data.get('venue')
            incoming_venue = incoming_data.get('venue')
            if normalize(existing_venue, 'venue') != normalize(incoming_venue, 'venue'):
                changed_blocked_fields.append('venue')
                
        for nested in logistics_nested:
            if nested in incoming_data and isinstance(incoming_data[nested], dict):
                exist_nested = existing_data.get(nested) or {}
                inc_nested = incoming_data[nested]
                for key, val in inc_nested.items():
                    if key != 'id':
                        exist_val = exist_nested.get(key)
                        if normalize(exist_val, key) != normalize(val, key):
                            changed_blocked_fields.append(f"{nested}.{key}")

    elif user_role == 'DEAN_COMPUTING':
        # Dean can ONLY edit: function_name, function_type, type_of_training
        blocked_main = academic_main - {'function_name', 'function_type', 'type_of_training'}
        blocked_main.add('venue')
        
        for field in blocked_main:
            if field in incoming_data:
                exist_val = existing_data.get(field)
                inc_val = incoming_data.get(field)
                if normalize(exist_val, field) != normalize(inc_val, field):
                    changed_blocked_fields.append(field)
                    
        for nested in logistics_nested:
            if nested in incoming_data and isinstance(incoming_data[nested], dict):
                exist_nested = existing_data.get(nested) or {}
                inc_nested = incoming_data[nested]
                for key, val in inc_nested.items():
                    if key != 'id':
                        exist_val = exist_nested.get(key)
                        if normalize(exist_val, key) != normalize(val, key):
                            changed_blocked_fields.append(f"{nested}.{key}")
                            
    elif user_role == 'MANAGEMENT':
        # Management must NOT edit academic main fields
        for field in academic_main:
            if field in incoming_data:
                exist_val = existing_data.get(field)
                inc_val = incoming_data.get(field)
                if normalize(exist_val, field) != normalize(inc_val, field):
                    changed_blocked_fields.append(field)
                    
    elif user_role == 'PRINCIPAL':
        # Principal can edit NOTHING
        all_main = academic_main | {'venue'}
        for field in all_main:
            if field in incoming_data:
                exist_val = existing_data.get(field)
                inc_val = incoming_data.get(field)
                if normalize(exist_val, field) != normalize(inc_val, field):
                    changed_blocked_fields.append(field)
        for nested in logistics_nested:
            if nested in incoming_data and isinstance(incoming_data[nested], dict):
                exist_nested = existing_data.get(nested) or {}
                inc_nested = incoming_data[nested]
                for key, val in inc_nested.items():
                    if key != 'id':
                        exist_val = exist_nested.get(key)
                        if normalize(exist_val, key) != normalize(val, key):
                            changed_blocked_fields.append(f"{nested}.{key}")
                            
    return changed_blocked_fields

class FunctionRequestViewSet(viewsets.ModelViewSet):
    serializer_class = FunctionRequestDetailSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_serializer_class(self):
        if self.action == 'list' and self.request.query_params.get('all_approved') == 'true':
            return PublicCalendarRequestSerializer
        if self.action in ('list', 'queue'):
            return FunctionRequestListSerializer
        return FunctionRequestDetailSerializer

    def get_permissions(self):
        if self.action in ['create', 'destroy']:
            return [IsFacultyOwner()]
        return super().get_permissions()

    def _base_queryset(self, include_nested=True):
        qs = FunctionRequest.objects.select_related('faculty__user', 'department', 'venue')
        if include_nested:
            qs = qs.prefetch_related(
                'guest_house',
                'refreshment',
                'transport',
                'power_camera',
                'memento',
                Prefetch(
                    'approval_logs',
                    queryset=ApprovalLog.objects.select_related('approver').order_by('timestamp')
                ),
            )
        return qs.order_by('-created_at')

    def get_queryset(self):
        user = self.request.user
        include_nested = self.action not in ('list', 'queue', 'stats')
        queryset = self._base_queryset(include_nested=include_nested)
        
        if self.request.query_params.get('all_approved') == 'true':
            return queryset.filter(status='APPROVED')
            
        if user.role == 'FACULTY':
            faculty_profile = getattr(user, 'faculty_profile', None)
            if not faculty_profile:
                return FunctionRequest.objects.none()
            return queryset.filter(faculty=faculty_profile)
        elif user.role == 'HOD':
            hod_profile = getattr(user, 'hod_profile', None)
            if not hod_profile:
                return FunctionRequest.objects.none()
            return queryset.filter(department=hod_profile.department)
        elif user.role == 'DEAN_COMPUTING':
            # Can only access requests from CSE, CSE(CS), AIDS, IT, CSBS
            computing_depts = ['CSE', 'CSE(CS)', 'AIDS', 'IT', 'CSBS']
            return queryset.filter(department__department_code__in=computing_depts)
        elif user.role == 'PRINCIPAL':
            return queryset
        return queryset

    @action(detail=False, methods=['get'])
    def stats(self, request):
        user = request.user
        qs = self.get_queryset()
        counts = {row['status']: row['total'] for row in qs.values('status').annotate(total=Count('id'))}

        approved = counts.get('APPROVED', 0)
        rejected = counts.get('REJECTED', 0)
        cancelled = counts.get('CANCELLED', 0)
        returned = counts.get('RETURNED_FOR_CORRECTION', 0)
        draft = counts.get('DRAFT', 0)

        if user.role == 'MANAGEMENT' or user.is_superuser:
            pending = counts.get('PENDING_MANAGEMENT', 0) + counts.get('PENDING_FINAL_CONFIRMATION', 0)
        elif user.role == 'PRINCIPAL':
            pending = counts.get('PENDING_PRINCIPAL', 0)
        elif user.role == 'DEAN_COMPUTING':
            pending = counts.get('PENDING_DEAN', 0)
        elif user.role == 'HOD':
            pending = counts.get('PENDING_HOD', 0)
        else:
            pending = (
                counts.get('PENDING_HOD', 0)
                + counts.get('PENDING_DEAN', 0)
                + counts.get('PENDING_MANAGEMENT', 0)
                + counts.get('PENDING_PRINCIPAL', 0)
                + counts.get('PENDING_FINAL_CONFIRMATION', 0)
                + returned
            )

        return Response({
            'pending': pending,
            'approved': approved,
            'rejected': rejected,
            'cancelled': cancelled,
            'returned': returned,
            'draft': draft,
            'total': sum(counts.values()),
        })

    @action(detail=False, methods=['get'])
    def queue(self, request):
        user = request.user
        base_qs = self._base_queryset(include_nested=False)
        queryset = FunctionRequest.objects.none()
        
        if user.role == 'HOD':
            hod_profile = getattr(user, 'hod_profile', None)
            if hod_profile:
                queryset = base_qs.filter(department=hod_profile.department, status='PENDING_HOD')
        elif user.role == 'DEAN_COMPUTING':
            computing_depts = ['CSE', 'CSE(CS)', 'AIDS', 'IT', 'CSBS']
            queryset = base_qs.filter(
                department__department_code__in=computing_depts, 
                status='PENDING_DEAN'
            )
        elif user.role == 'MANAGEMENT':
            queryset = base_qs.filter(status__in=['PENDING_MANAGEMENT', 'PENDING_FINAL_CONFIRMATION'])
        elif user.role == 'PRINCIPAL':
            queryset = base_qs.filter(status='PENDING_PRINCIPAL')

        page = self.paginate_queryset(queryset)
        if page is not None:
            serializer = self.get_serializer(page, many=True)
            return self.get_paginated_response(serializer.data)

        serializer = self.get_serializer(queryset, many=True)
        return Response(serializer.data)

    def create(self, request, *args, **kwargs):
        if request.user.role != 'FACULTY':
            return Response(
                {'detail': 'Only Faculty users can create function requests.'},
                status=status.HTTP_403_FORBIDDEN
            )
        if not getattr(request.user, 'faculty_profile', None):
            return Response(
                {'detail': 'Faculty profile is not configured for this user.'},
                status=status.HTTP_400_BAD_REQUEST
            )
        return super().create(request, *args, **kwargs)

    def perform_create(self, serializer):
        user = self.request.user
        faculty = getattr(user, 'faculty_profile', None)
        if not faculty:
            from rest_framework.exceptions import ValidationError
            raise ValidationError({'detail': 'Faculty profile is not configured for this user.'})
        dept = faculty.department
        status_val = self.request.data.get('status', 'PENDING_HOD')
        if status_val not in ['DRAFT', 'PENDING_HOD']:
            status_val = 'PENDING_HOD'
            
        serializer.save(faculty=faculty, department=dept, status=status_val)
        
        # Log to audit trail
        ApprovalLog.objects.create(
            function_request=serializer.instance,
            approver=user,
            stage='FACULTY',
            status='SUBMITTED' if status_val == 'PENDING_HOD' else 'DRAFT',
            remarks='Draft created' if status_val == 'DRAFT' else 'Request submitted to HOD'
        )

        if status_val == 'PENDING_HOD':
            from .notifications import send_hod_submission_notification
            send_hod_submission_notification(serializer.instance)

    def update(self, request, *args, **kwargs):
        req = self.get_object()
        user = request.user
        
        # Enforce server-side role-based editing constraints
        if user.role == 'FACULTY':
            if req.faculty != user.faculty_profile:
                return Response({"detail": "You do not own this request."}, status=status.HTTP_403_FORBIDDEN)
            if req.status not in ['DRAFT', 'RETURNED_FOR_CORRECTION']:
                return Response({"detail": "You can only edit draft requests or requests returned for correction."}, status=status.HTTP_403_FORBIDDEN)
        elif user.role == 'HOD':
            if req.department != user.hod_profile.department:
                return Response({"detail": "You cannot edit requests from other departments."}, status=status.HTTP_403_FORBIDDEN)
            if req.status != 'PENDING_HOD':
                return Response({"detail": "You can only edit requests during HOD review stage."}, status=status.HTTP_403_FORBIDDEN)
        elif user.role == 'DEAN_COMPUTING':
            computing_depts = ['CSE', 'CSE(CS)', 'AIDS', 'IT', 'CSBS']
            if req.department.department_code.upper() not in computing_depts:
                return Response({"detail": "You cannot edit requests outside Computing cluster."}, status=status.HTTP_403_FORBIDDEN)
            if req.status != 'PENDING_DEAN':
                return Response({"detail": "You can only edit requests during Dean review stage."}, status=status.HTTP_403_FORBIDDEN)
        elif user.role == 'MANAGEMENT':
            if req.status not in ['PENDING_MANAGEMENT', 'PENDING_FINAL_CONFIRMATION']:
                return Response({"detail": "You can only edit requests during Management review stages."}, status=status.HTTP_403_FORBIDDEN)
        elif user.role == 'PRINCIPAL':
            if req.status != 'PENDING_PRINCIPAL':
                return Response({"detail": "You can only edit requests during Principal review stage."}, status=status.HTTP_403_FORBIDDEN)
        elif not user.is_superuser:
            return Response({"detail": "Not authorized to modify this request."}, status=status.HTTP_403_FORBIDDEN)

        # Enforce responsibility-based editing policy (validate field-level changes)
        existing_serializer = self.get_serializer(req)
        unauthorized_changes = check_unauthorized_edits(user.role, existing_serializer.data, request.data)
        if unauthorized_changes:
            return Response(
                {"detail": f"You do not have permission to modify these responsibility-blocked fields: {', '.join(unauthorized_changes)}"},
                status=status.HTTP_403_FORBIDDEN
            )
            
        # Capture previous state of fields to track modifications
        old_values = {}
        fields_to_track = [
            'function_name', 'function_type', 'start_date', 'end_date', 'time_from', 'time_to',
            'venue', 'number_of_students', 'class_name', 'organizer_name', 'organizer_contact',
            'chief_guest_name', 'chief_guest_designation', 'chief_guest_organization'
        ]
        for field in fields_to_track:
            old_values[field] = getattr(req, field)
            
        is_resubmit = request.data.get('resubmit', False)
        
        serializer = self.get_serializer(req, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        updated_instance = serializer.save()
        
        # Determine changed fields for audit trail
        changes = []
        for field in fields_to_track:
            old_val = old_values[field]
            new_val = getattr(updated_instance, field)
            
            if field == 'venue':
                old_id = old_val.id if old_val else None
                new_id = new_val.id if new_val else None
                if old_id != new_id:
                    old_name = old_val.hall_name if old_val else 'None'
                    new_name = new_val.hall_name if new_val else 'None'
                    changes.append(f"Venue (from '{old_name}' to '{new_name}')")
            else:
                if str(old_val) != str(new_val):
                    field_name = field.replace('_', ' ').title()
                    changes.append(f"{field_name} (from '{old_val}' to '{new_val}')")
                    
        # Log to timeline audit trail if fields changed by an approver
        if changes and user.role != 'FACULTY':
            remarks = request.data.get('remarks', 'Administrative modification')
            change_description = ", ".join(changes)
            
            ApprovalLog.objects.create(
                function_request=updated_instance,
                approver=user,
                stage=user.role,
                status='MODIFIED',
                remarks=f"Modified: {change_description}. Remarks: {remarks}"
            )
            
        if is_resubmit and user.role == 'FACULTY':
            old_status = updated_instance.status
            if old_status == 'RETURNED_FOR_CORRECTION':
                new_status = updated_instance.previous_status or 'PENDING_HOD'
                updated_instance.status = new_status
                updated_instance.previous_status = None
            else:
                new_status = 'PENDING_HOD'
                updated_instance.status = new_status
            updated_instance.save()
            
            # Log resubmission
            ApprovalLog.objects.create(
                function_request=updated_instance,
                approver=user,
                stage='FACULTY',
                status='RESUBMITTED',
                remarks='Request resubmitted after changes'
            )
            
            from .notifications import send_resubmission_notification
            send_resubmission_notification(updated_instance, new_status)
            
        return Response(self.get_serializer(updated_instance).data)

    @action(detail=True, methods=['post'])
    def approve(self, request, pk=None):
        role = request.user.role
        remarks = request.data.get('remarks', '')

        # Strictly verify HOD, Dean, Management, Principal role permissions using custom DRF classes
        if role == 'HOD':
            perm = IsHODDepartment()
        elif role == 'DEAN_COMPUTING':
            perm = IsDeanComputing()
        elif role == 'MANAGEMENT':
            perm = IsManagementAO()
        elif role == 'PRINCIPAL':
            perm = IsPrincipal()
        else:
            return Response({"detail": "Not authorized to approve requests."}, status=status.HTTP_403_FORBIDDEN)

        with transaction.atomic():
            req = self.get_object()
            if not perm.has_object_permission(request, self, req):
                return Response({"detail": "Permission denied for this request context."}, status=status.HTTP_403_FORBIDDEN)

            if req.venue_id:
                SeminarHall.objects.select_for_update().filter(pk=req.venue_id).first()
            req = FunctionRequest.objects.select_for_update().select_related('department', 'venue', 'faculty__user').get(pk=req.pk)

            new_status = ''
            if role == 'HOD' and req.status == 'PENDING_HOD':
                computing_depts = ['CSE', 'CSE(CS)', 'AIDS', 'IT', 'CSBS']
                if req.department.department_code.upper() in computing_depts:
                    new_status = 'PENDING_DEAN'
                else:
                    new_status = 'PENDING_MANAGEMENT'
            elif role == 'DEAN_COMPUTING' and req.status == 'PENDING_DEAN':
                new_status = 'PENDING_MANAGEMENT'
            elif role == 'MANAGEMENT' and req.status == 'PENDING_MANAGEMENT':
                if not req.venue:
                    return Response(
                        {"detail": "Please assign a seminar hall before approving this request."},
                        status=status.HTTP_400_BAD_REQUEST
                    )
                if check_double_booking(req.venue, req.start_date, req.end_date, req.time_from, req.time_to, exclude_req_id=req.id):
                    return Response({"detail": "This seminar hall is already booked for the selected date and time range."}, status=status.HTTP_400_BAD_REQUEST)
                new_status = 'PENDING_PRINCIPAL'
            elif role == 'PRINCIPAL' and req.status == 'PENDING_PRINCIPAL':
                if check_double_booking(req.venue, req.start_date, req.end_date, req.time_from, req.time_to, exclude_req_id=req.id):
                    return Response({"detail": "This seminar hall is already booked for the selected date and time range."}, status=status.HTTP_400_BAD_REQUEST)
                new_status = 'PENDING_FINAL_CONFIRMATION'
            else:
                return Response({"detail": "You cannot approve this request at its current stage."}, status=status.HTTP_400_BAD_REQUEST)

            req.status = new_status
            req.save(update_fields=['status', 'updated_at'])

            ApprovalLog.objects.create(
                function_request=req,
                approver=request.user,
                stage=role,
                status='APPROVED',
                remarks=remarks
            )

        if new_status == 'PENDING_FINAL_CONFIRMATION':
            from .notifications import send_management_confirmation_notification
            send_management_confirmation_notification(req)
        elif new_status == 'PENDING_DEAN':
            from .notifications import send_dean_notification
            send_dean_notification(req)
        elif new_status == 'PENDING_MANAGEMENT':
            from .notifications import send_management_notification
            send_management_notification(req)
        elif new_status == 'PENDING_PRINCIPAL':
            from .notifications import send_principal_notification
            send_principal_notification(req)

        from .notifications import send_faculty_stage_progress_notification
        send_faculty_stage_progress_notification(req, role, new_status, remarks)

        return Response({"status": "approved", "new_status": new_status})

    @action(detail=True, methods=['post'])
    def confirm_booking(self, request, pk=None):
        user = request.user
        remarks = request.data.get('remarks', 'Booking confirmed by Management')

        if user.role != 'MANAGEMENT' and not user.is_superuser:
            return Response({"detail": "Only Management is authorized to confirm bookings."}, status=status.HTTP_403_FORBIDDEN)

        with transaction.atomic():
            req = self.get_object()
            if req.venue_id:
                SeminarHall.objects.select_for_update().filter(pk=req.venue_id).first()
            req = FunctionRequest.objects.select_for_update().select_related('department', 'venue', 'faculty__user').get(pk=req.pk)

            if req.status != 'PENDING_FINAL_CONFIRMATION':
                return Response({"detail": "Request must be in Pending Final Confirmation stage to confirm booking."}, status=status.HTTP_400_BAD_REQUEST)

            if check_double_booking(req.venue, req.start_date, req.end_date, req.time_from, req.time_to, exclude_req_id=req.id):
                return Response({"detail": "This seminar hall is already booked for the selected date and time range."}, status=status.HTTP_400_BAD_REQUEST)

            req.status = 'APPROVED'
            req.save(update_fields=['status', 'updated_at'])

            ApprovalLog.objects.create(
                function_request=req,
                approver=user,
                stage='MANAGEMENT',
                status='APPROVED',
                remarks=remarks
            )

        from .notifications import send_faculty_confirmed_notification
        send_faculty_confirmed_notification(req)

        return Response({"status": "confirmed", "new_status": "APPROVED"})

    @action(detail=True, methods=['post'])
    def reject(self, request, pk=None):
        req = self.get_object()
        role = request.user.role
        remarks = request.data.get('remarks', '')

        if role not in ['HOD', 'DEAN_COMPUTING', 'MANAGEMENT', 'PRINCIPAL'] and not request.user.is_superuser:
            return Response({"detail": "Not authorized to reject requests."}, status=status.HTTP_403_FORBIDDEN)

        allowed_statuses_by_role = {
            'HOD': {'PENDING_HOD'},
            'DEAN_COMPUTING': {'PENDING_DEAN'},
            'MANAGEMENT': {'PENDING_MANAGEMENT', 'PENDING_FINAL_CONFIRMATION'},
            'PRINCIPAL': {'PENDING_PRINCIPAL'},
        }
        terminal_statuses = {'APPROVED', 'REJECTED', 'CANCELLED'}

        if req.status in terminal_statuses:
            return Response(
                {"detail": f"Cannot reject a request that is already {req.status}."},
                status=status.HTTP_400_BAD_REQUEST
            )
        if not request.user.is_superuser and req.status not in allowed_statuses_by_role.get(role, set()):
            return Response(
                {"detail": "You cannot reject this request at its current stage."},
                status=status.HTTP_400_BAD_REQUEST
            )

        # HOD/Dean department checks
        if role == 'HOD':
            perm = IsHODDepartment()
        elif role == 'DEAN_COMPUTING':
            perm = IsDeanComputing()
        elif role == 'MANAGEMENT':
            perm = IsManagementAO()
        elif role == 'PRINCIPAL':
            perm = IsPrincipal()
            
        if role in ['HOD', 'DEAN_COMPUTING'] and not perm.has_object_permission(request, self, req):
            return Response({"detail": "Permission denied for this request context."}, status=status.HTTP_403_FORBIDDEN)

        req.status = 'REJECTED'
        req.save()

        ApprovalLog.objects.create(
            function_request=req,
            approver=request.user,
            stage=role,
            status='REJECTED',
            remarks=remarks
        )

        from .notifications import send_faculty_rejection_notification
        send_faculty_rejection_notification(req, remarks)

        return Response({"status": "rejected", "new_status": "REJECTED"})

    @action(detail=True, methods=['post'])
    def return_for_correction(self, request, pk=None):
        req = self.get_object()
        role = request.user.role
        remarks = request.data.get('remarks', '')

        if role not in ['HOD', 'DEAN_COMPUTING', 'MANAGEMENT', 'PRINCIPAL'] and not request.user.is_superuser:
            return Response({"detail": "Not authorized to return requests for correction."}, status=status.HTTP_403_FORBIDDEN)

        allowed_statuses_by_role = {
            'HOD': {'PENDING_HOD'},
            'DEAN_COMPUTING': {'PENDING_DEAN'},
            'MANAGEMENT': {'PENDING_MANAGEMENT', 'PENDING_FINAL_CONFIRMATION'},
            'PRINCIPAL': {'PENDING_PRINCIPAL'},
        }
        reviewable_statuses = {'PENDING_HOD', 'PENDING_DEAN', 'PENDING_MANAGEMENT', 'PENDING_PRINCIPAL', 'PENDING_FINAL_CONFIRMATION'}

        if req.status not in reviewable_statuses:
            return Response(
                {"detail": f"Cannot return a request for correction from {req.status} state."},
                status=status.HTTP_400_BAD_REQUEST
            )
        if not request.user.is_superuser and req.status not in allowed_statuses_by_role.get(role, set()):
            return Response(
                {"detail": "You cannot return this request for correction at its current stage."},
                status=status.HTTP_400_BAD_REQUEST
            )

        # Checks HOD/Dean department boundaries
        if role == 'HOD':
            perm = IsHODDepartment()
        elif role == 'DEAN_COMPUTING':
            perm = IsDeanComputing()
        elif role == 'MANAGEMENT':
            perm = IsManagementAO()
        elif role == 'PRINCIPAL':
            perm = IsPrincipal()
            
        if role in ['HOD', 'DEAN_COMPUTING'] and not perm.has_object_permission(request, self, req):
            return Response({"detail": "Permission denied for this request context."}, status=status.HTTP_403_FORBIDDEN)

        # Store previous status to resume from on resubmit
        req.previous_status = req.status
        req.status = 'RETURNED_FOR_CORRECTION'
        req.save()

        ApprovalLog.objects.create(
            function_request=req,
            approver=request.user,
            stage=role,
            status='RETURNED_FOR_CORRECTION',
            remarks=remarks
        )

        from .notifications import send_faculty_correction_notification
        send_faculty_correction_notification(req, remarks)

        return Response({"status": "returned_for_correction", "new_status": "RETURNED_FOR_CORRECTION"})

    @action(detail=True, methods=['post'])
    def cancel_request(self, request, pk=None):
        req = self.get_object()
        role = request.user.role
        remarks = request.data.get('remarks', 'Cancelled due to emergency')

        if role not in ['MANAGEMENT', 'PRINCIPAL'] and not request.user.is_superuser:
            return Response({"detail": "Not authorized to cancel requests."}, status=status.HTTP_403_FORBIDDEN)

        if req.status in ['REJECTED', 'CANCELLED']:
            return Response(
                {"detail": f"Cannot cancel a request that is already {req.status}."},
                status=status.HTTP_400_BAD_REQUEST
            )

        req.status = 'CANCELLED'
        req.save()

        ApprovalLog.objects.create(
            function_request=req,
            approver=request.user,
            stage=role,
            status='CANCELLED',
            remarks=remarks
        )

        from .notifications import send_cancellation_notification
        send_cancellation_notification(req, remarks)

        return Response({"status": "cancelled", "new_status": "CANCELLED"})

    @action(detail=True, methods=['get'])
    def generate_pdf(self, request, pk=None):
        from django.http import HttpResponse
        from .pdf_generator import generate_function_request_pdf
        
        req = self.get_object()
        pdf_buffer = generate_function_request_pdf(req)
        
        response = HttpResponse(pdf_buffer.getvalue(), content_type='application/pdf')
        response['Content-Disposition'] = f'attachment; filename="function_request_{req.id}.pdf"'
        return response
