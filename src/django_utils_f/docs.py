from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import OpenApiParameter
from rest_framework.settings import api_settings


class CustomOpenApiParameters:

    QUERY = OpenApiParameter(
        name="query",
        description="Datos a consultar de la respuesta.",
    )

    SEARCH = OpenApiParameter(
        name="search",
        description="Término de búsqueda.",
    )

    ORDERING = OpenApiParameter(
        name=api_settings.ORDERING_PARAM,
        description="Campos a utilizar cuando se ordenen los resultados. (Separados por coma)",
    )

    LIMIT = OpenApiParameter(
        name="limit",
        description="Cantidad de resultados",
        type=OpenApiTypes.INT,
    )

    LIST = [QUERY, SEARCH, ORDERING]
