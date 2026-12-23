"""A stand-in operating picture service, and the gRPC client that publishes to it."""

from concurrent import futures

import grpc

from . import track_pb2, track_pb2_grpc

FIELDS = ("uid", "source", "cot_type", "lat", "lon", "label", "detail", "observed_minute")


class _Partner(track_pb2_grpc.TrackServiceServicer):
    def Publish(self, request, context):
        return track_pb2.Ack(uid=request.uid, accepted=True)


class PartnerLink:
    def __init__(self) -> None:
        self.server = grpc.server(futures.ThreadPoolExecutor(max_workers=4))
        track_pb2_grpc.add_TrackServiceServicer_to_server(_Partner(), self.server)
        port = self.server.add_insecure_port("127.0.0.1:0")
        self.server.start()
        self.channel = grpc.insecure_channel(f"127.0.0.1:{port}")
        self.stub = track_pb2_grpc.TrackServiceStub(self.channel)

    @staticmethod
    def message(track: dict) -> track_pb2.Track:
        return track_pb2.Track(**{k: track[k] for k in FIELDS})

    def publish(self, track: dict) -> bool:
        return self.stub.Publish(self.message(track), timeout=5).accepted

    def close(self) -> None:
        self.channel.close()
        self.server.stop(0)
