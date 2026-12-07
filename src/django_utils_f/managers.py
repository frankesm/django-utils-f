"""Django managers bound to a model at subclass definition time."""

from __future__ import annotations

from django.db.models import Manager, Model


class ModelManager(Manager):
    """Declare the target model with `class MyManager(ModelManager, model=MyModel)`."""

    def __init_subclass__(cls, model: type[Model]) -> None:
        cls.model = model
        super().__init_subclass__()

    def __init__(self) -> None:
        # Django's Manager constructor resets the instance's model to None.
        model = self.model
        super().__init__()
        self.model = model
