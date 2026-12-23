from django.http import JsonResponse
from django.urls import path
from django.views.decorators.csrf import csrf_exempt
from graphene_django.views import GraphQLView

from cellfade.schema import schema


def health(_request):
    return JsonResponse({"ok": True})


urlpatterns = [
    path("health", health),
    path("graphql", csrf_exempt(GraphQLView.as_view(schema=schema, graphiql=False))),
]
