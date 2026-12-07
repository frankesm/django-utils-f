"""URL and RESTQL helpers for Django REST Framework serializers."""

from functools import lru_cache
from urllib.parse import urlencode

from django_restql.parser import Query
from rest_framework.reverse import reverse


def reverse_querystring(view_name, request=None, urlconf=None, query_kwargs=None, kwargs=None):
    """Reverse a view name and append URL-encoded query parameters, if supplied."""
    url = reverse(view_name, request=request, urlconf=urlconf, kwargs=kwargs)
    return f"{url}?{urlencode(query_kwargs)}" if query_kwargs else url


@lru_cache(maxsize=1)
class DjangoRestqlUtils:
    """Shared helpers for working with the field selection in a parsed RESTQL query."""

    def remove_field_name(self, parsed_query: Query) -> Query:
        """Return the same selection and arguments without its outer field name."""
        return Query(
            field_name=None,
            included_fields=parsed_query.included_fields,
            excluded_fields=parsed_query.excluded_fields,
            aliases=parsed_query.aliases,
            arguments=parsed_query.arguments,
        )

    def has_fields(self, query: Query):
        """Return a truthy value for an explicit selection, exclusion or alias."""
        return (
            (query.included_fields and "*" not in query.included_fields)
            or query.excluded_fields
            or query.aliases
        )

    def _generate_raw_query(self, query_obj):
        def process_field(field):
            if isinstance(field, Query):
                return f"{field.field_name}{self.generate_raw_query(field)}"
            return field

        result = [process_field(field) for field in query_obj.included_fields]
        result.extend(f"-{field}" for field in query_obj.excluded_fields)
        for field_name, alias in query_obj.aliases.items():
            result.remove(field_name)
            result.append(f"{alias}:{field_name}")
        return ",".join(result)

    def generate_raw_query(self, parsed_query: Query) -> str:
        """Render a field selection in braces; query arguments are not included."""
        return "{" + self._generate_raw_query(parsed_query) + "}"
