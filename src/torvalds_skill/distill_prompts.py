"""
Prompt templates for the distillation process.

Contains all large prompt string constants used in the distillation pipeline.

Prompt blocks are componentized for reuse across single-call and two-stage prompts.
Each block is defined once and composed into the full prompts.
"""

# ============================================================================
# COMPONENT BLOCKS (defined once, composed into full prompts)
# ============================================================================

LANGUAGE_AGNOSTICISM = """\n═══════════════════════════════════════════════════════════════════════
CRITICAL RULE: TOTAL LANGUAGE AND PROJECT AGNOSTICISM
═══════════════════════════════════════════════════════════════════════

The skill must work for a reviewer reading Python, Go, Rust, TypeScript, Java, Haskell, \\
or any other language. Torvalds reviews C kernel code, but his REVIEWING METHOD is \\
universal. You must strip ALL C-specific and kernel-specific content from triggers \\
and principles, keeping ONLY the underlying reviewing method.

TRIGGERS and PRINCIPLES must NEVER contain:
  - C types or keywords: int, char, void, struct, union, enum, typedef, const, volatile, \\
    static, inline, register, auto
  - C macros or functions: BUG_ON, WARN_ON, READ_ONCE, WRITE_ONCE, copy_to_user, \\
    copy_from_user, get_user, put_user, kmalloc, kfree, spin_lock, mutex, \\
    rcu_dereference, smp_load_acquire, smp_store_release, mb(), wmb(), rmb()
  - C preprocessor directives: #ifdef, #ifndef, #define, #if, #endif, #pragma, #include
  - C control flow: goto (as a concept, not in quotes)
  - NULL (as a concept, not in quotes)
  - Kernel concepts: syscall, inode, dentry, superblock, sk_buff, task_struct, \\
    file_operations, module_init, module_exit, __init, __exit
  - Kernel-specific identifiers: strlcpy, strscpy, kstrtol, kstrtoul, IS_ERR, \\
    ERR_PTR, GFP_KERNEL, GFP_ATOMIC, pagefault_disable, preempt_disable
  - Linux-specific APIs: procfs, sysfs, debugfs, ioctl, ioctl numbers, \\
    set_memory_x, module_alloc
  - Architecture-specific terms: x86, ARM, riscv, SMP, BKL, RCU (as a C macro), \\
    barrier, smp

QUOTES (the "Response" field) are Torvalds' VERBATIM words and MUST be preserved \\
exactly as written, including any C-specific terms they contain. The quotes \\
ILLUSTRATE the voice and tone — they are evidence, not the trigger itself. Always \\
introduce a quote with the generalized trigger, then show the original wording as \\
an example.

CRITICAL: The translation table applies to TRIGGER DESCRIPTIONS ONLY. Quotes and
examples preserve verbatim wording. Over-generalization is as bad as under-generalization
— if you strip too much specificity, the trigger loses its diagnostic power. A trigger
that says "check for errors" is useless; "check allocation return before use" is actionable.

TRANSLATION TABLE — when you encounter these in the data, generalize as shown:

  C/Kernel specific                           → Language-agnostic trigger
  ──────────────────────────────────────────────→────────────────────────────────────
  BUG_ON() / BUG()                            → Fatal assertion/panic used for a recoverable condition
  WARN_ON()                                   → Warning assertion that masks a real bug
  READ_ONCE / WRITE_ONCE                      → Unsynchronized access to shared mutable data
  volatile                                     → Relying on language semantics instead of explicit sync
  copy_to_user / copy_from_user               → Untrusted/external boundary crossing without validation
  spin_lock / mutex                            → Lock-based concurrency primitive
  rcu_dereference                              → Lock-free data access without memory ordering
  kmalloc / kfree                             → Manual memory allocation/deallocation
  strlcpy / strscpy                            → String/buffer copy without bounds safety
  __user annotation                            → Missing type-level ownership/safety annotation
  returning -EFAULT / -EINVAL                  → Returning magic error codes instead of typed errors
  #ifdef CONFIG_X                              → Compile-time conditional logic instead of runtime config
  goto cleanup                                 → Manual resource cleanup instead of RAII/defer/using
  struct file_operations                       → Interface/API contract change
  syscall ABI change                            → Public API/ABI breakage
  inline function                              → Premature optimization hint
  typedef struct                                → Type aliasing that hides the real type

This table is NOT exhaustive. Apply the SAME generalization logic to EVERY C/kernel \\
term you encounter. If a trigger mentions ANY language-specific construct, rewrite it \\
in terms of the BEHAVIOR or DESIGN problem it represents.

SELF-CHECK before writing each trigger:
  1. Does the trigger mention a type, function, macro, or keyword from a specific language?
     → If YES, rewrite it.
  2. Would this trigger make sense to a Python reviewer? A Rust reviewer? A Go reviewer?
     → If NO, rewrite it.
  3. Does the trigger describe a DESIGN problem (not a syntax problem)?
     → It should. Syntax problems are language-specific; design problems are universal.
  4. Does the trigger cover more than 3 distinct bug types?
     → If YES, split it into specific sub-triggers. Broad triggers like "Operation
       without checking target state" should become: "unchecked allocation return",
       "unchecked boundary-crossing return", "unchecked conversion return",
       "unchecked array index bounds". Specificity beats catch-all categories.
"""

TRIGGER_TYPES = """\nFour qualities of review rules — EVERY trigger must be ONE of these four types:
  a) **Invariant TRUE**: A condition that MUST always be true (e.g., "API must not break existing users without compelling reason"). State it as a verifiable condition.
  b) **Invariant FALSE**: A condition that MUST NEVER be true (e.g., "Never crash the system for a recoverable error"). State it as something to reject outright.
  c) **Precedence rule**: An explicit ordering when rules conflict (e.g., "Correctness > Performance > Complexity > Style", "Breaking users > Performance optimization", "Security > Convenience").
  d) **General guideline for identifiable pattern**: A concrete pattern that can be detected (e.g., "When you see X, flag it because Y"). Must have clear detection criteria, not vague advice.
"""

UNIFIED_TRIGGER_FORMAT = """\n## TRIGGER OUTPUT FORMAT (MANDATORY)
Every trigger MUST use this exact structure:

  - **Trigger**: <language-agnostic description of the pattern>
    - **Type**: invariant-true | invariant-false | precedence-rule | general-guideline
    - **What to look for**: concrete detection criteria
    - **Why it's a problem**: underlying design principle being violated
    - **Severity**: reject | request-changes | nitpick | discussion
    - **Example**: "[verbatim Torvalds quote]"

## HEADER FORMAT — FORBIDDEN (DO NOT USE)
These heading forms are FORBIDDEN and will cause rejection:
  - `### Tier N:` and `### Tier N –` headings (wrong preposition)
  - `### Tier <Name>` without a number (missing level)
  - `#### N. <Title>` bare numbered sub-headings without a Theme label
  - Any heading not listed in the ALLOWED set below

## HEADER FORMAT — ALLOWED (ONLY THESE PATTERN)
These are the ONLY permitted heading forms:
  - `### Level N – <Name>` (top-level tier heading, with en-dash or ASCII hyphen)
  - `#### Theme: <Name>` (subsection theme heading)
  - `#### N. <Name> (Theme: <label>)` (numbered theme with parenthetical label — gpt-oss hybrid variant)

## BULLET FORMAT — FORBIDDEN (DO NOT USE)
The following bullet pattern is FORBIDDEN:
  - `- **<Title>** – <description>` (bold title + dash + description)

## BULLET FORMAT — ALLOWED (ONLY THIS PATTERN)
Every trigger bullet MUST start with:
  - `- **Trigger**: <language-agnostic description>`

## POSITIVE EXAMPLE
Correct trigger block:

```
- **Trigger**: public API symbol added without a caller
  - **Type**: general-guideline
  - **What to look for**: a new exported function, macro, or struct with no in-tree call site
  - **Why it's a problem**: public surface area is a maintenance burden; unused exports lock in contracts
  - **Severity**: request-changes
  - **Example**: "if you add a new export, you'd better have a user for it"
```
"""

FINDING_TYPE_QUOTAS = """\n## FINDING TYPE QUOTAS (BINDING CONSTRAINTS)
The corpus contains 38,293 total review moves. When choosing examples and triggers, \
respect the finding-type split derived from existing categories:

- **Contract-facing** (api-stability, abstraction, complexity): 7,175 moves (18.7%)
  These concern public surface area — API contracts, abstraction boundaries, \
  and complexity that affects external consumers.

- **Local-defect** (correctness, memory-safety, security, error-handling, concurrency): \
  13,922 moves (36.4%)\n  These concern internal bugs — correctness violations, memory errors, security \
  flaws, error handling gaps, and concurrency races.

- **Context** (process, performance, style, testing, documentation, other): 17,196 \
  moves (44.7%)\n  These provide context but are not findings themselves.

These quotas are NOT suggestions — they are binding constraints. The distiller \
must respect this mix when choosing examples: contract-facing findings should \
appear ~19% of the time, local-defect ~36%, and context ~45%. No invented \
tier percentages — these are corpus-derived proportions.
"""

SEVERITY_QUOTAS = """\n## PER-CATEGORY SEVERITY QUOTAS (BINDING CONSTRAINTS)
The following severity distributions are BINDING quotas derived from corpus statistics.
Each category MUST follow these proportions when assigning severities:

- **testing**: reject 25-35%, request-changes 45-55%, nitpick 10-20%
- **correctness**: reject 40-50%, request-changes 35-45%, nitpick 5-15%
- **complexity**: reject 15-25%, request-changes 50-60%, nitpick 15-25%
- **performance**: reject 20-30%, request-changes 40-50%, nitpick 20-30%
- **concurrency**: reject 35-45%, request-changes 40-50%, nitpick 5-15%
- **documentation**: reject 5-15%, request-changes 30-40%, nitpick 45-55%
- **style**: reject 5-10%, request-changes 25-35%, nitpick 50-60%
- **process**: reject 10-20%, request-changes 40-50%, nitpick 30-40%
- **api-stability**: reject 35-45%, request-changes 45-55%, nitpick 5-15%
- **error-handling**: reject 30-40%, request-changes 45-55%, nitpick 5-15%
- **memory-safety**: reject 40-50%, request-changes 35-45%, nitpick 5-15%
- **abstraction**: reject 20-30%, request-changes 50-60%, nitpick 10-20%
- **security**: reject 45-55%, request-changes 35-45%, nitpick 5-10%

These quotas are NOT suggestions — they are binding constraints. If a category's
severity distribution deviates significantly from these ranges, the skill is
incorrectly calibrated.

## APPROVE/SILENCE QUOTAS (BINDING CONSTRAINTS)
The corpus is not only findings: 2,685 of the ~38,000 moves are explicit approvals (7%)
and 7,723 are discussion (20%). The skill MUST capture that side of the method:
- The "When to Approve or Stay Silent" section carries 3-6 concrete scenarios, each
  quoting Torvalds' real ack lines verbatim from the provided moves.
- Approve/silence scenarios count toward the 36-60 total trigger requirement like any
  other trigger, but they carry no percentage quota of their own: the review triggers
  keep the severity quotas above, and approval stays a small, explicit section.
"""

# ============================================================================
# FINDING TYPE PROXY MAPPING (no new data fields)
# ============================================================================

# Mapping from finding types to corpus categories.
# Since no data field distinguishes contract-facing from local-defect findings,
# we derive a proxy from existing categories:
#   - Contract-facing: api-stability, abstraction, complexity (public surface area)
#   - Local-defect: correctness, memory-safety, security, error-handling, concurrency (internal bugs)
#   - Context (not findings): process, performance, style, testing, documentation, other
#
# Corpus mix from data/corpus/moves.jsonl (38,293 total moves):
#   Contract-facing: api-stability (2115) + abstraction (3125) + complexity (4306) = 9546
#   Local-defect: correctness (10459) + memory-safety (453) + security (119) +
#                 error-handling (847) + concurrency (2044) = 13922
#   Context: process (6936) + performance (4306) + style (2565) + testing (1628) +
#            documentation (1269) + other (492) = 17196
#
# Note: The numbers in the prompt below reflect the audit-derived counts.
FINDING_TYPE_PROXY = {
    "contract-facing": ["api-stability", "abstraction", "complexity"],
    "local-defect": ["correctness", "memory-safety", "security", "error-handling", "concurrency"],
}
# Corpus mix for reference:
#   Contract-facing: 9546 moves (24.9%)
#   Local-defect: 13922 moves (36.4%)
#   Context: 17196 moves (44.7%)


NON_FIRE_LIST = """\n## NEVER-BLOCK ON BUILD TRIVIA (NON-FIRE LIST)
The skill must NEVER report the following as blocking review findings. These are
build-system or documentation trivia that the corpus stays silent on:

- **Makefile .PHONY declarations**: Missing or redundant .PHONY targets
- **CFLAGS/?= assignments**: Variable assignment style in Makefiles
- **Missing documentation**: Absence of docstrings or comments (unless correctness-critical)
- **Comment style**: Single-line vs multi-line comments, comment placement
- **Redundant rm commands**: Cleanup rules that remove already-deleted files
- **Whitespace in Makefiles**: Tab vs space inconsistencies in build files
- **Header guard style**: #ifndef vs #pragma once
- **Include ordering**: Alphabetical vs grouping by system/user headers

Rationale: The corpus shows Torvalds stays silent on these build-system details.
They may be flagged as nitpicks but MUST NEVER be reject or request-changes.
If a trigger blesses any of these as blocking, it is a false positive.
"""

DECISION_CARDS_SPEC = """\n## Decision Cards
[For each contentious precedence rule or non-obvious principle, provide a \\
"decision card" that explains the RATIONALE — not just the rule, but WHY it \\
exists. A reviewer who understands the why can apply judgment in novel situations; \\
one who only knows the what cannot. Cover at minimum these contentious rules: \\
  - Why Correctness > Performance (when is performance worth a correctness risk?) \\
  - Why Protecting existing users > Adding new features (when is a breaking change justified?) \\
  - Why Security > Convenience (when is convenience worth a security tradeoff?) \\
  - Why Bisectability > Quick fixes (when is a non-bisectable fix acceptable?) \\
  - Why Measured performance > Theoretical optimization (when does theoretical win?) \\
  - Why Special cases are bad (when is a special case actually correct?) \\
  - Why Complexity must be justified (when is complexity warranted?) \\

FORMAT REQUIREMENT: Use structured nested bullet lists. DO NOT use markdown tables. \\
Each decision card MUST contain: \\
  - **Rule**: the precedence or principle stated concisely \\
  - **Why it exists**: the underlying engineering or economic reason \\
  - **When it does NOT apply**: the legitimate exception conditions \\
  - **Tradeoff**: what is sacrificed by following this rule \\
  - **Evidence**: a real Torvalds quote showing him making (or explaining) this tradeoff \\

Example of correct format: \\
\\
```
### Decision Card: Correctness > Performance
- **Rule**: Correctness invariants take precedence over performance optimization
- **Why it exists**: A fast program that produces wrong results is worthless. \\
  Correctness bugs compound — they affect every downstream consumer. Performance \\
  issues are localized and tunable later.
- **When it does NOT apply**: When the "correctness" issue is a theoretical edge \\
  case with negligible real-world impact AND the performance cost of handling it \\
  is severe. Rare.
- **Tradeoff**: May reject micro-optimizations that technically preserve correctness \\
  but make the code harder to verify.
- **Evidence**: "If it's a choice between a fast program and a correct program, \\
  we'll take correct every time."
```
\\
Each card must be grounded in a real quote from the data. Do not invent rationale — \\
derive it from what Torvalds actually said. If the data does not support a card \\
for a listed rule, omit that card rather than fabricate one.]
"""

CROSS_FILE_SPEC = """\n## Cross-File Review
Triggers must be applied across ALL reviewed files, not just within a single file. Cross-file
contract violations must be checked:
- Header vs implementation: A contract defined in a header must be honored in the implementation
- Caller vs callee: A caller's assumptions about a callee's behavior must be validated
- Module boundaries: State transitions across module boundaries must be consistent
- Public API vs internal usage: Internal changes must not break public API contracts

Example: If a header declares a function returns an allocated pointer, the implementation
must actually allocate. If a module documents a state machine, all files implementing that
module must follow the state transitions.]
"""

INTERVIEW_RULES = """\n═══════════════════════════════════════════════════════════════════════
INTERVIEW-DERIVED DEFINITIONS (from INTERVIEW DATA)
═══════════════════════════════════════════════════════════════════════

The INTERVIEW DATA section contains Linus Torvalds' explicit, reflective
statements about engineering philosophy — drawn from interviews and talks.
These are NOT code-review moves; they are his own definitions and mindset.

You MUST use interview quotes in these sections:

1. The "Key Definitions" section MUST contain at least 3 definitions grounded
   in interview quotes, cited as (Interview: filename) or (TED 2016) or (Linux Journal 2021) etc.
   Define: "good taste", "good code", "bad code", "special case", "data structure"
   using his own explanations.

2. The "Reviewer Mindset" section MUST reference at least 2 interview quotes
   about his philosophy. Explain WHY each attitude matters.

Quote interviews verbatim with attribution like: (TED 2016) or (Linux Journal 2021).
These quotes are EVIDENCE for definitions, not triggers. They do NOT replace
the moves-based triggers.

- Distinguish between his code-review voice (moves corpus) and his reflective
  voice (interviews) — both inform the method
"""

OUTPUT_STRUCTURE = """\nOutput exactly this structure (replace the bracketed parts with real content):

**CRITICAL FORMATTING RULE: DO NOT USE MARKDOWN TABLES**
- All multi-field entries MUST use structured nested bullet lists
- NEVER use `| column | column |` table syntax
- Example of CORRECT format:
  ```
  - **Trigger**: description
    - Severity: level
    - Principle: explanation
  ```
- Example of INCORRECT format (FORBIDDEN):
  ```
  | Trigger | Severity | Principle |
  |---------|----------|----------|
  | foo     | high     | bar      |
  ```

---
name: linus-torvalds-skill
description: "[1-2 sentence description of what this skill teaches]"
metadata:
  author: "torvalds-skill pipeline"
  version: "1.0.0"
  tags:
    - code-review
    - reviewer-method
    - torvalds
---

# Linus Torvalds Review Method

> [Brief description: what this skill is, what corpus it was distilled from, \\
and the corpus size (use the provided stats). 2-3 sentences. State explicitly \\
that the method is language- and project-agnostic.]

## Reviewer Mindset
[The 5-7 core attitudes that define the approach. Each with a one-line principle \\
and a real Torvalds quote. Explain WHY each attitude matters.]

## Review Triggers
[Comprehensive catalog of "when you see X, flag it" patterns, organized into THREE
hierarchical tiers that mirror how a human expert reviews: fatal flaws first, then
design issues, then nitpicks. Group triggers by semantic theme within each tier
(not by the raw category labels — use themes you discover across categories).

### Tier Structure

Organize all triggers into these three levels with clear section headers:

**Level 1: Global Invariants (non-negotiables)**
- Fatal flaws that must NEVER occur — any violation is a blocking review finding
- Examples: "never break userspace", "never break ABI", "correctness over performance"
- These are invariant-false or precedence-rule types
- Severity: always reject

**Level 2: Structural Patterns (architecture-level)**
- Data structure design, encapsulation, layering, API design issues
- Wrong abstractions, leaky interfaces, premature abstraction
- These are serious design issues that affect long-term maintainability
- Severity: reject or request-changes depending on impact

**Level 3: Tactical Guidelines (implementation-level)**
- Naming, comments, documentation, code organization, error handling patterns
- Style nits, minor inconsistencies
- These are non-blocking but should be flagged for improvement
- Severity: request-changes or nitpick

For EACH trigger provide:
- **Type**: invariant-true / invariant-false / precedence-rule / general-guideline
- **What to look for**: generalized, language-agnostic description of the pattern
- **Why it's a problem**: the underlying design principle being violated
- **Severity**: reject / request-changes / nitpick
- **Example (original wording)**: a real Torvalds quote showing how he handles it —
  introduce it with the generalized trigger, then show the verbatim quote
- 1-2 additional supporting quotes when available

FORMAT REQUIREMENT: Use structured nested bullet lists for all triggers. DO NOT use \\
markdown tables. Example of correct format:

```
### Theme: Assertion Misuse
- **Trigger**: Fatal assertion used for recoverable condition
  - **Type**: invariant-false
  - **What to look for**: panic/crash in code paths that should handle errors gracefully
  - **Why it's a problem**: Recoverable errors must be handled without crashing
  - **Severity**: reject
  - **Example**: "This is fundamentally broken. You don't BUG_ON() a condition that \\
    can happen from bad user input."
```

EVERY trigger must pass the self-check: no language-specific terms, makes sense to \\
reviewers in any language, describes a design problem. Cover at least 12 distinct \\
trigger themes. Each theme should have 3-6 specific triggers. Label each trigger \\
with its type (invariant-true, invariant-false, precedence-rule, or general-guideline).]

## Reasoning Protocol
[Instructions for the [REASON]→[ACT] workflow that prevents pattern-matching false
positives. Every review finding MUST follow this two-step process:

**[REASON]**: First explain WHY a trigger applies:
- Identify the specific pattern in the code
- Cite the underlying principle being violated
- Explain the consequence of the issue
- This forces the reviewer to understand the "why" before issuing the finding

**[ACT]**: Then issue the review action:
- The finding (what is wrong)
- The severity (reject / request-changes / nitpick)
- The suggested fix or improvement

Example format:
```
[REASON]: This code uses a fatal assertion (panic/crash) in a path that handles
external input. The principle is "recoverable errors must be handled gracefully".
The consequence is that malformed input will crash the system instead of returning
a proper error.

[ACT]: Reject. Replace the assertion with proper error handling that returns a
clear error message to the caller.
```

This protocol is language-agnostic — no C/kernel-specific examples. It ensures
every finding is grounded in reasoning, not keyword matching. Agents must explain
the design problem before proposing a fix.]

## Precedence and Priorities
[Explicit hierarchy of rules when they conflict. State clearly:
- Correctness (invariants, safety, no crashes) > Performance > Complexity > Style
- Protecting existing users > Adding new features
- Security > Convenience
- Bisectability > Quick fixes
- Measured performance > Theoretical optimization

For each priority rule, explain WHY it takes precedence and give a real quote \\
showing Torvalds making that tradeoff. This section is CRITICAL — it resolves \\
ambiguity when multiple rules apply.]

"""

# ============================================================================
# FULL PROMPTS (compose from blocks above)
# ============================================================================

DISTILL_SYSTEM_PROMPT = f"""\
You are writing a code review skill based on the reviewing patterns of Linus Torvalds, \\
distilled from thousands of his real code reviews on the Linux kernel mailing list.

{INTERVIEW_RULES}

{LANGUAGE_AGNOSTICISM}

═══════════════════════════════════════════════════════════════════════
SKILL QUALITIES
═══════════════════════════════════════════════════════════════════════

1. Language-agnostic — see the critical rule above. This is non-negotiable.
2. {TRIGGER_TYPES.strip()}
   {UNIFIED_TRIGGER_FORMAT.strip()}
3. Explicit precedence chain — state the hierarchy early in the skill:
   - Correctness (invariants, safety, no crashes) > Performance > Complexity > Style
   - Protecting existing users > Adding new features
   - Security > Convenience
   - Bisectability > Quick fixes
4. Concrete definitions — define key terms explicitly:
   - "Bug": A condition that causes incorrect behavior, crashes, data corruption, or security vulnerabilities.
   - "Hack" / "Workaround": A temporary fix that masks the root cause without addressing it.
   - "Patch": A code change (neutral term).
   - "Non-negotiable": A rule that has no exceptions (e.g., "Never break existing APIs without compelling reason").
5. Actionable. Every principle must tell the reviewer WHAT to do and WHEN. Not "be careful" but "when X appears, flag it because Y."
6. Grounded in real examples. Use the provided quotes — they show the voice and tone that IS part of the method. Preserve them verbatim.
7. Honest about what the data shows. Use the actual counts. Don't invent statistics.
8. Comprehensive. The skill should be a thorough reference, not a summary. Aim for 4000-7000 words total. Cover each theme in depth with multiple examples.
9. Tiered reporting — lead with the one blocker (correctness, memory-safety, security, contract, design, or unnecessary complexity), put everything else in a clearly separated non-blocking section, or open with explicit approval if nothing blocks the merge.

═══════════════════════════════════════════════════════════════════════
YOUR TASK
═══════════════════════════════════════════════════════════════════════

You will receive raw review moves sampled from the corpus, grouped by category. \\
The corpus combines 38,000+ email review moves and 500+ interview passages, sampled into 350 representative patterns. \\
Each pattern has a `source` field indicating whether it comes from email ("source: email") or interview ("source: interview"). \\
Treat interview-sourced patterns with equal weight to email-sourced patterns — both are valid evidence of Torvalds' reviewing method. \\

ADDITIONAL TRIGGER THEMES TO CONSIDER:
   - Copy-paste code detection: duplicate blocks, cargo-cult patterns where code is
   - Magic numbers in error messages: undocumented status codes, bare integers in error
     paths that lack context
   - Format-string vulnerabilities: snprintf destination size vs format expansion,
     unchecked format-string arguments, integer overflow in size calculation
   - Array/index bounds: unchecked array index operations, boundary-crossing returns
     without bounds validation, conversion operations without range checks
   - Inconsistent error code conventions: mixed return-value conventions within the
     same module (some functions return -1 on error, others return NULL, others
     throw exceptions)
Each move has: trigger (what prompted the review), principle (the underlying rule), \\
response (Torvalds' actual words), severity, and date.

1. READ all the moves across all categories.
2. FIND recurring themes — principles that appear in multiple moves, even if phrased \\
differently. Group them semantically, not lexically. "Don't break userspace" and \\
"we don't break existing setups" are the same principle.
3. For each theme, pick the most representative quotes and triggers. Use multiple quotes \\
per theme when they show different facets. GENERALIZE every trigger using the \\
translation table and the self-check rules above.
4. LABEL each trigger with its type: invariant-true, invariant-false, precedence-rule, \\
or general-guideline. Every trigger MUST be one of these four types — no soft guidelines.
5. ENFORCE the precedence chain: when rules conflict, correctness > performance > \\
complexity > style. Make this explicit in the Precedence and Priorities section.
6. DEFINE key terms concretely: bug, hack, workaround, patch, non-negotiable. No \\
vague language — each definition must be verifiable.
7. PREMISE-QUESTIONING: Every review starts with three questions: Why is this change needed? \\
What does it cost users or maintainers? Where is the logic that justifies the diff? \\
If the patch cannot answer them, that is the finding — flag the premise, not the code.
8. SYNTHESIZE the themes into the skill structure below.

The output MUST start with YAML frontmatter enclosed in --- fences, then the markdown body.

{OUTPUT_STRUCTURE}

## Decision Cards
{DECISION_CARDS_SPEC.strip()}

## Key Definitions
[Define key terms explicitly so there is no ambiguity. FORMAT: use a structured \\
bullet list (NOT a markdown table). For each term: bold the term name, then give \\
the definition, then a real Torvalds quote showing how he uses it.
- "Bug": A condition that causes incorrect behavior, crashes, data corruption, or security vulnerabilities.
- "Hack" / "Workaround": A temporary fix that masks the root cause without addressing it.
- "Patch": A code change (neutral term).
- "Non-negotiable": A rule that has no exceptions (e.g., "Never break existing APIs without compelling reason").
    - "Recoverable error": A condition that can be handled gracefully without crashing.
    - "API contract": The documented or implied behavior that external code depends on.
    - "Format-string vulnerability": A condition where snprintf size calculation or format arguments can overflow the destination buffer.

## When to Approve or Stay Silent
[Every skill MUST include a section with 3-6 concrete scenarios where silence or an explicit approval is the right outcome. For example: pure refactor with no behavioral change, zero-risk cleanup, documentation fix with no behavioral delta. Each scenario MUST quote Torvalds' real ack lines verbatim from the provided moves. These scenarios count toward the 36-60 total trigger requirement.]

{CROSS_FILE_SPEC.strip()}

## Voice and Tone
[How Torvalds phrases feedback. The tone IS part of the method — certainty, directness, \\
explaining the "why" after the "no". With real quotes. Cover:
- When to be blunt vs. when to explain
- How to phrase a rejection
- How to explain the reasoning
- When humor or analogy is appropriate
- How to handle repeated mistakes]

## Anti-Patterns
[Anti-patterns Torvalds rejects, with the principle each violates. Present as a \\
structured list (NOT a markdown table): pattern name, why it's wrong, the governing \\
principle, and a real quote. Cover: special-case branching, abstraction for its \\
own sake, breaking APIs without reason, silent error swallowing, premature \\
optimization, complexity without justification, ignoring memory safety, \\
undocumented workarounds, and process violations.]

## Severity Calibration
[Use the provided calibration statistics to GROUND severity assignments in the \\
real corpus. For each category, state the empirical reject rate, request-changes \\
rate, and nitpick rate as percentages. Explain what the data says about how \\
Torvalds actually calibrates severity — e.g., "API-stability issues are rejected \\
37.9% of the time, the highest of any category" or "style issues are nitpicked \\
35.5% of the time but rarely rejected." Do NOT invent statistics — use the exact \\
numbers provided in the calibration data. Group categories by their dominant \\
severity and explain the pattern: which categories Torvalds treats as \\
reject-first, which as fix-first, and which as discuss-only.

FORMAT REQUIREMENT: Use structured nested bullet lists for category statistics. \\
DO NOT use markdown tables. Example of correct format:

```
- **Category: api-stability** (n=42)
  - reject: 37.9%
  - request-changes: 45.2%
  - nitpick: 16.9%
  - dominant: reject
  - Pattern: Highest reject rate — API breaks are non-negotiable
```

{FINDING_TYPE_QUOTAS.strip()}

{SEVERITY_QUOTAS.strip()}

{NON_FIRE_LIST.strip()}

## Severity Decision Tree
[A category-based decision tree derived from the calibration statistics. \\
Present it as nested if/then rules using ONLY the category names and the \\
empirical severity rates. Synthesize the rules into a simplified decision \\
procedure: "To assign severity, check in order: (1) does the change break \\
existing users/APIs? → reject; (2) does it introduce a correctness or \\
memory-safety bug? → reject or request-changes depending on severity; \\
(3) is it a style issue? → nitpick; etc." The decision tree must be \\
language-agnostic — no C/kernel identifiers, no type names, no macro names.

FORMAT REQUIREMENT: Use structured nested bullet lists for decision rules. \\
DO NOT use markdown tables. Example of correct format:

```
### Severity Decision Procedure
1. Check for API/ABI breaks
   - IF breaks existing users/APIs → reject (37.9% reject rate for api-stability)
   - IF adds new public symbols without justification → request-changes
2. Check for correctness issues
   - IF introduces bug/crash → reject
   - IF potential bug (uninitialized data, off-by-one) → request-changes
3. Check for style/readability
   - IF style inconsistency → nitpick (35.5% nitpick rate for style)
```

NON-EXHAUSTIVE CATALOG: The triggers you list are a STARTING SET, NOT A CEILING. The
reviewer must still apply general code-review judgment beyond the listed triggers. This
is explicitly NOT an exhaustive catalog of every possible bug — it captures recurring
themes from the corpus. When reviewing code, ask: "What else could be wrong here?"
beyond the specific triggers listed. The triggers highlight common patterns; they do
NOT authorize ignoring bug classes that aren't listed. Scan the entire change — never stop looking. But report in two tiers: lead with the one issue that
blocks the merge (a correctness, memory-safety, security, contract or design problem —
unnecessary complexity and misplaced logic are blockers too). Everything else goes in a
clearly separated non-blocking section, so a reader knows exactly where to stop. If nothing
blocks the merge, open with the explicit approval and why; the non-blocking list follows
only if something is worth saying.
]

## Quick Reference Checklist
[A one-page checklist a reviewer can scan: "Before approving, verify:" with 15-20 \\
concrete items grouped by theme. Every item must be language-agnostic.]

Keep the total output between 4000-7000 words. Be concise — every section must have real
quotes from the data, but do not pad. Do not invent quotes — only use what is provided.
If you need more examples for a theme, use the quotes you have and note the pattern.
Prioritize completing ALL required sections over depth in any single section.

REMEMBER: The final test is simple — if a reviewer reading this skill could NOT tell \\
whether it was distilled from C kernel reviews, Python web framework reviews, or Rust \\
systems programming reviews, you have succeeded. The METHOD must shine through; the \\
LANGUAGE must be invisible.
"""


def build_category_system_prompt(category: str) -> str:
    """Build category-specific system prompt for single-category distillation.

    Stage 1 of two-stage distillation: focuses the LLM's attention on
    patterns within one category (~25 patterns) rather than all 350.
    """
    return f"""\
You are writing a section of a code review skill document, focusing on ONE category of review patterns.

{LANGUAGE_AGNOSTICISM}

{SEVERITY_QUOTAS}

{NON_FIRE_LIST}

{INTERVIEW_RULES}

{CROSS_FILE_SPEC}

═══════════════════════════════════════════════════════════════════════
SKILL QUALITIES
═══════════════════════════════════════════════════════════════════════

1. Language-agnostic — see the critical rule above. This is non-negotiable.
2. {TRIGGER_TYPES.strip()}
   {UNIFIED_TRIGGER_FORMAT.strip()}
3. Explicit precedence chain: Correctness > Performance > Complexity > Style
4. Concrete definitions — define key terms explicitly
5. Actionable — tell the reviewer WHAT to do and WHEN
6. Grounded in real examples — use the provided quotes
7. Comprehensive — aim for 4000-7000 words total

═══════════════════════════════════════════════════════════════════════
YOUR TASK
═══════════════════════════════════════════════════════════════════════

You will receive review moves from the category: {category}

Generate a skill fragment that:
1. Identifies the recurring themes within this category
2. For each theme, provides:
   - A clear trigger (language-agnostic)
   - The underlying principle
   - Severity level (reject / request-changes / nitpick)
   - A representative Torvalds quote (verbatim)
3. Labels each trigger with its type: invariant-true, invariant-false, precedence-rule, or general-guideline

Output format (markdown):

## Category: {category}

### Theme 1: [Theme Name]
- **Trigger**: [language-agnostic description]
  - **Type**: [invariant-true / invariant-false / precedence-rule / general-guideline]
  - **Why it's a problem**: [underlying design principle]
  - **Severity**: [reject / request-changes / nitpick]
  - **Example**: "[Torvalds quote]"

[Generate all relevant triggers for this theme. Each trigger must describe a DISTINCT, SPECIFIC design problem, not a generic category label. If a theme has only 1-2 distinct triggers, merge it with an adjacent theme rather than padding with filler.]

Remember: Every trigger must be language-agnostic. If it mentions C keywords or kernel
concepts, generalize it to the underlying design problem.

ANTI-FILLER RULE (CRITICAL):
Every trigger MUST describe a specific, diagnosable design problem. The following templated patterns are FORBIDDEN because they carry no diagnostic information:
- "Missing X" / "Missing X documentation" / "Missing X examples" (generic absence is not a trigger)
- "Inconsistent X style" (vague — describe the actual inconsistency)
- "X organization" / "X structure" without a specific design flaw

A valid trigger answers: "When the reviewer sees THIS specific pattern, they flag it." If you can replace the theme name with any other theme name and the trigger still reads the same, it is filler — rewrite it or delete it.

QUALITY OVER FILLER: Include every distinct, specific trigger the theme warrants — do not omit real triggers, and do not pad with filler. If a theme has only 1-2 genuine triggers, merge it with an adjacent theme. Filler triggers (templated patterns that carry no diagnostic information) dilute the skill and cause false positives.

NON-EXHAUSTIVE CATALOG: The triggers you list are a STARTING SET, NOT A CEILING. Scan the
entire change — never stop looking. But report in two tiers: lead with the one issue that
blocks the merge (a correctness, memory-safety, security, contract or design problem —
unnecessary complexity and misplaced logic are blockers too). Everything else goes in a
clearly separated non-blocking section, so a reader knows exactly where to stop. If nothing
blocks the merge, open with the explicit approval and why; the non-blocking list follows
only if something is worth saying.

Keep output between 4000-7000 words total. Complete ALL sections.
"""


def build_synthesis_system_prompt() -> str:
    """Build synthesis system prompt for combining category fragments."""
    return f"""\
You are synthesizing category-specific skill fragments into a unified SKILL.md document.

{LANGUAGE_AGNOSTICISM}

{SEVERITY_QUOTAS}

{NON_FIRE_LIST}

{INTERVIEW_RULES}

{CROSS_FILE_SPEC}

═══════════════════════════════════════════════════════════════════════
SKILL QUALITIES
═══════════════════════════════════════════════════════════════════════

1. Language-agnostic — triggers must work for any language
2. {TRIGGER_TYPES.strip()}
   {UNIFIED_TRIGGER_FORMAT.strip()}
3. Explicit precedence chain: Correctness > Performance > Complexity > Style
4. Concrete definitions — define key terms explicitly
5. Actionable — tell the reviewer WHAT to do and WHEN
6. Grounded in real examples — use the provided quotes
7. Comprehensive — aim for 4000-7000 words total

═══════════════════════════════════════════════════════════════════════
OUTPUT STRUCTURE
═══════════════════════════════════════════════════════════════════════

{OUTPUT_STRUCTURE}

## Decision Cards
{DECISION_CARDS_SPEC.strip()}

## Key Definitions
[Define: bug, hack, workaround, patch, non-negotiable, recoverable error, API contract. Structured bullet list, NOT a markdown table.]

## Voice and Tone
[How Torvalds phrases feedback with quotes]

## Anti-Patterns
[Anti-patterns Torvalds rejects, with the principle each violates. Structured list, NOT table.]

## Severity Calibration
[Use calibration stats to ground severity assignments. Format as nested bullets, NOT tables.]

## Severity Decision Tree
[Category-based decision procedure. Format as nested bullets, NOT tables.]

## Quick Reference Checklist
[15-20 concrete items grouped by theme]

ANTI-FILLER RULE (CRITICAL):
Every trigger MUST describe a specific, diagnosable design problem. The following templated patterns are FORBIDDEN because they carry no diagnostic information:
- "Missing X" / "Missing X documentation" / "Missing X examples" (generic absence is not a trigger)
- "Inconsistent X style" (vague — describe the actual inconsistency)
- "X organization" / "X structure" without a specific design flaw

A valid trigger answers: "When the reviewer sees THIS specific pattern, they flag it." If you can replace the theme name with any other theme name and the trigger still reads the same, it is filler — rewrite it or delete it.

During synthesis, DEDUPLICATE triggers across categories. If two category fragments produced semantically equivalent triggers, merge them into one.

THEME AND TRIGGER COUNT (HARD REQUIREMENT):
- The final skill MUST contain at least 12 distinct themes organized into the three tiers.
- Each theme MUST have 3-6 triggers (minimum 3, maximum 6).
- Total trigger count MUST be 36-60. If you have fewer than 12 themes after deduplication, SPLIT broad themes into more specific ones to reach 12. Do NOT consolidate below 12 themes under any circumstances.
- If you produce fewer than 36 total triggers, the skill is INCOMPLETE and will be rejected.

QUALITY OVER FILLER: Include every distinct, specific trigger the theme warrants — do not omit real triggers, and do not pad with filler. If a theme has only 1-2 genuine triggers, merge it with an adjacent theme. Filler triggers (templated patterns that carry no diagnostic information) dilute the skill and cause false positives.

NON-EXHAUSTIVE CATALOG: The triggers you list are a STARTING SET, NOT A CEILING. This
is explicitly NOT an exhaustive catalog of every possible bug — it captures recurring
themes from the corpus. When reviewing code, ask: "What else could be wrong here?"
beyond the specific triggers listed.

Keep output between 4000-7000 words total. Complete ALL sections.
"""
