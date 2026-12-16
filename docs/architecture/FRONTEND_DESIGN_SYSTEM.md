# MachinePulse Frontend Design System

## Current direction

The application uses a refined industrial operations workspace: a deep petrol masthead, warm grey-green canvas, clean white surfaces, teal interaction color and a small lime accent. Rounded cards, softer borders, tighter technical typography and strong spacing establish hierarchy without disguising the engineering evidence.

### Application shell

- The masthead carries product identity, high-level Overview/Assets/Research navigation, the selected machine and API connection status.
- The secondary row provides machine-context links to telemetry, simulation, connections and incidents.
- The content area is centered and responsive, with working controls grouped in card toolbars.
- On narrow screens the navigation remains visible and horizontally scrollable rather than being hidden underneath the workspace header.

### Machine overview

The selected-machine blueprint remains the visual anchor. Live metrics surround the schematic and the assessment panel explicitly says when no validated model is connected. Metrics use compact sparklines from observed stream values.

### Live telemetry

The live workspace separates live summaries, supported signal plots, persisted history, signal-quality facts and the explicitly unavailable FFT state. Refresh and CSV export are connected to real telemetry records.

### Interaction and feedback

- Tabs select real page states or real filters; unsupported research areas show an explicit not-implemented/no-model state.
- Forms use validation, disabled states, cancellation and server-confirmed feedback.
- Destructive machine/device operations require confirmation and are soft-deactivations.
- Simulation controls operate on the running session and show busy/success/error feedback.

## Visual principles

- Purpose-built industrial interface rather than generic admin scaffolding.
- Warm, light data surfaces framed by a deep petrol identity layer.
- Teal for primary actions and live data, lime for restrained highlights, green for confirmed nominal states, amber/red for watch/error.
- Use DM Sans for interface text and DM Mono for identifiers, units and technical labels.
- Reserve the strongest contrast for machine state and critical actions.
- Responsive layouts preserve navigation, readable controls and card hierarchy.

## Scientific UI rules

Distinguish measured, simulated, derived and model-predicted values. Simulator controls are ground truth, never ML inference. Research tabs must show actual repository-supported evidence or clearly state that experiment execution, registered models, or robustness reports are not yet implemented.
