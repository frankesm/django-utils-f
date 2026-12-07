# django-utils-f

Reusable Django model managers, serializer fields, and OpenAPI parameters.
Install the distribution as `django-utils-f` and import it as
`django_utils_f`.

## Install locally

From this directory, with a virtual environment active:

```shell
python -m pip install .
```

To install it in another project before publishing, add the absolute file URI
of this directory to that project's `requirements.txt`. To print the exact line,
run this command from the library root:

```shell
python -c "from pathlib import Path; print('django-utils-f @ ' + Path.cwd().as_uri())"
```

## Document a view

After configuring Django settings, use the parameters in a view:

```python
from drf_spectacular.utils import extend_schema
from rest_framework.generics import ListAPIView

from django_utils_f.docs import CustomOpenApiParameters


@extend_schema(parameters=CustomOpenApiParameters.LIST)
class ProductListView(ListAPIView):
    ...
```

`LIST` documents `query`, `search`, and the configured DRF ordering parameter.
To document an integer limit as well, use
`parameters=[*CustomOpenApiParameters.LIST, CustomOpenApiParameters.LIMIT]`.
These declarations document a view; they do not implement filtering or pagination.

## Link or expand a related object

Return a `HyperlinkedNestedMethodConfig` from the parent serializer method.
With a request in the serializer context, the default response contains an
absolute URL. A RESTQL query such as `{product{name}}` returns the selected
fields instead.

Use this example after Django setup, with `django.contrib.contenttypes` in
`INSTALLED_APPS` (required by current RESTQL mixins).

```python
from django_restql.mixins import DynamicFieldsMixin
from rest_framework import serializers

from django_utils_f.fields import (
    HyperlinkedNestedMethodConfig,
    HyperlinkedNestedSerializerMethodField,
    URLConfig,
)


class ProductSerializer(DynamicFieldsMixin, serializers.Serializer):
    name = serializers.CharField()


class OrderSerializer(DynamicFieldsMixin, serializers.Serializer):
    product = HyperlinkedNestedSerializerMethodField(serializer_class=ProductSerializer)

    def get_product(self, order):
        if order.product is None:
            return None
        return HyperlinkedNestedMethodConfig(
            instance=order.product,
            url_config=URLConfig("product-detail", path_params={"pk": order.product.pk}),
        )
```

For input, `GenericHyperlinkedField(allowed_viewnames=["product-detail"])`
resolves a link using the target view's class-level queryset and its `pk` URL
parameter. An empty list rejects all routes; omitting `allowed_viewnames` or
passing `None` leaves route names unrestricted.
Pass the request in the serializer context and enforce object access
in the consuming application: resolving a link does not run the view's permissions.

## Use the helpers directly

```python
from django_utils_f.utils import DjangoRestqlUtils, reverse_querystring

url = reverse_querystring("product-detail", kwargs={"pk": 7}, query_kwargs={"lang": "en"})
```

`DjangoRestqlUtils()` works with parsed RESTQL queries: `remove_field_name`
removes the outer name without changing the input, `has_fields` checks whether
the selection calls for expansion, and `generate_raw_query` renders the field
selection (not its arguments).

## Bind a manager to a model

Declare the model on the manager subclass. Its instances can then build
querysets for that model without replacing the model's default manager:

```python
from catalog.models import Product
from django_utils_f.managers import ModelManager


class ProductManager(ModelManager, model=Product):
    pass


products = ProductManager().all()
```

## Use a read serializer after a write

Add `ReadSerializerMixin` to a DRF viewset when a write action should return
the same representation as the detail endpoint:

```python
from rest_framework.viewsets import ModelViewSet

from django_utils_f.mixins import ReadSerializerMixin
from catalog.serializers import ProductDetailSerializer, ProductWriteSerializer


class ProductViewSet(ReadSerializerMixin, ModelViewSet):
    def get_serializer_class(self):
        if self.action == "retrieve":
            return ProductDetailSerializer
        return ProductWriteSerializer
```

Inside a write action, `self.get_read_serializer(product).data` returns the
detail representation. Only serializer selection sees `GET` and `retrieve`;
the original method and action are restored before building the serializer
context. The helper does not save the object or change the response on its own.

## Track model history

Add `simple_history` to your Django project's `INSTALLED_APPS`, then inherit
from `Historical` in a model in your own installed app:

```python
from django.db import models
from django_utils_f.models import Historical


class Product(Historical):
    name = models.CharField(max_length=100)

    class Meta:
        db_table = "catalog_product"
```

Generate and review migrations in the consuming app, then apply them there.
`Historical` is abstract: it adds no table of its own. For the model above,
`product.history.all()` reads from `catalog_product_historial`. Normal model
saves and deletes produce history entries; queryset `update()` does not.

## Paginate only when a page is requested

Set `pagination_class = CustomPageNumberPagination` on a DRF list view or
viewset, importing it from `django_utils_f.pagination`.

- `/items/` and `/items/?limit=10` return the unpaginated list.
- `/items/?page=2&limit=10` returns page 2 with up to 10 items under `data`.
  The `meta` object contains counts, the current page, and links and page
  numbers for the next and previous pages.

Set DRF's `PAGE_SIZE` if requests with `page` but no `limit` should paginate
by default.

## Select permissions by operation

**With `DEBUG=True`, this mixin returns no DRF permissions, including for
writes.** Use `DEBUG=False` wherever these checks must apply.

```python
from rest_framework.permissions import IsAdminUser, IsAuthenticated
from rest_framework.viewsets import ModelViewSet

from django_utils_f.permissions import ByOperationPermissionMixin


class ProductViewSet(ByOperationPermissionMixin, ModelViewSet):
    permission_classes = {
        "read": [IsAuthenticated],
        "write": [IsAdminUser],
        "destroy": [IsAdminUser],
    }
```

A matching viewset action takes priority. Otherwise, GET, HEAD and OPTIONS
use `read`; other methods use `write`. An empty list explicitly selects no
permissions. If the selected rule is missing or `None`, the mixin reads
`REST_FRAMEWORK["DEFAULT_PERMISSION_CLASSES"]` directly. Define the
`REST_FRAMEWORK` settings dictionary and use permission classes, not dotted
strings, for this fallback. If the key is absent, it uses `IsAuthenticated`.

## Rate-limit requests by operation

Set `throttle_classes = [ByOperationAnonThrottle]` on a view or viewset,
importing it from `django_utils_f.throttling`. Set its `throttle_scopes`
dictionary to map operations to rates. For example, a viewset can use
`throttle_scopes = {"list": "10/m", "retrieve": "30/m"}`.

If the view has an `action` attribute, its value selects the operation.
Otherwise, GET, HEAD, and OPTIONS use `read`, and the other methods use
`write`. Operations without a rate and authenticated requests are not
limited by this class. The dictionary itself is required.

Use `throttle_classes = [ByOperationUserThrottle]` with the same
`throttle_scopes` configuration to limit requests by user ID when
authenticated and by IP address otherwise.

`ByOperationThrottle` is the reusable base. A concrete subclass must
provide `get_cache_key()` to limit requests for a configured operation.

## Run the tests

After installation, run `python -m unittest discover -s tests -v`.
