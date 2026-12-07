"""Hyperlink fields and configuration for Django REST Framework serializers."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from django.core.exceptions import ObjectDoesNotExist
from django.urls import Resolver404, resolve
from django_restql.fields import DynamicSerializerMethodField
from rest_framework import serializers

from .utils import DjangoRestqlUtils, reverse_querystring


class GenericHyperlinkedField(serializers.Field):
    """Resolve an input hyperlink to an object using the target view's queryset.

    Pass the current request in the serializer context. If supplied,
    allowed_viewnames restricts the accepted route names without namespaces.
    An empty list allows no routes; None leaves route names unrestricted.
    Resolving a link does not run the target view's permission checks.
    """

    default_error_messages = {
        "object_not_found": "Invalid hyperlink - Object does not exist.",
        "invalid_view": "The URL does not correspond to an allowed view.",
        "invalid_match": "Invalid hyperlink - Incorrect URL match.",
    }

    def __init__(self, allowed_viewnames=None, **kwargs):
        self.allowed_viewnames = allowed_viewnames
        super().__init__(**kwargs)

    def to_internal_value(self, data):
        request = self.context.get("request")
        try:
            match = resolve(data.replace(request.build_absolute_uri("/"), "/"))
        except Resolver404:
            self.fail("invalid_match")

        view_name = match.view_name.split(":")[-1]
        if self.allowed_viewnames is not None and view_name not in self.allowed_viewnames:
            self.fail("invalid_view")

        view = getattr(match.func, "cls", None)
        if hasattr(view, "queryset"):
            try:
                return view.queryset.get(pk=match.kwargs.get("pk"))
            except ObjectDoesNotExist:
                self.fail("object_not_found")


@dataclass(frozen=True)
class URLConfig:
    """A named route with optional path and query parameters."""

    view_name: str
    path_params: dict[str, Any] | None = None
    query_params: dict[str, Any] | None = None


@dataclass(frozen=True)
class HyperlinkedNestedMethodConfig:
    """Data and URL for a relation, with optional serializer and context overrides."""

    instance: Any
    url_config: URLConfig
    serializer_class: type[serializers.Serializer] | None = None
    extra_context: dict[str, Any] | None = None


class HyperlinkedNestedSerializerMethodField(DynamicSerializerMethodField):
    """Return a hyperlink by default, or serialize the fields requested by RESTQL.

    The parent method receives the object and returns HyperlinkedNestedMethodConfig
    or None. Supply a nested serializer on the field or on the returned config.
    """

    def __init__(self, serializer_class=None, many=False, method_name=None, **kwargs):
        super().__init__(method_name=method_name, **kwargs)
        self._restql_utils = DjangoRestqlUtils()
        self.serializer_class = serializer_class
        self.many = many

    def to_representation(self, value):
        method = getattr(self.parent, self.method_name)
        parsed_query = getattr(self.parent, "restql_nested_parsed_queries", {}).get(
            self.field_name
        )
        config = method(value)
        if not config:
            return None
        self._validate_config(config)

        if parsed_query is None or not self._restql_utils.has_fields(parsed_query):
            return self.reverse_url(config.url_config)
        if config.instance is None:
            return None

        self.serializer_class = config.serializer_class or self.serializer_class
        context = dict(self.context)
        context.update(config.extra_context or {})
        if "view" in context:
            view = context["view"]
            if not hasattr(view, "kwargs"):
                view.kwargs = {}
            path_params = config.url_config.path_params or {}
            view.kwargs.update(path_params)
            if path_params:
                view.lookup_url_kwarg = next((key for key in path_params if key != "pk"), "pk")

        kwargs = {"context": context, "many": self.many}
        # Newer RESTQL mixins load Django models. Only expansion needs them.
        from django_restql.mixins import DynamicFieldsMixin

        if issubclass(self.serializer_class, DynamicFieldsMixin):
            kwargs["parsed_query"] = parsed_query
        return self.serializer_class(instance=config.instance, **kwargs).data

    def reverse_url(self, url_config: URLConfig):
        return reverse_querystring(
            url_config.view_name,
            kwargs=url_config.path_params,
            query_kwargs=url_config.query_params,
            request=self.parent.context.get("request"),
        )

    def _validate_config(self, config):
        if not isinstance(config, HyperlinkedNestedMethodConfig):
            raise ValueError(
                f"Invalid return of {self.__class__.__name__} in {self.parent.__class__.__name__}, "
                f"expected a {HyperlinkedNestedMethodConfig.__name__}, got {type(config).__name__}"
            )
        if self.serializer_class is None and config.serializer_class is None:
            raise ValueError(
                f"The field '{self.field_name}' in {self.parent.__class__.__name__}'s is missing a "
                f"'SerializerClass' for nested representationfor '{self.__class__.__name__}'. "
                f"Specify one during initialization or in {HyperlinkedNestedMethodConfig.__name__}."
            )
