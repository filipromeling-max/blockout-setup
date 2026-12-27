# The build spec

You describe the drawing; `scripts/blockout.py build` turns it into pixels. You never write coordinates. By default you do not even choose grid cells: leave `col` and `row` out and the script places every node.

## Shape

```json
{
  "title": "Order platform",
  "nodes": [
    { "id": "title", "headline": "How a customer order reaches the ERP", "w": 560 },
    { "id": "user",  "type": "User",           "label": "Customers" },
    { "id": "edge",  "type": "Front Door" },
    { "id": "api",   "type": "AKS",            "label": "Orders API" },
    { "id": "bus",   "type": "Service Bus",    "label": "orders-events" },
    { "id": "work",  "type": "Function App",   "label": "Order processor" },
    { "id": "db",    "type": "SQL Database",   "label": "Orders DB" },
    { "id": "erp",   "label": "ERP (on-prem)", "icon": "building", "tint": "generic" },
    { "id": "kv",    "type": "Key Vault" },
    { "id": "q1",    "note": "Retry policy unknown:\nno config in repo", "color": "pink", "near": "bus" }
  ],
  "groups": [
    { "id": "vnet", "label": "vnet-orders-prod", "members": ["api", "bus", "work", "db"] },
    { "id": "az",   "label": "Azure", "kind": "section", "color": "compute", "members": ["edge", "vnet", "kv"] }
  ],
  "edges": [
    ["user", "edge", "HTTPS"],
    ["edge", "api"],
    ["api", "db", "reads, writes"],
    { "a": "api", "b": "bus", "label": "publishes", "line": "dashed" },
    { "a": "bus", "b": "work", "label": "triggers", "line": "dashed" },
    { "a": "work", "b": "erp", "label": "sync", "dir": "both" }
  ]
}
```

## Automatic layout (the default)

When no node has a `col` and `row` (or the spec says `"layout": "auto"`), `build`:

- puts each service in a column by following the connectors from where the flow starts (column 0) towards stores and downstream systems; a node with only outgoing connectors sits just left of what it calls;
- gives every boundary and section a block of cells that nothing else enters, nested blocks inside;
- puts services with no connectors beside the other members of their group, or, when the whole group is unconnected (shared services), in a row underneath the drawing;
- puts each note (or document) with `near` in a free cell next to that node, inside the same containers;
- puts headlines above the drawing at the left, in spec order;
- tries several arrangements and small moves, and keeps the one with the fewest crossings, connectors behind boxes, right-to-left arrows, long lines and bends.

What you control: the **direction of every connector** (caller → called, publisher → queue → consumer: this decides left and right), **group membership**, and the **order of nodes in the spec** (it breaks ties; list the main path first). A node may also carry just a `col`, to force its column.

`--pin` writes the chosen cells back into the spec. From then on the spec is in manual layout: move nodes by editing `col` and `row` and rebuild.

## Manual layout

Give every node a `col` and `row` (cells start at 0; one node per cell; unused numbers leave space). Use it to adjust a pinned layout, or when the person wants a particular arrangement. See "Layout patterns" below.

## Nodes

| Field | Meaning |
| --- | --- |
| `id` | Short, unique, stable. Used by groups and connectors. |
| `col`, `row` | Leave out for automatic layout. Otherwise the grid cell, starting at 0: columns run left to right, rows top to bottom, one node per cell, and every node needs both. |
| `near` | Automatic layout only, for a note or document: the id of the node it belongs beside. |
| `type` | Exact component name from [components.md](components.md). Leave out for a plain box. |
| `label` | The text on the box. Defaults to the type. When it differs from the type, the type shows underneath as a caption, so `"type": "AKS", "label": "Orders API"` reads as both. |
| `icon`, `tint` | For boxes without a type: one of the icons and tints listed at the end of components.md. |
| `link` | Optional. Id of another diagram in the same project, for drilling down (for example an "AKS" box linking to the cluster's own diagram). Copied to the file as is. |
| `note` | Makes the node a sticky note with this text (`\n` for a new line). Optional `color`: yellow, lime, pink, blue, green, white. |
| `headline` | Makes the node a headline: free text with no box, for a title or caption (`\n` for a new line). Optional `size` 20, 30 or 44 (default 30), optional `color` (muted, compute, network, data, integration, security, ai; ink when absent) and `w` (default 360; the height follows the text). Put one above the drawing for its title. |
| `w`, `h` | Only when a box must be larger than 152 × 72 (notes default to 176 × 120). The grid makes room. |

## Groups

A group lists its `members`: node ids and other group ids. The script draws the rectangle around them with padding, and nests groups inside groups.

- No `kind`: a dashed **boundary**, for something enforced (subscription, network, cluster, trust zone). Label it with the real name when you know it.
- `"kind": "section"`: a filled, titled **section**, for a logical area. `color`: generic, compute, data, integration, network, ai, security.
- In manual layout, a group's members should sit in neighbouring cells. If a group's rectangle would swallow a node that is not a member, move that node to another column or row.
- A node can be in one group chain only (a subnet inside a network inside a subscription is fine; two unrelated groups sharing a node is not).

## Edges

Short form `["from", "to", "label"]`, or an object with `a`, `b` and optional `label`, `dir` (`"both"`, `"none"`), `line` (`"dashed"`, `"dotted"`), `color` (compute, data, integration, security, network, ai).

- An end can be a group id: the connector attaches to the edge of that boundary or section. Use it for "everything in here talks to that".
- Solid is the main, synchronous path. Dashed is asynchronous, optional or out-of-band. Colour only when it separates two kinds of flow that would otherwise blur (for example data plane and control plane), and say what the colour means on a note.
- Connectors route themselves around boxes and keep to their own lanes. You cannot add bends; change the grid instead.

## Story (optional)

A story is the explanation shown when the drawing is presented. Add it when the drawing will be presented or explained to someone, or when the person asks for a walkthrough; leave it out for a plain diagram.

```json
"story": [
  { "title": "A customer arrives",
    "text": "Every request enters through Front Door. The firewall inspects it and API Management checks who is calling before anything reaches our services.",
    "members": ["user", "edge", "api"] }
]
```

- **members** lists the node ids and group ids the scene is about. Connectors between listed parts are lit automatically, a listed boundary or section brings its contents, and the frames around lit parts stay lit for context. Do not list connectors.
- **One scene per step of the flow**, in the order you would say it: 3 to 6 scenes, rarely more than 8. A part may appear in several scenes.
- **Title:** a short phrase for what happens ("The order is accepted"), not a label for the boxes.
- **Text:** one to three plain sentences, about 20 to 60 words. Say what happens and why it matters; name the services as the reader knows them. `\n` starts a new paragraph. No lists, no markdown.
- **Grounding:** the story may only claim what the drawing, the source or the person's description supports. Put doubts on a sticky note and, if it matters to the scene, mention it in the text ("Retry behaviour is not confirmed").
- The first scene should orient (who starts it and what they want); the last should say where it ends up or what is left open.

## Plan (optional)

Add a plan when the person asks for a delivery plan, a roadmap, initiatives or "what do we build first". It shows in plan mode and on the roadmap view. Leave it out otherwise.

```json
"plan": {
  "headline": "Orders go live on the new platform in Q1",
  "lanes": [ { "id": "platform", "name": "Platform", "color": "compute" }, { "id": "data", "name": "Data", "color": "data" } ],
  "initiatives": [
    { "id": "edge", "title": "Edge and API front door", "lane": "platform", "owner": "Platform team", "status": "on",
      "start": "2026-11-16", "end": "2027-01-15", "members": ["edge", "api"],
      "milestones": [ { "text": "WAF in prevention mode", "date": "2026-12-15" } ] },
    { "id": "orders", "title": "Orders service on AKS", "lane": "platform", "start": "2027-01-11", "end": "2027-03-31",
      "members": ["api", "db"], "deps": ["edge"], "needs": ["Two more AKS nodes"] }
  ]
}
```

- **members** lists node and group ids, as in a scene. An initiative is a piece of work that changes those parts.
- **3 to 8 initiatives**, each a deliverable outcome, not an activity ("Orders run on AKS", not "Kubernetes work").
- **Dates only when the source gives them.** Without dates leave `start` and `end` out, and say so on a note; never invent a schedule.
- `status`: none, on, risk, blocked, done. `deps`: initiative ids this one waits on. `objectives` (text list), `milestones` (`text`, `date`), `needs` (asks from other teams), `owner`, `outcome` are optional. `hill` (0 to 100: below 50 is still figuring it out, above is making it happen) is optional too; set it only when the source says where the work stands, otherwise the team places it on the **Hill** view.

## Layout patterns (manual layout)

These are what the automatic layout aims for, and what to do when you place nodes yourself.

**Flow left to right.** Put whoever starts the interaction in column 0 and stores or downstream systems in the last columns. Number the columns by hops from the start.

**Keep the main path on one row.** The eye follows a straight line. Put the happy path on the middle row, branches above and below it.

```
row 0                 Orders API      ·            Orders DB
row 1   Customers  Front Door   ·     Service Bus  ·            ERP
row 2                 Processor       (note)
```

**Stack what fans out.** When one service calls three, put the three in the next column on rows 0, 1 and 2, with the caller on row 1.

**Shared services go below.** Identity, secrets, monitoring and CI/CD sit on the bottom row, under what they serve, connected with dashed lines or left unconnected when the relationship is obvious. Do not let them cross the main path.

**Give containers their own cells.** Members of a group should form a block of cells (for example columns 2 to 4, rows 0 to 2) that no outsider sits in. Leave an empty column between two unrelated containers when their contents are dense.

**Notes sit beside what they question**, in an empty neighbouring cell, connected to it with a plain edge only when it is not obvious which box they mean.

**Fewer crossings beats shorter lines.** If two connectors cross, try swapping the rows of two nodes in the same column before anything else.

## Reading the output

`build` prints warnings, a text grid, `layout:` review lines and a count:

```
warning: Node "agent": "Agent" is not a component. Closest: AI Agent. It becomes a plain box; ...
       col 0        col 1        col 2        ...
row 0  ·            ·            Orders API
row 1  Customers    Front Door   ·
layout: 1 crossing connector pair(s): Orders API → Orders DB × Processor → ERP. Swap the rows ...
6 items, 5 connectors, 2 sections and boundaries.
wrote /Users/you/BLOCKOUT/Order platform.blockout.json
picture /tmp/blockout-preview/Order-platform.png
```

The `layout:` lines review the result as a reader would see it: crossing connectors, connectors that would run behind a box, arrows that point right to left, very long connectors, too many unlabelled connectors, many unconnected services, and a missing headline. `picture` appears with `--preview` (or `--preview path.png`); open it and look. `preview <drawing>` does the same for any existing drawing.

Treat every warning and review line as something to fix: a wrong component name, a label that is too long, two groups that overlap, or too many services. Then rebuild with `--force` (or `-o` for a different file).
