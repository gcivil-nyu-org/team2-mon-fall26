from django.urls import path

from . import views

app_name = "concierge"
urlpatterns = [
    path("agent/", views.agent_page, name="agent"),
    path("api/agent/locations/", views.locations, name="locations"),
    path("api/agent/hotspots/", views.hotspots, name="hotspots"),
    path("api/agent/hotspots/<int:pk>/", views.hotspot_detail, name="detail"),
    path("api/agent/status/", views.agent_status, name="status"),
    path("api/agent/chat/", views.agent_chat, name="chat"),
]
