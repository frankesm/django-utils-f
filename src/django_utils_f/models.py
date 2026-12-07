"""Abstract Django models for use in consumer applications."""

from django.db import models
from simple_history.models import HistoricalRecords


class _CustomHistoricalRecords(HistoricalRecords):
    def get_meta_options(self, model):
        options = super().get_meta_options(model)
        options["db_table"] = f"{model._meta.db_table}_historial"
        return options


class Historical(models.Model):
    """Record history for each concrete subclass in its own history table."""

    history = _CustomHistoricalRecords(inherit=True)

    class Meta:
        abstract = True
