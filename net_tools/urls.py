from drf_extension.router import DefaultRouter

from . import views

router = DefaultRouter()
router.register("endpoint_info", views.EndpointViewSet)
router.register("interface", views.InterfaceViewSet)
router.register("extra_interface_map", views.ExtraInterfaceMapViewSet)
router.register("endpoint_owner", views.EndpointOwnerViewSet)
router.register("clear_pass_owner", views.ClearPassOwnerViewSet)

urlpatterns = router.urls
