from rest_framework.throttling import ScopedRateThrottle


class WriteScopedThrottle(ScopedRateThrottle):
    """Apply a view's `throttle_scope` to state-changing requests only.

    Reading a list of bookings should not use up the booking allowance.
    """

    def allow_request(self, request, view):
        if request.method in ("GET", "HEAD", "OPTIONS"):
            return True
        return super().allow_request(request, view)


class UploadThrottleMixin:
    """Count only requests that carry a file towards the upload limit."""

    @property
    def throttle_scope(self):
        is_upload = (self.request.content_type or "").startswith("multipart/")
        return "upload" if is_upload else None
