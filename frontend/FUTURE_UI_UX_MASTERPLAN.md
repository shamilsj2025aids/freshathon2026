# Future UI/UX Masterplan

## Audit Source Of Truth

The active market simulation frontend lives in `frontend/src-market`, not `frontend/src`.

Primary audited files:

- `frontend/src-market/App.tsx`
- `frontend/src-market/components/auth/AuthScreen.tsx`
- `frontend/src-market/components/dashboard/Dashboard.tsx`
- `frontend/src-market/components/dashboard/SimulationPanel.tsx`
- `frontend/src-market/components/dashboard/AnalyticsPage.tsx`
- `frontend/src-market/components/dashboard/CompetitorAIRoomPage.tsx`
- `frontend/src-market/components/dashboard/AgentInsightTable.tsx`
- `frontend/src-market/components/dashboard/AgentDecisionPanel.tsx`
- `frontend/src-market/components/dashboard/RunHistoryPanel.tsx`

The attached workflow image was not readable in the workspace session, so this plan uses the current code behavior as the workflow source of truth.

## Current Workflow To Preserve

1. Auth entry
   - Google OAuth
   - GitHub OAuth
   - Email magic link
   - Guest mode

2. Cockpit
   - Configure simulation
   - Run simulation
   - Read top-line ML outputs
   - Inspect agent table and reasoning
   - Review run history
   - Access billing if authenticated

3. Graph Room
   - Read detailed analytics from the latest simulation result
   - Inspect visibility, recommendation lift, refund drag, channel mix, and influencer recommendations

4. AI Room
   - Open competitor analysis for the latest run
   - Load per-run AI memory/session
   - Ask follow-up questions
   - Persist remembered notes and strategy focus

## Non-Negotiable Preservation Rules

- Frontend redesign only
- Keep current backend routes and payload shapes unchanged
- Keep auth flow unchanged
- Keep guest mode unchanged
- Keep Stripe checkout behavior unchanged
- Keep the ML engine controls and outputs feature-complete
- Keep the AI room session flow unchanged
- Keep graph-room metrics and charts feature-complete

## Exact Current ML Control Inventory

Simulation controls currently rendered in the cockpit:

- `product_name`
- `price`
- `discount`
- `agent_count`
- `days`
- `start_month`
- `market_temperature`
- `volatility`
- `mode`
- `price_elasticity_preset`
- `competition_intensity`
- `traffic_channel_mix`
- `budget_constraint_enabled`

Current cockpit outputs and connected surfaces:

- Revenue
- Unique buyers
- Conversion
- Model quality / AUC
- Discovery lift
- Latest run briefing
- Model trained timestamp
- Recommendation catalog size
- Hybrid decision brain explainer
- Adaptive replay explainer
- Discovery layer explainer
- Learning loop explainer
- Creator intelligence explainer
- Buyers line chart
- Revenue line chart
- Agent snapshot table
- Full agent decision breakdown
- Persisted run archive
- Billing / guest mode state

## Exact Current Graph Room Inventory

- Revenue
- Conversion
- Recommendation lift
- Discovery catalog size
- Returns + cancellations
- Seasonal regime
- Buyers over time chart
- Revenue over time chart
- Conversion rate by day chart
- Target visibility by day chart
- Recommendation lift by day chart
- Latest-day snapshot
- Competitor purchases
- Lead channel
- Model quality
- Learning loop status
- Refund drag
- Refund value by day chart
- Returns and cancellations by day chart
- Product visibility chart
- Competitor-analysis teaser
- Channel performance cards
- Influencer recommendations panel

## Exact Current AI Room Inventory

- Current success
- Visible upside
- Confidence score
- Lead mistake / exploit
- Preferred topics memory
- Remembered notes
- Recent products memory
- Conversation transcript
- Quick prompts
- Per-run session loading state
- Per-run session error state
- Competitor mistake analysis
- Evidence lines
- Impact blocks
- Pattern / opportunity / warning summaries
- Recommended actions

## Current Agent Reasoning Inventory

- Agent identity
- Customer type
- Final action
- Whether the agent changed mind
- Previous action
- Reason summary
- Final confidence
- Buy threshold
- Leave threshold
- Effective price
- Affordability ratio
- Reference price
- Satisfaction
- Patience
- Risk aversion
- Recommendation status
- Recommendation boost
- Recommendation rank
- Season
- Seasonal multiplier
- Primary channel
- Competitor pressure
- Selected product
- Top competitor
- Brand trust
- Review score
- Quality score
- Shipping days
- Shipping cost
- Return risk
- Recommended products shown to the agent
- Ranked driver list
- Plain-language explanation trace

## High-Level Experience Direction

Future should feel like a living simulation environment rather than a normal dashboard. The user should enter through a cinematic entry chamber, arrive at a persistent control hub, then transition between the cockpit, graph room, and AI room through spatial camera motion and environmental cues.

The app should behave as one mounted system with a persistent world shell:

- one background scene
- one system core
- one motion language
- one shared HUD vocabulary
- no hard visual resets between modules

## Room-By-Room Redesign

### 1. Auth / Entry Gate

Transform the current auth screen into a reactor chamber:

- Central 3D energy core
- Login slab floating in front of the core
- Left/right orbital feature cards become holographic knowledge satellites
- OAuth and magic link remain exactly as wired now
- Guest mode remains available as a secondary action
- Environment readiness card remains visible as a diagnostics panel

### 2. Control Hub / Cockpit

The cockpit becomes the main control room:

- Persistent central simulation core in 3D
- Left rail: simulation inputs
- Center stage: current run pulse, status, and line visuals
- Right rail: agent table, reasoning, run history, and billing/guest state
- Top metrics become floating glass stat capsules
- Buyers and revenue charts become embedded holo-panels

### 3. ML Engine / Prediction Lab

This is the most important parity zone. Keep every current control and output, but re-layout them as:

- Input Dock
  - product name
  - numeric inputs
  - realism controls
  - toggles
  - sliders
- Thinking Chamber
  - animated neural lattice
  - flowing data particles
  - current run pulse
  - line charts
- Output Wall
  - revenue
  - buyers
  - conversion
  - model quality
  - discovery lift
  - learning loop
  - creator intelligence
- Agent Observatory
  - table + detail breakdown

### 4. Graph Room / Data Observatory

Turn analytics into a curved observatory deck:

- Main chart dome in the center
- Secondary insight cards orbiting the chart field
- Visibility and recommendation charts on one side
- Friction, refunds, and channel mix on the other
- Influencer intelligence in a lower strategy deck
- Competitor analysis preview acts like a portal to the AI room

### 5. AI Room / Conversation Chamber

Center the room around an AI orb:

- Left side keeps structured competitor intelligence
- Right side becomes a floating conversation stack
- Quick prompts become orbiting action chips
- Memory focus, remembered notes, and recent products become memory shards
- Loading session state becomes an orb sync animation

## Motion And Transition System

- Auth to cockpit: camera flies through the core
- Cockpit to graph room: lateral orbit move with chart field expanding into view
- Cockpit to AI room: forward dolly into the strategist orb
- Hover interactions: 8-12px lift, glow gain, border sharpening
- Buttons: short press compression plus energy sweep
- Panels: staggered reveal with depth fade
- Charts: animated tracing, pulse dots, crosshair glow
- AI responses: thinking halo, then streamed content bloom

## Visual System

### Palette

- Base void: `#040814`
- Deep navy: `#091224`
- Glass fill: `rgba(12, 20, 36, 0.52)`
- Cyan: `#67E8F9`
- Mint: `#7CFFB2`
- Ice white: `#EAF6FF`
- Amber: `#FFC857`
- Coral: `#FF6B7A`
- Muted text: `#8EA6C1`

### Typography

- Headings: `Sora`
- UI: `Space Grotesk`
- Telemetry: `IBM Plex Mono`

### Glass Rules

- Blur: `20px` to `28px`
- Border: `1px solid rgba(255,255,255,0.1)`
- Inner highlight: top white sheen
- Shadow: deep ambient plus cyan/mint bloom
- Optional subtle noise layer

## Implementation Architecture

Keep the backend integration layer stable. Refactor the frontend presentation into a persistent shell.

Recommended structure:

```txt
frontend/src-market/
  app/
    FutureShell.tsx
    SceneDirector.tsx
  scene/
    SystemCanvas.tsx
    camera/CameraRig.tsx
    environments/EntryGateScene.tsx
    environments/CockpitScene.tsx
    environments/GraphRoomScene.tsx
    environments/AIRoomScene.tsx
    effects/Particles.tsx
    effects/SystemBloom.tsx
  features/
    auth/
    cockpit/
    analytics/
    intelligence/
  components/
    system/GlassPanel.tsx
    system/HoloButton.tsx
    system/MetricCapsule.tsx
    system/SystemCore.tsx
    charts/
    ai/
  store/
    uiStore.ts
  styles/
    tokens.css
    globals.css
```

## Tech Stack

- React 18
- TypeScript
- Tailwind CSS
- Framer Motion
- React Three Fiber
- Drei
- Optional Zustand for scene state
- Keep existing Supabase and API client code

## Implementation Phases

### Phase 1

- Preserve all current API calls and auth logic
- Introduce global design tokens
- Create persistent shell and HUD primitives

### Phase 2

- Rebuild auth as Entry Gate
- Keep OAuth, magic link, guest mode, and redirects unchanged

### Phase 3

- Rebuild cockpit layout
- Keep current simulation controls unchanged
- Keep summary cards, line charts, run history, billing, agent table, and decision panel intact

### Phase 4

- Rebuild analytics as Graph Room
- Preserve every existing graph-room metric and panel

### Phase 5

- Rebuild AI room with preserved session and message flow
- Keep AI endpoints, guest memory behavior, and quick prompts unchanged

### Phase 6

- Add cinematic transitions, cursor system, polish, and demo-mode touches

## Explicit Preservation Statement

This redesign plan preserves:

- the current workflow
- the current backend API behavior
- the current auth flow
- the current billing flow
- the current guest mode
- the full ML engine feature set currently exposed in `src-market`
- the current graph room data coverage
- the current AI room session behavior

The redesign changes presentation, spatial layout, animation, and component architecture only.
