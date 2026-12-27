# Patterns for good architecture drawings

Most architecture questions fit one of a few shapes. Pick the closest, keep its column order and containers, and replace the parts with the real ones. Every skeleton below is a complete spec that builds as it is; they leave out `col` and `row`, so the automatic layout places them.

What makes a drawing good, whatever the shape:

- **It answers one question**, written as its headline.
- **The eye has a path**: one row from left to right carries the main flow; branches go above or below it.
- **Every connector says how**, and dashed lines mean "later" or "maybe" (asynchronous, optional, out of band).
- **Containers mean something**: a boundary is enforced, a section is a way of thinking. At most two levels deep.
- **Doubt is visible**: assumptions on pink notes, open questions on yellow ones, each next to what it is about.
- **It fits on a screen**: 6 to 15 services, at most about 7 columns.

## 1. Request path (web or API application)

Answers "what happens when someone uses it". Columns: who → edge → application → data, with integrations last.

```json
{
  "title": "Request path",
  "nodes": [
    { "id": "h", "headline": "What happens when a customer places an order", "w": 600 },
    { "id": "user", "type": "User", "label": "Customers" },
    { "id": "cdn", "type": "Front Door", "label": "Edge" },
    { "id": "web", "type": "Static Web App", "label": "Shop front end" },
    { "id": "api", "type": "App Service", "label": "Orders API" },
    { "id": "db", "type": "SQL Database", "label": "Orders DB" },
    { "id": "cache", "type": "Redis Cache", "label": "Session cache" },
    { "id": "pay", "label": "Payment provider", "icon": "globe", "tint": "generic" },
    { "id": "idp", "type": "Entra ID", "label": "Sign-in" },
    { "id": "n1", "note": "Assumed: payment provider called synchronously", "color": "pink", "near": "pay" }
  ],
  "groups": [ { "id": "app", "label": "Production subscription", "members": ["web", "api", "db", "cache"] } ],
  "edges": [
    ["user", "cdn", "HTTPS"], ["cdn", "web"], ["web", "api", "REST"],
    ["api", "db", "reads, writes"], ["api", "cache", "reads"], ["api", "pay", "charges"],
    { "a": "web", "b": "idp", "label": "OIDC", "line": "dashed" }
  ]
}
```

## 2. Event-driven processing

Answers "what happens after the request returns". The broker sits in the middle of the main row; producers left, consumers right, each consumer's own store beyond it. Every asynchronous hop is dashed.

```json
{
  "title": "Event-driven",
  "nodes": [
    { "id": "h", "headline": "How an accepted order is fulfilled", "w": 520 },
    { "id": "api", "type": "Container Apps", "label": "Orders API" },
    { "id": "bus", "type": "Service Bus", "label": "order-events" },
    { "id": "stock", "type": "Function App", "label": "Stock reservation" },
    { "id": "mail", "type": "Function App", "label": "Confirmation mail" },
    { "id": "ship", "type": "Logic App", "label": "Shipping" },
    { "id": "sdb", "type": "Cosmos DB", "label": "Stock" },
    { "id": "wms", "label": "Warehouse system", "icon": "building", "tint": "generic" },
    { "id": "dlq", "note": "Dead-letter handling not found in repo", "near": "bus" }
  ],
  "groups": [ { "id": "c", "label": "Consumers", "kind": "section", "color": "integration", "members": ["stock", "mail", "ship"] } ],
  "edges": [
    { "a": "api", "b": "bus", "label": "publishes", "line": "dashed" },
    { "a": "bus", "b": "stock", "label": "OrderAccepted", "line": "dashed" },
    { "a": "bus", "b": "mail", "label": "OrderAccepted", "line": "dashed" },
    { "a": "bus", "b": "ship", "label": "StockReserved", "line": "dashed" },
    ["stock", "sdb", "updates"], ["ship", "wms", "REST"]
  ]
}
```

## 3. Data pipeline

Answers "where does the data come from and where does it end up". Sections in stage order: sources → ingest → store and transform → serve → consumers. Use one section per stage, not a boundary.

```json
{
  "title": "Data pipeline",
  "nodes": [
    { "id": "h", "headline": "From operational systems to the sales dashboard", "w": 600 },
    { "id": "erp", "label": "ERP", "icon": "building", "tint": "generic" },
    { "id": "crm", "label": "CRM", "icon": "globe", "tint": "generic" },
    { "id": "adf", "type": "Data Factory", "label": "Nightly ingest" },
    { "id": "lake", "type": "Data Lake", "label": "Raw and curated" },
    { "id": "dbx", "type": "Databricks", "label": "Transform" },
    { "id": "wh", "type": "Synapse", "label": "Sales model" },
    { "id": "bi", "type": "Power BI", "label": "Sales dashboard" },
    { "id": "users", "type": "User", "label": "Sales managers" }
  ],
  "groups": [
    { "id": "src", "label": "Sources", "kind": "section", "color": "generic", "members": ["erp", "crm"] },
    { "id": "plat", "label": "Data platform", "kind": "section", "color": "data", "members": ["adf", "lake", "dbx", "wh"] }
  ],
  "edges": [
    ["erp", "adf", "extracts"], ["crm", "adf", "API"], ["adf", "lake", "lands"],
    ["lake", "dbx", "reads"], ["dbx", "wh", "loads"], ["wh", "bi", "DirectQuery"], ["users", "bi", "views"]
  ]
}
```

People who only look at something (`users → bi`) still get an arrow towards it: they start the interaction.

## 4. AI assistant (RAG and tools)

Answers "how does the assistant get its answer". Main row: user → app → orchestrator → model. Knowledge (search index, documents) below the orchestrator, tools above it. Draw the gateway, index and tools as separate boxes only when they are separately deployed; otherwise one AI Agent box is the honest level.

```json
{
  "title": "AI assistant",
  "nodes": [
    { "id": "h", "headline": "How the support assistant answers a question", "w": 600 },
    { "id": "user", "type": "User", "label": "Support agent" },
    { "id": "app", "type": "App Service", "label": "Assistant UI" },
    { "id": "orch", "type": "AI Agent", "label": "Orchestrator" },
    { "id": "gw", "type": "API Management", "label": "AI gateway" },
    { "id": "llm", "type": "Azure OpenAI", "label": "Chat model" },
    { "id": "search", "type": "AI Search", "label": "Knowledge index" },
    { "id": "docs", "type": "Storage Account", "label": "Manuals (PDF)" },
    { "id": "tool", "type": "MCP Server", "label": "Ticket tools" },
    { "id": "n1", "note": "Index refresh schedule unknown", "near": "search" }
  ],
  "groups": [ { "id": "ai", "label": "AI platform", "kind": "section", "color": "ai", "members": ["orch", "gw", "llm", "search", "docs", "tool"] } ],
  "edges": [
    ["user", "app", "asks"], ["app", "orch", "chat API"], ["orch", "gw", "prompts"], ["gw", "llm", "completions"],
    ["orch", "search", "retrieves"], { "a": "docs", "b": "search", "label": "indexed", "line": "dashed" }, ["orch", "tool", "calls"]
  ]
}
```

## 5. Landing zone or network view

Answers "where does everything live and what can reach what". Boundaries carry the real names (subscription, VNet, subnet) and nest at most two deep: subscription → network or subnet. A hub on the left, spokes to the right, on-premises at the far left.

```json
{
  "title": "Landing zone",
  "nodes": [
    { "id": "h", "headline": "Hub and spoke network for the orders workload", "w": 560 },
    { "id": "onprem", "label": "Head office", "icon": "building", "tint": "generic" },
    { "id": "gw", "type": "VPN Gateway" },
    { "id": "fw", "type": "Firewall", "label": "Hub firewall" },
    { "id": "aks", "type": "AKS", "label": "Orders cluster" },
    { "id": "pe", "type": "Private Endpoint", "label": "SQL private endpoint" },
    { "id": "sql", "type": "SQL Database", "label": "Orders DB" },
    { "id": "kv", "type": "Key Vault" },
    { "id": "log", "type": "Log Analytics", "label": "Central logs" }
  ],
  "groups": [
    { "id": "hub", "label": "vnet-hub (sub-connectivity)", "members": ["gw", "fw"] },
    { "id": "spoke", "label": "vnet-orders (sub-orders-prod)", "members": ["aks", "pe"] },
    { "id": "shared", "label": "Shared services", "kind": "section", "color": "security", "members": ["kv", "log"] }
  ],
  "edges": [
    ["onprem", "gw", "IPsec"], ["gw", "fw"], ["fw", "aks", "peering"], ["aks", "pe", "TDS"], ["pe", "sql"]
  ]
}
```

## 6. Options or before and after

Answers "what changes" or "which way should we go". One drawing per option, built from the same spec with the same ids, labels and order wherever they agree, so the layout stays put and the difference is what the eye lands on. Name the files so they sort together ("Checkout A - synchronous", "Checkout B - queued"). Put the trade-off on a note in each, and use `color` on a connector or a lime note to point at what is new.

## Checklist for the picture

Look at the preview and answer these before handing over:

1. Can you read the headline and know what question the drawing answers?
2. Does the main flow run along one row, left to right, without a jog?
3. Is every box in the container it belongs to, and no box in one it does not?
4. Does any connector cross another, or run behind a box? (The `layout:` lines list them.)
5. Is every connector label short and useful? Is each dashed line truly asynchronous or optional?
6. Are the notes next to what they question?
7. Would the person recognise their own names on the boxes?
