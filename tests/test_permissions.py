from types import SimpleNamespace
from unittest import TestCase

import django
from django.test import override_settings
from rest_framework.permissions import IsAdminUser, IsAuthenticated


def setUpModule():
    from django.conf import settings

    if not settings.configured:
        settings.configure()
    django.setup()


class ByOperationPermissionTests(TestCase):
    def setUp(self):
        from django_utils_f.permissions import ByOperationPermissionMixin

        self.view = ByOperationPermissionMixin()
        self.view.permission_classes = {
            "read": [IsAuthenticated],
            "write": [IsAdminUser],
            "publish": [IsAuthenticated, IsAdminUser],
        }

    def select(self, method):
        self.view.request = SimpleNamespace(method=method)
        return [type(permission) for permission in self.view.get_permissions()]

    @override_settings(DEBUG=False)
    def test_action_precedes_method_and_preserves_empty_list(self):
        self.view.action = "publish"
        self.assertEqual(self.select("POST"), [IsAuthenticated, IsAdminUser])
        self.view.permission_classes["publish"] = []
        self.assertEqual(self.select("POST"), [])

    @override_settings(DEBUG=False)
    def test_method_groups_with_or_without_an_action(self):
        for method in ("GET", "HEAD", "OPTIONS"):
            with self.subTest(method=method):
                self.assertEqual(self.select(method), [IsAuthenticated])
        self.view.action = "unmapped"
        for method in ("POST", "PUT", "PATCH", "DELETE"):
            with self.subTest(method=method):
                self.assertEqual(self.select(method), [IsAdminUser])

    @override_settings(DEBUG=False)
    def test_missing_rule_or_explicit_none_uses_configured_defaults(self):
        self.view.permission_classes = {"publish": None, "write": [IsAuthenticated]}
        with override_settings(REST_FRAMEWORK={"DEFAULT_PERMISSION_CLASSES": [IsAdminUser]}):
            self.assertEqual(self.select("GET"), [IsAdminUser])
            self.view.action = "publish"
            self.assertEqual(self.select("POST"), [IsAdminUser])
        with override_settings(REST_FRAMEWORK={}):
            self.assertEqual(self.select("POST"), [IsAuthenticated])

    @override_settings(DEBUG=True)
    def test_debug_returns_no_permissions(self):
        self.view.action = "publish"
        self.assertEqual(self.select("POST"), [])

    @override_settings(DEBUG=False, REST_FRAMEWORK={
        "DEFAULT_PERMISSION_CLASSES": [
            "rest_framework.permissions.IsAuthenticated", IsAdminUser,
        ],
    })
    def test_fallback_resolves_dotted_paths_and_keeps_classes(self):
        self.view.permission_classes = {}
        self.assertEqual(self.select("GET"), [IsAuthenticated, IsAdminUser])

    @override_settings(DEBUG=False, REST_FRAMEWORK={"DEFAULT_PERMISSION_CLASSES": []})
    def test_fallback_preserves_explicit_empty_defaults(self):
        self.view.permission_classes = {}
        self.assertEqual(self.select("GET"), [])
