# ADR-005: Hybrid Workspace with Machine Blueprint Overview

**Status:** Accepted
**Build:** 007
**Date:** 2026-08-27

## Decision

MachinePulse adopts a hybrid engineering workspace for the application shell and data-heavy workspaces, while the selected-machine Overview uses a machine-blueprint composition.

The decision is based on the approved visual reference direction:

- Application/workspace structure follows the Hybrid Workspace concept.
- Machine Overview follows the Machine Blueprint concept.
- Compact sparklines remain attached to primary metrics so values are presented with immediate temporal context.

## Rationale

MachinePulse is not a generic analytics dashboard. Its interface should communicate machine context, telemetry, condition and evidence without relying on the common dark-dashboard/sidebar/card-grid pattern.

The blueprint overview gives the selected physical/virtual asset visual priority. The hybrid workspace provides sufficient density for telemetry, diagnostics, incidents, maintenance and research as those modules mature.

## Rules

1. The global shell uses a compact top masthead and contextual workspace navigation.
2. The selected machine remains visible globally.
3. Machine Overview centers the asset schematic and surrounds it with live measurements.
4. Primary measurements pair numeric values with small trend graphs.
5. Live telemetry uses a denser multi-column engineering workspace.
6. Model insights must not be visually implied before validated models exist.
7. FFT/spectrum placeholders must be explicitly identified as inactive until real signal-processing outputs are available.
8. Status colors are semantic: green nominal, amber watch, red attention/critical, blue informational/interactive.
9. Simulation ground truth remains visually and semantically separate from model-derived machine state.
