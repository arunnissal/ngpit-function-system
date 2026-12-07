import json
import logging
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from django.core.mail import send_mail
from django.contrib.auth import get_user_model
from django.conf import settings
from departments.models import HOD

logger = logging.getLogger(__name__)
User = get_user_model()
_email_executor = ThreadPoolExecutor(max_workers=2, thread_name_prefix='email_notif')
BREVO_API_URL = 'https://api.brevo.com/v3/smtp/email'


def _send_email_safe(subject, body, recipient_list, context_label):
    try:
        send_mail(
            subject,
            body,
            settings.DEFAULT_FROM_EMAIL,
            recipient_list,
            fail_silently=False,
        )
        logger.info(f"Notification email sent to {recipient_list} ({context_label})")
    except Exception as exc:
        logger.exception(f"Failed to send email ({context_label}): {exc}")


def _send_via_brevo(subject, body, recipient_list, context_label):
    api_key = getattr(settings, 'BREVO_API_KEY', '')
    sender_email = getattr(settings, 'BREVO_SENDER_EMAIL', '') or settings.DEFAULT_FROM_EMAIL
    sender_name = getattr(settings, 'BREVO_SENDER_NAME', 'Dr. NGPIT Function System')
    timeout = getattr(settings, 'EMAIL_TIMEOUT', 10)

    payload = {
        'sender': {'name': sender_name, 'email': sender_email},
        'to': [{'email': email} for email in recipient_list],
        'subject': subject,
        'textContent': body,
    }
    req = urllib.request.Request(
        BREVO_API_URL,
        data=json.dumps(payload).encode('utf-8'),
        headers={
            'accept': 'application/json',
            'content-type': 'application/json',
            'api-key': api_key,
        },
        method='POST',
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            logger.info(f"Brevo email sent ({resp.status}) to {recipient_list} ({context_label})")
    except urllib.error.HTTPError as exc:
        err_body = exc.read().decode('utf-8', errors='replace')
        logger.error(f"Brevo API HTTP {exc.code} ({context_label}): {err_body}")
    except Exception as exc:
        logger.exception(f"Failed to send Brevo email ({context_label}): {exc}")


def _dispatch_notification(subject, body, recipient_list, context_label):
    """
    Dispatches notifications via Brevo HTTPS API when BREVO_API_KEY is configured
    (ideal for cloud hosts like Render Free tier that block SMTP ports), or falls
    back to Django's configured EMAIL_BACKEND. Always keeps locmem synchronous for tests.
    """
    if settings.EMAIL_BACKEND == 'django.core.mail.backends.locmem.EmailBackend':
        _send_email_safe(subject, body, recipient_list, context_label)
        return

    use_brevo = bool(getattr(settings, 'BREVO_API_KEY', ''))
    force_sync = getattr(settings, 'EMAIL_FORCE_SYNC', False)

    if use_brevo:
        if force_sync:
            _send_via_brevo(subject, body, recipient_list, context_label)
        else:
            _email_executor.submit(_send_via_brevo, subject, body, recipient_list, context_label)
        return

    is_smtp = settings.EMAIL_BACKEND == 'django.core.mail.backends.smtp.EmailBackend'
    if is_smtp and not force_sync:
        _email_executor.submit(_send_email_safe, subject, body, recipient_list, context_label)
    else:
        _send_email_safe(subject, body, recipient_list, context_label)


def send_hod_submission_notification(req):
    """
    Notifies the HOD of the requesting department when a Faculty submits a new request.
    """
    try:
        hod = HOD.objects.select_related('user').filter(department=req.department).first()
        if not hod or not hod.user.email:
            logger.warning(f"No HOD user/email found for department {req.department.department_code}")
            return

        subject = f"[Function Requirement] New Request #{req.id} Submitted for Approval"
        body = (
            f"Dear HOD,\n\n"
            f"A new function requirement request has been submitted by {req.faculty.user.get_full_name() or req.faculty.user.username} "
            f"for your department ({req.department.department_name}).\n\n"
            f"Request Details:\n"
            f"- Request ID: #{req.id}\n"
            f"- Event/Function Title: {req.function_name}\n"
            f"- Department: {req.department.department_code}\n"
            f"- Event Date: {req.start_date}\n"
            f"- Current Workflow Stage: Pending HOD Approval\n"
            f"- Required Action: Please log in to review and approve/reject the request.\n\n"
            f"Regards,\n"
            f"Function Requirement System"
        )
        _dispatch_notification(subject, body, [hod.user.email], f"HOD submission req #{req.id}")
    except Exception as e:
        logger.exception(f"Failed to prepare HOD submission notification for request #{req.id}: {e}")


def send_dean_notification(req):
    """
    Notifies the Dean of Computing when a request enters PENDING_DEAN stage.
    """
    try:
        recipients = list(
            User.objects.filter(role='DEAN_COMPUTING', is_active=True)
            .exclude(email='')
            .values_list('email', flat=True)
        )
        if not recipients:
            logger.warning("No Dean users with email found.")
            return

        subject = f"[Function Requirement] Action Required: Review Computing Request #{req.id}"
        body = (
            f"Dear Dean of Computing,\n\n"
            f"Request #{req.id} for the event '{req.function_name}' has been approved by the HOD "
            f"and is awaiting your review.\n\n"
            f"Request Details:\n"
            f"- Request ID: #{req.id}\n"
            f"- Event/Function Title: {req.function_name}\n"
            f"- Department: {req.department.department_code}\n"
            f"- Event Date: {req.start_date}\n"
            f"- Current Workflow Stage: Pending Dean Approval\n"
            f"- Required Action: Please log in to review and approve/reject the request.\n\n"
            f"Regards,\n"
            f"Function Requirement System"
        )
        _dispatch_notification(subject, body, recipients, f"Dean notification req #{req.id}")
    except Exception as e:
        logger.exception(f"Failed to prepare Dean notification for request #{req.id}: {e}")


def send_management_notification(req):
    """
    Notifies Management AO when a request enters PENDING_MANAGEMENT stage.
    """
    try:
        recipients = list(
            User.objects.filter(role='MANAGEMENT', is_active=True)
            .exclude(email='')
            .values_list('email', flat=True)
        )
        if not recipients:
            logger.warning("No Management users with email found.")
            return

        subject = f"[Function Requirement] Action Required: Allocate Hall/Logistics for Request #{req.id}"
        body = (
            f"Dear Management,\n\n"
            f"Request #{req.id} for the event '{req.function_name}' has been approved by the HOD/Dean "
            f"and is awaiting venue and logistics allocation.\n\n"
            f"Request Details:\n"
            f"- Request ID: #{req.id}\n"
            f"- Event/Function Title: {req.function_name}\n"
            f"- Department: {req.department.department_code}\n"
            f"- Event Date: {req.start_date}\n"
            f"- Current Workflow Stage: Pending Management Approval\n"
            f"- Required Action: Please log in to assign a venue and approve logistics.\n\n"
            f"Regards,\n"
            f"Function Requirement System"
        )
        _dispatch_notification(subject, body, recipients, f"Management notification req #{req.id}")
    except Exception as e:
        logger.exception(f"Failed to prepare Management notification for request #{req.id}: {e}")


def send_principal_notification(req):
    """
    Notifies the Principal when a request enters PENDING_PRINCIPAL stage.
    """
    try:
        recipients = list(
            User.objects.filter(role='PRINCIPAL', is_active=True)
            .exclude(email='')
            .values_list('email', flat=True)
        )
        if not recipients:
            logger.warning("No Principal users with email found.")
            return

        subject = f"[Function Requirement] Action Required: Final Review for Request #{req.id}"
        body = (
            f"Dear Principal,\n\n"
            f"Request #{req.id} for the event '{req.function_name}' has been processed by Management "
            f"and is awaiting your final executive approval.\n\n"
            f"Request Details:\n"
            f"- Request ID: #{req.id}\n"
            f"- Event/Function Title: {req.function_name}\n"
            f"- Department: {req.department.department_code}\n"
            f"- Venue Allocated: {req.venue.hall_name if req.venue else 'None'}\n"
            f"- Event Date: {req.start_date}\n"
            f"- Current Workflow Stage: Pending Principal Approval\n"
            f"- Required Action: Please log in to review and grant/reject approval.\n\n"
            f"Regards,\n"
            f"Function Requirement System"
        )
        _dispatch_notification(subject, body, recipients, f"Principal notification req #{req.id}")
    except Exception as e:
        logger.exception(f"Failed to prepare Principal notification for request #{req.id}: {e}")


def send_management_confirmation_notification(req):
    """
    Notifies Management when the Principal approves a request and it shifts to PENDING_FINAL_CONFIRMATION.
    """
    try:
        recipients = list(
            User.objects.filter(role='MANAGEMENT', is_active=True)
            .exclude(email='')
            .values_list('email', flat=True)
        )
        if not recipients:
            logger.warning("No Management/AO users with email found.")
            return

        subject = f"[Function Requirement] Action Required: Final Confirmation for Request #{req.id}"
        body = (
            f"Dear Management / Academic Office,\n\n"
            f"Request #{req.id} for the event '{req.function_name}' has been approved by the Principal "
            f"and is now awaiting your final booking confirmation.\n\n"
            f"Request Details:\n"
            f"- Request ID: #{req.id}\n"
            f"- Event/Function Title: {req.function_name}\n"
            f"- Department: {req.department.department_code}\n"
            f"- Venue Assigned: {req.venue.hall_name if req.venue else 'None'}\n"
            f"- Event Date: {req.start_date}\n"
            f"- Current Workflow Stage: Pending Final Confirmation\n"
            f"- Required Action: Please log in to confirm the seminar hall booking.\n\n"
            f"Regards,\n"
            f"Function Requirement System"
        )
        _dispatch_notification(subject, body, recipients, f"Management confirmation req #{req.id}")
    except Exception as e:
        logger.exception(f"Failed to prepare Management confirmation notification for request #{req.id}: {e}")


def send_faculty_stage_progress_notification(req, approved_by_role, new_status, remarks=""):
    """
    Notifies the Faculty owner whenever an intermediate reviewer (HOD, Dean, Management,
    Principal) approves the request, telling them who approved and which stage it is waiting for.
    """
    try:
        recipient = req.faculty.user.email
        if not recipient:
            logger.warning(f"No Faculty user email found for request #{req.id}")
            return

        role_labels = {
            'HOD': 'HOD',
            'DEAN_COMPUTING': 'Dean of Computing',
            'MANAGEMENT': 'Management (AO)',
            'PRINCIPAL': 'Principal',
        }
        next_stage_labels = {
            'PENDING_DEAN': 'Dean of Computing approval',
            'PENDING_MANAGEMENT': 'Management approval',
            'PENDING_PRINCIPAL': 'Principal approval',
            'PENDING_FINAL_CONFIRMATION': 'final Management booking confirmation',
        }

        approver_label = role_labels.get(approved_by_role, approved_by_role)
        waiting_label = next_stage_labels.get(new_status, new_status)
        faculty_name = req.faculty.user.get_full_name() or req.faculty.user.username

        subject = f"[Function Requirement] Update: {approver_label} Approved Request #{req.id} ({req.function_name})"
        body = (
            f"Dear {faculty_name},\n\n"
            f"{approver_label} has approved your request for '{req.function_name}' form request, "
            f"and it is now waiting for {waiting_label}.\n\n"
            f"Request Details:\n"
            f"- Request ID: #{req.id}\n"
            f"- Event/Function Title: {req.function_name}\n"
            f"- Department: {req.department.department_code}\n"
            f"- Event Date: {req.start_date}\n"
            f"- Approved By: {approver_label}\n"
            f"- Current Status: Waiting for {waiting_label}\n"
            f"- Remarks: {remarks or 'No remarks provided.'}\n\n"
            f"Regards,\n"
            f"Function Requirement System"
        )
        _dispatch_notification(subject, body, [recipient], f"Faculty progress ({approver_label}) req #{req.id}")
    except Exception as e:
        logger.exception(f"Failed to prepare Faculty stage progress notification for request #{req.id}: {e}")


def send_faculty_confirmed_notification(req):
    """
    Notifies the Faculty owner that their request booking is officially APPROVED.
    """
    try:
        recipient = req.faculty.user.email
        if not recipient:
            logger.warning(f"No Faculty user email found for request #{req.id}")
            return

        subject = f"[Function Requirement] APPROVED: Booking Confirmed for Request #{req.id}"
        body = (
            f"Dear {req.faculty.user.get_full_name() or req.faculty.user.username},\n\n"
            f"We are pleased to inform you that your request #{req.id} for the event '{req.function_name}' "
            f"has been fully approved and confirmed.\n\n"
            f"Booking Details:\n"
            f"- Request ID: #{req.id}\n"
            f"- Event/Function Title: {req.function_name}\n"
            f"- Department: {req.department.department_code}\n"
            f"- Confirmed Venue: {req.venue.hall_name if req.venue else 'None'}\n"
            f"- Event Date: {req.start_date}\n"
            f"- Status: APPROVED (Officially Reserved)\n\n"
            f"Regards,\n"
            f"Function Requirement System"
        )
        _dispatch_notification(subject, body, [recipient], f"Faculty confirmed req #{req.id}")
    except Exception as e:
        logger.exception(f"Failed to prepare Faculty confirmation notification for request #{req.id}: {e}")


def send_faculty_correction_notification(req, remarks=""):
    """
    Notifies Faculty that their request has been returned for correction.
    """
    try:
        recipient = req.faculty.user.email
        if not recipient:
            logger.warning(f"No Faculty user email found for request #{req.id}")
            return

        subject = f"[Function Requirement] Action Required: Request #{req.id} Returned for Correction"
        body = (
            f"Dear {req.faculty.user.get_full_name() or req.faculty.user.username},\n\n"
            f"Your request #{req.id} for the event '{req.function_name}' has been returned for correction.\n\n"
            f"Details:\n"
            f"- Request ID: #{req.id}\n"
            f"- Event/Function Title: {req.function_name}\n"
            f"- Status: RETURNED_FOR_CORRECTION\n"
            f"- Remarks / Reason: {remarks or 'No remarks provided.'}\n\n"
            f"Required Action: Please log in, update the requested details, and resubmit.\n\n"
            f"Regards,\n"
            f"Function Requirement System"
        )
        _dispatch_notification(subject, body, [recipient], f"Faculty correction req #{req.id}")
    except Exception as e:
        logger.exception(f"Failed to prepare Faculty correction notification for request #{req.id}: {e}")


def send_faculty_rejection_notification(req, remarks=""):
    """
    Notifies Faculty that their request has been rejected.
    """
    try:
        recipient = req.faculty.user.email
        if not recipient:
            logger.warning(f"No Faculty user email found for request #{req.id}")
            return

        subject = f"[Function Requirement] REJECTED: Request #{req.id} Has Been Rejected"
        body = (
            f"Dear {req.faculty.user.get_full_name() or req.faculty.user.username},\n\n"
            f"We regret to inform you that your request #{req.id} for the event '{req.function_name}' "
            f"has been rejected by the reviewing authority.\n\n"
            f"Details:\n"
            f"- Request ID: #{req.id}\n"
            f"- Event/Function Title: {req.function_name}\n"
            f"- Status: REJECTED\n"
            f"- Remarks / Reason: {remarks or 'No remarks provided.'}\n\n"
            f"Regards,\n"
            f"Function Requirement System"
        )
        _dispatch_notification(subject, body, [recipient], f"Faculty rejection req #{req.id}")
    except Exception as e:
        logger.exception(f"Failed to prepare Faculty rejection notification for request #{req.id}: {e}")


def send_cancellation_notification(req, remarks=""):
    """
    Notifies the Faculty owner, department HOD, and Management when a request is cancelled.
    """
    try:
        recipients = set()
        if req.faculty.user.email:
            recipients.add(req.faculty.user.email)

        hod = HOD.objects.select_related('user').filter(department=req.department).first()
        if hod and hod.user.email:
            recipients.add(hod.user.email)

        mgmt_emails = (
            User.objects.filter(role='MANAGEMENT', is_active=True)
            .exclude(email='')
            .values_list('email', flat=True)
        )
        recipients.update(mgmt_emails)

        recipients_list = list(recipients)
        if not recipients_list:
            logger.warning(f"No stakeholders found with emails for request #{req.id} cancellation")
            return

        subject = f"[Function Requirement] CANCELLED: Request #{req.id} Has Been Cancelled"
        body = (
            f"Dear Stakeholder,\n\n"
            f"Please be informed that the event request #{req.id} ('{req.function_name}') "
            f"has been cancelled, and any reserved venues have been released.\n\n"
            f"Cancellation Details:\n"
            f"- Request ID: #{req.id}\n"
            f"- Event/Function Title: {req.function_name}\n"
            f"- Department: {req.department.department_code}\n"
            f"- Venue Released: {req.venue.hall_name if req.venue else 'None'}\n"
            f"- Status: CANCELLED\n"
            f"- Remarks: {remarks or 'Cancelled due to administrative reasons.'}\n\n"
            f"Regards,\n"
            f"Function Requirement System"
        )
        _dispatch_notification(subject, body, recipients_list, f"Cancellation req #{req.id}")
    except Exception as e:
        logger.exception(f"Failed to prepare cancellation notification for request #{req.id}: {e}")


def send_resubmission_notification(req, target_status):
    """
    Notifies the target reviewer when Faculty resubmits a request.
    """
    if target_status == 'PENDING_HOD':
        send_hod_submission_notification(req)
    elif target_status == 'PENDING_DEAN':
        send_dean_notification(req)
    elif target_status == 'PENDING_MANAGEMENT':
        send_management_notification(req)
    elif target_status == 'PENDING_PRINCIPAL':
        send_principal_notification(req)
    elif target_status == 'PENDING_FINAL_CONFIRMATION':
        send_management_confirmation_notification(req)
