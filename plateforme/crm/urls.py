from django.urls import path

from crm import views

urlpatterns = [
    path("", views.accueil, name="accueil"),
    path("outils/<str:code>/", views.outil, name="outil"),          # MdV_A, MdV_B
    path("api/estimer/", views.api_estimer, name="api_estimer"),    # même calcul, en JSON
]
