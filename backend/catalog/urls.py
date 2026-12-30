from rest_framework.routers import SimpleRouter

from .views import CreatorSessionViewSet, PublicSessionViewSet

router = SimpleRouter()
router.register("sessions", PublicSessionViewSet, basename="session")
router.register("creator/sessions", CreatorSessionViewSet, basename="creator-session")
urlpatterns = router.urls
