# ============================================================
# CROP SAVER UGANDA — Django Backend
# ============================================================
# File: backend/cropsaver/models.py

from django.db import models
from django.contrib.auth.models import AbstractUser
import uuid


class District(models.Model):
    id = models.CharField(max_length=10, primary_key=True)
    name = models.CharField(max_length=100)
    region = models.CharField(max_length=100)
    drought_score = models.IntegerField()
    rainfall_mm = models.IntegerField()
    soil_type = models.CharField(max_length=100)
    population = models.IntegerField(default=0)

    def __str__(self):
        return f"{self.name} ({self.region})"


class User(AbstractUser):
    ROLES = [('farmer','Farmer'),('admin','Admin'),('trader','Trader'),('delivery','Delivery'),('investor','Investor')]
    LANGUAGES = [('english','English'),('luganda','Luganda'),('luo','Luo'),('ateso','Ateso')]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    phone = models.CharField(max_length=20, unique=True)
    role = models.CharField(max_length=20, choices=ROLES, default='farmer')
    district = models.ForeignKey(District, on_delete=models.SET_NULL, null=True, blank=True)
    language = models.CharField(max_length=20, choices=LANGUAGES, default='english')
    avatar = models.CharField(max_length=5, blank=True)
    is_verified = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    last_login_at = models.DateTimeField(null=True, blank=True)


class Crop(models.Model):
    CATEGORIES = [('Cereal','Cereal'),('Legume','Legume'),('Root Crop','Root Crop'),('Vegetable','Vegetable')]
    STATUS = [('available','Available'),('limited','Limited'),('out_of_stock','Out of Stock')]

    id = models.CharField(max_length=20, primary_key=True)
    name = models.CharField(max_length=200)
    category = models.CharField(max_length=50, choices=CATEGORIES)
    local_name_luganda = models.CharField(max_length=100, blank=True)
    local_name_luo = models.CharField(max_length=100, blank=True)
    local_name_ateso = models.CharField(max_length=100, blank=True)
    drought_score = models.IntegerField()
    survival_dry_days = models.IntegerField()
    yield_per_acre = models.CharField(max_length=50)
    maturity_days = models.IntegerField()
    price_per_kg = models.DecimalField(max_digits=10, decimal_places=2)
    seed_price_per_kg = models.DecimalField(max_digits=10, decimal_places=2)
    description = models.TextField()
    planting_tips = models.TextField(blank=True)
    irrigation_tips = models.TextField(blank=True)
    weather_suitability = models.TextField(blank=True)
    color = models.CharField(max_length=10, default='#16a34a')
    image = models.ImageField(upload_to='crops/', blank=True, null=True)
    status = models.CharField(max_length=20, choices=STATUS, default='available')
    rating = models.DecimalField(max_digits=3, decimal_places=1, default=0)
    reviews_count = models.IntegerField(default=0)
    recommended_districts = models.ManyToManyField(District, related_name='recommended_crops', blank=True)
    sdg_tags = models.JSONField(default=list, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return self.name


class Trader(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='trader_profile')
    business_name = models.CharField(max_length=200)
    location = models.CharField(max_length=200)
    phone = models.CharField(max_length=20)
    rating = models.DecimalField(max_digits=3, decimal_places=1, default=0)
    is_verified = models.BooleanField(default=False)
    delivery_days = models.IntegerField(default=5)
    crops = models.ManyToManyField(Crop, related_name='traders', blank=True)
    joined_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.business_name


class Order(models.Model):
    STATUSES = [('pending','Pending'),('confirmed','Confirmed'),('shipped','Shipped'),('delivered','Delivered'),('cancelled','Cancelled')]
    PAYMENT_METHODS = [('mtn_momo','MTN MoMo'),('airtel_money','Airtel Money'),('flutterwave','Flutterwave'),('pesapal','Pesapal'),('card','Card')]
    PAYMENT_STATUSES = [('pending','Pending'),('paid','Paid'),('failed','Failed'),('refunded','Refunded')]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    farmer = models.ForeignKey(User, on_delete=models.CASCADE, related_name='orders')
    crop = models.ForeignKey(Crop, on_delete=models.PROTECT)
    trader = models.ForeignKey(Trader, on_delete=models.SET_NULL, null=True)
    delivery_person = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name='deliveries')
    quantity_kg = models.DecimalField(max_digits=10, decimal_places=2)
    total_price = models.DecimalField(max_digits=12, decimal_places=2)
    status = models.CharField(max_length=20, choices=STATUSES, default='pending')
    payment_method = models.CharField(max_length=30, choices=PAYMENT_METHODS)
    payment_status = models.CharField(max_length=20, choices=PAYMENT_STATUSES, default='pending')
    delivery_address = models.TextField()
    delivery_lat = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    delivery_lng = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    order_date = models.DateTimeField(auto_now_add=True)
    shipped_date = models.DateTimeField(null=True, blank=True)
    delivered_date = models.DateTimeField(null=True, blank=True)
    notes = models.TextField(blank=True)

    def __str__(self):
        return f"Order #{str(self.id)[:8]} — {self.farmer.username} — {self.crop.name}"


class Review(models.Model):
    farmer = models.ForeignKey(User, on_delete=models.CASCADE, related_name='reviews')
    crop = models.ForeignKey(Crop, on_delete=models.CASCADE, related_name='reviews')
    order = models.OneToOneField(Order, on_delete=models.CASCADE, null=True, blank=True)
    rating = models.IntegerField(choices=[(i,i) for i in range(1,6)])
    comment = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)
    is_approved = models.BooleanField(default=True)

    def __str__(self):
        return f"Review by {self.farmer.username} on {self.crop.name}"


class WeatherAlert(models.Model):
    TYPES = [('drought','Drought'),('rain','Rain'),('planting','Planting'),('harvest','Harvest'),('pest','Pest')]
    SEVERITIES = [('low','Low'),('medium','Medium'),('high','High'),('critical','Critical')]

    title = models.CharField(max_length=200)
    message = models.TextField()
    alert_type = models.CharField(max_length=20, choices=TYPES)
    severity = models.CharField(max_length=20, choices=SEVERITIES, default='medium')
    districts = models.ManyToManyField(District, related_name='alerts')
    sent_sms = models.BooleanField(default=False)
    sent_whatsapp = models.BooleanField(default=False)
    sent_push = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    expires_at = models.DateTimeField(null=True, blank=True)

    def __str__(self):
        return f"{self.alert_type.upper()} Alert — {self.severity}"


class Tutorial(models.Model):
    TYPES = [('video','Video'),('guide','Guide'),('pdf','PDF')]
    title = models.CharField(max_length=200)
    category = models.CharField(max_length=50)
    content_type = models.CharField(max_length=10, choices=TYPES)
    duration_minutes = models.IntegerField(default=0)
    description = models.TextField()
    thumbnail = models.ImageField(upload_to='tutorials/', blank=True)
    video_url = models.URLField(blank=True)
    content = models.TextField(blank=True)
    language = models.CharField(max_length=20, default='english')
    created_at = models.DateTimeField(auto_now_add=True)


class Notification(models.Model):
    CHANNELS = [('in_app','In-App'),('sms','SMS'),('whatsapp','WhatsApp'),('push','Push')]
    title = models.CharField(max_length=200)
    message = models.TextField()
    target_role = models.CharField(max_length=20, blank=True)
    target_district = models.ForeignKey(District, on_delete=models.SET_NULL, null=True, blank=True)
    channel = models.CharField(max_length=20, choices=CHANNELS)
    sent_count = models.IntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)
    sent_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True)


class AuditLog(models.Model):
    user = models.ForeignKey(User, on_delete=models.SET_NULL, null=True)
    action = models.CharField(max_length=200)
    model = models.CharField(max_length=50)
    object_id = models.CharField(max_length=100, blank=True)
    details = models.JSONField(default=dict)
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
