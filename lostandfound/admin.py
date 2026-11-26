from django.contrib import admin
from .models import StudentProfile


@admin.register(StudentProfile)
class StudentProfileAdmin(admin.ModelAdmin):
    list_display = ('student_id', 'department', 'phone_number', 'user')
    search_fields = ('student_id', 'user__email')