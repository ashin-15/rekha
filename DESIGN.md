# Rekha (രേഖ) — Design System & Visual Guidelines

**Version:** 1.0.0  
**Project:** Rekha — Enterprise Change Intelligence Workbench  
**Identity Root:** Malayalam / Sanskrit *Rekha* (രേഖ) — "Line, Record, Trace, Blueprint"  
**Aesthetic Theme:** Unslopped Swiss Editorial Workbench  

---

## 1. Brand Philosophy & Core Identity

Rekha is built on a single foundational premise: **Trace the impact before you change it.**

In modern distributed software and organizational infrastructure, single-point edits trigger silent cascading failures across teams, tools, and regulatory bounds. Rekha solves this by creating a deterministic, verifiable graph of records, system dependencies, and organizational claims.

### The Identity Narrative
* **Etymology:** *Rekha* (രേഖ) translates to line, mark, record, or contour. It evokes the stroke of a stylus on a traditional *Thaliyola* (palm leaf manuscript) as well as the vector edge between dependency nodes.
* **Tone & Persona:** Authoritative, disciplined, quiet, and precise. Rekha acts like a senior system architect or forensic engineer—calm under pressure, relying on hard data over speculation.
* **Design Motto:** *"No loose claims, no untraced dependencies."*

---

## 2. Color Palette & Visual Tokens

The color system combines the clarity of 20th-century Swiss typography with purposeful status accents tailored for graph traversal and change analysis.

### Primary Surfaces & Neutral Hierarchy
| Token Name | Hex Code | Usage Scenario |
| :--- | :--- | :--- |
| `surface-canvas` | `#F7F6F3` | Warm Alabaster workbench background |
| `surface-card` | `#FFFFFF` | Crisp document slates, elevated node containers |
| `surface-muted` | `#EFECE6` | Secondary panel shading, table headers |
| `border-subtle` | `#E2DDD5` | Hairline dividers, grid guide lines |
| `text-primary` | `#0D1117` | Ink black headings, primary body, code blocks |
| `text-secondary` | `#57606A` | Meta tags, timestamps, secondary labels |
| `text-muted` | `#8C959F` | Watermarks, subtle grid ticks |

### Status & Graph Traversal Tokens
| Token Name | Hex Code | Purpose | Graph Meaning |
| :--- | :--- | :--- | :--- |
| `impact-direct` | `#DC2626` | Crimson / Vermilion | Changed entity, direct risk, broken contract |
| `impact-indirect` | `#D97706` | Amber / Ochre | Secondary hop, downstream listener impact |
| `evidence-link` | `#2563EB` | Cobalt Blue | Verified source connection, citation link |
| `status-verified` | `#059669` | Mint Green | Passing audit check, resolved assertion |
| `status-neutral` | `#4B5563` | Charcoal | Inactive source, historical version |

---

## 3. Typography & Language Integration

Rekha employs a high-contrast typographical hierarchy that pairs clean editorial serif accents with crisp sans-serif body copy and precision monospaced code elements.

### Font Stacks
```css
/* Display & Branding */
--font-brand: 'Playfair Display', 'Noto Serif Malayalam', Georgia, serif;

/* UI & Body Text */
--font-sans: 'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;

/* Data, Hashes & Graph Assertions */
--font-mono: 'JetBrains Mono', 'Fira Code', 'Courier New', monospace;
```

### Typographic Hierarchy
* **Display Banner / Logo:** $32\text{px}$ – $40\text{px}$ bold editorial lockup with Malayalam script integration.
* **Section Header (H1):** $24\text{px}$ (`font-weight: 600`, `letter-spacing: -0.02em`)
* **Subsection Header (H2):** $18\text{px}$ (`font-weight: 600`, `letter-spacing: -0.01em`)
* **Body Text:** $14\text{px}$ (`line-height: 1.6`, `#0D1117`)
* **Code / Hash / Citation:** $12.5\text{px}$ (`font-family: var(--font-mono)`, `#2563EB`)

---

## 4. Logo & Iconography System

```
     R E K H A  M O N O G R A M            M A L A Y A L A M  L O C K U P
  
        ┌──────┐                              ┌──────┐
        │ ┌──┐ │───● (Direct Impact)         │ രേഖ  │
        │ │  │ │                              └──────┘
        │ └──┴─┼───● (Evidence Link)          High-contrast serif
        │ ┌──┐ │                              script lockup for
        │ │  └─┼───● (Downstream Hop)          regional identity
        └─┴────┘
```

### Logo Construction Rules
1. **The R-Monogram:** Built from straight $90^\circ$ and $45^\circ$ vector segments, terminating in circular node anchors.
2. **Node Colors:**
   - Blue Node: Verified source proof point.
   - Crimson Node: Active change point or risk trigger.
3. **Malayalam Script Lockup (`രേഖ`):** Set in custom editorial serif to balance modern system architecture with Kerala cultural heritage.

---

## 5. UI Layout & Workbench Structure

Rekha uses a dual-pane workbench model designed for deep analysis and non-destructive inspection.

```
+-----------------------------------------------------------------------------+
| REKHA (രേഖ)  [ Workspace: Core API ]  [ Scope: Production ]  [ User: Lead ] |
+-------------------------------+---------------------------------------------+
| NAVIGATION & SOURCES          | INVESTIGATION & GRAPH WORKBENCH             |
| ----------------------------- | ------------------------------------------- |
| > Source Records (42)         | [ Graph View ]   [ Source Trace ]  [ Audit ] |
|   • Auth API v2.1             |                                             |
|   • Ordering Service          |   +-----------------------+                 |
|   • Invoicing Engine          |   | Production Auth API   | (Crimson)       |
|                               |   +-----------+-----------+                 |
| > Active Assertions           |               |                             |
|   • scope_overlap_v1          |         [Evidence Hop]                      |
|                               |               |                             |
| > Audit Trail                 |   +-----------v-----------+                 |
|   • 14:02 UTC - Scoped        |   | Invoicing Engine      | (Amber)         |
|   • 14:00 UTC - Indexed       |   +-----------------------+                 |
+-------------------------------+---------------------------------------------+
```

### Key UI Components

#### 1. Node Cards
* Standard rectangular borders (`1px solid #E2DDD5`).
* No heavy drop shadows; soft ambient outline on active state (`box-shadow: 0 2px 8px rgba(0,0,0,0.04)`).
* Color-coded border accent on the left edge ($3\text{px}$ width):
  * Red: Direct impact point.
  * Amber: Downstream affected service.
  * Blue: Informational reference.

#### 2. Source Citation Chips
* Monospaced pill design (`bg: #F0F4FF`, `text: #1D4ED8`, `border: 1px solid #BFDBFE`).
* Hover trigger opens exact passage drawer without changing page context.

#### 3. Conflict Alert Banner
* High-visibility banner styled with warning ochre background (`#FEF3C7`) and dark amber typography (`#92400E`).
* Displays rule ID (e.g., `scope_overlap_v1`) alongside exact conflicting source document IDs.

---

## 6. Diagram & Flowchart Standards

All visual graphics, sequence diagrams, and architecture maps generated for Rekha must adhere to the following principles:

1. **Background Canvas:** Warm Alabaster (`#F7F6F3`) with faint dot grid (`#E5E7EB`).
2. **Line Styles:**
   - Solid Lines ($1.5\text{px}$): Direct execution flow and system request paths.
   - Dashed Lines ($1.5\text{px}$): Optional model paths (Ollama/Groq) or asynchronous worker operations.
   - Red/Amber Paths: Active change dependency propagation.
3. **Badge Labels:** Minimalist rounded pills for edge labels (e.g., `[ Evidence Hop ]`).

---

## 7. Mathematical & Analytical Notations

When expressing graph algorithms, dependency reachability, or lexical scoring in documentation or UI inspect modals, use LaTeX notation:

* **Dependency Reachability:**
  $$\text{Reach}(v_0) = \{ v \in V \mid \exists \text{ path } v_0 \xrightarrow{\text{evidence}} v \}$$

* **Conflict Resolution Score:**
  $$S_{\text{conflict}} = \max_{i, j} \left( \text{Overlap}(P_i, P_j) \cdot \mathbb{I}(\text{Scope}_i = \text{Scope}_j) \right)$$

---

## 8. Tone of Voice & Copywriting Rules

* **Do:** Use clear, precise, declarative sentences ("The Auth API edit impacts 2 downstream services").
* **Don't:** Use AI buzzwords, vague superlatives, or market fluff ("Revolutionary ultra-smart cognitive engine").
* **Do:** Explicitly cite source files, line ranges, or commit hashes.
* **Don't:** Provide answers without backing citations.