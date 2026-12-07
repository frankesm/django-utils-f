"""Mixins for Django REST Framework viewsets."""


class ReadSerializerMixin:
    """Select the viewset's detail serializer without dispatching another request."""

    def get_read_serializer(self, *args, **kwargs):
        request = self.request
        original_method = request.method
        original_action = getattr(self, "action", None)
        try:
            request.method = "GET"
            self.action = "retrieve"
            serializer_class = self.get_serializer_class()
        finally:
            self.action = original_action
            request.method = original_method

        kwargs.setdefault("context", self.get_serializer_context())
        return serializer_class(*args, **kwargs)
