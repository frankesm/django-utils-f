from django.conf import settings
from django.utils.module_loading import import_string
from rest_framework.permissions import IsAuthenticated


class ByOperationPermissionMixin:
    """
    Determina los permisos según la operación que se realiza en la vista.
    """

    # noinspection PyUnresolvedReferences
    def get_permissions(self):
        old: dict = self.permission_classes

        if getattr(settings, "DEBUG"):
            return []

        if hasattr(self, "action") and self.action in old:
            permission_list = old.get(self.action)
        elif self.request.method in ["GET", "HEAD", "OPTIONS"]:
            permission_list = old.get("read")
        else:
            permission_list = old.get("write")

        if permission_list is None and not getattr(settings, "DEBUG"):
            permission_list = getattr(settings, "REST_FRAMEWORK", {}).get(
                "DEFAULT_PERMISSION_CLASSES", [IsAuthenticated]
            )
            permission_list = [
                import_string(permission) if isinstance(permission, str) else permission
                for permission in permission_list
            ]

        return [permission() for permission in permission_list]
