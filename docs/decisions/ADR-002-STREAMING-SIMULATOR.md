# ADR-002: Simulator uses the canonical telemetry path

Status: Accepted

The scenario simulator produces normalized telemetry events with `source=simulation`. Events are persisted using the same telemetry representation exposed by the API and broadcast to real-time consumers. Benchmark replay and hardware adapters must converge on this contract rather than introducing parallel application paths.

Simulation remains demonstration/testing evidence and must not be represented as physical validation.

> **Superseded in part by ADR-003:** the canonical streaming/persistence decision remains active, while named scenario presets were replaced by the stateful virtual-machine control model in Build 005.
