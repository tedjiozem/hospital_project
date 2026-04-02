from django.shortcuts import render, redirect, get_object_or_404
from django.contrib import messages
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.utils import timezone
from .models import Department, Doctor, Patient, Appointment, MedicalRecord, Bill, Staff, UserProfile
from .forms import (DepartmentForm, DoctorForm, PatientForm, AppointmentForm,
                    MedicalRecordForm, BillForm, StaffForm)


def home(request):
    return render(request, 'home.html')


def about(request):
    return render(request, 'about.html')


def contact(request):
    return render(request, 'contact.html')


def user_login(request):
    if request.user.is_authenticated:
        return redirect_after_login(request.user)
    if request.method == 'POST':
        username = request.POST.get('username')
        password = request.POST.get('password')
        user = authenticate(request, username=username, password=password)
        if user is not None:
            login(request, user)
            return redirect_after_login(user)
        else:
            return render(request, 'login.html', {'form': {'errors': True}})
    return render(request, 'login.html')


def redirect_after_login(user):
    try:
        role = user.profile.role
        if role == 'patient':
            return redirect('patient_dashboard')
        elif role == 'doctor':
            return redirect('doctor_dashboard')
    except UserProfile.DoesNotExist:
        pass
    return redirect('admin_dashboard')


def user_logout(request):
    logout(request)
    return redirect('home')


def user_register(request):
    if request.user.is_authenticated:
        return redirect_after_login(request.user)
    if request.method == 'POST':
        username = request.POST.get('username')
        email = request.POST.get('email')
        first_name = request.POST.get('first_name')
        last_name = request.POST.get('last_name')
        password1 = request.POST.get('password1')
        password2 = request.POST.get('password2')
        role = request.POST.get('role')

        errors = {}
        if User.objects.filter(username=username).exists():
            errors['username'] = ['Username already taken.']
        if User.objects.filter(email=email).exists():
            errors['email'] = ['Email already registered.']
        if password1 != password2:
            errors['password2'] = ['Passwords do not match.']
        if len(password1) < 8:
            errors['password1'] = ['Password must be at least 8 characters.']
        if role not in ['patient', 'doctor']:
            errors['role'] = ['Please select a valid role.']

        if errors:
            form = type('Form', (), {
                'errors': errors,
                'username': {'value': username},
                'email': {'value': email},
                'first_name': {'value': first_name},
                'last_name': {'value': last_name},
                'role': {'value': role},
            })()
            return render(request, 'register.html', {'form': form})

        user = User.objects.create_user(
            username=username, email=email, password=password1,
            first_name=first_name, last_name=last_name
        )
        user.profile.role = role
        user.profile.save()

        if role == 'patient':
            Patient.objects.create(
                user=user,
                first_name=first_name,
                last_name=last_name,
                email=email,
                phone='',
                date_of_birth=timezone.now().date(),
                address=''
            )
        elif role == 'doctor':
            Doctor.objects.create(
                user=user,
                first_name=first_name,
                last_name=last_name,
                email=email,
                phone='',
                date_of_birth=timezone.now().date(),
                address='',
                specialization='General',
                qualification='',
                consultation_fee=0
            )

        login(request, user)
        return redirect_after_login(user)

    form = type('Form', (), {'errors': None})()
    return render(request, 'register.html', {'form': form})


@login_required
def patient_dashboard(request):
    try:
        patient = request.user.patient
    except Patient.DoesNotExist:
        return redirect('home')

    context = {
        'patient': patient,
        'appointments': patient.appointments.all()[:10],
        'medical_records': patient.medical_records.all()[:10],
        'bills': patient.bills.all()[:10],
        'total_appointments': patient.appointments.count(),
        'completed_appointments': patient.appointments.filter(status='completed').count(),
        'pending_appointments': patient.appointments.filter(status='scheduled').count(),
        'pending_bills': patient.bills.filter(status='pending').count(),
        'total_bills_amount': sum(b.total_amount for b in patient.bills.filter(status='pending')),
    }
    return render(request, 'patient_dashboard.html', context)


@login_required
def doctor_dashboard(request):
    try:
        doctor = request.user.doctor
    except Doctor.DoesNotExist:
        return redirect('home')

    today = timezone.now().date()
    context = {
        'doctor': doctor,
        'today_appointments': doctor.appointments.filter(appointment_date=today).order_by('appointment_time'),
        'upcoming_appointments': doctor.appointments.filter(appointment_date__gte=today, status='scheduled').order_by('appointment_date', 'appointment_time')[:10],
        'recent_appointments': doctor.appointments.all().order_by('-appointment_date')[:10],
        'medical_records': doctor.medical_records.all()[:10],
        'total_patients': doctor.appointments.values('patient').distinct().count(),
        'total_appointments': doctor.appointments.count(),
        'completed_appointments': doctor.appointments.filter(status='completed').count(),
        'pending_appointments': doctor.appointments.filter(status='scheduled').count(),
    }
    return render(request, 'doctor_dashboard.html', context)


@login_required
def admin_dashboard(request):
    if request.user.is_staff or request.user.is_superuser:
        context = {
            'total_patients': Patient.objects.count(),
            'total_doctors': Doctor.objects.count(),
            'total_appointments': Appointment.objects.count(),
            'total_departments': Department.objects.count(),
            'total_staff': Staff.objects.count(),
            'pending_bills': Bill.objects.filter(status='pending').count(),
            'today_appointments': Appointment.objects.filter(
                appointment_date=timezone.now().date()
            ).order_by('appointment_time')[:5],
            'recent_patients': Patient.objects.order_by('-created_at')[:5],
            'recent_bills': Bill.objects.order_by('-created_at')[:5],
        }
        return render(request, 'dashboard.html', context)
    return redirect_after_login(request.user)


# Department Views
def department_list(request):
    departments = Department.objects.all().order_by('name')
    return render(request, 'departments/list.html', {'departments': departments})


def department_create(request):
    if request.method == 'POST':
        form = DepartmentForm(request.POST)
        if form.is_valid():
            form.save()
            messages.success(request, 'Department created successfully.')
            return redirect('department_list')
    else:
        form = DepartmentForm()
    return render(request, 'departments/form.html', {'form': form, 'title': 'Add Department'})


def department_edit(request, pk):
    department = get_object_or_404(Department, pk=pk)
    if request.method == 'POST':
        form = DepartmentForm(request.POST, instance=department)
        if form.is_valid():
            form.save()
            messages.success(request, 'Department updated successfully.')
            return redirect('department_list')
    else:
        form = DepartmentForm(instance=department)
    return render(request, 'departments/form.html', {'form': form, 'title': 'Edit Department'})


def department_delete(request, pk):
    department = get_object_or_404(Department, pk=pk)
    if request.method == 'POST':
        department.delete()
        messages.success(request, 'Department deleted successfully.')
        return redirect('department_list')
    return render(request, 'departments/confirm_delete.html', {'object': department, 'type': 'Department'})


# Doctor Views
def doctor_list(request):
    doctors = Doctor.objects.select_related('department').all().order_by('first_name')
    return render(request, 'doctors/list.html', {'doctors': doctors})


def doctor_create(request):
    if request.method == 'POST':
        form = DoctorForm(request.POST)
        if form.is_valid():
            form.save()
            messages.success(request, 'Doctor added successfully.')
            return redirect('doctor_list')
    else:
        form = DoctorForm()
    return render(request, 'doctors/form.html', {'form': form, 'title': 'Add Doctor'})


def doctor_detail(request, pk):
    doctor = get_object_or_404(Doctor.objects.select_related('department'), pk=pk)
    appointments = doctor.appointments.all()[:10]
    return render(request, 'doctors/detail.html', {'doctor': doctor, 'appointments': appointments})


def doctor_edit(request, pk):
    doctor = get_object_or_404(Doctor, pk=pk)
    if request.method == 'POST':
        form = DoctorForm(request.POST, instance=doctor)
        if form.is_valid():
            form.save()
            messages.success(request, 'Doctor updated successfully.')
            return redirect('doctor_detail', pk=pk)
    else:
        form = DoctorForm(instance=doctor)
    return render(request, 'doctors/form.html', {'form': form, 'title': 'Edit Doctor'})


def doctor_delete(request, pk):
    doctor = get_object_or_404(Doctor, pk=pk)
    if request.method == 'POST':
        doctor.delete()
        messages.success(request, 'Doctor deleted successfully.')
        return redirect('doctor_list')
    return render(request, 'doctors/confirm_delete.html', {'object': doctor, 'type': 'Doctor'})


# Patient Views
def patient_list(request):
    patients = Patient.objects.all().order_by('-created_at')
    return render(request, 'patients/list.html', {'patients': patients})


def patient_create(request):
    if request.method == 'POST':
        form = PatientForm(request.POST)
        if form.is_valid():
            form.save()
            messages.success(request, 'Patient added successfully.')
            return redirect('patient_list')
    else:
        form = PatientForm()
    return render(request, 'patients/form.html', {'form': form, 'title': 'Add Patient'})


def patient_detail(request, pk):
    patient = get_object_or_404(Patient, pk=pk)
    appointments = patient.appointments.all()[:10]
    medical_records = patient.medical_records.all()[:10]
    bills = patient.bills.all()[:10]
    return render(request, 'patients/detail.html', {
        'patient': patient,
        'appointments': appointments,
        'medical_records': medical_records,
        'bills': bills,
    })


def patient_edit(request, pk):
    patient = get_object_or_404(Patient, pk=pk)
    if request.method == 'POST':
        form = PatientForm(request.POST, instance=patient)
        if form.is_valid():
            form.save()
            messages.success(request, 'Patient updated successfully.')
            return redirect('patient_detail', pk=pk)
    else:
        form = PatientForm(instance=patient)
    return render(request, 'patients/form.html', {'form': form, 'title': 'Edit Patient'})


def patient_delete(request, pk):
    patient = get_object_or_404(Patient, pk=pk)
    if request.method == 'POST':
        patient.delete()
        messages.success(request, 'Patient deleted successfully.')
        return redirect('patient_list')
    return render(request, 'patients/confirm_delete.html', {'object': patient, 'type': 'Patient'})


# Appointment Views
def appointment_list(request):
    appointments = Appointment.objects.select_related('patient', 'doctor').all()
    return render(request, 'appointments/list.html', {'appointments': appointments})


def appointment_create(request):
    if request.method == 'POST':
        form = AppointmentForm(request.POST)
        if form.is_valid():
            form.save()
            messages.success(request, 'Appointment scheduled successfully.')
            return redirect('appointment_list')
    else:
        form = AppointmentForm()
    return render(request, 'appointments/form.html', {'form': form, 'title': 'Schedule Appointment'})


def appointment_detail(request, pk):
    appointment = get_object_or_404(Appointment.objects.select_related('patient', 'doctor'), pk=pk)
    return render(request, 'appointments/detail.html', {'appointment': appointment})


def appointment_edit(request, pk):
    appointment = get_object_or_404(Appointment, pk=pk)
    if request.method == 'POST':
        form = AppointmentForm(request.POST, instance=appointment)
        if form.is_valid():
            form.save()
            messages.success(request, 'Appointment updated successfully.')
            return redirect('appointment_detail', pk=pk)
    else:
        form = AppointmentForm(instance=appointment)
    return render(request, 'appointments/form.html', {'form': form, 'title': 'Edit Appointment'})


def appointment_delete(request, pk):
    appointment = get_object_or_404(Appointment, pk=pk)
    if request.method == 'POST':
        appointment.delete()
        messages.success(request, 'Appointment deleted successfully.')
        return redirect('appointment_list')
    return render(request, 'appointments/confirm_delete.html', {'object': appointment, 'type': 'Appointment'})


# Medical Record Views
def medical_record_list(request):
    records = MedicalRecord.objects.select_related('patient', 'doctor').all()
    return render(request, 'medical_records/list.html', {'records': records})


def medical_record_create(request):
    if request.method == 'POST':
        form = MedicalRecordForm(request.POST)
        if form.is_valid():
            form.save()
            messages.success(request, 'Medical record added successfully.')
            return redirect('medical_record_list')
    else:
        form = MedicalRecordForm()
    return render(request, 'medical_records/form.html', {'form': form, 'title': 'Add Medical Record'})


def medical_record_detail(request, pk):
    record = get_object_or_404(MedicalRecord.objects.select_related('patient', 'doctor'), pk=pk)
    return render(request, 'medical_records/detail.html', {'record': record})


def medical_record_edit(request, pk):
    record = get_object_or_404(MedicalRecord, pk=pk)
    if request.method == 'POST':
        form = MedicalRecordForm(request.POST, instance=record)
        if form.is_valid():
            form.save()
            messages.success(request, 'Medical record updated successfully.')
            return redirect('medical_record_detail', pk=pk)
    else:
        form = MedicalRecordForm(instance=record)
    return render(request, 'medical_records/form.html', {'form': form, 'title': 'Edit Medical Record'})


def medical_record_delete(request, pk):
    record = get_object_or_404(MedicalRecord, pk=pk)
    if request.method == 'POST':
        record.delete()
        messages.success(request, 'Medical record deleted successfully.')
        return redirect('medical_record_list')
    return render(request, 'medical_records/confirm_delete.html', {'object': record, 'type': 'Medical Record'})


# Bill Views
def bill_list(request):
    bills = Bill.objects.select_related('patient').all()
    return render(request, 'bills/list.html', {'bills': bills})


def bill_create(request):
    if request.method == 'POST':
        form = BillForm(request.POST)
        if form.is_valid():
            bill = form.save(commit=False)
            bill.total_amount = bill.amount + bill.tax - bill.discount
            bill.save()
            messages.success(request, 'Bill created successfully.')
            return redirect('bill_list')
    else:
        form = BillForm()
    return render(request, 'bills/form.html', {'form': form, 'title': 'Create Bill'})


def bill_detail(request, pk):
    bill = get_object_or_404(Bill.objects.select_related('patient', 'appointment'), pk=pk)
    return render(request, 'bills/detail.html', {'bill': bill})


def bill_edit(request, pk):
    bill = get_object_or_404(Bill, pk=pk)
    if request.method == 'POST':
        form = BillForm(request.POST, instance=bill)
        if form.is_valid():
            bill = form.save(commit=False)
            bill.total_amount = bill.amount + bill.tax - bill.discount
            bill.save()
            messages.success(request, 'Bill updated successfully.')
            return redirect('bill_detail', pk=pk)
    else:
        form = BillForm(instance=bill)
    return render(request, 'bills/form.html', {'form': form, 'title': 'Edit Bill'})


def bill_delete(request, pk):
    bill = get_object_or_404(Bill, pk=pk)
    if request.method == 'POST':
        bill.delete()
        messages.success(request, 'Bill deleted successfully.')
        return redirect('bill_list')
    return render(request, 'bills/confirm_delete.html', {'object': bill, 'type': 'Bill'})


# Staff Views
def staff_list(request):
    staff = Staff.objects.all().order_by('first_name')
    return render(request, 'staff/list.html', {'staff': staff})


def staff_create(request):
    if request.method == 'POST':
        form = StaffForm(request.POST)
        if form.is_valid():
            form.save()
            messages.success(request, 'Staff member added successfully.')
            return redirect('staff_list')
    else:
        form = StaffForm()
    return render(request, 'staff/form.html', {'form': form, 'title': 'Add Staff'})


def staff_edit(request, pk):
    staff_member = get_object_or_404(Staff, pk=pk)
    if request.method == 'POST':
        form = StaffForm(request.POST, instance=staff_member)
        if form.is_valid():
            form.save()
            messages.success(request, 'Staff member updated successfully.')
            return redirect('staff_list')
    else:
        form = StaffForm(instance=staff_member)
    return render(request, 'staff/form.html', {'form': form, 'title': 'Edit Staff'})


def staff_delete(request, pk):
    staff_member = get_object_or_404(Staff, pk=pk)
    if request.method == 'POST':
        staff_member.delete()
        messages.success(request, 'Staff member deleted successfully.')
        return redirect('staff_list')
    return render(request, 'staff/confirm_delete.html', {'object': staff_member, 'type': 'Staff Member'})
