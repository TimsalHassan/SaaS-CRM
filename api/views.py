from rest_framework import viewsets, status, permissions
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.authtoken.models import Token
from django.contrib.auth.hashers import make_password
from django.db.models import Count, Sum, DecimalField, Q
from django.db.models.functions import Coalesce
from django.utils import timezone
from django.core.exceptions import ValidationError

from .models import Tenant, TenantUser, Lead, Deal, AuditLog
from .serializers import (
    TenantSerializer, TenantUserSerializer, TenantUserCreateSerializer,
    LeadSerializer, LeadAssignSerializer, DealSerializer, DealAdvanceStageSerializer,
    AuditLogSerializer
)
from .permissions import (
    IsTenantAuthenticated, IsTenantOwnerOrAdmin, IsSalesRepOrAdmin,
    CanAccessLead, CanAccessDeal
)

class AuthViewSet(viewsets.ViewSet):
    permission_classes = [permissions.AllowAny]

    # def get_serializer_class(self):
    #     return super().get_serializer_class()
    
    @action(detail=False, methods=['post'], url_path='register-tenant')
    def register_tenant(self, request):
        try:
            tenant_name = request.data.get('tenant_name', '').strip()
            tenant_slug = request.data.get('tenant_slug', '').strip()
            owner_email = request.data.get('email', '').strip()
            password = request.data.get('password', '').strip()
            first_name = request.data.get('first_name', '').strip()
            last_name = request.data.get('last_name', '').strip()
            
            if not all([tenant_name, tenant_slug, owner_email, password, first_name, last_name]):
                return Response(
                    {'error': 'Missing required fields'},
                    status=status.HTTP_400_BAD_REQUEST
                )
            if Tenant.objects.filter(slug=tenant_slug).exists():
                return Response(
                    {'error': 'Tenant slug already exists'},
                    status=status.HTTP_400_BAD_REQUEST
                )
            if TenantUser.objects.filter(email=owner_email).exists():
                return Response(
                    {'error': 'Email already registered'},
                    status=status.HTTP_400_BAD_REQUEST
                )
            tenant = Tenant.objects.create(
                name=tenant_name,
                slug=tenant_slug,
                plan='free',
                max_users=3
            )
            user = TenantUser.objects.create(
                tenant=tenant,
                email=owner_email,
                username=owner_email,
                first_name=first_name,
                last_name=last_name,
                role='owner',
                is_active=True
            )
            user.set_password(password)
            user.save()
            
            token, _ = Token.objects.get_or_create(user=user)
            
            return Response({
                'tenant': TenantSerializer(tenant).data,
                'user': TenantUserSerializer(user).data,
                'token': token.key,
                'message': 'Tenant and owner account created successfully'
            }, status=status.HTTP_201_CREATED)
        
        except Exception as e:
            return Response(
                {'error': str(e)},
                status=status.HTTP_400_BAD_REQUEST
            )
    
    @action(detail=False, methods=['post'], url_path='login')
    def login(self, request):
        try:
            email = request.data.get('email', '').strip()
            password = request.data.get('password', '').strip()
            tenant_slug = request.data.get('tenant_slug', '').strip()
            
            if not all([email, password, tenant_slug]):
                return Response(
                    {'error': 'Missing email, password, or tenant_slug'},
                    status=status.HTTP_400_BAD_REQUEST
                )
            try:
                tenant = Tenant.objects.get(slug=tenant_slug)
            except Tenant.DoesNotExist:
                return Response(
                    {'error': 'Tenant not found'},
                    status=status.HTTP_404_NOT_FOUND
                )
            
            try:
                user = TenantUser.objects.get(email=email, tenant=tenant)
            except TenantUser.DoesNotExist:
                return Response(
                    {'error': 'Invalid email or password'},
                    status=status.HTTP_401_UNAUTHORIZED
                )
            
            if not user.check_password(password):
                return Response(
                    {'error': 'Invalid email or password'},
                    status=status.HTTP_401_UNAUTHORIZED
                )
            
            if not user.is_active:
                return Response(
                    {'error': 'User account is inactive'},
                    status=status.HTTP_403_FORBIDDEN
                )
            token, _ = Token.objects.get_or_create(user=user)

            return Response({
                'token': token.key,
                'user': TenantUserSerializer(user).data,
                'tenant': TenantSerializer(tenant).data,
            }, status=status.HTTP_200_OK)
        
        except Exception as e:
            return Response(
                {'error': str(e)},
                status=status.HTTP_400_BAD_REQUEST
            )
    
    @action(detail=False, methods=['post'], url_path='logout', permission_classes=[IsTenantAuthenticated])
    def logout(self, request):
        try:
            request.user.auth_token.delete()
            return Response(
                {'message': 'Successfully logged out'},
                status=status.HTTP_200_OK
            )
        except Exception as e:
            return Response(
                {'error': str(e)},
                status=status.HTTP_400_BAD_REQUEST
            )

class TenantViewSet(viewsets.ModelViewSet):
    serializer_class = TenantSerializer
    permission_classes = [IsTenantAuthenticated]

    def get_queryset(self):
        tenant = self.request.user.tenant
        if not tenant:
            return Tenant.objects.none()
        return Tenant.objects.filter(id=tenant.id)
    
    @action(detail=False, methods=['get'], url_path='me')
    def me(self, request):
        tenant = request.tenant
        if not tenant:
            return Response(
                {'error': 'No tenant associated with request'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        serializer = self.get_serializer(tenant)
        return Response(serializer.data)

class TenantUserViewSet(viewsets.ModelViewSet):
    serializer_class = TenantUserSerializer
    permission_classes = [IsTenantAuthenticated]
    
    def get_queryset(self):
        tenant = self.request.tenant
        if not tenant:
            return TenantUser.objects.none()
        return TenantUser.objects.filter(tenant=tenant)
    
    def get_serializer_class(self):
        if self.action == 'create':
            return TenantUserCreateSerializer
        return TenantUserSerializer
    
    def perform_create(self, serializer):
        if not self._is_owner_or_admin(self.request.user):
            return Response(
                {'error': 'Only owners and admins can add users'},
                status=status.HTTP_403_FORBIDDEN
            )
        
        user = serializer.save(tenant=self.request.tenant, is_active=True)
    
    def perform_update(self, serializer):
        if not self._is_owner_or_admin(self.request.user):
            return Response(
                {'error': 'Only owners and admins can update users'},
                status=status.HTTP_403_FORBIDDEN
            )
        
        serializer.save()
    
    def _is_owner_or_admin(self, user):
        return user.role in ['owner', 'admin']

class LeadViewSet(viewsets.ModelViewSet):
    serializer_class = LeadSerializer
    permission_classes = [IsTenantAuthenticated]
    filterset_fields = ['status', 'assigned_to']
    search_fields = ['name', 'email', 'company']
    ordering_fields = ['created_at', 'status']
    
    def get_queryset(self):
        tenant = self.request.tenant
        user = self.request.user
        
        if not tenant:
            return Lead.objects.none()
        
        qs = Lead.objects.active().filter(tenant=tenant)
        
        if user.role == 'sales_rep':
            qs = qs.filter(assigned_to=user)
        
        return qs.select_related('assigned_to', 'created_by')
    
    def perform_create(self, serializer):
        serializer.save(tenant=self.request.tenant, created_by=self.request.user)
    
    def perform_update(self, serializer):
        lead = self.get_object()

        if not self._can_edit_lead(self.request.user, lead):
            return Response(
                {'error': 'You do not have permission to edit this lead'},
                status=status.HTTP_403_FORBIDDEN
            )
        
        serializer.save()
    
    def perform_destroy(self, instance):
        if not self._is_owner_or_admin(self.request.user):
            return Response(
                {'error': 'Only owners and admins can delete leads'},
                status=status.HTTP_403_FORBIDDEN
            )
        
        instance.is_deleted = True
        instance.save()
    
    @action(detail=True, methods=['post'], url_path='assign')
    def assign(self, request, pk=None):
        lead = self.get_object()
        
        serializer = LeadAssignSerializer(data=request.data)
        if not serializer.is_valid():
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
        
        new_assignee = serializer.validated_data['assigned_to']
        old_assignee = lead.assigned_to
        
        if new_assignee.tenant_id != lead.tenant_id:
            return Response(
                {'error': 'Assignee must belong to the same tenant'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        lead.assigned_to = new_assignee
        lead.save()

        changes = {}
        if old_assignee:
            changes['assigned_to'] = {
                'before': old_assignee.id,
                'after': new_assignee.id
            }
        else:
            changes['assigned_to'] = {
                'before': None,
                'after': new_assignee.id
            }
        AuditLog.objects.create(
            tenant=lead.tenant,
            action='lead_reassigned',
            actor=request.user,
            entity_type='lead',
            entity_id=lead.id,
            changes=changes
        )
        return Response(
            LeadSerializer(lead).data,
            status=status.HTTP_200_OK
        )
    
    def _can_edit_lead(self, user, lead):
        if user.role in ['owner', 'admin']:
            return True
        if user.role == 'sales_rep' and lead.assigned_to_id == user.id:
            return True
        return False
    
    def _is_owner_or_admin(self, user):
        return user.role in ['owner', 'admin']


class DealViewSet(viewsets.ModelViewSet):
    serializer_class = DealSerializer
    permission_classes = [IsTenantAuthenticated]
    filterset_fields = ['stage']
    search_fields = ['lead__name']
    ordering_fields = ['created_at', 'stage', 'value']
    
    def get_queryset(self):
        tenant = self.request.tenant
        if not tenant:
            return Deal.objects.none()
        
        return Deal.objects.filter(tenant=tenant).select_related('lead', 'created_by')
    
    def perform_create(self, serializer):
        lead = serializer.validated_data.get('lead')
        
        if lead.tenant_id != self.request.tenant.id:
            return Response(
                {'error': 'Lead must belong to the same tenant'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        serializer.save(tenant=self.request.tenant, created_by=self.request.user)
    
    @action(detail=True, methods=['post'], url_path='advance-stage')
    def advance_stage(self, request, pk=None):
        deal = self.get_object()
        
        serializer = DealAdvanceStageSerializer(data=request.data)
        if not serializer.is_valid():
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
        
        new_stage = serializer.validated_data['stage']
        
        if not deal.can_move_to_stage(new_stage):
            allowed = deal.STAGE_PROGRESSION.get(deal.stage, [])
            return Response(
                {
                    'error': f"Cannot move from '{deal.stage}' to '{new_stage}'",
                    'allowed_stages': allowed
                },
                status=status.HTTP_400_BAD_REQUEST
            )

        old_stage = deal.stage
        deal.stage = new_stage

        if new_stage == 'closed_won':
            deal.actual_close_date = timezone.now().date()
        
        deal.save()
        if new_stage == 'closed_lost':
            deal.lead.status = 'lost'
            deal.lead.save()
        
        return Response(
            DealSerializer(deal).data,
            status=status.HTTP_200_OK
        )

class AuditLogViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = AuditLogSerializer
    permission_classes = [IsTenantAuthenticated]
    
    def get_queryset(self):
        tenant = self.request.tenant
        user = self.request.user
        
        if user.role not in ['owner', 'admin']:
            return AuditLog.objects.none()
        
        return AuditLog.objects.filter(tenant=tenant).select_related('actor')
    
    def list(self, request, *args, **kwargs):
        if request.user.role not in ['owner', 'admin']:
            return Response(
                {'error': 'Only owners and admins can view audit logs'},
                status=status.HTTP_403_FORBIDDEN
            )
        
        return super().list(request, *args, **kwargs)
