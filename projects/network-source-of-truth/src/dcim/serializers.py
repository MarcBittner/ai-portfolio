from rest_framework import serializers

from .models import ChangeLog, Device, Prefix, Rack, Report, WebhookDelivery


class RackSerializer(serializers.ModelSerializer):
    site = serializers.CharField(source="site.name")

    class Meta:
        model = Rack
        fields = ["id", "site", "name", "u_height"]


class DeviceSerializer(serializers.ModelSerializer):
    device_type = serializers.CharField(source="device_type.model")
    u_size = serializers.IntegerField(source="device_type.u_size")

    class Meta:
        model = Device
        fields = ["id", "name", "rack_id", "position", "u_size", "role", "device_type"]


class PrefixSerializer(serializers.ModelSerializer):
    site = serializers.CharField(source="site.name")

    class Meta:
        model = Prefix
        fields = ["id", "site", "cidr"]


class ChangeSerializer(serializers.ModelSerializer):
    class Meta:
        model = ChangeLog
        fields = ["id", "at", "object_type", "object_id", "action", "before", "after"]


class DeliverySerializer(serializers.ModelSerializer):
    event = serializers.SerializerMethodField()

    class Meta:
        model = WebhookDelivery
        fields = ["id", "at", "event", "status", "attempts", "response_code", "signature"]

    def get_event(self, obj):
        return f"{obj.change.object_type}.{obj.change.action}"


class ReportSerializer(serializers.ModelSerializer):
    class Meta:
        model = Report
        fields = ["id", "status", "progress", "queued_at", "started_at", "finished_at", "result"]
