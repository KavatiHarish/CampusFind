
from django import forms
from django.contrib.auth.models import User
from .models import StudentProfile


class StudentRegistrationForm(forms.Form):

    first_name = forms.CharField(max_length=100)
    last_name = forms.CharField(max_length=100)

    email = forms.EmailField()

    password = forms.CharField(
        min_length=8,
        widget=forms.PasswordInput
    )

    student_id = forms.CharField(max_length=30)
    department = forms.CharField(max_length=100)

    phone_number = forms.CharField(max_length=10)

    father_name = forms.CharField(max_length=100)
    mother_name = forms.CharField(max_length=100)

    photo = forms.ImageField()
    student_id_card = forms.FileField()

    def clean_email(self):
        email = self.cleaned_data['email'].strip().lower()

        if not email.endswith('@gmail.com'):
            raise forms.ValidationError(
                "Only Gmail addresses are allowed."
            )

        if User.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError(
                "This email is already registered."
            )

        return email

    def clean_password(self):
        password = self.cleaned_data['password']

        if len(password) < 8:
            raise forms.ValidationError(
                "Password must contain at least 8 characters."
            )

        return password

    def clean_phone_number(self):
        phone = self.cleaned_data['phone_number']

        if not phone.isdigit() or len(phone) != 10:
            raise forms.ValidationError(
                "Phone number must contain exactly 10 digits."
            )

        return phone

    def clean_student_id(self):
        student_id = self.cleaned_data['student_id'].strip()

        if StudentProfile.objects.filter(
            student_id=student_id
        ).exists():
            raise forms.ValidationError(
                "Student ID already registered."
            )

        return student_id
