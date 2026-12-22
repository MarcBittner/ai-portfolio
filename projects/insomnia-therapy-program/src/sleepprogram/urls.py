from django.urls import path
from django.views.decorators.csrf import csrf_exempt
from strawberry.django.views import GraphQLView

from sleepprogram.program import views
from sleepprogram.program.schema import schema

urlpatterns = [
    path("graphql", csrf_exempt(GraphQLView.as_view(schema=schema))),
    path("health", views.health),
    path("partner-report.csv", views.partner_report_csv),
]
