from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator
from django.db import models


class Category(models.Model):
    class Kind(models.TextChoices):
        ITEM = "ITEM", "Item"
        SERVICE = "SERVICE", "Service"

    name = models.CharField(max_length=80)
    slug = models.SlugField(max_length=80, unique=True)
    kind = models.CharField(max_length=8, choices=Kind.choices)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["kind", "name"]
        verbose_name_plural = "categories"

    def __str__(self):
        return f"{self.name} ({self.kind})"


class Listing(models.Model):
    """Single-table inheritance: ItemListing (SALE/EXCHANGE) and ServiceListing (OFFER/REQUEST)."""

    class Type(models.TextChoices):
        ITEM = "ITEM", "Item"
        SERVICE = "SERVICE", "Service"

    class Transaction(models.TextChoices):
        SALE = "SALE", "For sale"
        EXCHANGE = "EXCHANGE", "For exchange"

    class Condition(models.TextChoices):
        NEW = "NEW", "New"
        GOOD = "GOOD", "Good"
        FAIR = "FAIR", "Fair"

    class Direction(models.TextChoices):
        OFFER = "OFFER", "Service offered"
        REQUEST = "REQUEST", "Service requested"

    class Status(models.TextChoices):
        ACTIVE = "ACTIVE", "Active"
        CLOSED = "CLOSED", "Closed"
        HIDDEN = "HIDDEN", "Hidden by moderation"

    listing_type = models.CharField(max_length=8, choices=Type.choices)
    # ItemListing fields
    transaction_type = models.CharField(max_length=8, choices=Transaction.choices, blank=True)
    condition = models.CharField(max_length=4, choices=Condition.choices, blank=True)
    exchange_wish = models.CharField(max_length=255, blank=True)
    # ServiceListing fields
    service_direction = models.CharField(max_length=8, choices=Direction.choices, blank=True)
    budget = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True,
                                 validators=[MinValueValidator(0)])
    # Common fields
    title = models.CharField(max_length=120)
    description = models.TextField(max_length=4000)
    category = models.ForeignKey(Category, on_delete=models.PROTECT, related_name="listings")
    price = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True,
                                validators=[MinValueValidator(0)], help_text="Informative only (no online payment).")
    contact_info = models.CharField(max_length=200)
    status = models.CharField(max_length=6, choices=Status.choices, default=Status.ACTIVE, db_index=True)
    moderation_reason = models.CharField(max_length=255, blank=True)
    # Reference to Identity.User by identifier only (no cross-service foreign key).
    owner_id = models.PositiveBigIntegerField(db_index=True)
    owner_name = models.CharField(max_length=160, help_text="Snapshot of the owner's name from the JWT.")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["status", "listing_type", "-created_at"])]
        constraints = [
            models.CheckConstraint(condition=models.Q(price__gte=0) | models.Q(price__isnull=True), name="listing_price_positive"),
        ]

    def __str__(self):
        return self.title

    def clean(self):
        errors = {}
        if self.listing_type == self.Type.ITEM:
            if not self.transaction_type:
                errors["transaction_type"] = "Choose sale or exchange."
            if self.transaction_type == self.Transaction.SALE and self.price is None:
                errors["price"] = "A price is required for an item for sale."
            if self.transaction_type == self.Transaction.EXCHANGE and not self.exchange_wish:
                errors["exchange_wish"] = "Describe what you would like in exchange."
            self.service_direction, self.budget = "", None
        elif self.listing_type == self.Type.SERVICE:
            if not self.service_direction:
                errors["service_direction"] = "Choose service offer or service request."
            self.transaction_type, self.condition, self.exchange_wish = "", "", ""
        if self.category_id and self.category.kind != self.listing_type:
            errors["category"] = "This category does not match the listing type."
        if errors:
            raise ValidationError(errors)
