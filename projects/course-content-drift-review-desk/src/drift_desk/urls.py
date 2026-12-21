from django.urls import path
from django.views.decorators.csrf import csrf_exempt
from graphene_django.views import GraphQLView

from desk import views

urlpatterns = [
    path("health", views.health),
    path("graphql", csrf_exempt(GraphQLView.as_view(graphiql=False))),
    path("api/scan", views.scan),
    path("api/facts/<int:fact_id>", views.set_fact),
    path("api/suggestions/<int:sid>/polish", views.polish),
    path("api/reset", views.reset),
]
