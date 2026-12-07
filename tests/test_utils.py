from unittest import TestCase

from django.test import RequestFactory, override_settings
from django.urls import path
from django_restql.parser import QueryParser

from django_utils_f.utils import DjangoRestqlUtils, reverse_querystring


def setUpModule():
    from django.conf import settings

    if not settings.configured:
        settings.configure()


urlpatterns = [path("items/<int:pk>/", lambda request, pk: None, name="detail")]


class ReverseQuerystringTests(TestCase):
    @override_settings(ALLOWED_HOSTS=["testserver"], ROOT_URLCONF=__name__)
    def test_reverses_with_optional_request_and_query(self):
        self.assertEqual(reverse_querystring("detail", kwargs={"pk": 7}), "/items/7/")
        url = reverse_querystring(
            "detail", RequestFactory().get("/"), __name__, {"q": "a+b &c"}, {"pk": 7}
        )
        self.assertEqual(url, "http://testserver/items/7/?q=a%2Bb+%26c")


class RestqlUtilsTests(TestCase):
    def test_query_selection_round_trip(self):
        utils = DjangoRestqlUtils()
        self.assertIs(utils, DjangoRestqlUtils())
        parser = QueryParser()
        nested = parser.parse("{items{label:name,owner{id},-note}}").included_fields[0]
        anonymous = utils.remove_field_name(nested)
        self.assertIsNone(anonymous.field_name)
        self.assertEqual(nested.field_name, "items")
        self.assertTrue(utils.has_fields(anonymous))
        self.assertFalse(utils.has_fields(parser.parse("{*}")))
        raw = utils.generate_raw_query(anonymous)
        rebuilt = parser.parse(raw)
        self.assertEqual(rebuilt.excluded_fields, anonymous.excluded_fields)
        self.assertEqual(rebuilt.aliases, anonymous.aliases)
        self.assertCountEqual(rebuilt.included_fields, anonymous.included_fields)
