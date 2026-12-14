# Synapse UI standards for rollovers

From the user's review of the first Locations build (run 01, 2026-10-14). Stage 5 maps to these, Stage 6 builds them, Stage 7 checks them. Paths are in the Synapse repo unless they say otherwise.

## Precedence

**Mock < this standard < an explicit user decision.** Where the mock's styling conflicts with a rule here (for example, a light-blue selected row), the rule wins. Record each conflict in `run/decisions.md` as a logged decision: the mock element, the rule, and what was built. It changes presentation, not a result, so it is not an ask. A user decision that overrides a rule is quoted there too.

This precedence covers how a control looks, never what it accepts. A field's accepted values belong to legacy and the backend contract, not to the mock's styling or sample data ([Stage 4](stages/stage-4-reconciliation.md) step 9).

## Tables (interim, until onestack ships table styling)

onestack has no table component or table styling yet (`@onestack/ui` 1.0.2). Until it does, every data grid follows this. When onestack ships table styling, it replaces this section.

- **Library:** TanStack Table (`@tanstack/react-table`). It is not on Synapse `dev` (`d72da09`, 2026-10-09); the Assign branches add `^9.2.6`. List it at G5 as a new dependency with an ownership note (`dependency-ownership.md`) unless the rollover branch's base already has it.
- **Header:** black background, white text: `<thead className="... bg-black text-white">`. Worked example: `src/features/forecast-assign/components/targets-grid/targets-grid.tsx` line 102 on branch `bdegrieck/XF-18158-rollover-forecast-events-page-to-synapse` (`8cdbe02`).
- **Filter icon on every filterable column.** Default: every column is filterable. Exceptions are the selection checkbox and actions columns; any other exception is a G5 decision with a reason. The header holds `ColumnFilterPopover`: a ghost icon button (`variant="ghost" size="icon-xs"`, `className="text-white hover:bg-white/20 hover:text-white"`) showing `IconFilter`, or `IconFilterFilled` while a filter is on (`@tabler/icons-react`). It has no visible text. Its only label is the `aria-label`: `Filter {column}`, or `Filter {column} ({n} selected)` while a filter is on.
  - **Where it is:** `src/features/forecast-assign/components/column-filter-popover.tsx` on branch `bdegrieck/XF-18158-rollover-forecast-events-page-to-synapse` (`8cdbe02`) and `bdegrieck/XF-17991_bulk-limit-partial-unassign` (`c39395e`). It is not on `dev`. Check `origin/dev` first; if it is absent, copy the file from that commit into the feature's `components/` and record the copy as a G5 decision. A header checkbox on the black header uses `HEADER_CHECKBOX_CLASS` from the same file.
  - It filters through the column's faceted values (`header.column.getFilterValue()` and `setFilterValue`, `targets-grid.tsx` lines 119 to 124).
- **Selected row:** light OneStream grey, `bg-accent`, with `aria-selected`; hover `hover:bg-accent/50` (`targets-grid.tsx` line 154). `--accent` is `var(--os-gray-100)`, `hsl(0, 0%, 93%)`: `node_modules/@onestack/theme/src/theme.css` line 22 and `src/palette.css` line 20 (`@onestack/theme` 1.0.0). Never `bg-primary-muted` or `--os-cobalt-10`, the light blue the onestack mock uses for its selected row (`SensibleAI Forecast v3 OneStack.dc.html` line 7828).
- **Legacy grid menus.** A legacy grid's header Filters and column menu are covered by the header filter popovers. They are a Transform, not a Loss Register loss.

## Toolbar actions

Add, Delete, and Edit are icon-only buttons: `Button variant="ghost" size="icon"` from `@onestack/ui/button` with tabler `IconPlus`, `IconTrash`, and `IconPencil`, an `aria-label` naming the action ("Add location"), and a `Tooltip` with the same text. The onestack mock draws them the same way with its own icon set (`os-icon` `IconPlusExpand`, `IconDelete`, `IconEdit`, `SensibleAI Forecast v3 OneStack.dc.html` lines 2935 to 2937); map each icon to tabler by meaning.

## Dead mock controls

A mock control with no defined behavior (a `dead` element, or a `stub-with-gap` whose result the mock neither draws nor states) is **removed**, not given invented behavior. This is the recommendation on every such G2 clarification entry, and delegated or unattended runs take it. The user may give the control a behavior at G2, quoted in the entry.

Example: the Locations mock's View Selected / View All toggle only swapped its own colours (CL-LOC-1, `stub-with-gap`). Stage 2 recommended a behavior for it, run 01 bypassed G2 and built that (D-16), and the user removed the toggle. Removing a mock control does not remove legacy behavior: Stage 4 still pairs any legacy view behind it, and dropping that is an ask.
