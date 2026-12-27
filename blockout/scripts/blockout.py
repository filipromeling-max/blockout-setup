#!/usr/bin/env python3
"""BLOCKOUT drawing helper. Python 3 standard library only.

  blockout.py build <spec.json> [-o out.blockout.json] [--preview] [--pin]
                                                         lay out a spec and write a drawing
  blockout.py preview <drawing.blockout.json> [-o x.png] draw a picture of a drawing, to look at it
  blockout.py validate <drawing.blockout.json>           check an existing drawing

`build` does the pixel work. Either leave `col` and `row` out on every node and it places them (layers
left to right along the connectors, containers kept together, notes beside what they question), or place
services on a grid yourself. It lists which services each boundary or section contains and computes
positions, sizes and container rectangles with padding, then reviews the layout (crossings, connectors
through boxes, right-to-left arrows). `--preview` also draws a PNG (or SVG) you can look at, without
the BLOCKOUT app; `--pin` writes the cells it chose back into the spec so you can adjust them by hand.
"""
import argparse, copy, difflib, json, os, re, shutil, subprocess, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
with open(os.path.join(HERE, "..", "references", "components.json"), encoding="utf-8") as f:
    COMP = json.load(f)
NAMES = COMP["names"]
LOWER = {n.lower(): n for n in NAMES}
ALIAS = COMP["aliases"]
NW, NH, GAP_X, GAP_Y = 152, 72, 56, 48          # service size and the free gap between neighbours
NOTE_W, NOTE_H = 176, 120
PAD, TOP_BOUNDARY, TOP_SECTION, SECTION_TITLE = 24, 32, 24, 26
HEAD_W, HEAD_SIZES = 360, (20, 30, 44)
HEAD_COLORS = ["muted", "compute", "network", "data", "integration", "security", "ai"]
NOTE_COLORS = ["yellow", "lime", "pink", "blue", "green", "white"]
EDGE_COLORS = ["compute", "data", "integration", "security", "network", "ai"]
SECTION_COLORS = ["generic", "compute", "data", "integration", "network", "ai", "security"]



def clean_tags(raw, nid, warnings):
    """F-95: tags on notes and documents: a list of words, stored lower case without "#"."""
    if raw is None: return []
    if not isinstance(raw, list):
        warnings.append(f'Node "{nid}": tags must be a list of words'); return []
    out = []
    for t in raw:
        c = re.sub(r"[^a-z0-9_-]", "", re.sub(r"\s+", "-", str(t).strip().lstrip("#").lower()))[:40].strip("-_")
        if c and re.search(r"[a-z]", c) and c not in out: out.append(c)
    return out

def resolve_type(t, warnings, where):
    """Returns the exact component name, or None for a plain box."""
    if t is None:
        return None
    if t in NAMES:
        return t
    k = str(t).strip().lower()
    if k in LOWER:
        return LOWER[k]
    if k in ALIAS:
        warnings.append(f'{where}: "{t}" is a search term, used the component "{ALIAS[k]}"')
        return ALIAS[k]
    close = difflib.get_close_matches(k, list(LOWER) + list(ALIAS), n=3, cutoff=0.6)
    hint = ", ".join(sorted({LOWER.get(c) or ALIAS[c] for c in close}))
    warnings.append(f'{where}: "{t}" is not a component' + (f". Closest: {hint}" if hint else "") + ". It becomes a plain box; set icon and tint, or pick a real name.")
    return None


def default_out(title):
    name = re.sub(r"[/:\\]+", "-", title).strip() or "Untitled"
    home = os.path.join(os.path.expanduser("~"), "BLOCKOUT")
    env = os.environ.get("BLOCKOUT_DIR")
    folder = os.path.expanduser(env) if env else home if os.path.isdir(home) else os.path.join(os.getcwd(), "blockout")
    return os.path.join(folder, name + ".blockout.json")


def build(spec, errors, warnings):
    nodes_in, groups_in, edges_in = spec.get("nodes") or [], spec.get("groups") or [], spec.get("edges") or []
    ids = set()

    def claim(i, what):
        if not isinstance(i, str) or not i:
            errors.append(f"{what} needs a string id")
        elif i in ids:
            errors.append(f'Duplicate id "{i}"')
        ids.add(i)

    nodes, cells = {}, {}
    for n in nodes_in:
        claim(n.get("id"), "A node")
        nid = n.get("id")
        if not isinstance(n.get("col"), (int, float)) or not isinstance(n.get("row"), (int, float)):
            errors.append(f'Node "{nid}" needs numeric col and row. Give every node a col and row, or leave them out on every node (or set "layout": "auto") to have them placed'); continue
        note = "note" in n or n.get("kind") == "note"
        head = "headline" in n or n.get("kind") == "headline"
        is_doc = "doc" in n or n.get("kind") == "doc"
        out = {"id": nid}
        if is_doc:
            out.update(kind="doc", label=str(n.get("label") or n.get("title") or "Untitled document"), w=n.get("w", 220), h=n.get("h", 108))
            if "body" in n: out["body"] = str(n.get("body") or "")
            if n.get("docKind") in ("note", "adr", "runbook", "spec"): out["docKind"] = n["docKind"]
            tags = clean_tags(n.get("tags"), nid, warnings)
            if tags: out["tags"] = tags
        elif head:
            text = str(n.get("headline", n.get("label", "")))
            size = n.get("size", 30)
            if size not in HEAD_SIZES:
                warnings.append(f'Headline "{nid}": size must be one of {", ".join(map(str, HEAD_SIZES))}'); size = 30
            w = n.get("w", HEAD_W)
            per = max(4, int((w - 4) / (size * 0.56)))
            lines = sum(max(1, -(-len(p) // per)) for p in text.split("\n"))
            out.update(kind="headline", label=text, w=w, h=n.get("h", round(lines * size * 1.16 + 8)), size=size)
            if n.get("color"):
                if n["color"] in HEAD_COLORS: out["color"] = n["color"]
                else: warnings.append(f'Headline "{nid}": colour must be one of {", ".join(HEAD_COLORS)} (or leave out for ink)')
        elif note:
            out.update(kind="note", label=str(n.get("note", n.get("label", ""))), w=n.get("w", NOTE_W), h=n.get("h", NOTE_H))
            tags = clean_tags(n.get("tags"), nid, warnings)
            if tags: out["tags"] = tags
            if n.get("color"):
                if n["color"] in NOTE_COLORS: out["color"] = n["color"]
                else: warnings.append(f'Note "{nid}": colour must be one of {", ".join(NOTE_COLORS)}')
        else:
            t = resolve_type(n.get("type"), warnings, f'Node "{nid}"')
            if t: out["type"] = t
            out["label"] = str(n.get("label") or t or n.get("type") or nid)
            for k, allowed in (("icon", COMP["icons"]), ("tint", COMP["tints"])):
                if n.get(k):
                    if n[k] in allowed: out[k] = n[k]
                    else: warnings.append(f'Node "{nid}": {k} "{n[k]}" is not valid. Allowed: {", ".join(allowed)}')
            if "w" in n: out["w"] = n["w"]
            if "h" in n: out["h"] = n["h"]
            if n.get("link"): out["link"] = str(n["link"])
            if len(out["label"]) > 36: warnings.append(f'Node "{nid}": label is long ({len(out["label"])} characters). Aim for one to three words.')
        cell = (n["col"], n["row"])
        if cell in cells: errors.append(f'Nodes "{cells[cell]}" and "{nid}" are both at col {cell[0]}, row {cell[1]}')
        cells[cell] = nid
        nodes[nid] = dict(out=out, col=n["col"], row=n["row"], w=out.get("w", NW), h=out.get("h", NH))

    groups = {}
    for g in groups_in:
        claim(g.get("id"), "A group")
        groups[g.get("id")] = g
    if errors:
        return None

    def leaves(gid, seen=()):
        if gid in seen:
            errors.append(f'Group "{gid}" contains itself'); return []
        res = []
        for m in groups[gid].get("members") or []:
            if m in nodes: res.append(m)
            elif m in groups: res += leaves(m, seen + (gid,))
            else: errors.append(f'Group "{gid}" lists "{m}", which does not exist')
        return res

    span = {}
    for gid, g in groups.items():
        ls = leaves(gid)
        if not ls:
            errors.append(f'Group "{gid}" has no services in it'); continue
        cs, rs = [nodes[i]["col"] for i in ls], [nodes[i]["row"] for i in ls]
        span[gid] = (min(cs), max(cs), min(rs), max(rs))
    if errors:
        return None
    is_section = lambda g: g.get("kind") == "section"

    # Connectors between side-by-side neighbours need the gap to be as wide as their label.
    label_room = {}
    for e in edges_in:
        if isinstance(e, list): e = dict(zip(("a", "b", "label"), e))
        a, b, lab = nodes.get(e.get("a", e.get("from"))), nodes.get(e.get("b", e.get("to"))), str(e.get("label", "") or "")
        if a and b and lab and a["row"] == b["row"]:
            lo, hi = sorted((a["col"], b["col"]))
            label_room[(lo, hi)] = max(label_room.get((lo, hi), 0), len(lab) * 6.3 + 34)

    # Column and row offsets: room for the widest/tallest item, the standard gap, and every container border in between.
    cols, rows = sorted({n["col"] for n in nodes.values()}), sorted({n["row"] for n in nodes.values()})
    col_w = {c: max(n["w"] for n in nodes.values() if n["col"] == c) for c in cols}
    row_h = {r: max(n["h"] for n in nodes.values() if n["row"] == r) for r in rows}
    x, y = {}, {}
    for i, c in enumerate(cols):
        if i == 0: x[c] = 0; continue
        p = cols[i - 1]
        borders = PAD * sum(1 for s in span.values() if s[1] == p) + PAD * sum(1 for s in span.values() if s[0] == c)
        x[c] = x[p] + col_w[p] + max(GAP_X + borders, label_room.get((p, c), 0)) + max(0, c - p - 1) * (NW + GAP_X)
    for i, r in enumerate(rows):
        if i == 0: y[r] = 0; continue
        p = rows[i - 1]
        borders = PAD * sum(1 for s in span.values() if s[3] == p)
        borders += sum((TOP_SECTION + SECTION_TITLE if is_section(groups[g]) else TOP_BOUNDARY) for g, s in span.items() if s[2] == r)
        y[r] = y[p] + row_h[p] + GAP_Y + borders + max(0, r - p - 1) * (NH + GAP_Y)

    for n in nodes.values():
        n["out"]["x"] = round(x[n["col"]] + (col_w[n["col"]] - n["w"]) / 2)
        n["out"]["y"] = round(y[n["row"]] + (row_h[n["row"]] - n["h"]) / 2)

    rects = {}

    def rect(gid):
        if gid in rects: return rects[gid]
        g, boxes = groups[gid], []
        for m in g.get("members") or []:
            if m in nodes:
                o = nodes[m]["out"]; boxes.append((o["x"], o["y"], o["x"] + nodes[m]["w"], o["y"] + nodes[m]["h"]))
            else:
                r, child = rect(m), groups[m]
                boxes.append((r[0], r[1] - (SECTION_TITLE if is_section(child) else 0), r[2], r[3]))
        top = TOP_SECTION if is_section(g) else TOP_BOUNDARY
        rects[gid] = (min(b[0] for b in boxes) - PAD, min(b[1] for b in boxes) - top, max(b[2] for b in boxes) + PAD, max(b[3] for b in boxes) + PAD)
        return rects[gid]

    out_groups = []
    for gid, g in groups.items():
        r = rect(gid)
        o = {"id": gid, "x": r[0], "y": r[1], "w": r[2] - r[0], "h": r[3] - r[1], "label": str(g.get("label", ""))}
        if is_section(g):
            o["kind"] = "section"; o["color"] = g.get("color") if g.get("color") in SECTION_COLORS else "generic"
            if g.get("color") and g["color"] not in SECTION_COLORS: warnings.append(f'Group "{gid}": colour must be one of {", ".join(SECTION_COLORS)}')
        out_groups.append(o)
    member_of = {gid: set(leaves(gid)) for gid in groups}
    for gid, r in rects.items():        # a service that is not a member but lands inside or across the container
        for nid, n in nodes.items():
            o = n["out"]
            if nid not in member_of[gid] and o["x"] < r[2] and r[0] < o["x"] + n["w"] and o["y"] < r[3] and r[1] < o["y"] + n["h"]:
                warnings.append(f'"{nid}" is not a member of group "{gid}" but sits inside it. Add it to the members, or move it to a column or row outside the group.')
    for gid, a in rects.items():        # containers that cross without one holding the other
        for hid, b in rects.items():
            if gid < hid and a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3]:
                inside = lambda p, q: p[0] >= q[0] and p[1] >= q[1] and p[2] <= q[2] and p[3] <= q[3]
                if not inside(a, b) and not inside(b, a): warnings.append(f'Groups "{gid}" and "{hid}" overlap without one containing the other. Move their services to separate columns or rows.')

    out_edges = []
    for i, e in enumerate(edges_in):
        if isinstance(e, list): e = dict(zip(("a", "b", "label"), e))
        a, b = e.get("a", e.get("from")), e.get("b", e.get("to"))
        for end in (a, b):
            if end not in nodes and end not in groups: errors.append(f'Connector {i + 1} points at "{end}", which does not exist')
        if a == b: errors.append(f'Connector {i + 1} connects "{a}" to itself'); continue
        o = {"id": e.get("id") or f"e{i + 1}", "a": a, "b": b, "label": str(e.get("label", ""))}
        if e.get("dir") in ("both", "none"): o["dir"] = e["dir"]
        if e.get("line") in ("dashed", "dotted"): o["line"] = e["line"]
        if e.get("color") in EDGE_COLORS: o["color"] = e["color"]
        if len(o["label"]) > 24: warnings.append(f'Connector {a} → {b}: label is long. Use a protocol or a verb.')
        out_edges.append(o)
    services = sum(1 for n in nodes.values() if n["out"].get("kind") not in ("note", "headline", "doc"))
    if services > 18: warnings.append(f"{services} services is a lot for one drawing. Consider splitting it, or merging services that play the same role.")
    story_out = []
    for i, sc in enumerate(spec.get("story") or []):
        n = i + 1
        if not isinstance(sc, dict):
            errors.append(f"Scene {n} must be an object with title, text and members"); continue
        members = []
        for m in (sc.get("members") or sc.get("ids") or []):
            if m in nodes or m in groups:
                if m not in members: members.append(m)
            else: errors.append(f'Scene {n} lists "{m}", which is not a node or group id')
        title, text = str(sc.get("title") or "").strip(), str(sc.get("text") or "").strip()
        if not members: warnings.append(f"Scene {n} has no members, so presenting it shows the whole drawing.")
        if not title: warnings.append(f"Scene {n} has no title.")
        if not text: warnings.append(f"Scene {n} has no text.")
        if len(title) > 60: warnings.append(f"Scene {n}: the title is long ({len(title)} characters). Aim for a short phrase.")
        if len(text) > 500: warnings.append(f"Scene {n}: the text is long ({len(text)} characters). One to three sentences read best when presenting.")
        story_out.append({"id": f"sc{n}", "title": title, "text": text, "ids": members})
    if len(story_out) > 8: warnings.append(f"{len(story_out)} scenes is a lot to present. Merge neighbouring steps.")
    doc = {"title": str(spec.get("title") or "Untitled architecture"), "nodes": [n["out"] for n in nodes.values()], "edges": out_edges, "groups": out_groups, "story": story_out}
    if spec.get("plan"): doc["plan"] = build_plan(spec["plan"], set(nodes) | set(groups), errors, warnings)

    width = max(12, min(22, max(len(n["out"]["label"].split("\n")[0]) for n in nodes.values()) + 1))
    grid = ["       " + "".join(f"col {c}".ljust(width) for c in cols)]
    for r in rows:
        grid.append(f"row {r}".ljust(7) + "".join((nodes[cells[(c, r)]]["out"]["label"].split("\n")[0][: width - 1] if (c, r) in cells else "·").ljust(width) for c in cols))
    return doc, "\n".join(grid)


# ---------- automatic layout ----------

def _kind(n):
    if "note" in n or n.get("kind") == "note": return "note"
    if "headline" in n or n.get("kind") == "headline": return "headline"
    if "doc" in n or n.get("kind") == "doc": return "doc"
    return "service"


def _placed(n):
    num = lambda v: isinstance(v, (int, float)) and not isinstance(v, bool)
    return num(n.get("col")) and num(n.get("row"))


def _edge_pairs(spec):
    out = []
    for e in spec.get("edges") or []:
        if isinstance(e, list): e = dict(zip(("a", "b", "label"), e))
        if isinstance(e, dict): out.append((e.get("a", e.get("from")), e.get("b", e.get("to"))))
    return out


def needs_auto(spec):
    nodes = [n for n in spec.get("nodes") or [] if isinstance(n, dict)]
    return spec.get("layout") == "auto" or (nodes and not any(_placed(n) for n in nodes))


def auto_layout(spec):
    out = []
    for sinks in ("far", "near"):
        out += _auto_layout(spec, sinks)
    return out


def _auto_layout(spec, sinks):
    """Returns candidate specs with col and row filled in: layers follow the connectors left to right,
    each boundary or section keeps a block of cells to itself, notes sit beside the node in `near`."""
    nodes = [n for n in spec.get("nodes") or [] if isinstance(n, dict) and n.get("id")]
    groups = {g.get("id"): g for g in spec.get("groups") or [] if isinstance(g, dict) and g.get("id")}
    by_id = {n["id"]: n for n in nodes}
    svc = [n["id"] for n in nodes if _kind(n) in ("service", "doc") and not n.get("near")]
    svc_set = set(svc)
    parent = {}
    for gid, g in groups.items():
        for m in g.get("members") or []:
            if m in by_id or m in groups: parent.setdefault(m, gid)
    pairs = [(a, b) for a, b in _edge_pairs(spec) if a in svc_set and b in svc_set and a != b]

    # 1. layers: break cycles (depth-first, in spec order), longest path, then pull sources next to what they feed
    succ, pred = {v: [] for v in svc}, {v: [] for v in svc}
    adj = {v: [] for v in svc}
    for a, b in pairs: adj[a].append(b)
    state, dag = {}, []
    def dfs(v):
        state[v] = 1
        for w in adj[v]:
            if state.get(w) == 1: dag.append((w, v))
            else:
                dag.append((v, w))
                if not state.get(w): dfs(w)
        state[v] = 2
    sys.setrecursionlimit(10000)
    for v in svc:
        if not state.get(v): dfs(v)
    for a, b in set(dag):
        succ[a].append(b); pred[b].append(a)
    connected = {v for p in pairs for v in p}
    col, order, indeg = {}, [], {v: len(set(pred[v])) for v in svc}
    queue = [v for v in svc if indeg[v] == 0]
    while queue:
        v = queue.pop(0); order.append(v)
        for w in set(succ[v]):
            indeg[w] -= 1
            if indeg[w] == 0: queue.append(w)
    for v in order:
        col[v] = max([col[u] + 1 for u in set(pred[v])], default=0)
    if sinks == "near":     # stores and other end points sit right after the first thing that uses them
        for v in order:
            if pred[v] and not succ[v]: col[v] = min(col[u] for u in set(pred[v])) + 1
    for v in reversed(order):
        if not pred[v] and succ[v]: col[v] = min(col[w] for w in succ[v]) - 1
    for v in svc:
        if isinstance(by_id[v].get("col"), (int, float)): col[v] = by_id[v]["col"]
    cols_used = sorted(col[v] for v in svc if v in connected) or [0]
    mid_col = cols_used[len(cols_used) // 2]

    def leaves(gid, seen=()):
        res = []
        for m in groups[gid].get("members") or []:
            if m in svc_set: res.append(m)
            elif m in groups and m not in seen: res += leaves(m, seen + (gid,))
        return res
    # unconnected services: beside their group's other members, else under the middle of the drawing
    spread = {}
    for v in svc:
        if v in connected or isinstance(by_id[v].get("col"), (int, float)): continue
        g = parent.get(v)
        mates = [col[m] for m in (leaves(g) if g else []) if m in connected]
        if mates: col[v] = sorted(mates)[len(mates) // 2]
        else: spread.setdefault(g, []).append(v)
    for g, vs in spread.items():      # a row of shared services, centred under the drawing
        for i, v in enumerate(vs): col[v] = mid_col - (len(vs) - 1) // 2 + i

    nbrs = {v: [] for v in svc}
    for a, b in pairs: nbrs[a].append(b); nbrs[b].append(a)

    def place(target):
        """One packing pass: containers bottom-up as blocks, then loose services, each near its target row."""
        local = {}            # gid -> (dict id -> (col, local row), c0, c1, height)

        def pack_group(gid, seen=()):
            if gid in local: return local[gid]
            cells, occupied = {}, set()
            kids = [m for m in groups[gid].get("members") or [] if m in groups and m not in seen]
            for k in kids: pack_group(k, seen + (gid,))
            kids.sort(key=lambda k: target.get(k, 0))
            for k in kids:
                kc, k0, k1, kh = local[k]
                r = 0
                while any((c, rr) in occupied for c in range(k0, k1 + 1) for rr in range(r, r + kh)): r += 1
                for c in range(k0, k1 + 1):
                    for rr in range(r, r + kh): occupied.add((c, rr))
                for i, (c, rr) in kc.items(): cells[i] = (c, rr + r)
            mine = sorted([m for m in groups[gid].get("members") or [] if m in svc_set], key=lambda m: target.get(m, 0))
            for m in mine:
                c, r = col[m], 0
                while (c, r) in occupied: r += 1
                occupied.add((c, r)); cells[m] = (c, r)
            if not cells:
                local[gid] = ({}, 0, 0, 0); return local[gid]
            cs = [c for c, _ in cells.values()]
            local[gid] = (cells, min(cs), max(cs), max(r for _, r in cells.values()) + 1)
            return local[gid]

        top = [g for g in groups if g not in parent]
        for g in top: pack_group(g)
        pos, rects = {}, []
        def free(c0, c1, r0, r1):
            return not any(c0 <= x1 and x0 <= c1 and r0 <= y1 and y0 <= r1 for x0, x1, y0, y1, _ in rects)
        taken = set()
        def put_group(g, want_mid, below=None):
            cells, c0, c1, h = local[g]
            if not cells: return
            want = want_mid - (h - 1) / 2
            rng = range(below, below + 60) if below is not None else range(-30, 31)
            r = min((rr for rr in rng if free(c0, c1, rr, rr + h - 1) and not any((c, rr2) in taken for c in range(c0, c1 + 1) for rr2 in range(rr, rr + h))),
                    key=lambda rr: (abs(rr - want), abs(rr)))
            rects.append((c0, c1, r, r + h - 1, g))
            for i, (c, rr) in cells.items(): pos[i] = (c, rr + r); taken.add((c, rr + r))
        def put_node(v, want, below=None):
            c = col[v]
            rng = range(below, below + 80) if below is not None else range(-40, 41)
            r = min((rr for rr in rng if (c, rr) not in taken and free(c, c, rr, rr)), key=lambda rr: (abs(rr - want), abs(rr)))
            pos[v] = (c, r); taken.add((c, r))
        live = lambda g: any(v in connected for v in leaves(g))
        for g in sorted([g for g in top if live(g)], key=lambda g: target.get(g, 0)): put_group(g, target.get(g, 0))
        for v in sorted([v for v in svc if v not in pos and v in connected], key=lambda v: (col[v], target.get(v, 0))): put_node(v, target.get(v, 0))
        bottom = max([r for _, r in pos.values()], default=-1) + 1
        for g in [g for g in top if not live(g)]: put_group(g, bottom, below=bottom)
        for v in [v for v in svc if v not in pos]: put_node(v, bottom, below=bottom)
        return pos, rects

    def targets_from(pos):
        t = {}
        for v in svc:
            ns = [pos[w][1] for w in nbrs[v] if w in pos]
            t[v] = sum(ns) / len(ns) if ns else pos.get(v, (0, 0))[1]
        for g in groups:
            ext = [pos[w][1] for v in leaves(g) for w in nbrs[v] if w in pos and w not in leaves(g)]
            inner = [t[v] for v in leaves(g)]
            vals = ext or inner
            t[g] = sum(vals) / len(vals) if vals else 0
        return t

    candidates, target = [], {}
    for _ in range(6):
        pos, rects = place(target)
        candidates.append((pos, rects))
        target = targets_from(pos)
    # the order in the spec, top to bottom, as one more candidate
    target = {v: i for i, v in enumerate(svc)}
    for g in groups: target[g] = sum(target[v] for v in leaves(g)) / max(1, len(leaves(g)))
    candidates.append(place(target))

    out = []
    for pos, rects in candidates:
        s = copy.deepcopy(spec)
        s.pop("layout", None)
        sid = {n.get("id"): n for n in s.get("nodes") or [] if isinstance(n, dict)}
        sg = {g.get("id"): g for g in s.get("groups") or [] if isinstance(g, dict)}
        taken = dict((p, v) for v, p in pos.items())
        for v, (c, r) in pos.items(): sid[v]["col"], sid[v]["row"] = c, r
        # group rectangles in cells, to keep notes and loose items out of other people's containers
        grect = {}
        def cell_rect(gid):
            ls = [pos[v] for v in leaves(gid) if v in pos]
            if not ls: return None
            return (min(c for c, _ in ls), max(c for c, _ in ls), min(r for _, r in ls), max(r for _, r in ls))
        for g in groups: grect[g] = cell_rect(g)
        def chain(i):
            res, p = [], parent.get(i)
            while p and p not in res: res.append(p); p = parent.get(p)
            return res
        def inside(c, r):
            return [g for g, R in grect.items() if R and R[0] <= c <= R[1] and R[2] <= r <= R[3]]
        # notes and documents with `near`, and items with no place at all
        ring = [(0, 1), (1, 0), (0, -1), (-1, 0), (1, 1), (1, -1), (-1, 1), (-1, -1)]
        for n in s.get("nodes") or []:
            if not isinstance(n, dict) or _placed(n) or n.get("id") in pos: continue
            k, near = _kind(n), n.get("near")
            if near in sid and _placed(sid[near]):
                bc, br = sid[near]["col"], sid[near]["row"]
                allowed = set(chain(near))
                spot = None
                for dist in (1, 2, 3):
                    for dc, dr in ring:
                        c, r = bc + dc * dist, br + dr * dist
                        if (c, r) in taken: continue
                        if not set(inside(c, r)) <= allowed: continue
                        spot = (c, r); break
                    if spot: break
                if spot:
                    n["col"], n["row"] = spot; taken[spot] = n["id"]
                    hosts = [g for g in chain(near) if g in inside(*spot)]
                    if hosts and n["id"] not in (sg[hosts[0]].get("members") or []):
                        sg[hosts[0]].setdefault("members", []).append(n["id"])
                    continue
        placed_now = [m for m in sid.values() if _placed(m)]
        if placed_now:
            dc, dr = min(m["col"] for m in placed_now), min(m["row"] for m in placed_now)
            for m in placed_now: m["col"] -= dc; m["row"] -= dr
        all_cells = [(m["col"], m["row"]) for m in sid.values() if _placed(m)] or [(0, 0)]
        c_min, c_max = min(c for c, _ in all_cells), max(c for c, _ in all_cells)
        r_min, r_max = min(r for _, r in all_cells), max(r for _, r in all_cells)
        heads = [n for n in s.get("nodes") or [] if isinstance(n, dict) and not _placed(n) and _kind(n) == "headline"]
        for i, n in enumerate(heads):
            n["col"], n["row"] = c_min, r_min - len(heads) + i
        if heads:
            for m in s.get("nodes") or []:
                if _placed(m): m["row"] += len(heads)
            r_min += len(heads); r_max += len(heads)
        rest = [n for n in s.get("nodes") or [] if isinstance(n, dict) and not _placed(n)]
        for i, n in enumerate(rest):
            n["col"], n["row"] = c_max + 1, r_min + i
        out.append(s)
    return out


# ---------- layout review ----------

def _centre(o, w=NW, h=NH):
    return (o["x"] + o.get("w", w) / 2, o["y"] + o.get("h", h) / 2)


def _cross(p1, p2, p3, p4):
    d = lambda a, b, c: (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])
    d1, d2, d3, d4 = d(p3, p4, p1), d(p3, p4, p2), d(p1, p2, p3), d(p1, p2, p4)
    return ((d1 > 0) != (d2 > 0)) and ((d3 > 0) != (d4 > 0)) and 0 not in (d1, d2, d3, d4)


def _seg_hits_box(p, q, b, pad=6):
    x0, y0, x1, y1 = b[0] + pad, b[1] + pad, b[2] - pad, b[3] - pad
    t0, t1, dx, dy = 0.0, 1.0, q[0] - p[0], q[1] - p[1]
    for pp, qq in ((-dx, p[0] - x0), (dx, x1 - p[0]), (-dy, p[1] - y0), (dy, y1 - p[1])):
        if pp == 0:
            if qq < 0: return False
        else:
            t = qq / pp
            if pp < 0: t0 = max(t0, t)
            else: t1 = min(t1, t)
            if t0 > t1: return False
    return True


def review(doc):
    """Looks at the laid-out drawing the way a reader would. Returns (score, findings); lower is better."""
    nodes = {n["id"]: n for n in doc["nodes"]}
    groups = {g["id"]: g for g in doc["groups"]}
    label = lambda i: (nodes[i].get("label") if i in nodes else groups[i].get("label")) or i
    boxes = {i: (n["x"], n["y"], n["x"] + n.get("w", NW), n["y"] + n.get("h", NH)) for i, n in nodes.items() if n.get("kind") != "headline"}
    segs = []
    for e in doc["edges"]:
        a, b = e["a"], e["b"]
        if a not in nodes or b not in nodes: continue
        segs.append((e, _centre(nodes[a]), _centre(nodes[b])))
    crossings, through, backward, long_, bends, upright = [], [], [], [], [], []
    for i, (e, p, q) in enumerate(segs):
        for f, r, s in segs[i + 1:]:
            if {e["a"], e["b"]} & {f["a"], f["b"]}: continue
            if _cross(p, q, r, s): crossings.append((e, f))
        path = _route(nodes[e["a"]], nodes[e["b"]])
        hit = next((nid for nid, bx in boxes.items() if nid not in (e["a"], e["b"]) and any(_seg_hits_box(path[k], path[k + 1], bx) for k in range(len(path) - 1))), None)
        if hit: through.append((e, hit))
        if abs(q[1] - p[1]) > 4 and abs(q[0] - p[0]) > 4: bends.append(e)
        if abs(q[1] - p[1]) > abs(q[0] - p[0]) and nodes[e["a"]].get("kind") != "note": upright.append(e)
        if e.get("dir") != "both" and q[0] < p[0] - NW / 2 and nodes[e["a"]].get("kind") != "note": backward.append(e)
        if abs(q[0] - p[0]) > 3.5 * (NW + GAP_X) or abs(q[1] - p[1]) > 3.5 * (NH + GAP_Y): long_.append(e)
    arrow = lambda e: f'{label(e["a"])} → {label(e["b"])}'
    out = []
    if crossings:
        out.append(f"{len(crossings)} crossing connector pair(s): " + "; ".join(f"{arrow(e)} × {arrow(f)}" for e, f in crossings[:4]) + ". Swap the rows of two nodes in one column, or move a branch above or below the main row.")
    if through:
        out.append(f"{len(through)} connector(s) would pass behind a box: " + "; ".join(f'{arrow(e)} over "{label(n)}"' for e, n in through[:4]) + ". The app routes around it, but the line gets bends; put the ends in neighbouring cells or move the box in the way.")
    if backward:
        out.append(f"{len(backward)} arrow(s) point right to left: " + "; ".join(arrow(e) for e in backward[:4]) + ". Fine for a reply or a feedback loop; otherwise move the target to the right of its source.")
    if long_:
        out.append(f"{len(long_)} long connector(s): " + "; ".join(arrow(e) for e in long_[:4]) + ". Bring the two ends closer together.")
    services = [n for n in doc["nodes"] if n.get("kind") not in ("note", "headline", "doc")]
    unlabelled = [e for e in doc["edges"] if not e.get("label") and e["a"] in nodes and nodes[e["a"]].get("kind") != "note"]
    if services and len(unlabelled) > len(doc["edges"]) / 2:
        out.append(f"{len(unlabelled)} of {len(doc['edges'])} connectors have no label. Say how they talk (HTTPS, publishes, reads).")
    linked = {e["a"] for e in doc["edges"]} | {e["b"] for e in doc["edges"]}
    lonely = [n for n in services if n["id"] not in linked]
    if len(lonely) > max(2, len(services) // 3):
        out.append(f"{len(lonely)} services have no connector: " + ", ".join(n.get("label", n["id"]) for n in lonely[:5]) + ". Connect them, put them in a shared-services section, or leave them out.")
    if services and not any(n.get("kind") == "headline" for n in doc["nodes"]):
        out.append('No headline. Add one above the drawing that says what it shows ("headline": "...", size 30).')
    score = 4 * len(crossings) + 3 * len(through) + len(backward) + len(long_) + 0.5 * len(bends) + 0.3 * len(upright)
    return score, out


# ---------- picture ----------

TINT = {"compute": "#2563eb", "network": "#7c3aed", "data": "#0f8f7e", "integration": "#d9560b", "security": "#cf2f2f", "ai": "#b526c9", "ops": "#4b5a6e", "generic": "#5f5b52"}
NOTE_FILL = {"yellow": "#FFF1A8", "lime": "#E8FC9A", "pink": "#FFD6DD", "blue": "#D3E5FF", "green": "#D2F0D9", "white": "#FFFFFF"}
BG, SURFACE, INK, MUTED, STROKE, EDGE, GLINE = "#F3F1E9", "#FFFFFF", "#141619", "#59606A", "#C4C1B6", "#2A2D33", "#6F7680"


def _esc(t):
    return str(t).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;")


def _wrap(text, width_px, size):
    per = max(4, int(width_px / (size * 0.56)))
    lines = []
    for para in str(text).split("\n"):
        line = ""
        for word in para.split(" "):
            if line and len(line) + 1 + len(word) > per: lines.append(line); line = word
            else: line = (line + " " + word).strip()
        lines.append(line)
    return lines


def _route(a, b):
    """An orthogonal path between two boxes, close to what the app draws."""
    (ax, ay), (bx, by) = _centre(a), _centre(b)
    aw, ah, bw, bh = a.get("w", NW), a.get("h", NH), b.get("w", NW), b.get("h", NH)
    dx, dy = bx - ax, by - ay
    if abs(dx) - (aw + bw) / 2 >= abs(dy) - (ah + bh) / 2 - 10:
        sx, ex = ax + (aw / 2 if dx > 0 else -aw / 2), bx - (bw / 2 if dx > 0 else -bw / 2)
        if abs(dy) < 2: return [(sx, ay), (ex, by)]
        mx = (sx + ex) / 2
        return [(sx, ay), (mx, ay), (mx, by), (ex, by)]
    sy, ey = ay + (ah / 2 if dy > 0 else -ah / 2), by - (bh / 2 if dy > 0 else -bh / 2)
    if abs(dx) < 2: return [(ax, sy), (bx, ey)]
    my = (sy + ey) / 2
    return [(ax, sy), (ax, my), (bx, my), (bx, ey)]


def render_svg(doc):
    nodes, groups = doc["nodes"], doc["groups"]
    xs = [n["x"] for n in nodes] + [g["x"] for g in groups]
    ys = [n["y"] for n in nodes] + [g["y"] - SECTION_TITLE for g in groups]
    xe = [n["x"] + n.get("w", NW) for n in nodes] + [g["x"] + g["w"] for g in groups]
    ye = [n["y"] + n.get("h", NH) for n in nodes] + [g["y"] + g["h"] for g in groups]
    if not xs: xs, ys, xe, ye = [0], [0], [400], [200]
    m = 48
    x0, y0, w, h = min(xs) - m, min(ys) - m, max(xe) - min(xs) + 2 * m, max(ye) - min(ys) + 2 * m
    o = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{w:.0f}" height="{h:.0f}" viewBox="{x0:.0f} {y0:.0f} {w:.0f} {h:.0f}" font-family="Arial, Helvetica, sans-serif">',
         '<defs>' + "".join(f'<marker id="ar-{k}" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M0 0 10 5 0 10z" fill="{c}"/></marker>' for k, c in list(TINT.items()) + [("edge", EDGE)]) + '</defs>',
         f'<rect x="{x0 - 4 * w}" y="{y0 - 4 * h}" width="{9 * w}" height="{9 * h}" fill="{BG}"/>']
    for g in sorted(groups, key=lambda g: -g["w"] * g["h"]):
        if g.get("kind") == "section":
            c = TINT.get(g.get("color"), TINT["generic"])
            o.append(f'<rect x="{g["x"]}" y="{g["y"]}" width="{g["w"]}" height="{g["h"]}" rx="12" fill="{c}" fill-opacity="0.07" stroke="{c}" stroke-opacity="0.35"/>')
            o.append(f'<text x="{g["x"] + 4}" y="{g["y"] - 9}" font-size="13" font-weight="700" fill="{c}">{_esc(g.get("label", ""))}</text>')
        else:
            o.append(f'<rect x="{g["x"]}" y="{g["y"]}" width="{g["w"]}" height="{g["h"]}" rx="10" fill="none" stroke="{GLINE}" stroke-width="1.3" stroke-dasharray="6 5"/>')
            o.append(f'<text x="{g["x"] + 12}" y="{g["y"] + 20}" font-size="12" fill="{MUTED}">{_esc(g.get("label", ""))}</text>')
    by_id = {n["id"]: n for n in nodes}
    by_id.update({g["id"]: dict(g, h=g["h"]) for g in groups})
    labels = []
    for e in doc["edges"]:
        a, b = by_id.get(e["a"]), by_id.get(e["b"])
        if not a or not b: continue
        pts = _route(a, b)
        c = TINT.get(e.get("color")) or EDGE
        mk = e.get("color") if e.get("color") in TINT else "edge"
        dash = ' stroke-dasharray="7 5"' if e.get("line") == "dashed" else ' stroke-dasharray="2 4"' if e.get("line") == "dotted" else ""
        ends = "" if e.get("dir") == "none" else f' marker-end="url(#ar-{mk})"' + (f' marker-start="url(#ar-{mk})"' if e.get("dir") == "both" else "")
        o.append(f'<polyline points="{" ".join(f"{x:.0f},{y:.0f}" for x, y in pts)}" fill="none" stroke="{c}" stroke-width="1.6"{dash}{ends}/>')
        if e.get("label"):
            i = len(pts) // 2
            (px, py), (qx, qy) = pts[i - 1], pts[i]
            labels.append(((px + qx) / 2, (py + qy) / 2, e["label"]))
    for n in nodes:
        x, y, nw, nh, k = n["x"], n["y"], n.get("w", NW), n.get("h", NH), n.get("kind")
        if k == "headline":
            size = n.get("size", 30)
            c = TINT.get(n.get("color")) or (MUTED if n.get("color") == "muted" else INK)
            for i, line in enumerate(_wrap(n.get("label", ""), nw, size)):
                o.append(f'<text x="{x}" y="{y + size * (i + 0.9) * 1.16:.0f}" font-size="{size}" font-weight="700" fill="{c}">{_esc(line)}</text>')
        elif k == "note":
            o.append(f'<rect x="{x}" y="{y}" width="{nw}" height="{nh}" rx="4" fill="{NOTE_FILL.get(n.get("color"), NOTE_FILL["yellow"])}" stroke="#00000014"/>')
            for i, line in enumerate(_wrap(n.get("label", ""), nw - 20, 12)[:8]):
                o.append(f'<text x="{x + 10}" y="{y + 20 + i * 15}" font-size="12" fill="{INK}">{_esc(line)}</text>')
        elif k == "doc":
            o.append(f'<rect x="{x}" y="{y}" width="{nw}" height="{nh}" rx="8" fill="{SURFACE}" stroke="{STROKE}"/><path d="M{x + 14} {y + 14}h14l6 6v18h-20z" fill="none" stroke="{MUTED}"/>')
            o.append(f'<text x="{x + 44}" y="{y + 30}" font-size="13" font-weight="700" fill="{INK}">{_esc(n.get("label", ""))[:28]}</text>')
        else:
            cat = n.get("tint") if n.get("tint") in TINT else COMP.get("categories", {}).get(n.get("type"), "generic")
            c = TINT.get(cat, TINT["generic"])
            o.append(f'<rect x="{x}" y="{y}" width="{nw}" height="{nh}" rx="10" fill="{SURFACE}" stroke="{STROKE}"/>')
            o.append(f'<rect x="{x + 12}" y="{y + nh / 2 - 13:.0f}" width="26" height="26" rx="7" fill="{c}" fill-opacity="0.14" stroke="{c}"/>')
            cap = n.get("type") if n.get("type") and n.get("type") != n.get("label") else ""
            lines = _wrap(n.get("label", ""), nw - 58, 13)[:2]
            total = len(lines) * 16 + (14 if cap else 0)
            ty = y + nh / 2 - total / 2 + 12
            for i, line in enumerate(lines):
                o.append(f'<text x="{x + 48}" y="{ty + i * 16:.0f}" font-size="13" font-weight="700" fill="{INK}">{_esc(line)}</text>')
            if cap: o.append(f'<text x="{x + 48}" y="{ty + len(lines) * 16:.0f}" font-size="11" fill="{MUTED}">{_esc(cap[:24])}</text>')
        if n.get("link"):
            o.append(f'<text x="{x + nw - 16}" y="{y + 16}" font-size="12" fill="{MUTED}">↗</text>')
    for lx, ly, t in labels:
        tw = len(t) * 6.2 + 12
        o.append(f'<rect x="{lx - tw / 2:.0f}" y="{ly - 9:.0f}" width="{tw:.0f}" height="18" rx="9" fill="{BG}" stroke="{STROKE}"/>')
        o.append(f'<text x="{lx:.0f}" y="{ly + 4:.0f}" font-size="11" text-anchor="middle" fill="{INK}">{_esc(t)}</text>')
    o.append("</svg>")
    return "\n".join(o)


def write_picture(doc, out=None):
    """Writes a PNG when a converter is available (rsvg-convert, cairosvg, ImageMagick, Inkscape, macOS Quick Look), else the SVG."""
    name = re.sub(r"[^\w.-]+", "-", doc.get("title") or "drawing").strip("-") or "drawing"
    if not out:
        folder = os.path.join(tempfile.gettempdir(), "blockout-preview")
        os.makedirs(folder, exist_ok=True)
        out = os.path.join(folder, name + ".png")
    out = os.path.abspath(out)
    svg = render_svg(doc)
    svg_path = out[:-4] + ".svg" if out.lower().endswith(".png") else out
    with open(svg_path, "w", encoding="utf-8") as f: f.write(svg)
    if not out.lower().endswith(".png"): return svg_path
    m = re.search(r'width="(\d+)" height="(\d+)"', svg)
    w = int(m.group(1)) if m else 1600
    scale = 2 if w < 1400 else 1
    try:
        import cairosvg  # optional
        cairosvg.svg2png(bytestring=svg.encode(), write_to=out, scale=scale); return out
    except Exception:
        pass
    tries = []
    if shutil.which("rsvg-convert"): tries.append(["rsvg-convert", "-z", str(scale), "-o", out, svg_path])
    if shutil.which("magick"): tries.append(["magick", "-density", str(96 * scale), svg_path, out])
    if shutil.which("inkscape"): tries.append(["inkscape", svg_path, "--export-type=png", f"--export-filename={out}", f"--export-dpi={96 * scale}"])
    for cmd in tries:
        try:
            if subprocess.run(cmd, capture_output=True, timeout=60).returncode == 0 and os.path.exists(out): return out
        except Exception: pass
    if shutil.which("qlmanage"):
        d = tempfile.mkdtemp()
        try:
            # Quick Look makes square thumbnails: pad the picture to a square, render, then crop it back.
            hh = int(m.group(2)) if m else w
            side = max(w, hh)
            vb = re.search(r'viewBox="([-\d.]+) ([-\d.]+) ([-\d.]+) ([-\d.]+)"', svg)
            vx, vy = float(vb.group(1)), float(vb.group(2))
            sq = svg.replace(m.group(0), f'width="{side}" height="{side}"', 1).replace(vb.group(0), f'viewBox="{vx - (side - w) / 2:.0f} {vy - (side - hh) / 2:.0f} {side} {side}"', 1)
            sq_path = os.path.join(d, "square.svg")
            with open(sq_path, "w", encoding="utf-8") as f: f.write(sq)
            px = min(4000, side * scale)
            subprocess.run(["qlmanage", "-t", "-s", str(px), "-o", d, sq_path], capture_output=True, timeout=60)
            got = sq_path + ".png"
            if os.path.exists(got):
                k = px / side
                if shutil.which("sips"):
                    subprocess.run(["sips", "--cropToHeightWidth", str(round(hh * k)), str(round(w * k)), got], capture_output=True, timeout=60)
                shutil.move(got, out); return out
        except Exception: pass
    return svg_path


def validate(path, errors, warnings):
    try:
        with open(path, encoding="utf-8") as f: top = json.load(f)
    except (OSError, ValueError) as ex:
        errors.append(f"Cannot read {path}: {ex}"); return ""
    doc = top.get("doc", top) if isinstance(top, dict) else None
    if not isinstance(doc, dict) or not all(isinstance(doc.get(k), list) for k in ("nodes", "edges", "groups")):
        errors.append("Not a BLOCKOUT drawing: expected doc.nodes, doc.edges and doc.groups"); return ""
    num = lambda v: isinstance(v, (int, float)) and not isinstance(v, bool)
    seen, boxes = set(), []
    for kind in ("nodes", "groups", "edges"):
        for o in doc[kind]:
            i = o.get("id") if isinstance(o, dict) else None
            if not isinstance(i, str): errors.append(f"An entry in {kind} has no id"); continue
            if i in seen: errors.append(f'Duplicate id "{i}"')
            seen.add(i)
    for n in doc["nodes"]:
        if not (num(n.get("x")) and num(n.get("y"))): errors.append(f'Node "{n.get("id")}" needs numeric x and y'); continue
        if n.get("kind") not in ("note", "headline", "doc") and n.get("type") is not None and n["type"] not in NAMES:
            resolve_type(n["type"], warnings, f'Node "{n.get("id")}"')
        if n.get("kind") == "doc" and "body" in n and not isinstance(n["body"], str):
            errors.append(f'Document "{n.get("id")}": body must be a string')
        boxes.append((n.get("id"), n.get("label", ""), n["x"], n["y"], n["x"] + n.get("w", NW), n["y"] + n.get("h", NH)))
    for g in doc["groups"]:
        if not all(num(g.get(k)) for k in ("x", "y", "w", "h")): errors.append(f'Group "{g.get("id")}" needs numeric x, y, w and h')
    for o in doc["nodes"] + doc["groups"]:
        if "link" in o and not (isinstance(o["link"], str) and o["link"]):
            errors.append(f'"{o.get("id")}": link must be the id of another diagram in the same project')
    targets = {n.get("id") for n in doc["nodes"]} | {g.get("id") for g in doc["groups"]}
    for e in doc["edges"]:
        for k in ("a", "b"):
            if e.get(k) not in targets: errors.append(f'Connector "{e.get("id")}" points at "{e.get(k)}", which does not exist')
    for i, a in enumerate(boxes):
        for b in boxes[i + 1:]:
            if a[2] + 4 < b[4] and b[2] + 4 < a[4] and a[3] + 4 < b[5] and b[3] + 4 < a[5]:
                warnings.append(f'"{a[1] or a[0]}" and "{b[1] or b[0]}" overlap')
    for g in doc["groups"]:
        if not all(num(g.get(k)) for k in ("x", "y", "w", "h")): continue
        gx0, gy0, gx1, gy1 = g["x"], g["y"], g["x"] + g["w"], g["y"] + g["h"]
        for b in boxes:
            touches = b[2] < gx1 and gx0 < b[4] and b[3] < gy1 and gy0 < b[5]
            inside = b[2] >= gx0 and b[3] >= gy0 and b[4] <= gx1 and b[5] <= gy1
            if touches and not inside: warnings.append(f'"{b[1] or b[0]}" sits across the edge of "{g.get("label") or g.get("id")}"')
    story = doc.get("story")
    if story is not None:
        if not isinstance(story, list): errors.append("story must be a list of scenes")
        else:
            targets |= {e.get("id") for e in doc["edges"]}
            seen_scenes = set()
            for i, sc in enumerate(story):
                if not isinstance(sc, dict): errors.append(f"Scene {i + 1} is not an object"); continue
                sid = sc.get("id")
                if sid in seen_scenes: errors.append(f'Duplicate scene id "{sid}"')
                seen_scenes.add(sid)
                for m in sc.get("ids") or []:
                    if m not in targets: warnings.append(f'Scene {i + 1} lists "{m}", which does not exist')
                if not sc.get("ids"): warnings.append(f"Scene {i + 1} has no parts, so presenting it shows the whole drawing")
                if not (sc.get("title") or sc.get("text")): warnings.append(f"Scene {i + 1} has no title or text")
    nscenes = len(story) if isinstance(story, list) else 0
    ninit = check_plan(doc["plan"], targets, errors, warnings) if doc.get("plan") is not None else 0
    return f'{len(doc["nodes"])} items, {len(doc["edges"])} connectors, {len(doc["groups"])} sections and boundaries' + (f", {nscenes} scenes" if nscenes else "") + (f", {ninit} initiatives" if ninit else "") + "."


PLAN_STATUS = ("none", "on", "risk", "blocked", "done")
LANE_COLORS = ("generic", "compute", "data", "integration", "network", "ai", "security", "ops")
DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def valid_hill(v):
    """A place on the hill: 0 (start of uphill) to 100 (done); absent when the initiative is not on the hill."""
    return isinstance(v, (int, float)) and not isinstance(v, bool) and 0 <= v <= 100


def build_plan(spec, parts, errors, warnings):
    """Turns the spec's plan (lanes and initiatives with members) into the file's doc.plan."""
    if not isinstance(spec, dict): errors.append("plan must be an object with lanes and initiatives"); return None
    lanes = []
    for i, l in enumerate(spec.get("lanes") or [{"id": "l1", "name": "Delivery"}]):
        lid = str(l.get("id") or f"l{i + 1}")
        lanes.append({"id": lid, "name": str(l.get("name") or lid), "color": l.get("color") if l.get("color") in LANE_COLORS else LANE_COLORS[(i + 1) % len(LANE_COLORS)]})
    lane_ids, out, ids = [l["id"] for l in lanes], [], set()
    for i, it in enumerate(spec.get("initiatives") or []):
        n, iid = i + 1, str(it.get("id") or f"in{i + 1}")
        if iid in ids: errors.append(f'Duplicate initiative id "{iid}"')
        ids.add(iid)
        members = []
        for m in it.get("members") or it.get("ids") or []:
            if m in parts:
                if m not in members: members.append(m)
            else: errors.append(f'Initiative "{iid}" lists "{m}", which is not a node or group id')
        o = {"id": iid, "title": str(it.get("title") or "").strip(), "lane": it.get("lane") if it.get("lane") in lane_ids else lane_ids[0],
             "owner": str(it.get("owner") or ""), "status": it.get("status") if it.get("status") in PLAN_STATUS else "none",
             "start": str(it.get("start") or ""), "end": str(it.get("end") or ""), "outcome": str(it.get("outcome") or ""),
             "objectives": [{"text": str(x), "done": False} if not isinstance(x, dict) else {"text": str(x.get("text", "")), "done": bool(x.get("done"))} for x in it.get("objectives") or []],
             "milestones": [{"text": str(x.get("text", "")), "date": str(x.get("date", "")), "done": bool(x.get("done"))} for x in it.get("milestones") or []],
             "needs": [str(x) for x in it.get("needs") or []], "deps": [str(x) for x in it.get("deps") or []], "ids": members, "update": str(it.get("update") or "")}
        if it.get("hill") is not None:
            if valid_hill(it["hill"]): o["hill"] = round(it["hill"])
            else: errors.append(f'Initiative "{iid}": hill must be a number from 0 to 100 (where it stands on the hill)')
        if not o["title"]: warnings.append(f"Initiative {n} has no title.")
        for k in ("start", "end"):
            if o[k] and not DATE.match(o[k]): errors.append(f'Initiative "{iid}": {k} must be a date like 2027-03-31')
        if o["start"] and o["end"] and o["end"] < o["start"]: errors.append(f'Initiative "{iid}" ends before it starts')
        for m in o["milestones"]:
            if m["date"] and not DATE.match(m["date"]): errors.append(f'Initiative "{iid}": milestone date "{m["date"]}" must look like 2027-03-31')
        if it.get("lane") and it.get("lane") not in lane_ids: warnings.append(f'Initiative "{iid}": lane "{it.get("lane")}" does not exist; put in "{lane_ids[0]}"')
        out.append(o)
    for o in out:
        for d in o["deps"]:
            if d not in ids: errors.append(f'Initiative "{o["id"]}" depends on "{d}", which is not an initiative')
    return {"headline": str(spec.get("headline") or ""), "lanes": lanes, "initiatives": out, "weeks": []}


def check_plan(plan, targets, errors, warnings):
    if not isinstance(plan, dict): errors.append("plan must be an object"); return 0
    lanes = {l.get("id") for l in plan.get("lanes") or [] if isinstance(l, dict)}
    its = [i for i in plan.get("initiatives") or [] if isinstance(i, dict)]
    ids = [i.get("id") for i in its]
    for i in its:
        iid = i.get("id")
        if ids.count(iid) > 1: errors.append(f'Duplicate initiative id "{iid}"')
        if lanes and i.get("lane") not in lanes: warnings.append(f'Initiative "{iid}" is in lane "{i.get("lane")}", which does not exist')
        if i.get("status", "none") not in PLAN_STATUS: errors.append(f'Initiative "{iid}": status must be one of {", ".join(PLAN_STATUS)}')
        for k in ("start", "end"):
            if i.get(k) and not DATE.match(str(i[k])): errors.append(f'Initiative "{iid}": {k} must be a date like 2027-03-31')
        if i.get("hill") is not None and not valid_hill(i["hill"]): errors.append(f'Initiative "{iid}": hill must be a number from 0 to 100')
        for m in i.get("ids") or []:
            if m not in targets: warnings.append(f'Initiative "{iid}" lists "{m}", which does not exist')
        for d in i.get("deps") or []:
            if d not in ids: errors.append(f'Initiative "{iid}" depends on "{d}", which is not an initiative')
    return len(its)


def read_doc(path, errors):
    try:
        with open(path, encoding="utf-8") as f: top = json.load(f)
    except (OSError, ValueError) as ex:
        errors.append(f"Cannot read {path}: {ex}"); return None
    doc = top.get("doc", top) if isinstance(top, dict) else None
    if not isinstance(doc, dict) or not all(isinstance(doc.get(k), list) for k in ("nodes", "edges", "groups")):
        errors.append("Not a BLOCKOUT drawing: expected doc.nodes, doc.edges and doc.groups"); return None
    doc.setdefault("title", os.path.basename(path).replace(".blockout.json", ""))
    return doc


def layout_score(spec):
    ce, cw = [], []
    r = build(spec, ce, cw)
    if ce or not r: return None
    cells = [(n["col"], n["row"]) for n in spec["nodes"]]
    spread = (max(c for c, _ in cells) - min(c for c, _ in cells)) + (max(r_ for _, r_ in cells) - min(r_ for _, r_ in cells))
    return review(r[0])[0] + 3 * sum(1 for w in cw if "sits inside" in w or "overlap" in w) + 0.05 * spread


def compact(spec):
    """Closes empty columns and rows left by the automatic layout."""
    nodes = [n for n in spec.get("nodes") or [] if _placed(n)]
    for k in ("col", "row"):
        used = {v: i for i, v in enumerate(sorted({n[k] for n in nodes}))}
        for n in nodes: n[k] = used[n[k]]
    return spec


def improve(spec, score, rounds=3):
    """Hill-climbs: moves one service at a time to a nearby free cell while the layout score drops."""
    spec = copy.deepcopy(spec)
    movable = [n for n in spec["nodes"] if _kind(n) in ("service", "doc") and not n.get("near")]
    def move(n, cell):
        """Moves a service; its notes (`near`) come along when their new cell is free."""
        dc, dr = cell[0] - n["col"], cell[1] - n["row"]
        n["col"], n["row"] = cell
        followers = [m for m in spec["nodes"] if m.get("near") == n["id"]]
        for m in followers:
            taken = {(o["col"], o["row"]) for o in spec["nodes"] if o is not m}
            dest = (m["col"] + dc, m["row"] + dr)
            if dest not in taken: m["col"], m["row"] = dest
    for _ in range(rounds):
        better = False
        for n in movable:
            taken = {(m["col"], m["row"]) for m in spec["nodes"] if m is not n}
            home = (n["col"], n["row"])
            saved = {m["id"]: (m["col"], m["row"]) for m in spec["nodes"] if m.get("near") == n["id"]}
            best = (score, home)
            for dc in (-1, 0, 1):
                for dr in (-2, -1, 0, 1, 2):
                    cell = (home[0] + dc, home[1] + dr)
                    if cell == home or cell in taken: continue
                    move(n, cell)
                    sc = layout_score(spec)
                    if sc is not None and sc < best[0] - 1e-9: best = (sc, cell)
                    move(n, home)
                    for m in spec["nodes"]:
                        if m["id"] in saved: m["col"], m["row"] = saved[m["id"]]
            if best[1] != home: move(n, best[1]); score, better = best[0], True
        if not better: break
    for m in spec["nodes"]: m.pop("near", None)
    return spec


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("build"); b.add_argument("spec"); b.add_argument("-o", "--out"); b.add_argument("--force", action="store_true")
    b.add_argument("--preview", nargs="?", const="", default=None, metavar="PNG", help="also draw a picture (default: a temp folder)")
    b.add_argument("--pin", action="store_true", help="write the cells chosen by the automatic layout back into the spec")
    v = sub.add_parser("validate"); v.add_argument("drawing")
    pv = sub.add_parser("preview"); pv.add_argument("drawing"); pv.add_argument("-o", "--out")
    a = ap.parse_args()
    errors, warnings = [], []
    if a.cmd == "validate":
        summary = validate(a.drawing, errors, warnings)
        for e in errors: print("error: " + e)
        for w in warnings: print("warning: " + w)
        if not errors:
            for line in review(read_doc(a.drawing, []))[1]: print("layout: " + line)
            print(summary + ("" if warnings else " No problems found."))
        return 1 if errors else 0
    if a.cmd == "preview":
        doc = read_doc(a.drawing, errors)
        if not doc:
            for e in errors: print("error: " + e)
            return 1
        for line in review(doc)[1]: print("layout: " + line)
        print("picture " + write_picture(doc, a.out))
        return 0
    try:
        with open(a.spec, encoding="utf-8") as f: spec = json.load(f)
    except (OSError, ValueError) as ex:
        print(f"error: cannot read the spec: {ex}"); return 1
    auto = needs_auto(spec)
    if auto:
        best = None
        for cand in auto_layout(spec):
            sc = layout_score(cand)
            if sc is not None and (best is None or sc < best[0]): best = (sc, cand)
        if best: spec = compact(improve(best[1], best[0]))
    res = build(spec, errors, warnings)
    if errors or not res:
        for e in errors: print("error: " + e)
        return 1
    doc, grid = res
    out = a.out or default_out(doc["title"])
    if os.path.exists(out) and not a.force and not a.out:
        print(f"error: {out} already exists. Pass -o with another path, or --force to replace it."); return 1
    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
    stem = os.path.basename(out)
    doc["title"] = stem[: -len(".blockout.json")] if stem.endswith(".blockout.json") else doc["title"]
    with open(out, "w", encoding="utf-8") as f:
        json.dump({"app": "blockout", "version": 1, "doc": doc}, f, indent=1, ensure_ascii=False)
    for w in warnings: print("warning: " + w)
    if auto: print("layout: placed automatically" + (" (--pin writes the cells into the spec)" if not a.pin else ""))
    print(grid)
    for line in review(doc)[1]: print("layout: " + line)
    if auto and a.pin:
        with open(a.spec, encoding="utf-8") as f: raw = json.load(f)
        cells = {n["id"]: (n["col"], n["row"]) for n in spec.get("nodes") or []}
        for n in raw.get("nodes") or []:
            if n.get("id") in cells: n["col"], n["row"] = cells[n["id"]]; n.pop("near", None)
        raw["groups"] = spec.get("groups", raw.get("groups"))
        raw.pop("layout", None)
        with open(a.spec, "w", encoding="utf-8") as f: json.dump(raw, f, indent=1, ensure_ascii=False)
        print("pinned the cells in " + os.path.abspath(a.spec))
    print(f'{len(doc["nodes"])} items, {len(doc["edges"])} connectors, {len(doc["groups"])} sections and boundaries' + (f', {len(doc["story"])} scenes.' if doc["story"] else "."))
    print("wrote " + os.path.abspath(out))
    if a.preview is not None:
        print("picture " + write_picture(doc, a.preview or None))
    return 0


if __name__ == "__main__":
    sys.exit(main())
