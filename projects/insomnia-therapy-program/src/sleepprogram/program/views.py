import csv

from django.http import HttpResponse, JsonResponse

from . import services
from .models import Patient


def health(request):
    return JsonResponse({"status": "ok", "patients": Patient.objects.count()})


def partner_report_csv(request):
    response = HttpResponse(content_type="text/csv")
    response["Content-Disposition"] = 'attachment; filename="partner-report.csv"'
    fields = ["sponsor", "enrolled", "measured", "suppressed", "mean_change", "responder_percent", "remission_percent"]
    writer = csv.DictWriter(response, fieldnames=fields)
    writer.writeheader()
    writer.writerows(services.partner_report())
    return response
