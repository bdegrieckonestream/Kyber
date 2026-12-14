# Ben's personal layer (parked)

Personal Kyber content lives outside the plugin and outside team layers, in `~/.kyber/`. This folder parks what was in the base plugin so it can be copied there.

| Path here | Copy to | What it is |
| --- | --- | --- |
| `extensions/kyber/SKILL.md` | `~/.kyber/extensions/kyber/SKILL.md` | Branch names: `bdegrieck/{TICKET}_{slug}` locally, `cursor/{TICKET}_{slug}` in the cloud. Was `extensions/bdegrieck/kyber` |

A matching `~/.kyber/config.json` that also wires `os-test-ui` (personal for now) into the `ui-proof` slot:

```json
{
  "schemaVersion": 1,
  "handle": "bdegrieck",
  "slots": {
    "ui-proof": {
      "skill": "~/repos/ben-datasense-workflows/.cursor/skills/os-test-ui/SKILL.md",
      "when": "the diff changes OneStream UI (Synapse screens)"
    }
  }
}
```

Adjust the `skill` path to where `os-test-ui` lives on the machine. The branch rule could also move into the `branch-naming` slot (`"branch-naming": {"rule": "..."}`) instead of the extension; either works.
