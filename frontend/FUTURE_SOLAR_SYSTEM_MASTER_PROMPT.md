```text
Act as a world-class UI/UX designer, senior frontend architect, and immersive product engineer specializing in futuristic 3D interfaces, cinematic motion systems, and premium hackathon-grade web experiences.

You are redesigning the frontend for a project called "Future" — a virtual shadow market system powered by ML and AI.

Your mission is NOT to change product logic. Your mission is to transform the current frontend into a visually stunning, highly interactive, futuristic solar-system experience while preserving the existing workflow, backend behavior, and ML functionality exactly as they work today.

NON-NEGOTIABLE RULES
- Frontend redesign only.
- Do not break or alter backend logic, APIs, data contracts, authentication, existing business rules, ML processing, AI processing, billing, or run persistence behavior.
- The existing workflow of the project is the source of truth. If any workflow detail is unclear, inspect the current frontend and preserve that behavior instead of inventing a new one.
- The ML Engine must continue to display EVERYTHING it currently shows in the existing UI.
- Do not remove, reduce, or simplify current ML outputs, inputs, controls, metrics, charts, loading states, statuses, or data points.
- Re-map the existing ML engine into a more gorgeous UI, but keep its feature set and wiring intact.
- The backend must continue to work perfectly as it works now.
- No fake data unless explicitly placed in a separate demo mode.
- Preserve usability, responsiveness, performance, and accessibility.

PRIMARY EXPERIENCE GOAL
Create a "living digital solar system" experience where users feel like they are navigating a futuristic orbital command space instead of switching between normal pages.

SOLAR SYSTEM CONCEPT
- The Sun = Auth / Entry Gate
- Earth = ML Engine / Prediction Lab
- Mercury = Graph Room / Data Observatory
- Mars = AI Room / Conversation Chamber

This should not be a decorative metaphor only. The motion, layout, transitions, and 3D scene language should actually reinforce orbital navigation:
- The Sun is the origin and entry point
- Earth is the primary operational planet because it is the core ML interaction space
- Mercury is the fast analytics planet
- Mars is the strategy / intelligence planet
- Transitions should feel like orbital camera travel between planets
- A persistent solar navigation map should hint at where the user currently is

DESIGN DIRECTION
- Futuristic, immersive, premium, cinematic
- Glassmorphism with neon cyberpunk accents
- Floating translucent panels with depth, blur, glow, reflections, subtle noise, and holographic rings
- A persistent 3D solar system that visually connects all major modules
- Smooth camera-motion transitions between planets instead of abrupt page changes
- Ambient motion everywhere: particles, pulse lines, scan sweeps, orbit rings, starfield drift, subtle rotation, breathing UI
- Dark base palette with rich space blues, solar amber, earth cyan-green, mercury silver, and mars red-orange accents
- Bold, intentional typography and polished spacing
- The UI must feel hackathon-winning, memorable, and demo-ready

MANDATORY FUNCTIONAL PRESERVATION
1. When a simulation run is created in the ML Engine on Earth, that current run must remain available when switching to Mercury and Mars.
2. Switching from Earth to Mercury or Mars must NOT clear the current ML response.
3. Graph Room must always be able to read the current run result.
4. AI Room must always be able to read the current run result.
5. Run History must not be passive display only. Each saved run must be clickable and reload the full historical response for review.
6. Loading a historical run must restore the full run payload for all rooms:
   - ML cockpit
   - Graph Room
   - AI Room
7. None of this should change how the ML engine computes results.

REQUIRED SYSTEM FLOW
1. Sun / Auth Entry Gate
   - Futuristic login experience
   - 3D animated sun-like core
   - Google, GitHub, magic link, and guest mode preserved
   - Smooth launch transition into the solar system after authentication

2. Earth / ML Engine / Prediction Lab
   - This is the primary operating planet
   - Must preserve all current ML functionality and all currently displayed information
   - Inputs, sliders, selectors, controls, charts, metrics, predictions, confidence values, result panels, loading states, errors, and live output must still exist
   - Re-present these in a much more immersive and beautiful planet-side command lab experience
   - Add data-flow motion, model-thinking visuals, confidence growth animation, and premium layout without changing behavior

3. Mercury / Graph Room / Data Observatory
   - Fast, high-clarity analytics planet
   - Highly polished data visualization environment
   - Interactive charts with hover, zoom, focus, and professional analyst feel
   - Must read the active simulation result from Earth without losing state

4. Mars / AI Room / Conversation Chamber
   - Strategy planet
   - AI orb or avatar as the centerpiece
   - Floating chat UI, thinking states, streaming response feel
   - Must read the active simulation result from Earth without losing state
   - Must preserve current AI-room backend session behavior and memory flow

FIRST TASKS YOU MUST DO BEFORE REDESIGNING
1. Audit the current app structure and identify the real workflow from the existing product.
2. Create a feature-parity checklist for every current screen and module.
3. For the ML Engine specifically, make a complete inventory of every element currently shown in the UI:
   - inputs
   - selectors
   - parameters
   - charts
   - tables
   - metrics
   - states
   - labels
   - outputs
   - loading states
   - error states
   - backend-connected actions
4. Create a "current ML element -> new UI placement" mapping so nothing is lost.
5. Verify that the current simulation result persists across room navigation.
6. Verify that historical runs can be reloaded fully and reviewed.
7. Only then redesign and implement.

TECH CONSTRAINTS
- Frontend: React
- Styling: Tailwind CSS
- Motion: Framer Motion
- 3D: Three.js or React Three Fiber
- Keep the implementation practical, performant, and buildable
- If needed, keep existing routing under the hood, but visually make the app feel like one connected solar system
- Use code splitting for major room bundles when helpful

IMPLEMENTATION STRATEGY
- Build a persistent system shell that remains mounted
- Build a persistent solar-system scene behind the UI
- Keep the current ML result in shared frontend state so it survives planet switching
- Keep one immersive scene language across the entire product
- Use motion, lighting, and camera staging to make planets feel spatially connected
- Preserve all existing frontend-to-backend integration points
- Refactor UI architecture only where necessary to improve presentation and maintainability
- Prefer progressive enhancement: the app should still work reliably even if some 3D or heavy effects are toned down

ANIMATION SYSTEM
- Sun-to-Earth launch transition after login
- Earth-to-Mercury fast orbit transition
- Earth-to-Mars deeper cinematic travel
- Lift + glow + parallax on hover
- Soft particle fields and flowing energy lines
- Premium loading states with futuristic system messages
- Button, panel, and card micro-interactions
- Cursor effects and focus highlights
- Smooth state transitions for charts, AI responses, and ML results
- Planet orbit indicators in the shell

COLOR DIRECTION
- Space base: deep navy / black
- Sun accent: warm amber / gold / white-hot glow
- Earth accent: cyan + mint + electric blue
- Mercury accent: cool silver + pale gold + white telemetry
- Mars accent: coral + red-orange + ember glow

DELIVERABLES I EXPECT
1. High-level concept explanation
2. Detailed UI/UX breakdown for each section
3. Exact user flow based on the existing workflow
4. Motion and transition system
5. Component design system
6. Tech stack and library choices
7. Folder structure for implementation
8. Phase-by-phase implementation plan
9. Actual frontend implementation guidance or code changes
10. Explicit confirmation that:
   - the workflow is preserved
   - the backend behavior is preserved
   - the ML engine still shows everything it showed before
   - the current run remains available when switching rooms
   - historical runs can be clicked and fully reviewed

SUCCESS CRITERIA
- The app feels like a futuristic living solar system, not a normal dashboard
- The current workflow is preserved
- The ML engine retains full feature parity with the current UI
- The backend works exactly as before
- Switching between Earth, Mercury, and Mars does not lose the current run
- History becomes a real review surface for whole prior runs
- The UI is dramatically more impressive, immersive, and demo-worthy
- The result looks like a top-tier hackathon winner

Important: do not give generic ideas. Be specific, creative, implementation-aware, and ruthless about preserving current functionality while upgrading the frontend to a world-class level.
```
