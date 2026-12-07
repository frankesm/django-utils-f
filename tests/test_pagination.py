from unittest import TestCase

import django
from django.test import override_settings


def setUpModule():
    from django.conf import settings

    if not settings.configured:
        settings.configure()
    django.setup()


class PaginationTests(TestCase):
    def setUp(self):
        from django_utils_f.pagination import CustomPageNumberPagination
        from rest_framework.test import APIRequestFactory

        self.paginator = CustomPageNumberPagination()
        self.factory = APIRequestFactory()

    def paginate(self, **params):
        from rest_framework.request import Request

        request = Request(self.factory.get("/items/", params))
        return self.paginator.paginate_queryset([1, 2, 3, 4, 5], request)

    def test_page_is_opt_in_even_with_a_default_size_or_limit(self):
        self.paginator.page_size = 3
        for params in ({}, {"limit": 2}, {"page": "", "limit": 2}):
            with self.subTest(params=params):
                self.assertIsNone(self.paginate(**params))
        self.assertEqual(self.paginate(page=1), [1, 2, 3])

    @override_settings(ALLOWED_HOSTS=["testserver"])
    def test_limit_links_and_metadata(self):
        page = self.paginate(page=2, limit=2)
        self.assertEqual(self.paginator.get_paginated_response(page).data, {
            "meta": {
                "itemCount": 5, "pageCount": 3, "currentPage": 2,
                "next": "http://testserver/items/?limit=2&page=3", "nextPage": 3,
                "previous": "http://testserver/items/?limit=2", "previousPage": 1,
            },
            "data": [3, 4],
        })
        for number, link in ((1, "previous"), (3, "next")):
            with self.subTest(page=number):
                page = self.paginate(page=number, limit=2)
                meta = self.paginator.get_paginated_response(page).data["meta"]
                self.assertIsNone(meta[link])
                self.assertIsNone(meta[link + "Page"])

    def test_schema_retains_upstream_shape_and_parameter_examples(self):
        self.paginator.page_query_param = "p"
        items = {"type": "array", "items": {"type": "integer"}}
        schema = self.paginator.get_paginated_response_schema(items)
        self.assertEqual(schema["required"], ["count", "results"])
        self.assertEqual(schema["properties"]["data"], items)
        meta = schema["properties"]["meta"]["properties"]
        for link in ("next", "previous"):
            self.assertEqual(meta[link]["example"], "http://api.example.org/accounts/?p=2")
