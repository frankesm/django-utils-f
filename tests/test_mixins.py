from unittest import TestCase

import django
from rest_framework import serializers

from django_utils_f.mixins import ReadSerializerMixin


def setUpModule():
    from django.conf import settings

    if not settings.configured:
        settings.configure()
    django.setup()


class ReadSerializer(serializers.Serializer):
    name = serializers.CharField()


class WriteSerializer(serializers.Serializer):
    pass


class ReadSerializerMixinTests(TestCase):
    def setUp(self):
        from rest_framework.request import Request
        from rest_framework.test import APIRequestFactory
        from rest_framework.viewsets import GenericViewSet

        class ExampleView(ReadSerializerMixin, GenericViewSet):
            def get_serializer_class(self):
                if (self.request.method, self.action) == ("GET", "retrieve"):
                    return ReadSerializer
                return WriteSerializer

            def get_serializer_context(self):
                return {**super().get_serializer_context(), "action": self.action}

        self.view = ExampleView()
        self.view.request = Request(APIRequestFactory().patch("/products/7/"))
        self.view.action = "partial_update"
        self.view.format_kwarg = None

    def test_selects_detail_serializer_and_builds_context_after_restoration(self):
        serializer = self.view.get_read_serializer({"name": "sample"})

        self.assertIsInstance(serializer, ReadSerializer)
        self.assertEqual(serializer.data, {"name": "sample"})
        self.assertIs(serializer.context["request"], self.view.request)
        self.assertEqual(serializer.context["action"], "partial_update")
        self.assertEqual(self.view.request.method, "PATCH")
        self.assertIs(self.view.get_serializer_class(), WriteSerializer)

    def test_forwards_many_and_respects_explicit_context(self):
        context = {"source": "caller"}
        serializer = self.view.get_read_serializer(
            [{"name": "sample"}], many=True, context=context
        )
        self.assertEqual(serializer.data, [{"name": "sample"}])
        self.assertIs(serializer.context, context)

    def test_restores_state_if_serializer_selection_raises(self):
        def fail_selection():
            raise ValueError("Cannot select serializer")

        self.view.get_serializer_class = fail_selection
        with self.assertRaisesRegex(ValueError, "Cannot select serializer"):
            self.view.get_read_serializer()
        self.assertEqual(
            (self.view.request.method, self.view.action), ("PATCH", "partial_update")
        )
