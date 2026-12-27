# Finding what belongs in the drawing

Two starting points: a real codebase, or a description or idea. Both end in the same list: services, connectors, containers, and open questions.

## From a codebase

The source is the authority. A README, a folder name or a dependency in a manifest tells you where to look, not what is true.

### 1. Fix the question and the slice

Restate what the drawing must answer. Then choose the smallest part of the repository that answers it. "How does checkout work" needs the checkout path, not the admin tool that shares the repo. For a monorepo, name which apps or packages you are drawing and which you are leaving out.

### 2. Find what actually runs

Look for runtime units before reading logic. In rough order of reliability:

- **Deployment and infrastructure:** Terraform, Bicep, CloudFormation, Pulumi, Helm charts, Kubernetes manifests, `docker-compose`, serverless configs, CI/CD deploy steps. These name the real services, stores, networks and identities.
- **Entry points:** `main` functions, server bootstraps, route registrations, queue or event handlers, scheduled jobs, CLI commands.
- **Configuration:** environment variable names and connection settings show which external systems exist. Names like `SERVICEBUS_CONNECTION`, `REDIS_URL` or `OPENAI_ENDPOINT` are leads to confirm, not facts.
- **Manifests:** package files and lockfiles tell you which SDKs are present. Presence is the weakest evidence.

Each candidate becomes a box only when you find it deployed or started.

### 3. Trace the path, from call sites

Starting at the entry point for the question, follow the calls until each one reaches its real input, output or side effect. For every connector you intend to draw, you should be able to point at the line where it happens:

- **Who calls whom:** the HTTP client call, the SDK call, the message publish, the handler registration.
- **Who reads and writes which store:** find the actual query or write. "The orders module owns orders" does not prove that module talks to the database; a repository class with a `save` that issues the query does.
- **Direction and style:** request/response, publish/subscribe, scheduled pull. This decides the arrow direction, the label and whether the line is dashed.

Keep a short evidence list while you read: `service or connector → path:line`. You will not put it in the drawing, but you use it to separate fact from guess, and to answer "where did you get that" afterwards.

Three traps:

- **Configured is not used.** A client that is constructed but never called on the normal path is an optional capability. Leave it out, or draw it dashed with a note.
- **An interface is not a service.** An injected adapter, a local stub and a managed cloud service are three different claims. Draw the one the deployment actually wires up; if you cannot tell, say so on a note.
- **A name is not a behaviour.** A folder called `events` does not mean there is an event bus.

### 4. Find the boundaries

From infrastructure and configuration: which subscription or account, which network or cluster, which services are public and which are private, where identity is checked. A boundary in the drawing should correspond to something that is enforced. If the repository has no infrastructure code, do not invent a network layout; use sections for logical areas instead and note that deployment is unknown.

### 5. Choose the level

Now reduce. The reader wants to see the system, not the code.

- One box per deployable unit, managed service, data store, external system or kind of user.
- Merge things that play the same role and connect the same way (three workers consuming the same queue are one box with a label like "Workers (3)").
- Leave out libraries, internal modules, build tooling and test infrastructure unless the question is about them.
- Keep the main path and the branches that change behaviour (auth, a cache, an async hand-off, a fallback). Drop logging and metrics calls unless observability is the question; one "Observability" box fed by a dashed connector is usually enough.
- If you end up above about 15 services, split by question (for example "request path" and "data pipeline") and make two drawings.

### 6. Name what you do not know

Anything you could not confirm stays visible as a sticky note beside the thing it affects: "Queue type unknown: only an interface in src/bus.ts", "Assumed private endpoint; no network config in repo". Resolve a doubt by reading one more file when that is cheap; otherwise keep the note. A drawing with three honest notes is better than one that looks complete and is wrong.

### 7. Know when to stop

Stop reading when every service and connector you plan to draw has a line of evidence or a note, and the remaining unknowns would not change the picture. There is no target number of files to read.

## From a description or an idea

There is no source to check, so the risk moves from inventing facts to hiding decisions.

### 1. Pull out the parts

Read the description once for each of these and write down what you find:

- **Who or what starts it:** users, client apps, partner systems, schedules, devices.
- **How it gets in:** edge, gateway, API, ingestion.
- **What does the work:** services, functions, agents, pipelines.
- **What it remembers:** databases, caches, queues, files, indexes.
- **What it depends on outside itself:** identity, third-party APIs, existing systems.
- **What goes across everything:** secrets, monitoring, deployment.
- **Where the lines are:** environments, networks, trust zones, teams.

### 2. Fill gaps on purpose

An idea always leaves holes: no data store named, no identity, no way in. Fill each with the most conventional choice for the stated platform, and record every such choice as a note ("Assumed Entra ID for sign-in"). If one missing decision would change the shape of the whole drawing (for example synchronous versus event-driven, or one region versus two), ask that single question first; otherwise draw and note.

### 3. Keep the idea's own words

Label boxes with the person's names for things ("Orders API", "Pricing engine") and put the technology underneath through the component type. The drawing should read as their system, not as a vendor reference architecture.

### 4. Options are separate drawings

When the person is choosing between approaches, make one drawing per option with the same layout and names wherever they agree, so the difference is what the eye lands on. Name the files so they sort together ("Checkout A - synchronous", "Checkout B - queued").

## Turning the list into components

- Find the exact component name in [components.md](components.md). Search terms in that file help you match ("k8s" is AKS, "queue" is Service Bus or Queue).
- Prefer a specific managed service when the source or the description names one; prefer the generic entry (Database, Queue, API, Microservice) when it does not. Do not upgrade "a database" to a particular product.
- For something with no fitting component (a mainframe, a partner's system, a custom appliance), leave `type` out and choose an `icon` and a `tint`.
- AI systems: draw the model, the gateway in front of it, the orchestrator or agent, its tools (MCP servers, functions), its memory and its knowledge sources as separate boxes only when they are separately deployed or separately governed. Otherwise one "AI Agent" box is the honest level.

## Before you build: a quick check

- Can you say in one sentence what the drawing answers?
- Does every connector have a direction you can justify and a label that says how?
- Is every assumption on a note?
- Would the person recognise their own names on the boxes?
