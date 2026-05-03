"""
mcp/messages.py
===============
MCP (Model Context Protocol) message types for inter-agent communication.
Agents send typed messages to consult each other before finalising a response.
"""

from __future__ import annotations
from dataclasses import dataclass, field
from enum import Enum
from datetime import datetime
from typing import Any


class MCPMessageType(str, Enum):
    CONSULT_REQUEST  = "consult_request"
    CONSULT_RESPONSE = "consult_response"
    BROADCAST        = "broadcast"
    PLAN             = "plan"
    REFLECT          = "reflect"
    ERROR            = "error"


@dataclass
class MCPMessage:
    msg_type:    MCPMessageType
    sender:      str
    receiver:    str
    payload:     dict[str, Any]
    msg_id:      str  = ""
    timestamp:   str  = ""
    trace:       list = field(default_factory=list)

    def __post_init__(self):
        if not self.timestamp:
            self.timestamp = datetime.utcnow().isoformat()
        if not self.msg_id:
            import uuid
            self.msg_id = str(uuid.uuid4())[:8]

    def to_dict(self) -> dict:
        return {
            "msg_id":    self.msg_id,
            "msg_type":  self.msg_type.value,
            "sender":    self.sender,
            "receiver":  self.receiver,
            "payload":   self.payload,
            "timestamp": self.timestamp,
            "trace":     self.trace,
        }


@dataclass
class AgentConsultRequest:
    """An agent asking another agent for specialised input."""
    requesting_agent: str
    target_agent:     str
    question:         str
    context:          dict[str, Any] = field(default_factory=dict)
    customer_id:      int | None     = None

    def to_mcp_message(self) -> MCPMessage:
        return MCPMessage(
            msg_type = MCPMessageType.CONSULT_REQUEST,
            sender   = self.requesting_agent,
            receiver = self.target_agent,
            payload  = {
                "question":    self.question,
                "context":     self.context,
                "customer_id": self.customer_id,
            },
        )


@dataclass
class AgentConsultResponse:
    """Response from a consulted agent."""
    responding_agent:  str
    requesting_agent:  str
    answer:            str
    confidence:        float = 1.0
    metadata:          dict[str, Any] = field(default_factory=dict)

    def to_mcp_message(self) -> MCPMessage:
        return MCPMessage(
            msg_type = MCPMessageType.CONSULT_RESPONSE,
            sender   = self.responding_agent,
            receiver = self.requesting_agent,
            payload  = {
                "answer":     self.answer,
                "confidence": self.confidence,
                "metadata":   self.metadata,
            },
        )
