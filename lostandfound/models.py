from django.db import models
from django.contrib.auth.models import User


class StudentProfile(models.Model):

    user = models.OneToOneField(
        User,
        on_delete=models.CASCADE
    )

    student_id = models.CharField(max_length=30, unique=True)
    department = models.CharField(max_length=100)
    phone_number = models.CharField(max_length=10)
    father_name = models.CharField(max_length=100)
    mother_name = models.CharField(max_length=100)

    photo = models.ImageField(upload_to='student_photos/')
    student_id_card = models.FileField(upload_to='student_id_cards/')

    def __str__(self):
        return self.user.email



class LostFoundItem(models.Model):

    ITEM_TYPES = [
        ('lost', 'Lost'),
        ('found', 'Found'),
    ]

    CATEGORY_CHOICES = [
        ('Electronics', 'Electronics'),
        ('Books', 'Books'),
        ('Clothing', 'Clothing'),
        ('Accessories', 'Accessories'),
        ('Documents', 'Documents'),
        ('Others', 'Others'),
    ]

    LOCATION_CHOICES = [
        ('Library', 'Library'),
        ('Classroom', 'Classroom'),
        ('College Canteen', 'College Canteen'),
        ('Parking Area', 'Parking Area'),
        ('Playground', 'Playground'),
    ]

    STATUS_CHOICES = [
        ('open', 'Open'),
        ('matched', 'Matched'),
        ('returned', 'Returned'),
    ]

    posted_by = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name='reported_items'
    )

    item_type = models.CharField(
        max_length=10,
        choices=ITEM_TYPES
    )

    title = models.CharField(max_length=200)

    description = models.TextField(blank=True)

    category = models.CharField(
        max_length=50,
        choices=CATEGORY_CHOICES
    )

    brand = models.CharField(
        max_length=100,
        blank=True,
        default=''
    )

    color = models.CharField(
        max_length=50,
        blank=True,
        default=''
    )

    location = models.CharField(
        max_length=100,
        choices=LOCATION_CHOICES
    )

    item_date = models.DateField()

    # Private identifying details for found items
    hidden_details = models.TextField(blank=True, default='')

    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default='open'
    )

    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.title} - {self.item_type}"


class ItemPhoto(models.Model):

    item = models.ForeignKey(
        LostFoundItem,
        on_delete=models.CASCADE,
        related_name='photos'
    )

    image = models.ImageField(upload_to='lost_found_items/')

    def __str__(self):
        return self.item.title

class ItemMatch(models.Model):

    MATCH_STATUS = [
        ('pending', 'Pending'),
        ('accepted', 'Accepted'),
        ('rejected', 'Rejected'),
    ]

    lost_item = models.ForeignKey(
        LostFoundItem,
        on_delete=models.CASCADE,
        related_name='lost_matches'
    )

    found_item = models.ForeignKey(
        LostFoundItem,
        on_delete=models.CASCADE,
        related_name='found_matches'
    )

    match_score = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        default=0
    )

    status = models.CharField(
        max_length=20,
        choices=MATCH_STATUS,
        default='pending'
    )

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=['lost_item', 'found_item'],
                name='unique_lost_found_match'
            )
        ]

    def __str__(self):
        return f"{self.lost_item.title} - {self.match_score}%"


class ItemClaim(models.Model):

    CLAIM_STATUS = [
        ('pending', 'Pending'),
        ('accepted', 'Accepted'),
        ('rejected', 'Rejected'),
        ('cancelled', 'Cancelled'),
    ]

    # Connects this claim to the exact potential match
    match = models.ForeignKey(
        ItemMatch,
        on_delete=models.CASCADE,
        related_name='claims',
        null=True,
        blank=True
    )

    # The found item being claimed
    item = models.ForeignKey(
        LostFoundItem,
        on_delete=models.CASCADE,
        related_name='claims'
    )

    # The student who lost the item
    claimant = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name='item_claims'
    )

    verification_answer = models.TextField()

    proof = models.FileField(
        upload_to='claim_proofs/',
        blank=True
    )

    status = models.CharField(
        max_length=20,
        choices=CLAIM_STATUS,
        default='pending'
    )

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=['item', 'claimant'],
                name='unique_item_claimant'
            )
        ]

    def __str__(self):
        return f"{self.claimant.username} - {self.item.title}"



class ItemHandover(models.Model):

    claim = models.OneToOneField(
        ItemClaim,
        on_delete=models.CASCADE,
        related_name='handover'
    )

    # Both students must confirm the return
    claimant_confirmed = models.BooleanField(default=False)

    finder_confirmed = models.BooleanField(default=False)

    handover_notes = models.TextField(blank=True)

    # Selected campus handover location
    handover_location = models.CharField(
        max_length=200,
        blank=True,
        default=''
    )

    # Set only after both students confirm
    handed_over_at = models.DateTimeField(
        null=True,
        blank=True
    )

    def __str__(self):
        return f"Handover: {self.claim.item.title}"
