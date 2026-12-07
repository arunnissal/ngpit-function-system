from rest_framework import serializers
from rest_framework_simplejwt.serializers import TokenObtainPairSerializer
from django.contrib.auth import get_user_model

User = get_user_model()

class CustomTokenObtainPairSerializer(TokenObtainPairSerializer):
    @classmethod
    def get_token(cls, user):
        token = super().get_token(user)

        # Add custom claims
        token['email'] = user.email
        token['role'] = user.role
        token['name'] = user.get_full_name() or user.username
        token['is_superuser'] = user.is_superuser
        return token

class UserSerializer(serializers.ModelSerializer):
    department = serializers.SerializerMethodField()
    department_id = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = ['id', 'email', 'username', 'role', 'is_active', 'department', 'department_id', 'is_superuser']

    def _get_dept_obj(self, obj):
        if obj.role == 'FACULTY':
            prof = getattr(obj, 'faculty_profile', None)
            return prof.department if prof and prof.department_id else None
        elif obj.role == 'HOD':
            prof = getattr(obj, 'hod_profile', None)
            return prof.department if prof and prof.department_id else None
        return None

    def get_department(self, obj):
        dept = self._get_dept_obj(obj)
        return dept.department_name if dept else None

    def get_department_id(self, obj):
        dept = self._get_dept_obj(obj)
        return dept.id if dept else None
