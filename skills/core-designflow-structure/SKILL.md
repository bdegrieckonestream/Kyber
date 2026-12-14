---
name: core-designflow-structure
description: Scaffold and guide DesignFlow projects -- the team's standard design process based on Righting Software and volatility-based decomposition. Use when creating a new designflow, seeding a designflow directory, asking about designflow structure, or when the user mentions designflow, design process, or volatility decomposition for a new product or subsystem.
metadata:
  kyber-version: "1"
  origin: onestream-developer
  upstream-repo: https://github.com/DataSenseSoftware/onestream-developer
  upstream-path: .claude/skills/core-designflow-structure
  upstream-commit: b4c5cc92d96ad04d9e747d1e8762357048a985bc
---

# DesignFlow Structure

DesignFlow is the team's standard design process for any new product, solution, or subsystem. It is grounded in *Righting Software* principles and volatility-based decomposition.

> *"Requirements will change. The hallmark of a bad design is that when requirements change, the design has to change. That is a failed design. So design for all future use cases, known and unknown, in your initial design."*

## Document Header Standard

**Every markdown file** in a designflow (except `assets/`) MUST start with a standard header:

```markdown
# Document Title

**Status:** Draft | In Review | Official | Deprecated | Archived
**Created:** YYYY-MM-DDTHH:MMZ
**Changelog:**
- YYYY-MM-DDTHH:MMZ: Description of change
- YYYY-MM-DDTHH:MMZ: Initial draft
```

Rules:

- **Timestamps are UTC** in ISO 8601 format (`YYYY-MM-DDTHH:MMZ`). Never use local time or date-only.
- **Status values:** `Draft` (work in progress), `In Review` (awaiting feedback), `Official` (approved/stable), `Deprecated` (superseded), `Archived` (no longer relevant).
- **Changelog** is reverse-chronological (newest first). Every meaningful edit gets a one-line entry.
- The last changelog entry should always be the initial draft.
- A `---` horizontal rule separates the header from the document body.

When seeding template files, set `Created` to the current UTC timestamp and add a single `Initial draft` changelog entry.

## Directory Structure

Every DesignFlow lives as a named folder under a `designflows/` directory. The default location is `designflows/` at the root of the `design-docs` repository, but it can be placed in any repo where the team decides to colocate design with code.

```
designflows/<designflow-name>/
├── index.md                                # Landing page & per-step progress tracker
├── designflow-guide.md                     # Process guide (copy from template)
├── project-detail.md                       # Project metadata & status
├── assets/                                 # Images, diagrams, binary assets
├── research/                               # Step 1: Research notes & landscape analysis
│   └── brainstorming/                      #   Numbered brainstorming & spike documents
├── vvb/                                    # Step 2: Vision, Value Transformation, Business Objectives
├── use-case-activity-diagrams/              # Step 3: Use case activity diagrams
├── current-state/                          # As-is architecture baseline (before redesign)
├── volatility-decomposition/               # Step 4a: Volatility-based decomposition
├── system-architecture/                    # Step 4b: System architecture diagrams & narratives
│   └── subsystems/                         #   Per-subsystem documents
├── ui-design/                              # Step 4c: UI design references (optional)
├── pseudocode/                             # Step 4d: Pseudocode & code stubs
├── definitions/                            # Step 4e: Terms & definitions
│   └── terms/
│       ├── index.md                        #   Alphabetized glossary index
│       └── <term-name>.md                  #   One file per term
└── worklog/                                # Transient agent working documents
    └── {YYYY-MM-DD}-{topic}/
        ├── index.md                        #   Session summary & artifact index
        ├── brainstorming/                  #   Numbered research notes
        ├── designs/                        #   Design docs & implementation trackers
        └── verifications/                  #   Verification analysis folders
```

### Folder Purposes

| Folder | Step | Purpose |
|--------|------|---------|
| `research/` | 1 | Landscape analysis, competitor research, open-source evaluation, user interviews. Use `research/brainstorming/` for numbered spike docs (`XXXX-<title>.md`). |
| `vvb/` | 2 | Vision statement, Value Transformation KPIs (Efficiency/Effectiveness/Tech Debt/Risk), Business Objectives by persona |
| `use-case-activity-diagrams/` | 3 | Use case activity diagrams (Mermaid preferred) |
| `current-state/` | -- | Documents the **as-is** system state before re-architecture; pain points, boundaries, components |
| `volatility-decomposition/` | 4a | Requirement gathering, volatility axes analysis, component volatility mapping |
| `system-architecture/` | 4b | Architecture diagrams and narratives; `subsystems/` for per-subsystem docs |
| `ui-design/` | 4c | Figma references, mockup screenshots, UI phase review notes (optional) |
| `pseudocode/` | 4d | Algorithm sketches, code stubs in target language |
| `definitions/terms/` | 4e | One-file-per-term glossary with an `index.md` linking all terms alphabetically |
| `worklog/` | any | Transient agent working documents: brainstorming, designs, impl trackers, verifications (see [Worklog](#worklog)) |
| `assets/` | any | Screenshots, exported images, and other binary files referenced by docs |

### Assets

The `assets/` folder holds **binary and non-markdown artifacts** referenced from designflow documents: screenshots, exported PNGs from Figma, external diagrams, logos, etc.

**Naming convention:** `<step-or-topic>-<descriptive-name>.<ext>` (e.g. `use-case-project-creation-flow.png`, `ui-design-dashboard-mockup.png`).

Reference assets from markdown with relative paths: `![Description](../assets/filename.png)`.

### Diagrams Standard -- Mermaid

**Use Mermaid for all visual diagrams authored in the designflow.** Mermaid diagrams are embedded directly in markdown as fenced code blocks, making them versionable, diffable, and renderable in GitHub, Confluence, and most markdown tools.

Preferred Mermaid diagram types by step:

| Step | Diagram Type | Mermaid Syntax |
|------|-------------|----------------|
| Use Case Activity Diagrams (3) | Activity / flowchart | `flowchart TD` or `flowchart LR` |
| Volatility Decomposition (4a) | Component / class | `classDiagram` or `graph TD` |
| System Architecture (4b) | C4-style / flowchart | `flowchart TD` with subgraphs |
| Sequence flows | Sequence diagram | `sequenceDiagram` |
| State machines | State diagram | `stateDiagram-v2` |

When a diagram is **not expressible in Mermaid** (e.g. Figma mockups, complex Draw.io exports), export as PNG and place in `assets/`.

### Files Not Folders

Three files live at the DesignFlow root:

- **`index.md`** -- Landing page with a per-step progress tracker. This is the first file anyone reads.
- **`designflow-guide.md`** -- The DesignFlow process overview (copy from template).
- **`project-detail.md`** -- Project metadata: designer(s), contributor(s), sponsor(s), dates, status.

### Step States (index.md progress tracker)

Each step in the `index.md` progress table uses one of these states:

| State | Meaning |
|-------|---------|
| `Not Started` | No work begun |
| `In Progress` | Actively being worked on |
| `In Review` | Draft complete, awaiting team feedback or sign-off |
| `Completed` | Signed off and finalized |
| `Skipped` | Intentionally not applicable for this designflow |

## Seeding a New DesignFlow

When the user asks to create or seed a new DesignFlow:

1. **Ask for the designflow name** if not provided (lowercase-hyphens, e.g. `forecast-agent`, `data-pipeline`).
2. **Ask for the target location** -- default is `designflows/<name>/` in the `design-docs` repo, but the user may specify another repo or path.
3. **Create the directory structure** using the template below.
4. **Copy template files** from this skill's `templates/` directory, substituting the designflow name where indicated.
5. **Do NOT create empty files** -- only create the root files (`index.md`, `designflow-guide.md`, `project-detail.md`) and the VVB and definitions templates.
6. **Add `.gitkeep`** to every empty directory so the folder structure is preserved in git.

### Seeding Script

Run from the target repository root (bash / Git Bash on Windows):

```bash
DESIGNFLOW_NAME="<name>"
BASE="designflows/${DESIGNFLOW_NAME}"

mkdir -p "${BASE}"/{assets,vvb,use-case-activity-diagrams,current-state}
mkdir -p "${BASE}"/research/brainstorming
mkdir -p "${BASE}"/volatility-decomposition
mkdir -p "${BASE}"/system-architecture/subsystems
mkdir -p "${BASE}"/{ui-design,pseudocode}
mkdir -p "${BASE}"/definitions/terms
mkdir -p "${BASE}"/worklog

# Add .gitkeep to directories that won't contain seeded files
for dir in assets current-state use-case-activity-diagrams volatility-decomposition \
           ui-design pseudocode research/brainstorming \
           system-architecture/subsystems worklog; do
  touch "${BASE}/${dir}/.gitkeep"
done
```

After creating directories, copy the template files from this skill into the DesignFlow:

| Template Source (relative to this skill) | Destination |
|---|---|
| `templates/index.md` | `<base>/index.md` |
| `templates/designflow-guide.md` | `<base>/designflow-guide.md` |
| `templates/project-detail.md` | `<base>/project-detail.md` |
| `templates/vvb.md` | `<base>/vvb/vision-value-business-objectives.md` |
| `templates/definitions-index.md` | `<base>/definitions/terms/index.md` |

The `templates/term.md` file is **not** copied during seeding -- it is the template used when adding a new term to an existing designflow.

Replace `{{DESIGNFLOW_NAME}}` placeholders in copied files with the actual designflow name. Set `{{TIMESTAMP_UTC}}` to the current UTC timestamp in `YYYY-MM-DDTHH:MMZ` format.

## The DesignFlow Process (Summary)

| Step | Name | Key Question |
|------|------|-------------|
| 1 | **Research** | How have others solved this? What's in the ecosystem? |
| 2 | **VVB** | What's the vision? What KPIs matter? Who are the personas? |
| 3 | **Use Case Activity Diagrams** | What are the user flows and atomic actions? |
| 4 | **Iterative Design** | Do the VD, architecture, UI, and pseudocode all agree? |
| 5 | **Sign-Off** | Does the team approve each step? |
| 6 | **Jira & Planning** | What are the tasks and release plan? |

For the full process guide with detailed instructions per step, see [templates/designflow-guide.md](templates/designflow-guide.md).

## Best Practices

- **Document all research.** Others will touch this system. Write it down.
- **Don't fear redoing designs.** Better to scrap now than after implementation starts.
- **Seek feedback early and often.** Even async sharing of WIP docs is valuable.
- **First-timers:** Connect daily with a DesignFlow-experienced team member.
- **Iterate Step 4.** The iterative steps (VD, architecture, UI, pseudocode) should converge -- they all need to tell the same story.
- **Use the `core-al-socratic-partner` skill for brainstorming.** When exploring ideas in `research/brainstorming/`, invoke the Socratic Partner to rigorously challenge assumptions, apply volatility-based decomposition, and benchmark against world-class solutions. This is highly recommended for Step 1 research and any brainstorming throughout the designflow.
- **Use the `core-designflow-juval-lowy-critic` skill for design reviews.** Point the Lowy Critic at any designflow artifact (VVB, use case activity diagrams, volatility decomposition, system architecture) to get an opinionated review grounded in *Righting Software* principles. The critic writes findings to the designflow's `worklog/` as a verification article.

## Worklog

The `worklog/` directory holds **transient agent working documents** within a designflow -- brainstorming, iterative design, implementation plans, skeptic reviews, and verification findings. It is working material, not published design artifacts.

### Structure

Each work session gets a timestamped topic folder:

```
worklog/
└── {YYYY-MM-DD}-{topic}/
    ├── index.md                              # Session summary and artifact index
    ├── brainstorming/
    │   └── XXXX-{descriptive-title}.md       # Numbered research notes
    ├── designs/
    │   ├── XXXX-design-{descriptive-title}.md  # Design document
    │   └── XXXX-impl-{descriptive-title}.md    # Implementation tracker
    └── verifications/
        └── XXXX-verification-{descriptive-title}/
            ├── index.md                      # Master findings index
            └── XX-{specialty}.md             # Individual specialty articles
```

### Conventions

All naming, numbering, templates, and conventions follow the **`core-al-agents-worklog`** skill. That skill is the single source of truth for worklog file naming, sequencing, and templates. Key points:

- **Topic folders:** `{YYYY-MM-DD}-{topic}` using lowercase hyphens
- **Brainstorming:** `XXXX-{descriptive-title}.md` -- four-digit prefix, sequential
- **Design/impl pairs:** `XXXX-design-{title}.md` paired with `XXXX-impl-{title}.md` -- same number, matching titles
- **Verifications:** `XXXX-verification-{title}/` containing `index.md` and `XX-{specialty}.md` articles
- Not every subdirectory is required -- create only what the session needs

### Worklog vs. DesignFlow Steps

| Dimension | DesignFlow step folders | `worklog/` |
|-----------|------------------------|------------|
| Audience | Team, reviewers, stakeholders | Agent and developer working memory |
| Lifecycle | Curated, survives sign-off | Ephemeral, session-scoped |
| Quality bar | Publication-ready | Good-enough for context transfer |

Findings from `worklog/` that have lasting value should be **promoted**: research insights move into `research/`, design decisions become content in step folders, validated patterns become architecture narratives.

### Cross-Referencing Rules

- **DesignFlow step folders MUST NOT link to worklog.** Files in `research/`, `vvb/`, `system-architecture/`, etc. must never reference worklog content -- it is ephemeral and may be pruned.
- **Worklog MAY link to step folders.** Worklog documents can freely reference designflow step content.

## Definitions / Terms Pattern

The `definitions/terms/` folder uses a **one-file-per-term** pattern:

- **`index.md`** -- Alphabetized master index with summary tables (A-D, E-K, L-O, P-S, T-Z). Each row links to the term's dedicated file.
- **`<term-name>.md`** -- One file per term, named with lowercase-hyphens matching the term.

### Term File Structure

Each term file follows this structure (see `templates/term.md` for the full template):

```markdown
# Term Name

**Status:** Draft | Official
**Created:** YYYY-MM-DDTHH:MMZ
**Changelog:**
- YYYY-MM-DDTHH:MMZ: Initial draft

---

Brief definition of the term (1-3 sentences).

## Additional Information

- Bullet points with deeper context, constraints, relationships.

## Examples

- Concrete usage examples.

## Related Terms

- [Other Term](other-term.md) -- brief explanation of relationship
```

When adding a new term: create the term file from `templates/term.md`, then add a row to the appropriate alphabetical section in `index.md`.

## Templates

The `templates/` directory contains ready-to-copy template files:

| File | Purpose |
|------|---------|
| [index.md](templates/index.md) | Landing page with per-step progress tracker and quick links |
| [designflow-guide.md](templates/designflow-guide.md) | Full DesignFlow process guide with all 6 steps |
| [project-detail.md](templates/project-detail.md) | Project metadata table (designers, dates, status) |
| [vvb.md](templates/vvb.md) | Vision, Value Transformation & Business Objectives with KPI tables |
| [definitions-index.md](templates/definitions-index.md) | Alphabetized glossary index (one-file-per-term pattern) |
| [term.md](templates/term.md) | Individual term definition template (used when adding terms) |
