
from django.shortcuts import render, redirect, get_object_or_404
from django.core.mail import send_mail
from django.conf import settings
from django.contrib.auth.models import User
from django.contrib.auth import authenticate, login as auth_login
from django.contrib import messages
from django.db import transaction, IntegrityError
from django.contrib.auth.decorators import login_required
from django.utils import timezone
from django.contrib.auth import logout
from django.db.models import Q
from django.utils.dateparse import parse_date

from difflib import SequenceMatcher
from decimal import Decimal
import random

from .models import (
    StudentProfile,
    LostFoundItem,
    ItemPhoto,
    ItemMatch,
    ItemClaim,
    ItemHandover
)

from .forms import StudentRegistrationForm


# =====================================================
# CAMPUS HANDOVER LOCATIONS
# =====================================================

HANDOVER_LOCATIONS = [
    "College Canteen",
    "College Library - Ground Floor",
    "Main Entrance",
    "College Parking Area",
    "Administrative Block",
    "Student Waiting Area",
    "Sports Ground",
    "Computer Lab Entrance",
]


# =====================================================
# EMAIL FUNCTION
# =====================================================

def send_campus_email(subject, message, recipient_email):

    if not recipient_email:
        print("EMAIL NOT SENT: Recipient email is missing.")
        return False

    try:
        email_sent = send_mail(
            subject=subject,
            message=message,
            from_email=settings.DEFAULT_FROM_EMAIL,
            recipient_list=[recipient_email],
            fail_silently=False
        )

        if email_sent == 1:
            print("EMAIL SENT SUCCESSFULLY:", recipient_email)
            return True

        print("EMAIL WAS NOT SENT:", recipient_email)
        return False

    except Exception as e:
        print("EMAIL ERROR:", repr(e))
        return False


# =====================================================
# MATCHING ALGORITHM
# =====================================================

def calculate_match_score(lost, found):

    score = 0.0

    # Category - 25 points
    if lost.category == found.category:
        score += 25

    # Title similarity - 15 points
    title_similarity = SequenceMatcher(
        None,
        lost.title.lower().strip(),
        found.title.lower().strip()
    ).ratio()

    score += title_similarity * 15

    # Brand - 15 points
    if lost.brand and found.brand:
        if lost.brand.strip().lower() == found.brand.strip().lower():
            score += 15

    # Color - 15 points
    if lost.color and found.color:
        if lost.color.strip().lower() == found.color.strip().lower():
            score += 15

    # Location - 15 points
    if lost.location == found.location:
        score += 15

    # Date proximity - 10 points
    if lost.item_date and found.item_date:

        difference = abs(
            (lost.item_date - found.item_date).days
        )

        if difference <= 7:
            score += max(0, 10 - difference)

    # Description - 5 points
    if lost.description and found.description:

        similarity = SequenceMatcher(
            None,
            lost.description.lower().strip(),
            found.description.lower().strip()
        ).ratio()

        score += similarity * 5

    return round(score, 2)


def find_matching_items(new_item):

    opposite_type = (
        'found' if new_item.item_type == 'lost'
        else 'lost'
    )

    possible_items = LostFoundItem.objects.filter(
        item_type=opposite_type,
        status='open'
    ).exclude(
        posted_by=new_item.posted_by
    )

    matches_found = 0

    for existing_item in possible_items:

        if new_item.item_type == 'lost':
            lost_item = new_item
            found_item = existing_item
        else:
            lost_item = existing_item
            found_item = new_item

        score = calculate_match_score(
            lost_item,
            found_item
        )

        if score >= 50:

            match, created = ItemMatch.objects.get_or_create(
                lost_item=lost_item,
                found_item=found_item,
                defaults={
                    'match_score': Decimal(str(score))
                }
            )

            if not created and match.status == 'pending':

                match.match_score = Decimal(str(score))
                match.save(update_fields=['match_score'])

            if created:

                recipient_email = lost_item.posted_by.email
                student_name = lost_item.posted_by.first_name
                item_title = lost_item.title

                transaction.on_commit(
                    lambda email=recipient_email,
                           name=student_name,
                           title=item_title:

                    send_campus_email(
                        subject="Possible Match Found - Campus Find",
                        message=f"""
Hello {name},

Good news!

A possible match has been found for your lost item.

Lost Item: {title}

Please log in to Campus Find and visit the Browse Items page
to review the matching found item.

If you believe this is your item, submit an ownership claim.

Thank you,
Campus Find Team
""",
                        recipient_email=email
                    )
                )

            matches_found += 1

    return matches_found


# =====================================================
# STUDENT REGISTRATION
# =====================================================

def registration(request):

    if request.method == 'POST':

        form = StudentRegistrationForm(
            request.POST,
            request.FILES
        )

        if form.is_valid():

            data = form.cleaned_data

            try:

                with transaction.atomic():

                    user = User.objects.create_user(
                        username=data['email'],
                        email=data['email'],
                        password=data['password'],
                        first_name=data['first_name'],
                        last_name=data['last_name']
                    )

                    StudentProfile.objects.create(
                        user=user,
                        student_id=data['student_id'],
                        department=data['department'],
                        phone_number=data['phone_number'],
                        father_name=data['father_name'],
                        mother_name=data['mother_name'],
                        photo=data['photo'],
                        student_id_card=data['student_id_card']
                    )

                    transaction.on_commit(
                        lambda email=user.email,
                               name=user.first_name:

                        send_campus_email(
                            subject='Welcome to Campus Find',
                            message=f"""
Hello {name},

Welcome to Campus Find!

Your student account has been successfully registered.

You can now log in and use the Campus Find application.

Thank you!
Campus Find Team
""",
                            recipient_email=email
                        )
                    )

                messages.success(
                    request,
                    "Registration successful! Please log in."
                )

                return redirect('login')

            except IntegrityError as e:

                print("DATABASE ERROR:", repr(e))

                messages.error(
                    request,
                    "This email or student ID is already registered."
                )

            except Exception as e:

                print("REGISTRATION ERROR:", repr(e))

                messages.error(
                    request,
                    "Registration failed. Please check your details and try again."
                )

        else:

            print("FORM VALIDATION ERRORS:", form.errors)

    else:

        form = StudentRegistrationForm()

    return render(
        request,
        'registration.html',
        {'form': form}
    )


# =====================================================
# STUDENT LOGIN
# =====================================================

def login(request):

    if request.method == 'POST':

        email = request.POST.get(
            'email', ''
        ).strip().lower()

        password = request.POST.get('password', '')

        user = authenticate(
            request,
            username=email,
            password=password
        )

        if user is not None:

            auth_login(request, user)

            return redirect('home')

        messages.error(
            request,
            "Invalid email or password."
        )

    return render(request, 'login.html')


# =====================================================
# HOME PAGE
# =====================================================

@login_required(login_url='login')
def Home(request):

    query = request.GET.get('q', '').strip()

    search_results = LostFoundItem.objects.none()

    if query:

        search_results = LostFoundItem.objects.filter(
            Q(title__icontains=query) |
            Q(description__icontains=query) |
            Q(brand__icontains=query) |
            Q(category__icontains=query)
        ).prefetch_related(
            'photos'
        ).order_by('-created_at')

    try:
        student_id = request.user.studentprofile.student_id
    except StudentProfile.DoesNotExist:
        student_id = 'Not Available'

    context = {
        'query': query,
        'search_results': search_results,
        'username': request.user.username,
        'student_id': student_id,
    }

    return render(request, 'home.html', context)


# =====================================================
# BROWSE PAGE
# =====================================================

@login_required(login_url='login')
def Browse(request):

    items = LostFoundItem.objects.select_related(
        'posted_by'
    ).prefetch_related(
        'photos'
    ).order_by('-created_at')

    matches = ItemMatch.objects.filter(
        status='pending',
        match_score__gte=50,
        lost_item__status='open',
        found_item__status='open'
    ).filter(
        Q(lost_item__posted_by_id=request.user.id) |
        Q(found_item__posted_by_id=request.user.id)
    ).select_related(
        'lost_item',
        'found_item',
        'lost_item__posted_by',
        'found_item__posted_by'
    ).order_by('-match_score')

    for match in matches:

        match.can_claim = (
            match.lost_item.posted_by_id == request.user.id
        )

        match.is_finder = (
            match.found_item.posted_by_id == request.user.id
        )

    # Create missing handover records for older accepted claims
    accepted_claim_ids = ItemClaim.objects.filter(
        Q(item__posted_by=request.user) |
        Q(claimant=request.user),
        status='accepted'
    ).values_list('id', flat=True)

    for claim_id in accepted_claim_ids:

        ItemHandover.objects.get_or_create(
            claim_id=claim_id,
            defaults={
                'handover_location': random.choice(HANDOVER_LOCATIONS)
            }
        )

    # Claims received by the finder
    incoming_claims = ItemClaim.objects.filter(
        item__posted_by=request.user
    ).exclude(
        status='cancelled'
    ).select_related(
        'item',
        'claimant',
        'match',
        'handover'
    ).prefetch_related(
        'claimant__studentprofile'
    ).order_by('-created_at')

    # Claims submitted by the logged-in student
    my_claims = ItemClaim.objects.filter(
        claimant=request.user
    ).exclude(
        status='cancelled'
    ).select_related(
        'item',
        'item__posted_by',
        'match',
        'handover'
    ).order_by('-created_at')

    context = {
        'items': items,
        'matches': matches,
        'incoming_claims': incoming_claims,
        'my_claims': my_claims,
        'handover_locations': HANDOVER_LOCATIONS,
    }

    return render(request, 'browse.html', context)


# =====================================================
# MY CLAIMS PAGE
# =====================================================

@login_required(login_url='login')
def my_claims(request):

    claims = ItemClaim.objects.filter(
        claimant=request.user
    ).exclude(
        status='cancelled'
    ).select_related(
        'item',
        'item__posted_by',
        'match',
        'handover'
    ).prefetch_related(
        'item__photos'
    ).order_by('-created_at')

    context = {
        'claims': claims,
    }

    return render(
        request,
        'my_claims.html',
        context
    )


# =====================================================
# DASHBOARD
# =====================================================

@login_required(login_url='login')
def Dashboard(request):

    total_students = StudentProfile.objects.count()

    today = timezone.localdate()

    today_students = StudentProfile.objects.filter(
        user__date_joined__date=today
    ).count()

    total_departments = StudentProfile.objects.values(
        'department'
    ).distinct().count()

    month_students = StudentProfile.objects.filter(
        user__date_joined__year=today.year,
        user__date_joined__month=today.month
    ).count()

    recent_students = StudentProfile.objects.select_related(
        'user'
    ).order_by('-user__date_joined')[:5]

    context = {
        'total_students': total_students,
        'today_students': today_students,
        'total_departments': total_departments,
        'month_students': month_students,
        'recent_students': recent_students,
    }

    return render(request, 'dashboard.html', context)


# =====================================================
# REPORT LOST OR FOUND ITEM
# =====================================================

@login_required(login_url='login')
def Report(request):

    if request.method == 'POST':

        item_type = request.POST.get('item_type')

        title = request.POST.get('title', '').strip()
        description = request.POST.get('description', '').strip()
        category = request.POST.get('category')
        brand = request.POST.get('brand', '').strip()
        color = request.POST.get('color', '').strip()
        location = request.POST.get('location')

        hidden_details = request.POST.get(
            'hidden_details', ''
        ).strip()

        item_date = parse_date(
            request.POST.get('item_date', '')
        )

        photos = request.FILES.getlist('photos')

        if item_type not in ['lost', 'found']:

            messages.error(
                request,
                "Please select Lost or Found."
            )

        elif (
            not title
            or category not in dict(LostFoundItem.CATEGORY_CHOICES)
            or location not in dict(LostFoundItem.LOCATION_CHOICES)
            or not item_date
        ):

            messages.error(
                request,
                "Please fill in all required fields."
            )

        elif item_date > timezone.localdate():

            messages.error(
                request,
                "Item date cannot be in the future."
            )

        elif len(photos) > 5:

            messages.error(
                request,
                "Maximum 5 photos allowed."
            )

        elif any(
            not photo.content_type
            or not photo.content_type.startswith('image/')
            or photo.size > 5 * 1024 * 1024
            for photo in photos
        ):

            messages.error(
                request,
                "Upload valid images only. Maximum size is 5 MB each."
            )

        else:

            try:

                with transaction.atomic():

                    item = LostFoundItem.objects.create(
                        posted_by=request.user,
                        item_type=item_type,
                        title=title,
                        description=description,
                        category=category,
                        brand=brand,
                        color=color,
                        location=location,
                        item_date=item_date,
                        hidden_details=(
                            hidden_details if item_type == 'found' else ''
                        )
                    )

                    for photo in photos:

                        ItemPhoto.objects.create(
                            item=item,
                            image=photo
                        )

                    matches_found = find_matching_items(item)

                if matches_found:

                    messages.success(
                        request,
                        f"Report submitted! Found {matches_found} potential matches."
                    )

                else:

                    messages.success(
                        request,
                        "Report submitted successfully! No matching items found yet."
                    )

                return redirect('browse')

            except Exception as e:

                print("REPORT ERROR:", repr(e))

                messages.error(
                    request,
                    "Unable to submit your report. Please try again."
                )

    selected_type = request.GET.get('type', '')

    if selected_type not in ['lost', 'found']:
        selected_type = ''

    return render(
        request,
        'report.html',
        {'selected_type': selected_type}
    )


# =====================================================
# LOGOUT
# =====================================================

@login_required(login_url='login')
def logout_view(request):

    logout(request)

    return redirect('login')


# =====================================================
# STUDENT SUBMITS OWNERSHIP CLAIM
# =====================================================

@login_required(login_url='login')
def create_claim(request, match_id):

    if request.method != 'POST':
        return redirect('browse')

    match = get_object_or_404(
        ItemMatch,
        id=match_id
    )

    if match.lost_item.posted_by_id != request.user.id:

        messages.error(
            request,
            "You cannot claim this item."
        )

        return redirect('browse')

    if (
        match.status != 'pending'
        or match.lost_item.status != 'open'
        or match.found_item.status != 'open'
    ):

        messages.error(
            request,
            "This match is no longer available for claiming."
        )

        return redirect('browse')

    verification_answer = request.POST.get(
        'verification_answer', ''
    ).strip()

    proof = request.FILES.get('proof')

    if not verification_answer:

        messages.error(
            request,
            "Please enter identifying details."
        )

        return redirect('browse')

    if proof:

        allowed_types = [
            'image/jpeg',
            'image/png',
            'image/jpg',
            'application/pdf'
        ]

        if proof.content_type not in allowed_types:

            messages.error(
                request,
                "Only JPG, PNG and PDF files are allowed."
            )

            return redirect('browse')

        if proof.size > 5 * 1024 * 1024:

            messages.error(
                request,
                "Proof file must be smaller than 5 MB."
            )

            return redirect('browse')

    try:

        with transaction.atomic():

            claim = ItemClaim.objects.create(
                match=match,
                item=match.found_item,
                claimant=request.user,
                verification_answer=verification_answer,
                proof=proof
            )

            finder = match.found_item.posted_by

            transaction.on_commit(
                lambda email=finder.email,
                       name=finder.first_name,
                       title=match.found_item.title,
                       claimant_name=request.user.get_full_name():

                send_campus_email(
                    subject="New Ownership Claim - Campus Find",
                    message=f"""
Hello {name},

Someone has submitted an ownership claim for your found item.

Found Item: {title}

Student claiming the item:
{claimant_name}

Please log in to Campus Find and visit the Browse Items page.

Review the ownership verification details and either ACCEPT
or REJECT the claim.

Thank you,
Campus Find Team
""",
                    recipient_email=email
                )
            )

    except IntegrityError:

        messages.error(
            request,
            "You have already submitted a claim for this item."
        )

        return redirect('browse')

    messages.success(
        request,
        "Your claim request has been sent to the finder."
    )

    return redirect('browse')


# =====================================================
# FINDER ACCEPTS OR REJECTS CLAIM
# =====================================================

@login_required(login_url='login')
def update_claim_status(request, claim_id, new_status):

    if request.method != 'POST':
        return redirect('browse')

    if new_status not in ['accepted', 'rejected']:

        messages.error(
            request,
            "Invalid claim status."
        )

        return redirect('browse')

    with transaction.atomic():

        claim = get_object_or_404(
            ItemClaim.objects.select_for_update().select_related(
                'item',
                'item__posted_by',
                'match',
                'claimant'
            ),
            id=claim_id
        )

        finder = claim.item.posted_by
        claimant = claim.claimant
        item_title = claim.item.title

        if claim.item.posted_by_id != request.user.id:

            messages.error(
                request,
                "You cannot respond to this claim."
            )

            return redirect('browse')

        if claim.status != 'pending':

            messages.error(
                request,
                "This claim has already been processed."
            )

            return redirect('browse')

        if not claim.match:

            messages.error(
                request,
                "This claim is not connected to a valid match."
            )

            return redirect('browse')

        if new_status == 'accepted':

            already_accepted = ItemClaim.objects.filter(
                item=claim.item,
                status='accepted'
            ).exclude(
                id=claim.id
            ).exists()

            if already_accepted:

                messages.error(
                    request,
                    "Another claim has already been accepted for this item."
                )

                return redirect('browse')

            suggested_location = random.choice(
                HANDOVER_LOCATIONS
            )

            claim.status = 'accepted'
            claim.save(update_fields=['status'])

            claim.match.status = 'accepted'
            claim.match.save(update_fields=['status'])

            claim.match.lost_item.status = 'matched'
            claim.match.lost_item.save(update_fields=['status'])

            claim.match.found_item.status = 'matched'
            claim.match.found_item.save(update_fields=['status'])

            handover, created = ItemHandover.objects.get_or_create(
                claim=claim,
                defaults={
                    'handover_location': suggested_location
                }
            )

            if not handover.handover_location:

                handover.handover_location = suggested_location

                handover.save(
                    update_fields=['handover_location']
                )

            selected_location = handover.handover_location

            messages.success(
                request,
                f"Claim accepted! Suggested handover location: "
                f"{selected_location}. You can change this location if needed."
            )

        else:

            claim.status = 'rejected'
            claim.save(update_fields=['status'])

            claim.match.status = 'rejected'
            claim.match.save(update_fields=['status'])

            selected_location = ""

            messages.success(
                request,
                "You have rejected this claim."
            )

        # Send notification emails after transaction commits
        def send_claim_notification():

            if new_status == 'accepted':

                send_campus_email(
                    subject="Your Item Claim Has Been Accepted - CampusFind",
                    message=f"""
Hello {claimant.first_name},

Good news!

Your ownership claim for "{item_title}" has been ACCEPTED.

Suggested Handover Location:
{selected_location}

The finder can change this location if necessary.

Please check your CampusFind dashboard for the final handover location.

Both students must confirm the handover after receiving the item.

Thank you,
CampusFind Team
""",
                    recipient_email=claimant.email
                )

                send_campus_email(
                    subject="Claim Accepted - Handover Details - CampusFind",
                    message=f"""
Hello {finder.first_name},

You have ACCEPTED the ownership claim for "{item_title}".

Suggested Handover Location:
{selected_location}

You can change the handover location from your CampusFind dashboard.

Both students must confirm the handover after receiving the item.

Thank you,
CampusFind Team
""",
                    recipient_email=finder.email
                )

            else:

                send_campus_email(
                    subject="Your Item Claim Has Been Rejected - CampusFind",
                    message=f"""
Hello {claimant.first_name},

Your ownership claim for "{item_title}" has been REJECTED.

Please log in to CampusFind to check your claim status.

Thank you,
CampusFind Team
""",
                    recipient_email=claimant.email
                )

        transaction.on_commit(send_claim_notification)

    return redirect('browse')


# =====================================================
# UPDATE HANDOVER LOCATION
# =====================================================

@login_required(login_url='login')
def update_handover_location(request, claim_id):

    if request.method != 'POST':
        return redirect('browse')

    new_location = request.POST.get(
        'handover_location', ''
    ).strip()

    if new_location not in HANDOVER_LOCATIONS:

        messages.error(
            request,
            "Please select a valid location."
        )

        return redirect('browse')

    with transaction.atomic():

        claim = get_object_or_404(
            ItemClaim.objects.select_for_update().select_related(
                'item',
                'item__posted_by',
                'claimant'
            ),
            id=claim_id
        )

        # Only the finder can change the location
        if claim.item.posted_by_id != request.user.id:

            messages.error(
                request,
                "Only the item finder can change the location."
            )

            return redirect('browse')

        if claim.status != 'accepted':

            messages.error(
                request,
                "Only accepted claims can have their location changed."
            )

            return redirect('browse')

        handover = get_object_or_404(
            ItemHandover.objects.select_for_update(),
            claim=claim
        )

        # Location cannot be changed after either student confirms
        if (
            handover.handed_over_at
            or handover.finder_confirmed
            or handover.claimant_confirmed
        ):

            messages.error(
                request,
                "The handover has already been confirmed. "
                "The location cannot be changed."
            )

            return redirect('browse')

        old_location = handover.handover_location

        if old_location == new_location:

            messages.info(
                request,
                "This is already the selected handover location."
            )

            return redirect('browse')

        handover.handover_location = new_location

        handover.save(
            update_fields=['handover_location']
        )

        claimant = claim.claimant
        finder = claim.item.posted_by
        item_title = claim.item.title

        recipients = list(dict.fromkeys([
            claimant.email,
            finder.email
        ]))

        recipients = [
            email for email in recipients if email
        ]

        def send_location_notification():

            for email in recipients:

                send_campus_email(
                    subject="CampusFind - Handover Location Updated",
                    message=f"""
Hello,

The handover location for "{item_title}" has been updated.

Previous Location:
{old_location}

New Handover Location:
{new_location}

Please meet at the new location to complete the item handover.

Remember that both students must confirm the handover.

Thank you,
CampusFind Team
""",
                    recipient_email=email
                )

        transaction.on_commit(send_location_notification)

    messages.success(
        request,
        f"Handover location updated successfully: {new_location}"
    )

    return redirect('browse')


# =====================================================
# ACCEPT CLAIM
# =====================================================

@login_required(login_url='login')
def accept_claim(request, claim_id):

    return update_claim_status(
        request,
        claim_id,
        'accepted'
    )


# =====================================================
# REJECT CLAIM
# =====================================================

@login_required(login_url='login')
def reject_claim(request, claim_id):

    return update_claim_status(
        request,
        claim_id,
        'rejected'
    )


# =====================================================
# BOTH STUDENTS CONFIRM HANDOVER
# =====================================================

@login_required(login_url='login')
def confirm_handover(request, claim_id):

    if request.method != 'POST':
        return redirect('browse')

    with transaction.atomic():

        claim = get_object_or_404(
            ItemClaim.objects.select_for_update().select_related(
                'item',
                'item__posted_by',
                'match',
                'claimant'
            ),
            id=claim_id
        )

        if claim.status != 'accepted':

            messages.error(
                request,
                "This claim has not been accepted."
            )

            return redirect('browse')

        if not claim.match:

            messages.error(
                request,
                "No valid match is associated with this claim."
            )

            return redirect('browse')

        # Create handover if it does not exist
        handover, created = ItemHandover.objects.get_or_create(
            claim=claim,
            defaults={
                'handover_location': random.choice(HANDOVER_LOCATIONS)
            }
        )

        # Lock the handover record
        handover = ItemHandover.objects.select_for_update().get(
            claim=claim
        )

        if handover.handed_over_at:

            messages.info(
                request,
                "This handover has already been completed."
            )

            return redirect('browse')

        # Claimant confirms receiving the item
        if claim.claimant_id == request.user.id:

            if handover.claimant_confirmed:

                messages.info(
                    request,
                    "You have already confirmed the handover."
                )

                return redirect('browse')

            handover.claimant_confirmed = True

        # Finder confirms handing over the item
        elif claim.item.posted_by_id == request.user.id:

            if handover.finder_confirmed:

                messages.info(
                    request,
                    "You have already confirmed the handover."
                )

                return redirect('browse')

            handover.finder_confirmed = True

        else:

            messages.error(
                request,
                "You are not part of this handover."
            )

            return redirect('browse')

        send_notification = False

        # Both students must confirm
        if (
            handover.claimant_confirmed
            and handover.finder_confirmed
        ):

            handover.handed_over_at = timezone.now()

            # Update lost item status
            claim.match.lost_item.status = 'returned'

            claim.match.lost_item.save(
                update_fields=['status']
            )

            # Update found item status
            claim.match.found_item.status = 'returned'

            claim.match.found_item.save(
                update_fields=['status']
            )

            send_notification = True

        handover.save()

        if send_notification:

            item_title = claim.item.title

            recipients = list(dict.fromkeys([
                claim.claimant.email,
                claim.item.posted_by.email
            ]))

            recipients = [
                email for email in recipients if email
            ]

            def send_return_notifications():

                for email in recipients:

                    send_campus_email(
                        subject="CampusFind - Item Successfully Returned",
                        message=f"""
Hello,

The item "{item_title}" has been successfully handed over and received.

Both the finder and the owner have confirmed the handover.

Item Status: SUCCESSFULLY RETURNED

Thank you for using CampusFind!

CampusFind Team
""",
                        recipient_email=email
                    )

            transaction.on_commit(send_return_notifications)

        completed = handover.handed_over_at is not None

    if completed:

        messages.success(
            request,
            "Congratulations! The item has been successfully returned. "
            "Both students have been notified by email."
        )

    else:

        messages.success(
            request,
            "Your confirmation has been recorded. "
            "Waiting for the other student."
        )

    return redirect('browse')


# =====================================================
# DELETE ITEM
# =====================================================

@login_required(login_url='login')
def delete_item(request, item_id):

    if request.method == 'POST':

        item = get_object_or_404(
            LostFoundItem,
            id=item_id
        )

        if item.posted_by_id != request.user.id:

            messages.error(
                request,
                "You cannot delete someone else's report."
            )

            return redirect('browse')

        item.delete()

        messages.success(
            request,
            "Item report deleted successfully."
        )

    return redirect('browse')
