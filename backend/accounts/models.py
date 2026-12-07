from django.contrib.auth.models import AbstractUser
from django.db import models

class User(AbstractUser):
    ROLE_CHOICES = (
        ('FACULTY', 'Faculty'),
        ('HOD', 'HOD'),
        ('MANAGEMENT', 'Management / AO'),
        ('PRINCIPAL', 'Principal'),
        ('DEAN_COMPUTING', 'Dean Computing'),
    )
    role = models.CharField(max_length=20, choices=ROLE_CHOICES, default='FACULTY')
    
    # Auth & Security Fields
    first_login_completed = models.BooleanField(default=False)
    password_setup_token = models.CharField(max_length=100, blank=True, null=True)
    password_setup_token_expiry = models.DateTimeField(blank=True, null=True)

    class Meta:
        indexes = [
            models.Index(fields=['role'], name='user_role_idx'),
            models.Index(fields=['email'], name='user_email_idx'),
        ]

    def __str__(self):
        return f"{self.username} ({self.get_role_display()})"
