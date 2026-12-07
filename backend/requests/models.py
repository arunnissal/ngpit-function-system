from django.db import models
from departments.models import Faculty, Department
from halls.models import SeminarHall

class FunctionRequest(models.Model):
    STATUS_CHOICES = (
        ('DRAFT', 'Draft'),
        ('PENDING_HOD', 'Pending HOD Approval'),
        ('PENDING_DEAN', 'Pending Dean Approval'),
        ('PENDING_MANAGEMENT', 'Pending Management Approval'),
        ('PENDING_PRINCIPAL', 'Pending Principal Approval'),
        ('PENDING_FINAL_CONFIRMATION', 'Pending Final Confirmation'),
        ('RETURNED_FOR_CORRECTION', 'Returned for Correction'),
        ('APPROVED', 'Approved'),
        ('REJECTED', 'Rejected'),
        ('CANCELLED', 'Cancelled'),
    )

    faculty = models.ForeignKey(Faculty, on_delete=models.PROTECT)
    department = models.ForeignKey(Department, on_delete=models.CASCADE)
    status = models.CharField(max_length=30, choices=STATUS_CHOICES, default='DRAFT')
    previous_status = models.CharField(max_length=30, blank=True, null=True)

    # Step 1 Fields
    function_name = models.CharField(max_length=200)
    function_type = models.CharField(max_length=100)
    start_date = models.DateField(null=True, blank=True)
    end_date = models.DateField(null=True, blank=True)
    number_of_days = models.IntegerField(default=1)
    time_from = models.TimeField()
    time_to = models.TimeField()
    venue = models.ForeignKey(SeminarHall, on_delete=models.SET_NULL, null=True, blank=True)
    type_of_training = models.CharField(max_length=100, blank=True)
    number_of_students = models.IntegerField(default=0)
    class_name = models.CharField(max_length=100, blank=True)
    student_transport_required = models.BooleanField(default=False)
    student_transport_details = models.TextField(blank=True)
    
    organizer_name = models.CharField(max_length=100)
    organizer_contact = models.CharField(max_length=20, blank=True)
    
    chief_guest_name = models.CharField(max_length=100, blank=True)
    chief_guest_designation = models.CharField(max_length=100, blank=True)
    chief_guest_organization = models.CharField(max_length=200, blank=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        indexes = [
            models.Index(fields=['status'], name='req_status_idx'),
            models.Index(fields=['start_date'], name='req_start_date_idx'),
            models.Index(fields=['-created_at'], name='req_created_at_idx'),
            models.Index(fields=['venue', 'status', 'start_date', 'end_date'], name='req_venue_sched_idx'),
        ]

    def __str__(self):
        return f"{self.function_name} ({self.department.department_code})"
