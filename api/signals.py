from django.db.models.signals import pre_save, post_save
from django.dispatch import receiver
from django.core.exceptions import ValidationError
from django.utils import timezone
import logging
import json

from .models import TenantUser, Lead, Deal, AuditLog, Tenant

logger = logging.getLogger(__name__)


@receiver(pre_save, sender=TenantUser)
def enforce_tenant_user_limit(sender, instance, **kwargs):
    if instance.pk:
        return
    
    tenant = instance.tenant
    current_user_count = tenant.users.count()
    max_users = tenant.get_plan_max_users()
    
    if current_user_count >= max_users:
        plan_name = tenant.get_plan_display()
        raise ValidationError(
            f"User limit reached for {plan_name} plan. "
            f"Current: {current_user_count}/{max_users}. "
            f"Please upgrade your plan to add more users."
        )

@receiver(post_save, sender=TenantUser)
def audit_user_added(sender, instance, created, **kwargs):
    if created:
        AuditLog.objects.create(
            tenant=instance.tenant,
            action='user_added',
            actor=None,
            entity_type='user',
            entity_id=instance.id,
            changes={
                'email': instance.email,
                'role': instance.role,
                'is_active': instance.is_active,
            }
        )
        logger.info(
            f"User added to tenant {instance.tenant.slug}: "
            f"{instance.email} ({instance.get_role_display()})"
        )
        
@receiver(pre_save, sender=Lead)
def validate_lead_assignment(sender, instance, **kwargs):
    if instance.assigned_to:
        if instance.assigned_to.role != 'sales_rep':
            raise ValidationError("Only sales representatives can be assigned leads")
        
        if instance.assigned_to.tenant_id != instance.tenant_id:
            raise ValidationError("Assigned user must belong to the same tenant")

@receiver(post_save, sender=Lead)
def audit_lead_changes(sender, instance, created, **kwargs):
    try:
        if created:
            AuditLog.objects.create(
                tenant=instance.tenant,
                action='lead_created',
                actor=instance.created_by,
                entity_type='lead',
                entity_id=instance.id,
                changes={
                    'name': instance.name,
                    'email': instance.email,
                    'status': instance.status,
                }
            )
            logger.info(f"Lead created: {instance.name} in tenant {instance.tenant.slug}")
        else:
            pass
    except Exception as e:
        logger.error(f"Error auditing lead changes: {str(e)}")

@receiver(pre_save, sender=Deal)
def validate_deal_stage_transition(sender, instance, **kwargs):
    if not instance.pk:
        return
    
    try:
        old_instance = Deal.objects.get(pk=instance.pk)
    except Deal.DoesNotExist:
        return
    
    if old_instance.stage != instance.stage:
        if not instance.can_move_to_stage(instance.stage):
            allowed = instance.STAGE_PROGRESSION.get(old_instance.stage, [])
            raise ValidationError(
                f"Cannot move from '{old_instance.stage}' to '{instance.stage}'. "
                f"Allowed stages: {allowed if allowed else 'None'}"
            )

@receiver(post_save, sender=Lead)
def audit_lead_reassignment(sender, instance, created, **kwargs):
    pass
