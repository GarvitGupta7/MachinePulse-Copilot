# ADR-003: Replace Preset Scenarios with a Stateful Virtual Machine Environment

**Status:** Accepted
**Build:** 005

## Context
The earlier simulator exposed independent presets such as Normal, Imbalance, Overheating, Noise and Missing Sensor. This was useful for early streaming development but mixed machine condition with sensor-quality faults and encouraged contradictory interpretations.

## Decision
MachinePulse now uses one stateful virtual-machine environment per machine. Users manipulate operating state, health severity and sensor perturbations independently. Named fault presets are no longer the primary simulator abstraction.

## Consequences
- Operating changes produce related changes across multiple sensor channels.
- Noise/drift/missing data are measurement perturbations rather than machine faults.
- Ground-truth controls are explicitly separated from future ML evidence.
- The simulator remains suitable for software testing and demonstrations without being described as a digital twin.
- NASA C-MAPSS remains the RUL benchmark track; the rotating-machinery benchmark remains a separate diagnostics track.
