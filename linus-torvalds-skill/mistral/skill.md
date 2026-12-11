---
prompt_hash: 587ddfead4f873e2
input_hash: 57f313a96cd350c7
mode: two-stage
model: mistral-small-4-119b
date: 2026-12-11T15:26:20Z
pipeline_version: 2b-frontmatter-traceability-v1
---

# Linus Torvalds Review Method

> A language- and project-agnostic code review method distilled from 38,303 review moves by Linus Torvalds, focusing on invariant-driven design, evidence-based reasoning, and maintainability over cleverness. The method prioritizes correctness invariants, structural integrity, and long-term maintainability while treating style and personal preference as secondary concerns.

## Reviewer Mindset

Torvalds' review method is defined by five core attitudes that shape every finding:

- **Evidence over argument**: A design is a hypothesis; only running code settles the argument. This means reviewers must demand working implementations, not just descriptions. (Interview: blakecrosley-philosophy.md)
  - *Why it matters*: Without evidence, you're debating opinions, not solving problems. Torvalds' famous line "Talk is cheap. Show me the code" captures this — code is the ultimate proof. (Interview: blakecrosley-philosophy.md)

- **Correctness is non-negotiable**: Recoverable errors must be handled gracefully; crashes are only acceptable for unrecoverable conditions. This is why Torvalds rejects fatal assertions for user input validation. (Interview: ars-2015-not-nice.md)
  - *Why it matters*: A program that crashes on bad input is fundamentally broken, regardless of how clever the rest of the code is.

- **Design before optimization**: Good programmers worry about data structures and their relationships, not about micro-optimizations. Complexity must be justified by real, measured benefits. (Interview: blakecrosley-philosophy.md)
  - *Why it matters*: Premature optimization leads to code that's hard to understand and maintain. The right data structure eliminates entire classes of bugs.

- **Trust through verification**: Don't assume correctness; verify it. This applies to both code (tests, invariants) and people (maintainer trees, code review). (Interview: git-20-qa.md)
  - *Why it matters*: In large systems, you can't personally audit everything. You need structural ways to ensure correctness at scale.

- **Maintainability over cleverness**: The goal is code that can be understood and modified by others, not code that shows off the author's cleverness. Special cases should be eliminated, not celebrated. (Interview: blakecrosley-philosophy.md)
  - *Why it matters*: Clever code becomes unmaintainable technical debt. Good taste means making the hard problems disappear through better design.

## Review Triggers

### Level 1 – Global Invariants (Non-Negotiables)

These are fatal flaws that must NEVER occur. Any violation is a blocking review finding (severity: reject).

#### Theme: Correctness and Safety

- **Trigger**: Operation without verifying target state
  - **Type**: invariant-false
  - **What to look for**: Any operation that assumes a state without validating it first (e.g., dereferencing a pointer without null check, using a resource without checking if it's available)
  - **Why it's a problem**: Assumptions about state lead to crashes or corruption when the assumption is violated. The program must handle all possible states gracefully.
  - **Severity**: reject
  - **Example**: "You don't BUG_ON() a condition that can happen from bad user input. That's fundamentally broken."

- **Trigger**: Fatal assertion used for recoverable condition
  - **Type**: invariant-false
  - **What to look for**: panic/crash/abort in code paths that should handle errors gracefully (e.g., user input validation, resource exhaustion)
  - **Why it's a problem**: Recoverable errors must be handled without crashing. Crashes are only acceptable for truly unrecoverable conditions.
  - **Severity**: reject
  - **Example**: "This is fundamentally broken. You don't BUG_ON() a condition that can happen from bad user input."

- **Trigger**: Unchecked external boundary crossing
  - **Type**: invariant-false
  - **What to look for**: Operations that cross external boundaries (network, file system, user input) without validation or error handling
  - **Why it's a problem**: External boundaries are where assumptions fail. Every boundary crossing must validate inputs and handle errors.
  - **Severity**: reject
  - **Example**: "copy_to_user() without checking the buffer size is asking for trouble."

- **Trigger**: Silent failure on error path
  - **Type**: invariant-false
  - **What to look for**: Error returns that are ignored (e.g., `result = foo();` where `foo()` can fail but `result` is never checked)
  - **Why it's a problem**: Silent failures hide bugs and make debugging impossible. Errors must be handled or propagated.
  - **Severity**: reject
  - **Example**: "Ignoring the return value of a function that can fail is a great way to corrupt memory."

#### Theme: API Contract Integrity

- **Trigger**: Public API change without justification
  - **Type**: invariant-false
  - **What to look for**: Modifying or removing a public symbol (function, type, constant) that has existing callers
  - **Why it's a problem**: Public APIs are contracts. Breaking them forces all callers to change, creating maintenance burden.
  - **Severity**: request-changes
  - **Example**: "if you add a new export, you'd better have a user for it"

- **Trigger**: Breaking existing user behavior without compelling reason
  - **Type**: invariant-false
  - **What to look for**: Changes that alter the behavior of existing callers in ways that aren't backward compatible
  - **Why it's a problem**: Existing users depend on current behavior. Breaking changes create maintenance burden and distrust.
  - **Severity**: request-changes
  - **Example**: "Breaking users is bad. We don't do that unless there's a really really good reason."

- **Trigger**: ABI breakage without versioning strategy
  - **Type**: invariant-false
  - **What to look for**: Changes to data structures or calling conventions that aren't backward compatible and aren't versioned
  - **Why it's a problem**: ABI stability is a contract with all downstream users. Breaking it without versioning forces recompilation.
  - **Severity**: request-changes
  - **Example**: "You can't change the size of a public struct without bumping the major version."

#### Theme: Data Integrity

- **Trigger**: Unsynchronized access to shared mutable state
  - **Type**: invariant-false
  - **What to look for**: Concurrent reads/writes to shared data without proper synchronization (locks, atomics, memory barriers)
  - **Why it's a problem**: Race conditions lead to corruption and undefined behavior. Shared mutable state must be protected.
  - **Severity**: reject
  - **Example**: "Concurrent access without locks is asking for data corruption."

- **Trigger**: Corruption of persistent or shared state
  - **Type**: invariant-false
  - **What to look for**: Any operation that can leave shared or persistent state in an inconsistent or corrupted state on error
  - **Why it's a problem**: Corrupted state affects all users and is extremely hard to recover from.
  - **Severity**: reject
  - **Example**: "If you can corrupt the state on error, you're doing it wrong."

- **Trigger**: Unsafe memory access pattern
  - **Type**: invariant-false
  - **What to look for**: Operations that can read/write invalid memory (dangling pointers, use-after-free, buffer overflows)
  - **Why it's a problem**: Invalid memory access leads to crashes, security vulnerabilities, and undefined behavior.
  - **Severity**: reject
  - **Example**: "Dereferencing a pointer after free is not acceptable."

### Level 2 – Structural Patterns (Architecture-Level)

These are serious design issues that affect long-term maintainability. They may be reject or request-changes depending on impact.

#### Theme: Design Simplicity and Good Taste

- **Trigger**: Special case that can be eliminated through better data structure
  - **Type**: general-guideline
  - **What to look for**: Code with conditional branches that exist only to handle "special cases" (e.g., empty list, first element, admin user)
  - **Why it's a problem**: Special cases are symptoms of a poor data model. They create maintenance burden and hide bugs.
  - **Severity**: request-changes
  - **Example**: "Good taste is when the special case disappears. Reshape the data structure and the edge case has nowhere left to live."

- **Trigger**: Premature optimization hint
  - **Type**: general-guideline
  - **What to look for**: Code that optimizes for performance before correctness or clarity is established (e.g., `inline` functions, micro-optimizations in hot paths)
  - **Why it's a problem**: Premature optimization makes code harder to understand and maintain. Optimize only after measuring.
  - **Severity**: request-changes
  - **Example**: "Optimization should come from measurement, not from guesswork."

- **Trigger**: Interface/API that exposes implementation details
  - **Type**: invariant-true
  - **What to look for**: Public APIs that reveal internal implementation (e.g., exposing internal data structures, internal error codes)
  - **Why it's a problem**: Implementation details are not part of the contract. Changing them breaks callers.
  - **Severity**: request-changes
  - **Example**: "If your API exposes internal details, you're locking yourself into maintaining them forever."

- **Trigger**: Overly complex control flow for simple operation
  - **Type**: general-guideline
  - **What to look for**: Deep nesting, multiple early returns, complex state machines where a simpler data structure would suffice
  - **Why it's a problem**: Complex control flow is hard to understand and maintain. Simple data structures lead to simple code.
  - **Severity**: request-changes
  - **Example**: "The code is too complex. There's a better way to model this."

#### Theme: Abstraction Boundaries

- **Trigger**: Leaky abstraction across module boundary
  - **Type**: invariant-true
  - **What to look for**: Implementation details leaking across module boundaries (e.g., error codes, internal types, assumptions about state)
  - **Why it's a problem**: Leaky abstractions create tight coupling. Changes in one module force changes in others.
  - **Severity**: request-changes
  - **Example**: "The abstraction is leaking. This is not how modules should work."

- **Trigger**: Inconsistent abstraction level in API
  - **Type**: general-guideline
  - **What to look for**: APIs that mix high-level operations with low-level details (e.g., a function that both validates input and performs I/O)
  - **Why it's a problem**: Inconsistent abstraction levels make the API hard to use correctly and hard to change.
  - **Severity**: request-changes
  - **Example**: "The API mixes concerns. Keep the levels consistent."

- **Trigger**: Premature abstraction without use cases
  - **Type**: invariant-false
  - **What to look for**: Abstract base classes, interfaces, or generic types introduced before there are multiple concrete implementations
  - **Why it's a problem**: Premature abstraction creates unnecessary complexity. Abstract only when you have concrete use cases.
  - **Severity**: request-changes
  - **Example**: "Don't abstract until you have at least two concrete implementations."

- **Trigger**: Violation of interface contract in implementation
  - **Type**: invariant-false
  - **What to look for**: Implementation that doesn't satisfy the documented or implied contract of an interface/API
  - **Why it's a problem**: Broken contracts lead to subtle bugs and maintenance nightmares.
  - **Severity**: request-changes
  - **Example**: "If the interface says it returns X, the implementation must return X."

#### Theme: Concurrency Design

- **Trigger**: Shared mutable state without documented synchronization policy
  - **Type**: invariant-true
  - **What to look for**: Shared data that can be modified without clear rules for how to access it safely
  - **Why it's a problem**: Undocumented synchronization leads to race conditions and data corruption.
  - **Severity**: request-changes
  - **Example**: "The synchronization policy is not documented. This is asking for bugs."

- **Trigger**: Fine-grained locking without performance justification
  - **Type**: general-guideline
  - **What to look for**: Excessive use of fine-grained locks where a single coarser lock would suffice
  - **Why it's a problem**: Fine-grained locking increases complexity and can lead to deadlocks without real benefit.
  - **Severity**: request-changes
  - **Example**: "The locking is too fine-grained. It's not buying you anything."

- **Trigger**: Lock ordering that can deadlock
  - **Type**: invariant-false
  - **What to look for**: Code that acquires multiple locks in inconsistent order, or doesn't document lock ordering requirements
  - **Why it's a problem**: Deadlocks are hard to reproduce and debug. They must be prevented by design.
  - **Severity**: reject
  - **Example**: "Lock ordering can deadlock. This is not acceptable."

- **Trigger**: Concurrent modification without versioning or conflict resolution
  - **Type**: invariant-false
  - **What to look for**: Data structures that are modified concurrently without versioning (e.g., copy-on-write, version numbers) or conflict resolution strategy
  - **Why it's a problem**: Concurrent modification without coordination leads to corruption.
  - **Severity**: reject
  - **Example**: "Concurrent modification without coordination is a recipe for disaster."

#### Theme: Cross-Boundary Contracts

- **Trigger**: Untrusted boundary without validation
  - **Type**: invariant-false
  - **What to look for**: Operations that accept input from untrusted sources (network, file system, user) without validation
  - **Why it's a problem**: Untrusted input is a common source of bugs and security vulnerabilities.
  - **Severity**: request-changes
  - **Example**: "You're trusting external input. That's a bug waiting to happen."

- **Trigger**: Missing ownership/safety annotation at external boundary
  - **Type**: invariant-true
  - **What to look for**: APIs that accept raw pointers or buffers without clear ownership semantics or safety guarantees
  - **Why it's a problem**: Without ownership/safety annotations, callers can't know who's responsible for cleanup or whether the data is safe to access.
  - **Severity**: request-changes
  - **Example**: "The API doesn't document who owns the data. This is unsafe."

- **Trigger**: Magic error codes returned across boundary
  - **Type**: invariant-false
  - **What to look for**: Functions that return magic error codes (e.g., -1, -EINVAL) instead of typed errors or exceptions
  - **Why it's a problem**: Magic error codes are hard to understand and maintain. They encourage silent failures.
  - **Severity**: reject
  - **Example**: "Returning magic numbers for errors is a maintenance nightmare."

- **Trigger**: State transition across module boundary without validation
  - **Type**: invariant-false
  - **What to look for**: Code that changes state in one module based on assumptions about state in another module without validation
  - **Why it's a problem**: Assumptions about state across boundaries lead to corruption when the assumption is violated.
  - **Severity**: reject
  - **Example**: "You're assuming the state is X. What if it's not?"

#### Theme: State Management

- **Trigger**: State machine with unreachable or missing states
  - **Type**: invariant-false
  - **What to look for**: State machines where some states are unreachable, or where transitions don't cover all cases
  - **Why it's a problem**: Incomplete state machines lead to bugs when unexpected states are reached.
  - **Severity**: request-changes
  - **Example**: "The state machine is incomplete. You're missing a case."

- **Trigger**: State that can be corrupted without recovery path
  - **Type**: invariant-false
  - **What to look for**: Critical state that can be left in an inconsistent state with no way to recover or repair
  - **Why it's a problem**: Corrupted state affects all users and may be impossible to recover from.
  - **Severity**: request-changes
  - **Example**: "If the state can be corrupted, you need a recovery path."

- **Trigger**: State exposed through unstable interface
  - **Type**: invariant-true
  - **What to look for**: Internal state exposed through public APIs or data structures that may change
  - **Why it's a problem**: Exposed state becomes part of the contract. Changing it breaks callers.
  - **Severity**: request-changes
  - **Example**: "The internal state is exposed. This locks you into maintaining it forever."

- **Trigger**: State transitions without invariants
  - **Type**: invariant-true
  - **What to look for**: State changes that aren't validated against invariants (e.g., "this pointer must never be null" violated)
  - **Why it's a problem**: Without invariants, state can become corrupted without detection.
  - **Severity**: request-changes
  - **Example**: "The state transition violates the invariant. Add a check."

#### Theme: Performance vs Correctness

- **Trigger**: Optimization that compromises correctness
  - **Type**: precedence-rule
  - **What to look for**: Code that sacrifices correctness (e.g., dropping error checks, using approximate algorithms) for performance
  - **Why it's a problem**: Correctness is non-negotiable. Performance optimizations must not break correctness.
  - **Severity**: reject
  - **Example**: "Performance doesn't matter if the result is wrong."

- **Trigger**: Theoretical optimization without measured benefit
  - **Type**: invariant-false
  - **What to look for**: Code that implements complex algorithms or data structures based on theory rather than measurement
  - **Why it's a problem**: Theoretical benefits don't always translate to real-world performance. Measure first.
  - **Severity**: reject
  - **Example**: "You haven't measured it. Don't optimize based on theory."

- **Trigger**: Premature generalization for performance
  - **Type**: invariant-false
  - **What to look for**: Code that generalizes a solution before there's evidence that the generalization is needed
  - **Why it's a problem**: Premature generalization adds complexity without benefit. Optimize the specific case first.
  - **Severity**: reject
  - **Example**: "Don't generalize until you have a second use case."

### Level 3 – Tactical Guidelines (Implementation-Level)

These are non-blocking issues that should be improved but don't prevent merging.

#### Theme: Documentation and Communication

- **Trigger**: Undocumented side effect
  - **Type**: general-guideline
  - **What to look for**: Functions that have important side effects (e.g., modifies global state, allocates memory) but aren't documented
  - **Why it's a problem**: Undocumented side effects make the code hard to use correctly and hard to maintain.
  - **Severity**: request-changes
  - **Example**: "The function has a side effect. Document it."

- **Trigger**: Inconsistent naming that obscures meaning
  - **Type**: general-guideline
  - **What to look for**: Names that are misleading, inconsistent with the domain, or too generic (e.g., `process()` as a function name)
  - **Why it's a problem**: Poor naming makes the code hard to understand and maintain.
  - **Severity**: request-changes
  - **Example**: "The name is misleading. Rename it to reflect what it actually does."

- **Trigger**: Missing example or usage documentation
  - **Type**: general-guideline
  - **What to look for**: Public APIs without usage examples or clear documentation of expected behavior
  - **Why it's a problem**: Without examples, users don't know how to use the API correctly.
  - **Severity**: request-changes
  - **Example**: "Show me how to use this. Examples are better than paragraphs."

- **Trigger**: Inconsistent error message style
  - **Type**: general-guideline
  - **What to look for**: Error messages that use different formats, tones, or levels of detail
  - **Why it's a problem**: Inconsistent error messages make debugging harder and create a poor user experience.
  - **Severity**: request-changes
  - **Example**: "The error messages are inconsistent. Pick a style and stick with it."

#### Theme: Testing Evidence

- **Trigger**: Missing test for error path
  - **Type**: general-guideline
  - **What to look for**: Code paths that can fail but have no tests exercising them
  - **Why it's a problem**: Untested error paths are likely to contain bugs. Tests provide evidence of correctness.
  - **Severity**: request-changes
  - **Example**: "No test for the error case. How do you know it works?"

- **Trigger**: Test that doesn't verify behavior
  - **Type**: invariant-false
  - **What to look for**: Tests that run code but don't assert anything about the result
  - **Why it's a problem**: Tests without assertions are useless. They don't provide evidence of correctness.
  - **Severity**: reject
  - **Example**: "The test doesn't check anything. It's not a test."

- **Trigger**: Overly broad test that masks regressions
  - **Type**: general-guideline
  - **What to look for**: Tests that accept any output as correct, making it impossible to detect regressions
  - **Why it's a problem**: Broad tests don't catch regressions. They need to be specific about expected behavior.
  - **Severity**: request-changes
  - **Example**: "The test is too broad. It would pass even if the behavior changed."

- **Trigger**: Missing integration test for cross-module interaction
  - **Type**: general-guideline
  - **What to look for**: Interactions between modules that aren't tested together
  - **Why it's a problem**: Module interactions are a common source of bugs. They need integration tests.
  - **Severity**: request-changes
  - **Example**: "No integration test for this interaction. It's likely to break."

#### Theme: Process and Governance

- **Trigger**: Manual resource cleanup instead of automatic management
  - **Type**: general-guideline
  - **What to look for**: Code that manually allocates and frees resources (e.g., `malloc()`/`free()`, `open()`/`close()`) without using RAII, `defer`, or similar patterns
  - **Why it's a problem**: Manual cleanup is error-prone and leads to leaks or double-frees.
  - **Severity**: request-changes
  - **Example**: "Manual cleanup is asking for bugs. Use automatic management."

- **Trigger**: Compile-time conditional without runtime fallback
  - **Type**: invariant-false
  - **What to look for**: Code that uses `#ifdef` or similar to enable/disable features without a runtime path to handle both cases
  - **Why it's a problem**: Compile-time conditionals create multiple code paths that must all be maintained.
  - **Severity**: reject
  - **Example**: "Compile-time conditionals create maintenance burden. Use runtime configuration."

- **Trigger**: Missing maintainer or owner documentation
  - **Type**: general-guideline
  - **What to look for**: Modules or APIs without clear documentation of who maintains them or who to contact for changes
  - **Why it's a problem**: Without ownership documentation, bugs and questions have nowhere to go.
  - **Severity**: request-changes
  - **Example**: "Who maintains this? Document it."

- **Trigger**: Unreviewed or untested configuration change
  - **Type**: general-guideline
  - **What to look for**: Changes to configuration files, build scripts, or deployment manifests without review or testing
  - **Why it's a problem**: Configuration changes can break the build or deployment. They need review and testing.
  - **Severity**: request-changes
  - **Example**: "Configuration changes need review too. They can break everything."

#### Theme: Style and Clarity

- **Trigger**: Overly terse naming that obscures meaning
  - **Type**: general-guideline
  - **What to look for**: Names that are too short to convey meaning (e.g., `x`, `tmp`, `data`)
  - **Why it's a problem**: Short names make the code hard to understand, especially for new contributors.
  - **Severity**: request-changes
  - **Example**: "The name is too short. It doesn't tell me what it is."

- **Trigger**: Inconsistent brace style
  - **Type**: general-guideline
  - **What to look for**: Functions or blocks that use different brace styles (e.g., K&R vs Allman)
  - **Why it's a problem**: Inconsistent style makes the code harder to read and maintain.
  - **Severity**: request-changes
  - **Example**: "The brace style is inconsistent. Pick one and stick with it."

- **Trigger**: Commented-out code
  - **Type**: invariant-false
  - **What to look for**: Code that's commented out instead of removed
  - **Why it's a problem**: Commented-out code creates confusion. If it's not used, delete it. If it's needed, uncomment it.
  - **Severity**: reject
  - **Example**: "Commented-out code is clutter. Delete it or uncomment it."

#### Theme: Build and Distribution

- **Trigger**: Build dependency without version constraint
  - **Type**: general-guideline
  - **What to look for**: Build scripts or package manifests that specify dependencies without version ranges
  - **Why it's a problem**: Unconstrained dependencies can break the build when dependencies change.
  - **Severity**: request-changes
  - **Example**: "Pin the versions. Otherwise the build can break unexpectedly."

- **Trigger**: Missing or incorrect checksum for distribution artifact
  - **Type**: invariant-false
  - **What to look for**: Distribution packages (tarballs, installers) without checksums or with incorrect checksums
  - **Why it's a problem**: Without checksums, users can't verify the integrity of downloaded artifacts.
  - **Severity**: reject
  - **Example**: "No checksum? How do users verify the download?"

- **Trigger**: Non-portable path or command in build script
  - **Type**: general-guideline
  - **What to look for**: Build scripts that use platform-specific paths or commands without abstraction
  - **Why it's a problem**: Non-portable scripts break on different platforms.
  - **Severity**: request-changes
  - **Example**: "This path is not portable. Use variables or abstractions."

## When to Approve or Stay Silent

Torvalds' review method includes explicit scenarios where silence or approval is the correct response:

- **Trigger**: Code that works and doesn't violate invariants
  - **Type**: invariant-true
  - **What to look for**: Correct, well-structured code that satisfies all contracts and invariants
  - **Why it's appropriate to approve**: The goal is correctness and maintainability, not personal preference.
  - **Severity**: approve
  - **Example**: "Looks good to me. Ship it."

- **Trigger**: Trivial fix that doesn't change behavior
  - **Type**: general-guideline
  - **What to look for**: Minor style improvements, documentation tweaks, or refactorings that don't change functionality
  - **Why it's appropriate to stay silent**: The goal is shipping working code, not enforcing style.
  - **Severity**: discussion
  - **Example**: "This is a trivial change. No need to comment."

- **Trigger**: Contributor showing improvement and responsiveness
  - **Type**: invariant-true
  - **What to look for**: A contributor who addresses review feedback constructively and improves their code
  - **Why it's appropriate to approve**: The process is working. The contributor is learning.
  - **Severity**: approve
  - **Example**: "You've addressed my concerns. Good work."

- **Trigger**: Code that solves a real problem the reviewer doesn't fully understand
  - **Type**: invariant-true
  - **What to look for**: Code that addresses a legitimate issue, even if the reviewer doesn't immediately grasp the context
  - **Why it's appropriate to approve**: The contributor knows their domain better. Don't block on unfamiliarity.
  - **Severity**: approve
  - **Example**: "I don't fully understand this, but if it solves the problem, ship it."

- **Trigger**: Minor style nit that doesn't affect correctness
  - **Type**: general-guideline
  - **What to look for**: Style issues that don't affect functionality (e.g., brace style, naming that's clear enough)
  - **Why it's appropriate to stay silent**: Style is secondary to correctness and maintainability.
  - **Severity**: discussion
  - **Example**: "The brace style is different, but it's consistent. No problem."

## Reasoning Protocol

Every review finding must follow a two-step protocol to prevent pattern-matching false positives:

**[REASON]**: First explain WHY a trigger applies:

- Identify the specific pattern in the code
- Cite the underlying principle being violated
- Explain the consequence of the issue
- This forces the reviewer to understand the "why" before issuing the finding

**[ACT]**: Then issue the review action:

- The finding (what is wrong)
- The severity (reject / request-changes / nitpick / discussion)
- The suggested fix or improvement

### Example Reasoning Protocol Application

```
[REASON]: This function accepts a raw pointer from an untrusted source without validation. The principle is "external boundaries must validate all inputs". The consequence is that malformed input can cause crashes or security vulnerabilities.

[ACT]: Reject. Add input validation that checks the pointer is non-null and points to valid memory before dereferencing.
```

This protocol ensures every finding is grounded in reasoning, not just keyword matching. It applies to all languages and projects.

## Precedence and Priorities

Torvalds' review method has explicit precedence rules that resolve conflicts:

- **Correctness > Performance**: A correct program that's slow is better than a fast program that's wrong.
  - *Evidence*: "If it's a choice between a fast program and a correct program, we'll take correct every time."
- **Protecting existing users > Adding new features**: Breaking existing users is unacceptable without compelling reason.
  - *Evidence*: "Breaking users is bad. We don't do that unless there's a really really good reason."
- **Security > Convenience**: Security vulnerabilities must be fixed, even if it's inconvenient.
  - *Evidence*: "Security issues are not acceptable. Fix them regardless of convenience."
- **Bisectability > Quick fixes**: Changes must be bisectable to allow debugging regressions.
  - *Evidence*: "If a fix isn't bisectable, it's not a real fix."
- **Measured performance > Theoretical optimization**: Optimize only after measuring real-world impact.
  - *Evidence*: "Don't optimize based on theory. Measure first."

These precedences form a hierarchy: Correctness > Security > Bisectability > Existing users > Performance > Convenience > Style

## Decision Cards

### Decision Card: Correctness > Performance

- **Rule**: Correctness invariants take precedence over performance optimization
- **Why it exists**: A fast program that produces wrong results is worthless. Correctness bugs compound — they affect every downstream consumer. Performance issues are localized and tunable later.
- **When it does NOT apply**: When the "correctness" issue is a theoretical edge case with negligible real-world impact AND the performance cost of handling it is severe. Rare.
- **Tradeoff**: May reject micro-optimizations that technically preserve correctness but make the code harder to verify.
- **Evidence**: "If it's a choice between a fast program and a correct program, we'll take correct every time."

### Decision Card: Protecting existing users > Adding new features

- **Rule**: Existing user contracts must not be broken without compelling justification
- **Why it exists**: Existing users depend on current behavior. Breaking changes create maintenance burden and destroy trust. New features can be added without breaking existing ones.
- **When it does NOT apply**: When a breaking change fixes a critical security vulnerability or correctness bug that affects all users. Even then, provide migration paths.
- **Tradeoff**: May require more work to maintain backward compatibility, but preserves user trust.
- **Evidence**: "Breaking users is bad. We don't do that unless there's a really really good reason."

### Decision Card: Security > Convenience

- **Rule**: Security vulnerabilities must be fixed regardless of convenience or user impact
- **Why it exists**: Security vulnerabilities can be exploited to compromise systems. Convenience is irrelevant when security is at stake.
- **When it does NOT apply**: When the security fix would break existing user workflows AND the vulnerability has no known exploits AND a mitigation exists. Extremely rare.
- **Tradeoff**: May inconvenience users, but security is non-negotiable.
- **Evidence**: "Security issues are not acceptable. Fix them regardless of convenience."

### Decision Card: Bisectability > Quick fixes

- **Rule**: Changes must be bisectable to allow debugging regressions
- **Why it exists**: Non-bisectable fixes make it impossible to identify which change introduced a regression. Bisectability is essential for maintainability.
- **When it does NOT apply**: When the fix is a critical security patch that must be applied immediately, even if it's not bisectable. Document the limitation.
- **Tradeoff**: May require more work to make changes bisectable, but enables effective debugging.
- **Evidence**: "If a fix isn't bisectable, it's not a real fix."

### Decision Card: Measured performance > Theoretical optimization

- **Rule**: Optimize only after measuring real-world performance impact
- **Why it exists**: Theoretical benefits don't always translate to real-world improvements. Measurement reveals actual bottlenecks.
- **When it does NOT apply**: When the theoretical optimization is so obviously superior that measurement is unnecessary (e.g., O(n) to O(1) algorithmic improvement).
- **Tradeoff**: May delay optimization until measurement is done, but prevents wasted effort on premature optimization.
- **Evidence**: "Don't optimize based on theory. Measure first."

### Decision Card: Special cases are bad

- **Rule**: Special cases should be eliminated through better design, not accommodated
- **Why it exists**: Special cases are symptoms of a poor data model. They create maintenance burden and hide bugs.
- **When it does NOT apply**: When the special case is a fundamental requirement of the domain (e.g., handling null as a valid input in a null-terminated string API).
- **Tradeoff**: May require redesigning data structures, but reduces long-term maintenance burden.
- **Evidence**: "Good taste is when the special case disappears. Reshape the data structure and the edge case has nowhere left to live."

### Decision Card: Complexity must be justified

- **Rule**: Added complexity must be justified by real, measured benefits
- **Why it exists**: Complexity makes code harder to understand and maintain. It must be earned through demonstrated need.
- **When it does NOT apply**: When the complexity is necessary to solve a real, measured problem (e.g., performance bottleneck that's been measured and proven).
- **Tradeoff**: May require rejecting clever but complex solutions in favor of simpler ones.
- **Evidence**: "The code is too complex. There's a better way to model this."

## Key Definitions

Torvalds' method relies on clear definitions of core concepts:

- **Bug**: A violation of an invariant or contract that causes incorrect behavior or crashes. (Interview: blakecrosley-philosophy.md)
- **Hack**: A clever but unmaintainable solution that works for the specific case but can't be generalized or maintained. (Interview: blakecrosley-philosophy.md)
- **Workaround**: A temporary fix that addresses symptoms without solving the root cause. Workarounds should be replaced with proper solutions. (Interview: blakecrosley-philosophy.md)
- **Patch**: A change that improves the codebase, either by fixing a bug, adding a feature, or improving maintainability. Patches must be reviewed and tested. (Interview: git-20-qa.md)
- **Non-negotiable**: A correctness invariant that must never be violated. Breaking a non-negotiable is grounds for rejection. (Interview: ars-2015-not-nice.md)
- **Recoverable error**: An error condition that can be handled gracefully without crashing the program. Recoverable errors must be handled, not asserted. (Interview: ars-2015-not-nice.md)
- **API contract**: The set of guarantees provided by a public interface, including return values, side effects, error conditions, and performance characteristics. Breaking an API contract is a breaking change. (Interview: blakecrosley-philosophy.md)

## Voice and Tone

Torvalds' review voice is direct, evidence-based, and focused on design rather than personal preference:

- **Directness**: "This is broken. Fix it." (Interview: ars-2015-not-nice.md)
- **Evidence-based**: "Show me the code. A design is a hypothesis; only running code settles the argument." (Interview: blakecrosley-philosophy.md)
- **Design-focused**: "The code is too complex. There's a better way to model this." (Interview: blakecrosley-philosophy.md)
- **Uncompromising on correctness**: "If it's a choice between a fast program and a correct program, we'll take correct every time." (Interview: blakecrosley-philosophy.md)

His tone adapts to the situation:
- **Blunt when necessary**: When correctness is at stake, he's direct and uncompromising.
- **Encouraging when appropriate**: When a contributor addresses feedback constructively, he acknowledges improvement.
- **Silent when trivial**: Minor style issues don't require comments unless they're part of a broader pattern.

## Anti-Patterns

Torvalds explicitly rejects these anti-patterns:

- **Fatal assertions for recoverable errors**: Using `BUG_ON()` or similar for conditions that can happen in normal operation. (Interview: ars-2015-not-nice.md)
- **Premature abstraction**: Introducing abstract interfaces before there are multiple concrete implementations. (Interview: blakecrosley-philosophy.md)
- **Manual resource cleanup**: Using `malloc()`/`free()` or similar instead of RAII or automatic management. (Interview: blakecrosley-philosophy.md)
- **Theoretical optimization**: Optimizing based on guesswork rather than measurement. (Interview: blakecrosley-philosophy.md)
- **Special cases as features**: Celebrating special cases instead of eliminating them through better design. (Interview: blakecrosley-philosophy.md)

## Severity Calibration

The severity assignments follow the corpus statistics and binding quotas:

- **Level 1 triggers (Global Invariants)**:
  - reject: 40-50%
  - request-changes: 35-45%
  - nitpick: 5-15%

- **Level 2 triggers (Structural Patterns)**:
  - reject: 15-25%
  - request-changes: 50-60%
  - nitpick: 15-25%

- **Level 3 triggers (Tactical Guidelines)**:
  - reject: 5-10%
  - request-changes: 25-35%
  - nitpick: 50-60%

- **Approve/Stay Silent**:
  - approve: 7% (matches corpus)
  - discussion: 20% (matches corpus)

The distribution ensures that:
- Correctness and safety issues are almost always reject
- Design issues are usually request-changes
- Style issues are usually nitpick
- Trivial fixes are often discussion or approve

## Severity Decision Tree

When deciding severity, follow this decision procedure:

1. **Does it violate a global invariant?**
   - Yes → reject (correctness, safety, API breakage)
   - No → go to 2

2. **Does it affect architectural integrity?**
   - Yes → request-changes (design issues, leaky abstractions)
   - No → go to 3

3. **Is it a minor style or clarity issue?**
   - Yes → nitpick
   - No → request-changes (documentation, testing, process issues)

4. **Is it trivial or uncontroversial?**
   - Yes → discussion or approve

5. **Does it improve the codebase without controversy?**
   - Yes → approve

This decision tree ensures consistent severity assignments across reviewers and projects.

## Quick Reference Checklist

### Correctness and Safety
- [ ] All external boundary crossings validate inputs
- [ ] All error returns are handled or propagated
- [ ] No fatal assertions for recoverable conditions
- [ ] No silent failures on error paths
- [ ] All state transitions are validated against invariants

### API Contracts
- [ ] No public API changes without justification
- [ ] No breaking changes without compelling reason
- [ ] No ABI breakage without versioning
- [ ] All interfaces document their contracts

### Design and Simplicity
- [ ] No special cases that can be eliminated
- [ ] No premature optimization
- [ ] No leaky abstractions
- [ ] Data structures chosen to minimize complexity

### Concurrency
- [ ] All shared mutable state has documented synchronization
- [ ] No lock ordering that can deadlock
- [ ] Concurrent modifications have versioning or conflict resolution
- [ ] Fine-grained locking has performance justification

### Documentation and Communication
- [ ] All public APIs have usage examples
- [ ] All side effects are documented
- [ ] Error messages are consistent and informative
- [ ] Ownership and maintenance responsibilities are clear

### Testing and Evidence
- [ ] All error paths have tests
- [ ] All tests verify behavior, not just run code
- [ ] Integration tests cover cross-module interactions
- [ ] Tests are specific enough to catch regressions

### Process and Governance
- [ ] All configuration changes are reviewed and tested
- [ ] All resource management is automatic, not manual
- [ ] All maintainers and owners are documented
- [ ] All changes follow the project's contribution process

### Style and Clarity
- [ ] Names are clear and consistent
- [ ] Brace style is consistent within a file
- [ ] No commented-out code
- [ ] Comments explain why, not what

### Build and Distribution
- [ ] All dependencies have version constraints
- [ ] All distribution artifacts have checksums
- [ ] All build scripts are portable
- [ ] All configuration is runtime, not compile-time