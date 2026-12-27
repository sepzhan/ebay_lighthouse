from django.conf.urls import url
from drf_extension.router import DefaultRouter
from rest_framework_nested import routers

from . import views

router = DefaultRouter()
router.register("event", views.EventViewSet)
router.register("archived_event", views.ArchivedEventViewSet)
router.register("event_tag", views.EventTagViewSet)
router.register("mute_rule", views.AlertMuteRuleViewSet)
router.register("bulk_creation_note", views.BulkCreationNoteViewSet)
router.register("bulk_creation_any_note", views.BulkCreationAnyNoteViewSet)
router.register("maintenance_notice", views.MaintenanceNoticeViewSet)

router_extend = routers.SimpleRouter()
router_extend.register(r"event", views.EventViewSet)
event_router = routers.NestedSimpleRouter(router_extend, r"event", lookup="event")
event_router.register(r"alert", views.AlertViewSet, basename="alert")
event_router.register(r"note", views.NoteViewSet, basename="note")
event_router.register(r"any_note", views.AnyNoteViewSet, basename="any_note")

router_extend.register(r"archived_event", views.ArchivedEventViewSet)
archived_event_router = routers.NestedSimpleRouter(router_extend, r"archived_event", lookup="archived_event")
archived_event_router.register(r"alert", views.ArchivedAlertViewSet, basename="alert")
archived_event_router.register(r"note", views.ArchivedNoteViewSet, basename="note")

urlpatterns = router.urls + router_extend.urls + event_router.urls + archived_event_router.urls

urlpatterns += [
    url(r"^unread", views.unread),
    url(r"^read", views.read),
    url(r"^mark_as_unread", views.mark_as_unread),
]
