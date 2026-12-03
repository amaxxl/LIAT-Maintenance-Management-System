
from django.contrib.admin import AdminSite


class LIATAdminSite(AdminSite):
    site_header = "LIAT Administration"
    site_title = "LIAT Admin"

    def has_permission(self, request):
        if not super().has_permission(request):
            return False

        user = request.user

        try:
            from .models import Profile
            return user.liat_profile.role == Profile.ADMIN
        except (Profile.DoesNotExist, AttributeError):
            return False
