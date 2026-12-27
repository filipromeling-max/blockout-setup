# The drawing file format

Read this when you edit an existing drawing by hand. For a new drawing, use the build spec instead; it writes this format for you.

A drawing is a file named `<name>.blockout.json`:

```json
{
  "app": "blockout",
  "version": 1,
  "doc": {
    "title": "Order platform",
    "nodes":  [ { "id": "n1", "x": 0, "y": 0, "type": "Front Door", "label": "Front Door" } ],
    "edges":  [ { "id": "e1", "a": "n1", "b": "n2", "label": "HTTPS" } ],
    "groups": [ { "id": "g1", "x": -24, "y": -32, "w": 408, "h": 128, "label": "vnet-prod" } ],
    "story":  [ { "id": "sc1", "title": "A customer arrives", "text": "Requests enter through Front Door.", "ids": ["n1", "g1"] } ]
  }
}
```

Coordinates are pixels; `x`,`y` is the top-left corner; y grows downward. The app shows the file name as the drawing's name.

## nodes

| Field | Required | Meaning |
| --- | --- | --- |
| `id` | yes | Unique in the file. |
| `x`, `y` | yes | Top-left corner. |
| `w`, `h` | no | Size. Default 152 × 72. |
| `type` | no | Exact component name from [components.md](components.md). Without it the node is a plain box. |
| `label` | yes | Text on the box. When it differs from `type`, the type shows as a caption. |
| `icon`, `tint` | no | Override the icon and colour. Use them for plain boxes. |
| `link` | no | Id of another diagram in the same project. In the web app the shape gets a ↗ marker that opens it (drill down). Sections and boundaries can have one too. Only set it to an id you got from the app or the MCP server. |
| `kind` | no | `"note"` makes it a sticky note: `label` is free text with `\n` for line breaks, usual size 176 × 120. |
| `color` | no | Notes: yellow, lime, pink, blue, green, white. Headlines: muted, compute, network, data, integration, security, ai (ink when absent). |
| `kind` `"headline"` | no | Free text with no box: `label` is the text, `size` 20, 30 or 44 (default 30), `w` the wrap width (usual 360), `h` about `lines × size × 1.16 + 8`. Used for titles and captions. |
| `kind` `"doc"` | no | Expandable Markdown document on the board: `label` is the title, `body` is Markdown text (with optional `[[wikilinks]]`, `![[Diagram]]` embeds, and `#tags`), `docKind` is `"note"`, `"adr"`, `"runbook"`, or `"spec"`. Default size 220 × 108. |
| `tags` | no | On a sticky note (`kind` `"note"`) or a document (`kind` `"doc"`): a list of tags shown as pills, lower case without `#`, e.g. `["security", "egress"]`. `#tags` written in the text also count. Reuse the project's existing tags rather than near-duplicates. |

## edges

| Field | Required | Meaning |
| --- | --- | --- |
| `id` | yes | Unique in the file. |
| `a`, `b` | yes | Ids of the two ends, each a node or a group. The arrow points from `a` to `b`. |
| `label` | no | Short text on the connector. |
| `dir` | no | `"both"` for arrows at both ends, `"none"` for no arrow. |
| `line` | no | `"dashed"` or `"dotted"`. Solid when absent. |
| `color` | no | compute, data, integration, security, network, ai. |

Connectors have no path in the file. The app routes them. Two boxes may have several connectors between them, in the same direction or both, each with its own id and label (for example one per protocol); the app draws them side by side.

## groups

| Field | Required | Meaning |
| --- | --- | --- |
| `id` | yes | Unique in the file. |
| `x`, `y`, `w`, `h` | yes | The rectangle. |
| `label` | yes | Name. May be empty. |
| `kind` | no | `"section"` for a filled, titled section. Absent means a dashed boundary. |
| `color` | no | Sections only: generic, compute, data, integration, network, ai, security. |

Containment is by position: a node belongs to a group when it sits inside the rectangle. There is no member list in the file.

## story (optional)

| Field | Required | Meaning |
| --- | --- | --- |
| `id` | yes | Unique among scenes. |
| `title` | no | Short heading shown in the scene box. |
| `text` | no | Plain text, `\n` for a new paragraph. Shown when the scene is open. |
| `ids` | yes | Ids of nodes, groups or connectors the scene is about. Connectors between listed parts are included automatically; a listed group brings its contents. |

Scenes play in array order when the drawing is presented. When you edit a drawing that has a story, keep scene ids, and when you delete or rename a part, fix or remove it in the scenes that list it (`validate` reports ids that no longer exist).

## plan (optional)

Initiatives built from parts of the drawing, shown in plan mode and on the roadmap.

```json
"plan": {
  "headline": "Orders go live in Q1",
  "lanes": [ { "id": "l1", "name": "Platform", "color": "compute" } ],
  "initiatives": [ { "id": "in1", "title": "Orders service on AKS", "lane": "l1", "owner": "Orders team", "status": "risk",
                     "start": "2026-11-16", "end": "2027-01-29", "outcome": "Orders API runs on AKS",
                     "objectives": [ { "text": "Load test at 3x peak", "done": false } ],
                     "milestones": [ { "text": "Cut-over", "date": "2027-01-25", "done": false } ],
                     "needs": [ "Two more nodes approved by finance" ], "deps": [ "in0" ], "ids": [ "n5", "n8" ], "update": "", "hill": 36 } ],
  "weeks": []
}
```

| Field | Meaning |
| --- | --- |
| `headline` | The one sentence for the readout. |
| `lanes` | Rows of the roadmap: `id`, `name`, `color` (generic, compute, data, integration, network, ai, security, ops). |
| `initiatives[].status` | none, on, risk, blocked, done. |
| `start`, `end`, milestone `date` | Dates as `yyyy-mm-dd`. |
| `deps` | Initiative ids this one waits on. A dependency that ends after this one starts is shown as a conflict. |
| `hill` | Optional. Where the initiative stands on the hill chart: 0 to 100, uphill (below 50) is figuring it out, downhill is making it happen. Leave it out when no one has placed it; the team usually sets it themselves in the check-in. |
| `ids` | Parts of the drawing (node, group or connector ids) the initiative is about. |
| `upd` | Written by the app: the week an initiative was last checked in (`2026-W47`). Leave it alone. |
| `weeks` | Saved check-ins, written by the app: `{ "week": "2026-W47", "saved": date, "items": { id: { "status", "update", "hill" } } }` (`hill` only when the initiative was on the hill). Leave them alone. |

When you edit a drawing with a plan, keep initiative ids, and when you delete or rename a part, fix the initiatives that list it (`validate` reports ids that no longer exist).

## Placing things by hand

- Services sit on a pitch of 208 px across (152 wide + 56 gap) and 120 px down (72 tall + 48 gap). Put a new service at an existing column x and row y where you can.
- A boundary encloses its contents with 24 px on the sides and bottom and 32 px on top. A section uses 24 px all round, and its title is drawn about 26 px above its top edge, so leave that much room above it.
- When you add a service inside a group and there is no free cell, grow the group's `w` or `h` by one pitch and shift whatever is to the right or below by the same amount.
- Never change an existing `id`. Never move, resize or relabel something the request did not mention.

## Checking

```bash
python3 <skill-folder>/scripts/blockout.py validate "<file>"
```

It reports invalid structure, duplicate ids, connectors that point at nothing, unknown component names (with the closest real name), overlapping services, and services that sit across a container's edge.
