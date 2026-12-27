from drf_extension.router import DefaultRouter

from . import views

router = DefaultRouter()
router.register("location-tag", views.LocationTagViewSet)
router.register("location", views.LocationViewSet)
router.register("location-shortcut", views.LocationShortcutViewSet)
router.register("device-tag", views.DeviceTagViewSet)
router.register("device", views.DeviceViewSet)
router.register("model", views.ModelViewSet)
router.register("module", views.ModuleViewSet)
router.register("report/location", views.LocationReportViewSet)
router.register("report/device", views.DeviceReportViewSet)
router.register("report/model", views.ModelReportViewSet)
router.register("report/module", views.ModuleReportViewSet)
router.register("device-operation-history", views.DeviceOperationHistoryViewSet)

urlpatterns = router.urls
