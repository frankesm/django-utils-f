from unittest import TestCase

from drf_spectacular.types import OpenApiTypes


class DocsTests(TestCase):
    def test_parameters_preserve_the_public_schema(self):
        from django.conf import settings

        if not settings.configured:
            settings.configure()

        from django.test import override_settings

        with override_settings(REST_FRAMEWORK={"ORDERING_PARAM": "sort_by"}):
            from django_utils_f.docs import CustomOpenApiParameters as params

            self.assertEqual(
                params.LIST, [params.QUERY, params.SEARCH, params.ORDERING]
            )
            all_params = [*params.LIST, params.LIMIT]
            self.assertEqual(
                [(item.name, item.type, item.description) for item in all_params],
                [
                    ("query", str, "Datos a consultar de la respuesta."),
                    ("search", str, "Término de búsqueda."),
                    (
                        "sort_by",
                        str,
                        "Campos a utilizar cuando se ordenen los resultados. "
                        "(Separados por coma)",
                    ),
                    ("limit", OpenApiTypes.INT, "Cantidad de resultados"),
                ],
            )
