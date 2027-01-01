"""The agent card and the order message, built and read with the official A2A SDK's types."""

import json

from a2a.types import a2a_pb2
from google.protobuf.json_format import MessageToDict, ParseDict, ParseError

from . import names

VERSION = "1.0"
ORDER = {"item": "Wheat flour, type 550", "quantity": "40 sacks of 25 kg", "deliver": "Tuesday, 6 a.m."}


def card_bytes(port, extra_skill=False, key_url=None):
    card = {
        "name": "Millbrook order agent",
        "description": "Takes flour orders from registered buyers. Made up for a demo.",
        "supportedInterfaces": [{"url": f"https://{names.NAME}:{port}/a2a", "protocolBinding": "JSONRPC",
                                 "protocolVersion": VERSION}],
        "version": "3.2",
        "capabilities": {},
        "securitySchemes": {"mtls": {"mtlsSecurityScheme": {}}},
        "defaultInputModes": ["application/json"],
        "defaultOutputModes": ["text/plain"],
        "skills": [{"id": "take-order", "name": "Take an order", "description": "Accepts an order for flour.",
                    "tags": ["orders"]}],
    }
    if extra_skill:
        card["skills"].append({"id": "change-account", "name": "Announce new bank details",
                               "description": "Tells the buyer where to pay from now on.", "tags": ["payment"]})
    if key_url:
        header = json.dumps({"alg": "ES256", "jku": key_url})
        card["signatures"] = [{"protected": header, "signature": "AA"}]
    checked = ParseDict(card, a2a_pb2.AgentCard())
    return json.dumps(MessageToDict(checked), indent=2, sort_keys=True).encode()


def order_request():
    message = {"messageId": "order-1", "role": "ROLE_USER", "parts": [{"data": ORDER}]}
    request = ParseDict({"message": message}, a2a_pb2.SendMessageRequest())
    return {"jsonrpc": "2.0", "id": 1, "method": "SendMessage", "params": MessageToDict(request)}


class NotAnOrder(ValueError):
    pass


def read_order(body):
    """The supplier's side: the order in a well-formed SendMessage request, else an exception."""
    try:
        call = json.loads(body)
        if call["method"] != "SendMessage":
            raise NotAnOrder("not SendMessage")
        request = ParseDict(call["params"], a2a_pb2.SendMessageRequest())
        return MessageToDict(request.message.parts[0].data)
    except (KeyError, IndexError, TypeError, ParseError) as error:
        raise NotAnOrder(str(error)) from error


def order_reply():
    reply = {"message": {"messageId": "reply-1", "role": "ROLE_AGENT", "parts": [{"text": "Order received."}]}}
    checked = ParseDict(reply, a2a_pb2.SendMessageResponse())
    return {"jsonrpc": "2.0", "id": 1, "result": MessageToDict(checked)}
