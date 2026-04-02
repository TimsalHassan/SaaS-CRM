from rest_framework import permissions


class IsTenantAuthenticated(permissions.BasePermission):
    def has_permission(self, request, view):
        return request.user and request.user.is_authenticated

class IsTenantOwnerOrAdmin(permissions.BasePermission):
    def has_permission(self, request, view):
        if not request.user or not request.user.is_authenticated:
            return False
        return request.user.role in ['owner', 'admin']

class IsSalesRepOrAdmin(permissions.BasePermission):
    def has_permission(self, request, view):
        if not request.user or not request.user.is_authenticated:
            return False
        return request.user.role in ['sales_rep', 'admin', 'owner']

class CanAccessLead(permissions.BasePermission):
    def has_object_permission(self, request, view, obj):
        if not request.user or not request.user.is_authenticated:
            return False
        if request.user.role in ['owner', 'admin']:
            return True
        if request.user.role == 'sales_rep':
            return obj.assigned_to_id == request.user.id
        return False

class CanAccessDeal(permissions.BasePermission):
    def has_object_permission(self, request, view, obj):
        if not request.user or not request.user.is_authenticated:
            return False
        if request.user.role in ['owner', 'admin']:
            return True
        if request.user.role == 'sales_rep':
            return obj.lead.assigned_to_id == request.user.id
        
        return False
