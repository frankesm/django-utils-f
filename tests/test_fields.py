from dataclasses import FrozenInstanceError
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import Mock

import django
from django.core.exceptions import ObjectDoesNotExist
from django.test import RequestFactory, override_settings
from django.urls import path
from rest_framework import serializers

from django_utils_f.fields import (
    GenericHyperlinkedField,
    HyperlinkedNestedMethodConfig,
    HyperlinkedNestedSerializerMethodField,
    URLConfig,
)


def setUpModule():
    from django.conf import settings

    if not settings.configured:
        settings.configure()
    django.setup()


def detail_view(request, pk):
    raise AssertionError("Resolving a hyperlink must not dispatch the view.")


urlpatterns = [
    path("items/<int:pk>/", detail_view, name="item-detail"),
    path("other/<int:pk>/", detail_view, name="other-detail"),
]


class GenericHyperlinkedFieldTests(TestCase):
    @override_settings(ROOT_URLCONF=__name__, ALLOWED_HOSTS=["testserver"], USE_I18N=False)
    def test_empty_allowlist_denies_before_lookup_but_none_is_unrestricted(self):
        class Restricted(serializers.Serializer):
            item = GenericHyperlinkedField(allowed_viewnames=[])

        class Unrestricted(serializers.Serializer):
            item = GenericHyperlinkedField(allowed_viewnames=None)

        queryset = Mock()
        detail_view.cls = SimpleNamespace(queryset=queryset)
        self.addCleanup(delattr, detail_view, "cls")
        data = {"item": "/items/7/"}
        context = {"request": RequestFactory().get("/")}

        denied = Restricted(data=data, context=context)
        self.assertFalse(denied.is_valid())
        self.assertEqual(denied.errors["item"][0].code, "invalid_view")
        queryset.get.assert_not_called()

        accepted = Unrestricted(data=data, context=context)
        self.assertTrue(accepted.is_valid(), accepted.errors)
        self.assertIs(accepted.validated_data["item"], queryset.get.return_value)
        queryset.get.assert_called_once_with(pk=7)

    @override_settings(ROOT_URLCONF=__name__, ALLOWED_HOSTS=["testserver"], USE_I18N=False)
    def test_resolves_pk_and_reports_invalid_input(self):
        class InputSerializer(serializers.Serializer):
            item = GenericHyperlinkedField(allowed_viewnames=["item-detail"])

        request = RequestFactory().get("/")
        queryset = Mock()
        detail_view.cls = SimpleNamespace(queryset=queryset)
        self.addCleanup(delattr, detail_view, "cls")

        def parse(url):
            return InputSerializer(data={"item": url}, context={"request": request})

        valid = parse(request.build_absolute_uri("/items/7/"))
        self.assertTrue(valid.is_valid(), valid.errors)
        self.assertIs(valid.validated_data["item"], queryset.get.return_value)
        queryset.get.assert_called_once_with(pk=7)

        queryset.get.side_effect = ObjectDoesNotExist
        for url, code in [
            ("/items/8/", "object_not_found"),
            ("/other/7/", "invalid_view"),
            ("/unknown/", "invalid_match"),
        ]:
            with self.subTest(url=url):
                invalid = parse(url)
                self.assertFalse(invalid.is_valid())
                self.assertEqual(invalid.errors["item"][0].code, code)


class ConfigTests(TestCase):
    def test_configs_preserve_defaults_and_are_frozen(self):
        url = URLConfig("item-detail")
        config = HyperlinkedNestedMethodConfig(instance=None, url_config=url)
        self.assertIs(config.url_config, url)
        self.assertIsNone(url.path_params)
        self.assertIsNone(url.query_params)
        self.assertIsNone(config.serializer_class)
        self.assertIsNone(config.extra_context)
        with self.assertRaises(FrozenInstanceError):
            url.view_name = "other-detail"
        with self.assertRaises(FrozenInstanceError):
            config.instance = object()


class NestedFieldTests(TestCase):
    @override_settings(
        ROOT_URLCONF=__name__,
        ALLOWED_HOSTS=["testserver"],
        INSTALLED_APPS=["django.contrib.contenttypes"],
    )
    def test_switches_from_link_to_selected_fields(self):
        from django_restql.mixins import DynamicFieldsMixin

        class Item(DynamicFieldsMixin, serializers.Serializer):
            name = serializers.CharField()
            note = serializers.CharField()

        class Container(DynamicFieldsMixin, serializers.Serializer):
            item = HyperlinkedNestedSerializerMethodField(serializer_class=Item)

            def get_item(self, obj):
                return HyperlinkedNestedMethodConfig(
                    instance=obj,
                    url_config=URLConfig("item-detail", {"pk": 7}, {"q": "a + b"}),
                )

        obj = {"name": "demo", "note": "details"}
        context = {"request": RequestFactory().get("/")}
        self.assertEqual(
            Container(obj, context=context).data["item"],
            "http://testserver/items/7/?q=a+%2B+b",
        )
        self.assertEqual(
            Container(obj, query="{item{name}}", context=context).data,
            {"item": {"name": "demo"}},
        )

    @override_settings(INSTALLED_APPS=["django.contrib.contenttypes"])
    def test_many_with_configured_serializer_and_context(self):
        from django_restql.mixins import DynamicFieldsMixin

        class Child(serializers.Serializer):
            label = serializers.SerializerMethodField()

            def get_label(self, obj):
                view = self.context["view"]
                return f"{self.context['prefix']}:{view.kwargs[view.lookup_url_kwarg]}:{obj}"

        class Container(DynamicFieldsMixin, serializers.Serializer):
            items = HyperlinkedNestedSerializerMethodField(many=True, method_name="children")

            def children(self, obj):
                return HyperlinkedNestedMethodConfig(
                    instance=obj,
                    url_config=URLConfig("unused", {"parent_pk": 7}),
                    serializer_class=Child,
                    extra_context={"prefix": "item"},
                )

        context = {"view": SimpleNamespace(), "prefix": "parent"}
        data = Container(["a", "b"], query="{items{label}}", context=context).data
        self.assertEqual(data, {"items": [{"label": "item:7:a"}, {"label": "item:7:b"}]})

    @override_settings(
        ROOT_URLCONF=__name__, INSTALLED_APPS=["django.contrib.contenttypes"]
    )
    def test_wildcard_alias_and_exclusion_with_many(self):
        from django_restql.mixins import DynamicFieldsMixin

        class Child(DynamicFieldsMixin, serializers.Serializer):
            name = serializers.CharField()
            note = serializers.CharField()

        class Container(DynamicFieldsMixin, serializers.Serializer):
            items = HyperlinkedNestedSerializerMethodField(serializer_class=Child, many=True)

            def get_items(self, obj):
                return HyperlinkedNestedMethodConfig(
                    obj["rows"], URLConfig("item-detail", {"pk": 7})
                )

        row = {"name": "a", "note": "b"}
        cases = [
            ("{items{*}}", [row], "/items/7/"),
            ("{items{label:name}}", [row], [{"label": "a"}]),
            ("{items{-name}}", [row], [{"note": "b"}]),
            ("{items{name}}", [], []),
            ("{items{name}}", None, None),
        ]
        for query, rows, expected in cases:
            with self.subTest(query=query, rows=rows):
                instance = {"rows": rows}
                self.assertEqual(Container(instance, query=query).data["items"], expected)
