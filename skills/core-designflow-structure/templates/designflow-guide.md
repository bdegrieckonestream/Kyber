# {{DESIGNFLOW_NAME}} -- DesignFlow Guide

**Status:** Draft
**Created:** {{TIMESTAMP_UTC}}
**Changelog:**
- {{TIMESTAMP_UTC}}: Initial draft

---

This is a living document that defines the design process for **{{DESIGNFLOW_NAME}}**. The objective is grounded in *Righting Software* principles and the volatility-based decomposition methodology.

## Righting Software Quotes

> *"Given nearly infinite time and energy while operating at practically 0% efficiency, nature has converged in volatility-based decomposition."*

> *"Requirements will change. The hallmark of a bad design is that when requirements change, the design has to change. That is a failed design. So design for all future use cases, known and unknown, in your initial design."*

---

## Design Directory Structure

Artifacts for this designflow live under `designflows/{{DESIGNFLOW_NAME}}/`. Use these folders to keep steps organized:

| Folder | Purpose |
|--------|---------|
| **`research/`** | Research notes, landscape analysis, and references (Step 1). Use `research/brainstorming/` for numbered spike docs. |
| **`vvb/`** | Vision, Value Transformation, and Business Objectives (Step 2). |
| **`use-case-activity-diagrams/`** | Use case activity diagrams (Step 3). |
| **`current-state/`** | Documents the **current** state of the system architecture (as-is). Capture existing components, boundaries, and pain points before re-architecture. |
| **`volatility-decomposition/`** | Volatility-based decomposition artifacts (Step 4a, iterative). |
| **`system-architecture/`** | System architecture diagrams and narratives; use **`system-architecture/subsystems/`** for per-subsystem docs (Step 4b, iterative). |
| **`ui-design/`** | UI design references, Figma links, mockup screenshots (Step 4c, optional). |
| **`pseudocode/`** | Pseudocode and code stubs (Step 4d, iterative). |
| **`definitions/terms/`** | Terms and definitions glossary (Step 4e, iterative). |
| **`worklog/`** | Transient agent working documents: brainstorming, designs, impl trackers, verifications. See `core-al-agents-worklog` skill for conventions. |
| **`assets/`** | Screenshots, exported images, and other binary files referenced by docs. |

### Diagrams

**Use Mermaid for all visual diagrams.** Embed them directly in markdown as fenced code blocks -- they are versionable, diffable, and render in GitHub/Confluence.

When a diagram cannot be expressed in Mermaid (e.g. Figma mockups, complex external diagrams), export as PNG and place in `assets/`.

---

## The DesignFlow Steps

### Step 1 -- Research

**Folder:** `research/`
**Brainstorming:** `research/brainstorming/` -- numbered spike documents (`XXXX-<descriptive-title>.md`)

**Objectives:**

- Know the landscape of how others or other companies have solved these problems.
- Understand what open-source packages are out there in the ecosystem and whether they could help.

**Detail:**

The more research you do up front, the more informed you are to make the right decisions as part of the design process. **Write down your research.**

**Common ideas to research (non-exhaustive):**

- Document the pros and cons of different open-source options.
- Write down what competitors seem to be doing well and not well.
- Write down general research so it may be shared with the rest of the team.
- How do users solve this problem today?
- Where does this fit in the overall process?
- Go interview people.

**Brainstorming:** Use `research/brainstorming/` for numbered exploration documents. It is highly recommended to use the **`core-al-socratic-partner`** skill when brainstorming -- it applies Socratic inquiry and volatility-based decomposition to rigorously challenge assumptions and benchmark against world-class solutions.

---

### Step 2 -- VVB (Vision, Value Transformation, and Business Objectives)

**Folder:** `vvb/`

#### Vision

**Objectives:** Define in 1-2 sentences what the vision of this system is.

**Detail:** This should be high level but embody the value of the product over the entire lifecycle of the product (not just the version 1 release).

#### Value Transformation

**Objectives:** Define OKRs under the Value Transformation Pillars that apply for this product.

**Detail:**

- **The Value Transformation Pillars:** Efficiency, Effectiveness, Technical Debt, Risk Mitigation
- **First Principles Thinking:** By defining KPIs under each pillar that should be minimized or maximized, you will get a better understanding of how this product will work.
- For each KPI, define: the title, one or more KPIs, and whether you should try to minimize or maximize it.

#### Business Objectives

**Objectives:** Define who the stakeholders (or user personas) of your system are.

- Who are stakeholders? What do they want? What do they actually need? Don't take their answer at face value.

**Detail:** Don't write these through the lens of an engineer or marketer. They should be written agnostic of the design. Let the list of business objectives drive the subsequent steps.

---

### Step 3 -- Use Case Activity Diagrams

**Folder:** `use-case-activity-diagrams/`

**Objectives:** Map out the user flows in a flow diagram.

**Detail:**

- What are the activities a user must step through to complete "actions" in your solution?
- **Avoid getting sucked into defining actual UI here.** Just think about the atomic actions that the user/system must do.
- Use **Mermaid flowcharts** (`flowchart TD` or `flowchart LR`) for activity and use case diagrams.

---

### Step 4 -- Iterative Steps

**Objective:** Triangulate the Volatility Decomposition, System Architecture, UI Design, and Pseudo Code to all be saying the same thing.

**Baseline:** Use `current-state/` as the as-is baseline. Document existing components, boundaries, and pain points there so the iterative work targets a clear re-architecture.

#### Iterative -- Volatility Decomposition

**Folder:** `volatility-decomposition/`
**Diagrams:** Mermaid `classDiagram` or `graph TD` for component decomposition.

1. **Gather Requirements** -- Be aware of solutions masquerading as requirements.
2. **Define the Volatility Components**
3. **Decompose the requirements along the axes of volatility:**
   - Axis 1: Across one customer over time
   - Axis 2: Across all customers at a given moment in time
4. **Helpful questions to ask yourself about a component:**
   - Write down how you expect the component will be updated.
   - If you change the concrete implementation of a component to use a different type of classes/service, will it affect other areas outside of this component?

#### Iterative -- System Architecture Diagram

**Folder:** `system-architecture/` (overview and cross-cutting); `system-architecture/subsystems/` (per-subsystem).
**Diagrams:** Mermaid `flowchart TD` with `subgraph` blocks for C4-style architecture diagrams; `sequenceDiagram` for interaction flows.

#### Iterative -- UI Design (Optional -- depends on stakeholders)

**Folder:** `ui-design/`

**Objective:** Leave Step 4 with a clear-cut UI that has buy-in from all major stakeholders.

**Notes:**

- Build use case activity diagrams first, then rely on those to encapsulate the volatile components as much as possible.
- Rely on **Figma Make** for quick solution mocking.

**UI Design Phases:**

1. **Phase 1:** Get it mocked. Iterate.
2. **Phase 2:** Seek engineering feedback. Iterate.
3. **Phase 3:** Seek senior leader engineering feedback. Iterate.
4. **Phase 4:** Seek end user/stakeholder feedback. Iterate.
5. **Phase 5:** UAT Feature Review Sign-Off (Senior Leadership + End Users + Stakeholders + Quality Ops).

#### Iterative -- Pseudo Code

**Folder:** `pseudocode/`

#### Iterative -- Actual Code Stubbing in the Language

#### Iterative -- Define Definitions

**Folder:** `definitions/terms/`

**Objectives:** Gather new language and definitions that you are creating as you go.

---

### Step 5 -- Team Sign-Off

- Sign-off required for each step of the process.
- 1-hour sign-off meeting where we walk through each step.

---

### Step 6 -- Jira Task Definition & Release Planning

---

> **Note:** If this is your 1st, 2nd, or 3rd time going through the DesignFlow process, make sure you are connecting on a daily or bi-daily basis with a DesignFlow-experienced team member. This helps ensure you stay on course.

---

## DesignFlow Best Practices

- **Document all your research.** You aren't going to be the only person that touches this system. You need to be able to quickly get others up to speed. It also forces you to better understand what you are reading.
- **Don't be afraid to redo designs.** It's okay to mess up and scrap a design or portions of a design. That's why we are doing it. Better to screw up now than before you start implementing it.
- **Seek feedback early and often.** Even if you are well versed at DesignFlow, seeking validation and opinions along the way -- even in the form of just sending them a link to your WIP DesignFlow document -- can be useful to get async feedback.

## DesignFlow FAQ

### How much time should I spend doing DesignFlow?

It should be anywhere from 1-4 weeks. The length depends on the size and scope of the overall project. Roughly 95% of DesignFlows should be completed in under 2 weeks. It goes up to 4 weeks if this is your first time on a Solution-sized project or for a very large project.

### Any recommendations when you first get to the Iterative Steps?

If you are working on a DesignFlow that requires a UI, start to try and build out the UI based on the Use Case Activity Diagram that you established.
