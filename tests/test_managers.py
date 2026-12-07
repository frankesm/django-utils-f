from unittest import TestCase

import django
from django.db import models
from django.test.utils import isolate_apps

from django_utils_f.managers import ModelManager


def setUpModule():
    from django.conf import settings

    if not settings.configured:
        settings.configure()
    django.setup()


class ModelManagerTests(TestCase):
    @isolate_apps()
    def test_each_manager_uses_its_declared_model(self):
        class Product(models.Model):
            class Meta:
                app_label = "catalog"

        class Order(models.Model):
            class Meta:
                app_label = "catalog"

        class ProductManager(ModelManager, model=Product):
            pass

        class OrderManager(ModelManager, model=Order):
            pass

        for manager_class, model in [(ProductManager, Product), (OrderManager, Order)]:
            with self.subTest(manager=manager_class.__name__):
                manager = manager_class()
                self.assertIs(manager.model, model)
                self.assertIs(manager.filter(pk=1).model, model)
