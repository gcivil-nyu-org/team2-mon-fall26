from django.urls import path

from . import views

app_name = "places"

urlpatterns = [
    path("api/hotspots/<int:pk>/places/", views.nearby, name="nearby"),
]
