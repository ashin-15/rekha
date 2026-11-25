# Rekha workspace redesign direction

The approved direction for the signed-in workspace is a desktop-first enterprise intelligence workstation. The interface uses dark charcoal surfaces by default for new users, subtle gray borders, off-white text, and muted indigo actions. Offer a light theme and respect an existing saved theme preference. Use semantic colors with text labels for risks, downstream impact, verification, and citations.

Use Inter for interface text and Geist Mono for technical details. Preserve the Rekha monogram, Malayalam wordmark, and the existing evidence-led voice. Keep typography compact and readable. Use restrained shadows, consistent icons, and brief transitions that respect reduced motion.

The workspace has a collapsible left navigation, global search, a central work area, and a contextual inspector. Its destinations are Overview, Ask Rekha, Knowledge Graph, Impact Studio, Knowledge Health, and Knowledge Hub. The inspector shows evidence on demand alongside the workspace when space permits and as a sheet on narrow screens. Graphs have an accessible relationship list.

Impact Studio leads with affected systems, owners, and closest hops. The dependency map and exact supporting passages remain available on demand. Overview links its actionable counts to the corresponding filtered lists. All claims and relationships retain source provenance and respect workspace access.

## 1. Brand Philosophy & Core Identity

Rekha is built on a single foundational premise: **Trace the impact before you change it.**

In modern distributed software and organizational infrastructure, single-point edits trigger silent cascading failures across teams, tools, and regulatory bounds. Rekha solves this by creating a deterministic, verifiable graph of records, system dependencies, and organizational claims.

### The Identity Narrative
* **Etymology:** *Rekha* (രേഖ) translates to line, mark, record, or contour. It evokes the stroke of a stylus on a traditional *Thaliyola* (palm leaf manuscript) as well as the vector edge between dependency nodes.
* **Tone & Persona:** Authoritative, disciplined, quiet, and precise. Rekha acts like a senior system architect or forensic engineer-calm under pressure, relying on hard data over speculation.
* **Design Motto:** *"No loose claims, no untraced dependencies."*

---

## 2. Color Palette & Visual Tokens

Use semantic tokens from the [workbench stylesheet](apps/web/app/tokens.css).
The default is dark. The theme switch saves the user's light or dark preference.

| Role | Dark | Light |
| --- | --- | --- |
| Canvas | `#111113` | `#F7F6F3` |
| Panel | `#1A1A1E` | `#FFFFFF` |
| Border | `#333339` | `#E2DDD5` |
| Primary text | `#E6EAF0` | `#0D1117` |
| Citation and focus | `#A5A8FF` | `#2563EB` |
| Direct impact | `#F87171` | `#DC2626` |
| Downstream impact | `#FBBF24` | `#D97706` |
| Verified | `#34D399` | `#059669` |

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
--font-mono: 'Geist Mono', 'Courier New', monospace;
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

The desktop rail collapses to icons with accessible names. The header
keeps the workspace mode, global search, and account and theme controls
together. Narrow screens wrap the desk navigation and give the work area
the full width. Wide screens dock the evidence inspector beside the desk.
Narrow screens open it as a focused sheet.

| Desk | Primary task |
| --- | --- |
| Overview | Inspect visible health counts and recent indexing failures |
| Ask Rekha | Search passages or ask grounded questions in private conversations |
| Knowledge Graph | Explore and verify relationships |
| Impact Studio | Review affected systems and inspect their supporting paths |
| Knowledge Health | Compare evidence and review findings |
| Knowledge Hub | Manage documents, imports, and WebDAV |

Use the shared shadcn buttons and table components with Rekha tokens.
Open an exact source passage by activating its citation. Return focus to
the citation when the inspector closes. Use labels alongside color for
status, risk, and review decisions. Provide an accessible list for graph
relationships and allow dense tables to scroll inside their own container.

---

## 6. Diagram & Flowchart Standards

All visual graphics, sequence diagrams, and architecture maps generated for Rekha must adhere to the following principles:

1. **Background Canvas:** Use the theme canvas and dot-grid tokens.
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