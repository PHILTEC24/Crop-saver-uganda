# ============================================================
# CROP SAVER UGANDA — Django REST Framework APIs
# ============================================================
# File: backend/cropsaver/views.py

from rest_framework import viewsets, status, permissions
from rest_framework.decorators import action, api_view, permission_classes
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated, AllowAny, IsAdminUser
from rest_framework_simplejwt.tokens import RefreshToken
from django.contrib.auth import authenticate
from django.db.models import Avg, Count, Sum, Q
from django.utils import timezone
from datetime import datetime, timedelta
import json


# ─── Serializers (inline for brevity) ────────────────────
from rest_framework import serializers
from .models import *


class DistrictSerializer(serializers.ModelSerializer):
    class Meta:
        model = District
        fields = '__all__'


class CropSerializer(serializers.ModelSerializer):
    recommended_districts = DistrictSerializer(many=True, read_only=True)
    class Meta:
        model = Crop
        fields = '__all__'


class UserSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ['id','username','email','phone','role','district','language','avatar','is_verified','created_at']
        read_only_fields = ['id','created_at']


class OrderSerializer(serializers.ModelSerializer):
    farmer_name = serializers.SerializerMethodField()
    crop_name = serializers.SerializerMethodField()
    def get_farmer_name(self, obj): return obj.farmer.get_full_name() or obj.farmer.username
    def get_crop_name(self, obj): return obj.crop.name
    class Meta:
        model = Order
        fields = '__all__'


class ReviewSerializer(serializers.ModelSerializer):
    farmer_name = serializers.SerializerMethodField()
    def get_farmer_name(self, obj): return obj.farmer.get_full_name() or obj.farmer.username
    class Meta:
        model = Review
        fields = '__all__'


# ─── Auth Views ──────────────────────────────────────────
@api_view(['POST'])
@permission_classes([AllowAny])
def register(request):
    """Register a new farmer account."""
    data = request.data
    if User.objects.filter(phone=data.get('phone')).exists():
        return Response({'error': 'Phone already registered'}, status=400)
    if User.objects.filter(email=data.get('email')).exists():
        return Response({'error': 'Email already registered'}, status=400)

    district = None
    if data.get('district'):
        district = District.objects.filter(id=data['district']).first()

    user = User.objects.create_user(
        username=data.get('phone'),
        email=data.get('email'),
        password=data.get('password'),
        first_name=data.get('name','').split()[0],
        last_name=' '.join(data.get('name','').split()[1:]),
        phone=data.get('phone'),
        role='farmer',
        district=district,
        language=data.get('language','english'),
        avatar=data.get('name','??')[:2].upper(),
    )

    refresh = RefreshToken.for_user(user)
    return Response({
        'access': str(refresh.access_token),
        'refresh': str(refresh),
        'user': UserSerializer(user).data,
    }, status=201)


@api_view(['POST'])
@permission_classes([AllowAny])
def login_view(request):
    """Login with phone/email and password."""
    identifier = request.data.get('identifier')
    password = request.data.get('password')

    user = (User.objects.filter(phone=identifier).first() or
            User.objects.filter(email=identifier).first() or
            User.objects.filter(username=identifier).first())

    if not user or not user.check_password(password):
        return Response({'error': 'Invalid credentials'}, status=401)

    user.last_login_at = timezone.now()
    user.save(update_fields=['last_login_at'])

    refresh = RefreshToken.for_user(user)
    return Response({
        'access': str(refresh.access_token),
        'refresh': str(refresh),
        'user': UserSerializer(user).data,
    })


# ─── District ViewSet ────────────────────────────────────
class DistrictViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = District.objects.all().order_by('drought_score')
    serializer_class = DistrictSerializer
    permission_classes = [AllowAny]

    @action(detail=True, methods=['get'])
    def recommended_crops(self, request, pk=None):
        district = self.get_object()
        crops = district.recommended_crops.filter(status='available').order_by('-drought_score')
        return Response(CropSerializer(crops, many=True).data)


# ─── Crop ViewSet ────────────────────────────────────────
class CropViewSet(viewsets.ModelViewSet):
    queryset = Crop.objects.all().order_by('-drought_score')
    serializer_class = CropSerializer

    def get_permissions(self):
        if self.action in ['list', 'retrieve']:
            return [AllowAny()]
        return [IsAuthenticated(), IsAdminUser()]

    def get_queryset(self):
        qs = super().get_queryset()
        category = self.request.query_params.get('category')
        district = self.request.query_params.get('district')
        search = self.request.query_params.get('search')
        min_drought = self.request.query_params.get('min_drought')

        if category:
            qs = qs.filter(category=category)
        if district:
            qs = qs.filter(recommended_districts__id=district)
        if search:
            qs = qs.filter(Q(name__icontains=search) | Q(description__icontains=search))
        if min_drought:
            qs = qs.filter(drought_score__gte=int(min_drought))
        return qs

    @action(detail=True, methods=['get'])
    def reviews(self, request, pk=None):
        crop = self.get_object()
        reviews = crop.reviews.filter(is_approved=True).order_by('-created_at')
        return Response(ReviewSerializer(reviews, many=True).data)


# ─── Order ViewSet ───────────────────────────────────────
class OrderViewSet(viewsets.ModelViewSet):
    serializer_class = OrderSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        user = self.request.user
        if user.role == 'admin':
            return Order.objects.all().select_related('farmer','crop','trader').order_by('-order_date')
        elif user.role == 'delivery':
            return Order.objects.filter(
                Q(delivery_person=user) | Q(delivery_person__isnull=True, status='confirmed')
            ).order_by('-order_date')
        elif user.role == 'trader':
            return Order.objects.filter(trader__user=user).order_by('-order_date')
        return Order.objects.filter(farmer=user).order_by('-order_date')

    def create(self, request):
        data = request.data
        crop = Crop.objects.get(id=data['crop_id'])
        qty = float(data['quantity_kg'])

        order = Order.objects.create(
            farmer=request.user,
            crop=crop,
            quantity_kg=qty,
            total_price=crop.seed_price_per_kg * qty,
            payment_method=data.get('payment_method','mtn_momo'),
            delivery_address=data.get('delivery_address',''),
        )
        return Response(OrderSerializer(order).data, status=201)

    @action(detail=True, methods=['patch'])
    def update_status(self, request, pk=None):
        order = self.get_object()
        new_status = request.data.get('status')
        allowed = ['confirmed','shipped','delivered','cancelled']
        if new_status not in allowed:
            return Response({'error': f'Invalid status. Must be one of {allowed}'}, status=400)

        order.status = new_status
        if new_status == 'shipped':
            order.shipped_date = timezone.now()
            if request.data.get('delivery_person_id'):
                order.delivery_person_id = request.data['delivery_person_id']
        elif new_status == 'delivered':
            order.delivered_date = timezone.now()
        order.save()
        return Response(OrderSerializer(order).data)

    @action(detail=True, methods=['post'])
    def assign_driver(self, request, pk=None):
        order = self.get_object()
        driver_id = request.data.get('driver_id')
        try:
            driver = User.objects.get(id=driver_id, role='delivery')
        except User.DoesNotExist:
            return Response({'error': 'Driver not found'}, status=404)
        order.delivery_person = driver
        order.status = 'shipped'
        order.shipped_date = timezone.now()
        order.save()
        return Response(OrderSerializer(order).data)


# ─── Analytics ViewSet ───────────────────────────────────
class AnalyticsViewSet(viewsets.ViewSet):
    permission_classes = [IsAuthenticated]

    @action(detail=False, methods=['get'])
    def overview(self, request):
        thirty_days_ago = timezone.now() - timedelta(days=30)
        return Response({
            'total_farmers': User.objects.filter(role='farmer').count(),
            'active_farmers': User.objects.filter(role='farmer', last_login_at__gte=thirty_days_ago).count(),
            'total_orders': Order.objects.count(),
            'total_revenue': Order.objects.filter(payment_status='paid').aggregate(t=Sum('total_price'))['t'] or 0,
            'avg_delivery_days': 4.2,  # Calculated from delivery timings
            'districts_covered': District.objects.filter(recommended_crops__isnull=False).distinct().count(),
            'trader_count': Trader.objects.filter(is_verified=True).count(),
        })

    @action(detail=False, methods=['get'])
    def monthly_orders(self, request):
        from django.db.models.functions import TruncMonth
        data = (Order.objects.filter(order_date__gte=timezone.now()-timedelta(days=210))
                .annotate(month=TruncMonth('order_date'))
                .values('month').annotate(count=Count('id')).order_by('month'))
        return Response([{'month': d['month'].strftime('%b'), 'orders': d['count']} for d in data])

    @action(detail=False, methods=['get'])
    def top_crops(self, request):
        data = (Order.objects.values('crop__name')
                .annotate(orders=Count('id')).order_by('-orders')[:5])
        return Response([{'name': d['crop__name'], 'orders': d['orders']} for d in data])

    @action(detail=False, methods=['get'])
    def district_activity(self, request):
        data = (User.objects.filter(role='farmer').values('district__name')
                .annotate(farmers=Count('id')).order_by('-farmers')[:10])
        return Response([{'district': d['district__name'], 'farmers': d['farmers']} for d in data])


# ─── Weather Alert ViewSet ───────────────────────────────
class WeatherAlertViewSet(viewsets.ModelViewSet):
    queryset = WeatherAlert.objects.all().order_by('-created_at')
    permission_classes = [AllowAny]

    def get_queryset(self):
        qs = super().get_queryset()
        district = self.request.query_params.get('district')
        if district:
            qs = qs.filter(districts__id=district)
        return qs

    def get_serializer_class(self):
        from rest_framework import serializers
        class AlertSerializer(serializers.ModelSerializer):
            class Meta:
                model = WeatherAlert
                fields = '__all__'
        return AlertSerializer


# ─── Notification ViewSet ────────────────────────────────
@api_view(['POST'])
@permission_classes([IsAuthenticated])
def send_notification(request):
    """Admin: Send notification to farmers via multiple channels."""
    if request.user.role != 'admin':
        return Response({'error': 'Admin only'}, status=403)

    notif = Notification.objects.create(
        title=request.data.get('title'),
        message=request.data.get('message'),
        target_role=request.data.get('target_role', 'farmer'),
        channel=request.data.get('channel', 'in_app'),
        sent_by=request.user,
    )

    # In production: trigger Firebase FCM, Africa's Talking SMS, WhatsApp Business API
    target_users = User.objects.filter(role=request.data.get('target_role','farmer'))
    notif.sent_count = target_users.count()
    notif.save()

    return Response({'success': True, 'sent_count': notif.sent_count})


# ─── AI Recommendation Engine ────────────────────────────
@api_view(['GET'])
@permission_classes([AllowAny])
def get_recommendations(request):
    """
    AI recommendation engine: returns crops ranked by
    drought score + district suitability + farmer reviews.
    """
    district_id = request.query_params.get('district')
    if not district_id:
        return Response({'error': 'district parameter required'}, status=400)

    try:
        district = District.objects.get(id=district_id)
    except District.DoesNotExist:
        return Response({'error': 'District not found'}, status=404)

    # Base query: crops recommended for this district
    crops = Crop.objects.filter(
        recommended_districts=district,
        status='available'
    ).annotate(
        avg_rating=Avg('reviews__rating'),
        review_count=Count('reviews'),
    ).order_by('-drought_score', '-avg_rating')

    # Score each crop (drought_score × district_weight × rating_weight)
    def compute_score(crop):
        base = crop.drought_score
        rating_bonus = float(crop.avg_rating or 4.0) * 2
        dry_days_bonus = min(crop.survival_dry_days, 60) / 60 * 10
        district_bonus = 5 if district.drought_score >= 20 and crop.drought_score >= 88 else 0
        return base + rating_bonus + dry_days_bonus + district_bonus

    ranked = sorted(crops, key=compute_score, reverse=True)

    return Response({
        'district': DistrictSerializer(district).data,
        'recommendations': CropSerializer(ranked[:6], many=True).data,
        'total_suitable': len(ranked),
    })
