from rest_framework import serializers
from .models import Tenant, TenantUser, Lead, Deal, AuditLog


class TenantSerializer(serializers.ModelSerializer):
    plan_display = serializers.CharField(source='get_plan_display', read_only=True)
    user_count = serializers.SerializerMethodField()
    
    class Meta:
        model = Tenant
        fields = ['id', 'name', 'slug', 'is_active', 'plan', 'plan_display', 
                  'max_users', 'user_count', 'created_at', 'updated_at']
        read_only_fields = ['created_at', 'updated_at']
    
    def get_user_count(self, obj):
        return obj.users.count()

class TenantUserSerializer(serializers.ModelSerializer):
    role_display = serializers.CharField(source='get_role_display', read_only=True)
    
    class Meta:
        model = TenantUser
        fields = ['id', 'email', 'first_name', 'last_name', 'role', 'role_display',
                  'is_active', 'created_at']
        read_only_fields = ['created_at']

class TenantUserCreateSerializer(serializers.ModelSerializer):
    password = serializers.CharField(write_only=True, min_length=8)
    
    class Meta:
        model = TenantUser
        fields = ['email', 'first_name', 'last_name', 'password', 'role']
    
    def create(self, validated_data):
        password = validated_data.pop('password')
        user = TenantUser(**validated_data)
        user.set_password(password)
        user.username = validated_data.get('email')
        return user

class LeadSerializer(serializers.ModelSerializer):
    assigned_to_name = serializers.CharField(
        source='assigned_to.get_full_name',
        read_only=True
    )
    created_by_name = serializers.CharField(
        source='created_by.get_full_name',
        read_only=True
    )
    
    class Meta:
        model = Lead
        fields = ['id', 'name', 'email', 'status',
                  'assigned_to', 'assigned_to_name', 'created_by', 'created_by_name',
                  'created_at', 'updated_at']
        read_only_fields = ['created_by', 'created_by_name', 'created_at', 'updated_at']
    
    def validate_assigned_to(self, value):
        if value and value.role != 'sales_rep':
            raise serializers.ValidationError("Only sales representatives can be assigned leads")
        return value

class LeadAssignSerializer(serializers.Serializer):
    assigned_to = serializers.PrimaryKeyRelatedField(
        queryset=TenantUser.objects.filter(role='sales_rep')
    )
    
    def validate_assigned_to(self, value):
        if value.role != 'sales_rep':
            raise serializers.ValidationError("Only sales representatives can be assigned leads")
        return value

class DealSerializer(serializers.ModelSerializer):
    lead_name = serializers.CharField(source='lead.name', read_only=True)
    stage_display = serializers.CharField(source='get_stage_display', read_only=True)
    created_by_name = serializers.CharField(
        source='created_by.get_full_name',
        read_only=True
    )
    can_move_to = serializers.SerializerMethodField()
    
    class Meta:
        model = Deal
        fields = ['id', 'lead', 'lead_name', 'value', 'stage', 'stage_display',
                  'expected_close_date', 'actual_close_date', 'created_by',
                  'created_by_name', 'can_move_to', 'created_at', 'updated_at']
        read_only_fields = ['created_by', 'actual_close_date', 'created_at', 'updated_at']
    
    def get_can_move_to(self, obj):
        return obj.STAGE_PROGRESSION.get(obj.stage, [])

class DealAdvanceStageSerializer(serializers.Serializer):
    stage = serializers.ChoiceField(choices=Deal.STAGE_CHOICES)
    
    def validate_stage(self, value):
        return value

class AuditLogSerializer(serializers.ModelSerializer):
    actor_name = serializers.CharField(source='actor.get_full_name', read_only=True)
    action_display = serializers.CharField(source='get_action_display', read_only=True)
    
    class Meta:
        model = AuditLog
        fields = ['id', 'action', 'action_display', 'actor', 'actor_name',
                  'entity_type', 'entity_id', 'changes', 'ip_address',
                  'created_at']
        read_only_fields = ['actor', 'ip_address', 'user_agent', 'created_at']

class LeadSummarySerializer(serializers.Serializer):
    status = serializers.CharField()
    count = serializers.IntegerField()

