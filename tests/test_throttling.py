from types import SimpleNamespace
from unittest import TestCase
from uuid import uuid4

import django
from django.core.cache.backends.locmem import LocMemCache
from django.core.exceptions import ImproperlyConfigured


def setUpModule():
    from django.conf import settings

    if not settings.configured:
        settings.configure()
    django.setup()


class ByOperationThrottleTests(TestCase):
    def setUp(self):
        from django_utils_f.throttling import ByOperationAnonThrottle

        self.throttle = ByOperationAnonThrottle()
        self.throttle.cache = LocMemCache(str(uuid4()), {})
        self.addCleanup(self.throttle.cache.clear)
        self.throttle.timer = lambda: 1000
        self.request = SimpleNamespace(
            method="GET", user=SimpleNamespace(is_authenticated=False),
            META={"REMOTE_ADDR": "192.0.2.1"},
        )

    def test_anonymous_limit_is_separate_per_action_and_model(self):
        def view(action, model_name):
            model = SimpleNamespace(_meta=SimpleNamespace(model_name=model_name))
            return SimpleNamespace(
                action=action, queryset=SimpleNamespace(model=model),
                throttle_scopes={"list": "1/m", "retrieve": "1/m"},
            )

        listing = view("list", "product")
        self.assertTrue(self.throttle.allow_request(self.request, listing))
        self.assertFalse(self.throttle.allow_request(self.request, listing))
        self.assertEqual(self.throttle.wait(), 60)
        self.assertTrue(self.throttle.allow_request(self.request, view("retrieve", "product")))
        self.assertTrue(self.throttle.allow_request(self.request, view("list", "category")))

    def test_method_fallback_and_unspecified_rate(self):
        view = SimpleNamespace(throttle_scopes={"read": "1/m"})
        self.assertTrue(self.throttle.allow_request(self.request, view))
        self.request.method = "HEAD"
        self.assertFalse(self.throttle.allow_request(self.request, view))
        self.request.method = "OPTIONS"
        self.assertFalse(self.throttle.allow_request(self.request, view))
        self.request.method = "POST"
        self.assertTrue(self.throttle.allow_request(self.request, view))
        self.assertIsNone(self.throttle.rate)
        self.assertEqual(self.throttle.scope, "write-")

    def test_authenticated_requests_do_not_consume_anonymous_limit(self):
        view = SimpleNamespace(throttle_scopes={"read": "1/m"})
        self.request.user.is_authenticated = True
        self.assertTrue(self.throttle.allow_request(self.request, view))
        self.assertTrue(self.throttle.allow_request(self.request, view))
        self.request.user.is_authenticated = False
        self.assertTrue(self.throttle.allow_request(self.request, view))
        self.assertFalse(self.throttle.allow_request(self.request, view))

    def test_user_throttle_separates_users_and_operations(self):
        from django_utils_f.throttling import ByOperationUserThrottle

        throttle = ByOperationUserThrottle()
        throttle.cache = self.throttle.cache
        throttle.timer = self.throttle.timer
        view = SimpleNamespace(action="list", throttle_scopes={
            "list": "1/m", "retrieve": "1/m",
        })
        self.request.user = SimpleNamespace(is_authenticated=True, pk=1)
        self.assertTrue(throttle.allow_request(self.request, view))
        self.assertFalse(throttle.allow_request(self.request, view))
        self.request.user.pk = 2
        self.assertTrue(throttle.allow_request(self.request, view))
        view.action = "retrieve"
        self.assertTrue(throttle.allow_request(self.request, view))

    def test_user_throttle_uses_ip_for_anonymous_requests(self):
        from django_utils_f.throttling import ByOperationUserThrottle

        throttle = ByOperationUserThrottle()
        throttle.cache = self.throttle.cache
        throttle.timer = self.throttle.timer
        view = SimpleNamespace(throttle_scopes={"read": "1/m"})
        self.assertTrue(throttle.allow_request(self.request, view))
        self.assertFalse(throttle.allow_request(self.request, view))
        self.request.META["REMOTE_ADDR"] = "192.0.2.2"
        self.assertTrue(throttle.allow_request(self.request, view))

    def test_missing_mapping_is_a_configuration_error(self):
        with self.assertRaisesRegex(ImproperlyConfigured, "Missing throttle_scopes"):
            self.throttle.allow_request(self.request, SimpleNamespace())

    def test_base_class_requires_concrete_cache_key_for_configured_operation(self):
        from django_utils_f.throttling import ByOperationThrottle

        view = SimpleNamespace(throttle_scopes={"read": "1/m"})
        with self.assertRaises(NotImplementedError):
            ByOperationThrottle().allow_request(self.request, view)
