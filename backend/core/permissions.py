from rest_framework.permissions import BasePermission


class IsCreator(BasePermission):
    message = "Only creators can do this. Switch your account to a creator account first."

    def has_permission(self, request, view):
        return bool(request.user.is_authenticated and request.user.is_creator)
