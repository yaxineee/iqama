from django.urls import path

from . import views

urlpatterns = [
    path("instances/", views.InstanceRegisterView.as_view()),
    path("instances/<str:instance_id>/", views.InstanceDetailView.as_view()),
    path("instances/<str:instance_id>/heartbeat/", views.HeartbeatView.as_view()),
    path("services/", views.ServiceListView.as_view()),
    path("services/<str:service_name>/", views.ServiceDiscoveryView.as_view()),
]
