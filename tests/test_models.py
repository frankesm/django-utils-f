import os
from pathlib import Path
import subprocess
import sys
from unittest import TestCase


class HistoricalTests(TestCase):
    def test_history_in_consumer_app(self):
        # Start Django with its own app registry and database, not the host settings.
        env = dict(os.environ, PYTHONPATH=os.pathsep.join(map(os.path.abspath, sys.path)))
        result = subprocess.run(
            [sys.executable, "-B", "-c",
             "from test_models import check_history; check_history()"],
            cwd=Path(__file__).parent,
            env=env,
            capture_output=True,
            text=True,
        )
        self.assertEqual(result.returncode, 0, result.stderr)


def check_history():
    import django
    from django.conf import settings

    settings.configure(
        SECRET_KEY="test",
        INSTALLED_APPS=["django.contrib.auth", "django.contrib.contenttypes",
                        "simple_history", __name__],
        DATABASES={"default": {"ENGINE": "django.db.backends.sqlite3", "NAME": ":memory:"}},
    )
    django.setup()

    from django.core.management import call_command
    from django.db import connection, models

    from django_utils_f.models import Historical

    class Product(Historical):
        name = models.CharField(max_length=40)

        class Meta:
            db_table = "catalog_product"

    class Category(Historical):
        pass

    assert Historical._meta.abstract
    assert Product.history.model._meta.db_table == "catalog_product_historial"
    assert Category.history.model._meta.db_table == "test_models_category_historial"

    call_command("migrate", verbosity=0)
    with connection.schema_editor() as editor:
        editor.create_model(Product)
        editor.create_model(Product.history.model)

    product = Product.objects.create(name="first")
    product.name = "second"
    product.save()
    pk = product.pk
    product.delete()
    entries = Product.history.filter(id=pk).order_by("history_id")
    assert list(entries.values_list("history_type", "name")) == [
        ("+", "first"), ("~", "second"), ("-", "second"),
    ]
