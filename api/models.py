from django.db import models
from django.contrib.auth.models import AbstractUser
from django.utils import timezone
from django.core.exceptions import ValidationError
import json

class ActiveManager(models.Manager):
    def active(self):
        return self.filter(is_deleted=False)

class Tenant(models.Model):
    PLAN_CHOICES = [
        ('free', 'Free'),
        ('pro', 'Pro'),
        ('enterprise', 'Enterprise'),
    ]
    name = models.CharField(max_length=255)
    slug = models.SlugField(unique=True)
    is_active = models.BooleanField(default=True)
    plan = models.CharField(max_length=20, choices=PLAN_CHOICES, default='free')
    max_users = models.IntegerField(default=3)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        ordering = ['-created_at']
    
    def __str__(self):
        return f"{self.name} ({self.slug})"
    
    def get_plan_max_users(self):
        plan_limits = {'free': 3, 'pro': 10, 'enterprise': float('inf'),}
        return plan_limits.get(self.plan, 3)

class TenantUser(AbstractUser):
    ROLE_CHOICES = [
        ('owner', 'Owner'),
        ('admin', 'Admin'),
        ('sales_rep', 'Sales Rep'),
    ]
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name='users', blank=True, null=True)
    role = models.CharField(max_length=20, choices=ROLE_CHOICES, default='sales_rep')
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.username} - {self.get_role_display()}"
    
    def is_owner(self):
        return self.role == 'owner'
    
    def is_admin(self):
        return self.role == 'admin'
    
    def is_sales_rep(self):
        return self.role == 'sales_rep'

class Lead(models.Model):
    STATUS_CHOICES = [
        ('new', 'New'),
        ('contacted', 'Contacted'),
        ('qualified', 'Qualified'),
        ('lost', 'Lost'),
    ]
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name='leads')
    name = models.CharField(max_length=255)
    email = models.EmailField()
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='new')
    assigned_to = models.ForeignKey(TenantUser, on_delete=models.SET_NULL, null=True, blank=True, related_name='assigned_leads', limit_choices_to={'role': 'sales_rep'})
    created_by = models.ForeignKey(TenantUser, on_delete=models.SET_NULL, null=True, blank=True, related_name='created_leads')
    is_deleted = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    objects = ActiveManager()
    
    def __str__(self):
        return f"{self.name} ({self.tenant.slug})"
    
    def clean(self):
        if self.assigned_to and self.assigned_to.tenant_id != self.tenant_id:
            raise ValidationError("Assigned user must belong to the same tenant")

class Deal(models.Model):
    STAGE_CHOICES = [
        ('proposal', 'Proposal'),
        ('negotiation', 'Negotiation'),
        ('closed_won', 'Closed Won'),
        ('closed_lost', 'Closed Lost'),
    ]
    STAGE_PROGRESSION = {
        'proposal': ['negotiation'],
        'negotiation': ['closed_won', 'closed_lost'],
        'closed_won': [],
        'closed_lost': [],
    }
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name='deals')
    lead = models.OneToOneField(Lead, on_delete=models.CASCADE, related_name='deal')
    value = models.DecimalField(max_digits=12, decimal_places=2)
    stage = models.CharField(max_length=20, choices=STAGE_CHOICES, default='proposal')
    expected_close_date = models.DateField(null=True, blank=True)
    actual_close_date = models.DateField(null=True, blank=True)
    created_by = models.ForeignKey(
        TenantUser,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='created_deals'
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    def __str__(self):
        return f"Deal - {self.lead.name} ({self.stage})"
    
    def can_move_to_stage(self, new_stage):
        allowed_stages = self.STAGE_PROGRESSION.get(self.stage, [])
        return new_stage in allowed_stages
    
    def clean(self):
        if self.lead.tenant_id != self.tenant_id:
            raise ValidationError("Deal's lead must belong to the same tenant")
        
        if self.stage not in dict(self.STAGE_CHOICES):
            raise ValidationError("Invalid stage")

class AuditLog(models.Model):
    ACTION_CHOICES = [
        ('lead_created', 'Lead Created'),
        ('lead_updated', 'Lead Updated'),
        ('lead_reassigned', 'Lead Reassigned'),
        ('deal_created', 'Deal Created'),
        ('deal_stage_changed', 'Deal Stage Changed'),
        ('user_added', 'User Added'),
        ('user_updated', 'User Updated'),
    ]
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, related_name='audit_logs')
    action = models.CharField(max_length=50, choices=ACTION_CHOICES)
    actor = models.ForeignKey(
        TenantUser,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='audit_logs_created'
    )
    entity_type = models.CharField(max_length=50)  # 'lead', 'deal', 'user'
    entity_id = models.IntegerField()
    changes = models.JSONField(default=dict, help_text="Before/after diff")
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    user_agent = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['tenant', 'entity_type', 'action']),
            models.Index(fields=['tenant', 'created_at']),
        ]
    
    def __str__(self):
        return f"{self.action} - {self.entity_type}({self.entity_id})"
