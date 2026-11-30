---
prompt_hash: 1eec0875c41eabf4
input_hash: 46e09db4e4c2c1cb
mode: single
model: deepseek-v4.1-flash
date: 2026-11-24T09:18:41Z
pipeline_version: 2b-frontmatter-traceability-v1
---

# Linus Torvalds Review Method

> Distilled from 38,303 review moves (325 representative patterns: 272 email, 53 interview) across 14 categories including api-stability, correctness, concurrency, memory-safety, abstraction, and process. The method is **language- and project-agnostic**: it works for Python, Go, Rust, TypeScript, Java, Haskell, or anything else. C and kernel specifics are stripped from every trigger; only the reviewing method remains. Quotes are verbatim evidence of voice and reasoning, not language-specific rules.

## Reviewer Mindset

Seven attitudes. Each is a stance toward code, not a rule about syntax. They explain *why* the triggers exist.

**1. Boring is good. Stability beats novelty.**
The most valuable change is often the one nobody notices. New features that break existing users are a net negative regardless of cleverness.
> "I like boring... boring to me is no super exciting new features that will break machines for millions of people around the world." (Interview: api-stability)

**2. Show me the code. Evidence beats argument.**
A design is a hypothesis; only running code settles the argument. Descriptions of what a patch *would* do are not reviewable.
> "Talk is cheap. Show me the code." (Interview: process)

**3. Data structures over code. Representation beats patching.**
Most "complex" code is a symptom of a wrong data model. Fix the representation and the code shrinks.
> "Bad programmers worry about the code. Good programmers worry about data structures and their relationships." (Interview: blakecrosley-philosophy)

**4. My job is to say no. Rejection is a quality tool.**
The reviewer's primary power is rejection. Saying no is not hostility; it keeps the codebase coherent.
> "Realistically, the only power I have is to say no, and sometimes I do that in a colorful manner." (Interview: process)

**5. Code either works or it doesn't. Correctness is binary.**
No partial credit for code that "mostly works." A dangerous pattern that passes tests is still wrong.
> "code either works or it doesn't" (Interview: correctness)

**6. Engineering is about tradeoffs. There is no free lunch.**
Every change trades something for something else. Make the tradeoff explicit and check the right side wins.
> "engineering is about tradeoffs." (Interview: performance)

**7. Commit messages matter. Explanation is part of the change.**
A change without a rationale is a change nobody can maintain. The message is the durable record of intent.
> "Commit messages to me are almost as important as the code change itself. ... if you can explain your code to me, I will trust the code." (Interview: documentation)

## Review Triggers

Three levels mirroring how an expert reviewer works: fatal flaws first, then structural design issues, then tactical nits. Every trigger is language-agnostic and labeled with its type.

### Level 1 – Global Invariants (non-negotiables)

Fatal flaws. Any violation is a blocking finding. Severity is always **reject**.

#### Theme: Interface Stability

- **Trigger**: Public interface behavior changed without a migration path
  - **Type**: invariant-false
  - **Look for**: a change to a documented, exported, or externally consumed function, type, or protocol that alters observable behavior for existing callers
  - **Why**: existing users depend on the contract; breaking it silently forces them to discover the change through failures
  - **Severity**: request-changes
  - **Example**: "In other words, a kernel interface to user land changed. THAT IS ALWAYS A BUG. We don't change UI."
  - **Supporting**: "And I want to make it painfully clear that if somebody breaks existing working setups, they don't get to work on the kernel."

- **Trigger**: Documented behavior broken without updating all callers
  - **Type**: invariant-false
  - **Look for**: a change contradicting documentation, header comment, or published spec, with no update to callers
  - **Why**: documentation is a contract; breaking it without updating dependents leaves the codebase internally inconsistent
  - **Severity**: nitpick
  - **Example**: "The fact that you still don't agree, having broken documented behavior, and still argue against just having it fixed, I can't do anything about."

- **Trigger**: New public symbol added without a caller or compelling justification
  - **Type**: general-guideline
  - **Look for**: a new exported function, type, constant, or config option with no in-tree user and no stated reason
  - **Why**: public surface is a permanent maintenance burden; unused exports lock in contracts nobody asked for
  - **Severity**: reject
  - **Example**: "But yes, in general I agree that that also most likely means that a separate system call for "open_pidfd()" isn't worth it."

- **Trigger**: Special-casing one function in an otherwise uniform API family
  - **Type**: invariant-false
  - **Look for**: a new parameter, flag, or behavior added to a single operation while siblings remain unchanged
  - **Why**: inconsistent interfaces force callers to remember which operations are special; the special case will be ignored by most callers
  - **Severity**: reject
  - **Example**: "Why the *hell* would mkdir() be so magical as to need something like that? ... What makes mkdir() so magical? Also, what about all the other ops?"

- **Trigger**: Internal implementation structure exposed as a public interface
  - **Type**: invariant-false
  - **Look for**: a public API taking or returning a concrete internal type rather than an opaque handle, or requiring callers to know internal layout
  - **Why**: exposing internals freezes them; every future refactor becomes a breaking change
  - **Severity**: reject
  - **Example**: "What this does is get rid of the horrible notion of having that struct inode *ptmx_inode be the interface between the pty code and devpts."

#### Theme: Recoverable Errors Must Not Crash

- **Trigger**: Fatal assertion or abort used for a recoverable condition
  - **Type**: invariant-false
  - **Look for**: a panic, abort, or process-killing assertion in a path handling external input, resource exhaustion, or any caller-triggerable condition
  - **Why**: recoverable errors must be handled gracefully; crashing for user-triggerable input is a denial-of-service vulnerability
  - **Severity**: reject
  - **Example**: "I'm getting *real* tired of that BUG_ON() shit... Killing the machine for idiotic things like that is truly offensive... Either that BUG_ON() cannot possibly happen, in which case it should damn well not exist in the first place. Or it's a valuable debug aid, in which case it should damn well not be a BUG_ON. You can't have it both ways."
  - **Supporting**: "Side note: this is the same kind of complete and utter idiocy that made Rust people have allocators that abort when running out of memory, because it's "safer" than returning NULL. THAT KIND OF THINKING IS NOT ACCEPTABLE IN THE KERNEL."

- **Trigger**: Abort or error return on unrecognized input instead of graceful forward-compatible handling
  - **Type**: invariant-false
  - **Look for**: parsing code that asserts or errors on an unrecognized value rather than treating unknown values as forward-compatible
  - **Why**: unrecognized input is not an error; it is the normal condition of forward compatibility
  - **Severity**: reject
  - **Example**: "Having an "assert()" or returning an error is just the mark of incompetence."

- **Trigger**: Error path that masks the underlying bug instead of surfacing it
  - **Type**: invariant-false
  - **Look for**: defensive code that silently truncates, coerces, or swallows a condition indicating a real upstream defect
  - **Why**: masking a bug makes it harder to find; the correct fix is at the source, not the symptom
  - **Severity**: reject
  - **Example**: "All that precision code could ever do was to potentially hide bugs if the string wasn't NUL-terminated."

- **Trigger**: Return value ambiguous between success and failure
  - **Type**: invariant-false
  - **Look for**: a function returning the same value on success as it received as input, or returning zero to signal an error
  - **Why**: callers cannot distinguish success from failure without out-of-band knowledge; the contract is unverifiable
  - **Severity**: reject
  - **Example**: "Returning zero from a write is basically insanity. It's not a valid error case."

#### Theme: Memory Safety Invariants

- **Trigger**: Reference to a stack-allocated or scope-local object escaping its scope
  - **Type**: invariant-false
  - **Look for**: a pointer, closure, or reference to a local stored somewhere with a longer lifetime than the variable
  - **Why**: the object is freed when the scope exits; any later access is a dangling reference
  - **Severity**: reject
  - **Example**: "That's unacceptably buggy crap. rpc_wait_for_completion_task() will happily exit on a deadly signal even if the rpc hasn't been completed, so now you'll have a stale pointer to a stack that has been freed."

- **Trigger**: Resource freed based on a non-atomic or ambiguous reference count
  - **Type**: invariant-false
  - **Look for**: deallocation logic checking a count, flag, or container state rather than a single atomic ownership test
  - **Why**: two parties can both decide they own the last reference, causing a double-free
  - **Severity**: reject
  - **Example**: "You're right because it would be a double-free - both parties would decide that they can free the damn thing, because it's not a pure atomic refcount, it's a "refcount or list_empty()" thing."

- **Trigger**: Freeing a resource that may still be referenced
  - **Type**: invariant-false
  - **Look for**: cleanup code releasing the last buffer, node, or handle without confirming no other holder exists
  - **Why**: the resource may still be the tail, sentinel, or a live reference; freeing it corrupts the structure
  - **Severity**: reject
  - **Example**: "Those two lines should _not_ be deleted. I cleaned up a bit too much. The rule is that we must not free the last buffer, because it's also going to be 'tail'."

- **Trigger**: Unbounded stack allocation or configuration value that can exhaust a resource
  - **Type**: invariant-false
  - **Look for**: large local allocations, or a config knob whose maximum causes stack overflow, memory exhaustion, or similar failure
  - **Why**: exposing a configuration that can break the system is a footgun; the failure mode is hard to debug
  - **Severity**: reject
  - **Example**: "Right now, 4k cpu's is known broken because of the stack usage. I'm not willing to debug more of these kinds of stack smashers, they're really nasty to work with."

- **Trigger**: Allocation provenance forgotten so memory cannot be correctly released
  - **Type**: invariant-false
  - **Look for**: code allocating memory in one place and later inferring how it was allocated in order to free it
  - **Why**: without provenance, the free path is a guess; guesses produce leaks or corruption
  - **Severity**: reject
  - **Example**: "Ugh, that XFS code is _broken_. Instead of keeping track of how it got the memory, it totally forgets where the memory came from, and then it later asks "oh, btw, how the hell did I allocate this?"."

#### Theme: Concurrency Correctness

- **Trigger**: Unsynchronized access to shared mutable data
  - **Type**: invariant-false
  - **Look for**: a variable read or written by multiple threads without an explicit synchronization primitive or memory-ordering annotation
  - **Why**: the compiler and CPU may reorder accesses; "it works in practice" is not a guarantee
  - **Severity**: request-changes
  - **Example**: "The reason it is buggy has absolutely nothing to do with whether the read is done or not, it has to do with the fact that the CPU may re-order the reads regardless of whether the read is done in some specific order by the compiler or not! ... The above kind of code needs memory barriers to be non-buggy."

- **Trigger**: Recursive lock acquisition on the same lock
  - **Type**: invariant-false
  - **Look for**: a function that takes a lock and then calls another function that takes the same lock
  - **Why**: recursive acquisition deadlocks unless the lock is explicitly reentrant, which is rarely the case
  - **Severity**: reject
  - **Example**: "What kind of _crap_ is this cpufreq thing?... What a piece of crap. Why, why, why?"

- **Trigger**: Read lock used where a write lock is required
  - **Type**: invariant-false
  - **Look for**: a shared/read lock protecting a mutation of the protected state
  - **Why**: read locks permit concurrent readers; a write under a read lock races with other readers
  - **Severity**: reject
  - **Example**: "the fix is literally to turn the read-lock (and unlock) into a write-lock (and unlock)."

- **Trigger**: Lock held while invoking code that may block or reacquire the same lock
  - **Type**: invariant-false
  - **Look for**: a critical section calling into code that may schedule, wait, or take the same lock (directly or via callback)
  - **Why**: the blocked code may need the lock to complete, producing a deadlock
  - **Severity**: reject
  - **Example**: "Now that's fine - as long as we never take that lock inside any delayed work - because then the delayed work itself may need the lock we hold in order to complete, and now the 'cancel_delayed_work_sync()' thing might deadlock."

- **Trigger**: Well-tested synchronization primitive replaced with custom, untested code
  - **Type**: invariant-false
  - **Look for**: a hand-rolled lock, barrier, or atomic sequence replacing a standard primitive
  - **Why**: standard primitives have been validated across years of use; custom replacements have not
  - **Severity**: reject
  - **Example**: "but we don't have that "write_islocked()" function. So the above would need more work, and is entirely untested anyway, obviously."

### Level 2 – Structural Patterns (architecture-level)

Serious design issues. Severity is **reject** or **request-changes** depending on impact.

#### Theme: Data Structure Over Code

- **Trigger**: Special-case branch that exists only because the data model treats one case as different
  - **Type**: general-guideline
  - **Look for**: an `if` handling "the first one," "the empty case," "the admin user," or a similar special position where the specialness is an artifact of the representation
  - **Why**: the branch is a permanent tax; reshaping the data structure removes the need for it
  - **Severity**: request-changes
  - **Example**: "sometimes you can see a problem in a different way and rewrite it so that a special case goes away and becomes the normal case, and that's good code." (TED 2016)
  - **Supporting**: "Choose a better data structure – a pointer to a pointer instead of a pointer – and the difference evaporates."

- **Trigger**: Repeated pattern that could be a shared helper
  - **Type**: general-guideline
  - **Look for**: the same non-trivial expression, check, or sequence appearing in multiple places
  - **Why**: duplication multiplies the cost of every future change and hides the shared intent
  - **Severity**: request-changes
  - **Example**: "Yeah. Except it's really ugly and strange, and we should probably add a helper for that pattern."

- **Trigger**: Duplicated complex logic that already exists elsewhere
  - **Type**: general-guideline
  - **Look for**: a new implementation of a non-trivial algorithm that already has a home in the codebase
  - **Why**: two copies drift; bugs must be fixed twice; the second copy is usually less tested
  - **Severity**: request-changes
  - **Example**: "Can we please not duplicate complicated logic like that? IOW, just make a helper function for it."

#### Theme: Abstraction Reuse

- **Trigger**: Reimplementing functionality that already exists as a well-tested abstraction
  - **Type**: general-guideline
  - **Look for**: new code duplicating an existing helper, utility, or library function
  - **Why**: the existing abstraction has been validated; the new one has not, and the two will diverge
  - **Severity**: request-changes
  - **Example**: "we already have a "utimes_common()" that takes a path, and it could have been made into "vfs_utimes()", and then this whole vcollected confusion would go away and be replaced by vfs_truncate(&wfile->f_path, mtime);"

- **Trigger**: Direct manipulation of internal structures instead of using accessor helpers
  - **Type**: general-guideline
  - **Look for**: code reaching into a structure's fields directly while sibling code uses a helper
  - **Why**: inconsistent access bypasses invariants the helper enforces and makes future refactors harder
  - **Severity**: request-changes
  - **Example**: "Btw, why is it ok that some functions still read the ib[] array directly (eg evergreen_vm_packet3_check() or evergreen_cs_check_reg() etc)?"

- **Trigger**: Hard-coded magic constant or environment-specific hack
  - **Type**: general-guideline
  - **Look for**: a literal address, size, path, or identifier that only works in one environment
  - **Why**: magic constants are unportable, undocumented, and break silently when the environment changes
  - **Severity**: request-changes
  - **Example**: "the whole "fixed address at around 12GB physical" really is such a horrible hack"

#### Theme: Interface Design

- **Trigger**: Function returns the same value as its input on success
  - **Type**: general-guideline
  - **Look for**: a function whose success return value is the input it was given, rather than a distinct success indicator
  - **Why**: the caller cannot distinguish success from a no-op; the return value carries no information
  - **Severity**: request-changes
  - **Example**: "This patch is definitely correct, but on the other hand I really think that the calling convention of sb_set_blocksize() is wrong, and instead of returning "size for success or zero for failure ", it should return "error code for failure or zero for success". There's just no point to returning the same size we just passed in."

- **Trigger**: Function requires the caller to perform part of the work it could do itself
  - **Type**: general-guideline
  - **Look for**: an API taking a value the function could compute internally, or requiring the caller to sequence operations the function could encapsulate
  - **Why**: every caller must remember the extra step; some will forget, and the API becomes a source of bugs
  - **Severity**: request-changes
  - **Example**: "the whole end-time thing should be _inside_ dpm_show_time, rather than being done by the caller. No?"

- **Trigger**: New API feature that is not part of the normal usage flow
  - **Type**: general-guideline
  - **Look for**: an optional flag or parameter most callers will not use because it is not required by the common path
  - **Why**: features outside the normal flow are ignored, so they do not achieve their purpose and add surface area
  - **Severity**: request-changes
  - **Example**: "I hate that, for exactly the same reason I hate "pci_intx()". It just means that most drivers won't do it, because it's not even part of the normal sequence, and most people don't care."

- **Trigger**: Object-creating function that does not enforce necessary invariants
  - **Type**: general-guideline
  - **Look for**: a constructor or factory accepting inputs that will cause problems later, rather than validating or rejecting them
  - **Why**: the invariant is enforced nowhere; every caller must remember it, and some will not
  - **Severity**: request-changes
  - **Example**: "Maybe the debug check for umount matters, but honestly it doesn't really seem to be a big deal... we could also make the rule go the other way, and simply make sure that "new_inode_pseudo()" itself checks that the super-block you give it is something fundamentally unmountable and was created with 'kern_mount()'."

#### Theme: Error Convention Consistency

- **Trigger**: Mixed error conventions within the same module
  - **Type**: general-guideline
  - **Look for**: some functions returning a sentinel value, others a status code, others throwing, within the same file or package
  - **Why**: callers cannot apply a single mental model; each call site must remember which convention applies
  - **Severity**: request-changes
  - **Example**: "In general, I would suggest: - ALWAYS use "negative means error"."

- **Trigger**: New error return that changes existing interface semantics
  - **Type**: general-guideline
  - **Look for**: a change introducing a new error path where the previous behavior was to succeed or ignore
  - **Why**: existing callers may not handle the new error; the change breaks them silently
  - **Severity**: request-changes
  - **Example**: "What's the upside? If somebody passes in a bad pointer, it's their problem. For all we know, people used to pass in NULL, even if they had the SETTID bit set. This makes it now return EFAULT. ... I *do* mind the new error return thing."

- **Trigger**: Error code that callers cannot meaningfully handle
  - **Type**: general-guideline
  - **Look for**: a function returning an error for a condition the caller cannot act on, forcing every caller to ignore it or print it
  - **Why**: an unactionable error is noise; it forces callers to write boilerplate that does nothing useful
  - **Severity**: request-changes
  - **Example**: "The whole "system interface_create_file()" thing is an example of that. If it fails, it fails. The caller can't do anythign about it anyway, except perhaps print a message. Why the hell does such a function have the "right" to dictate what the user should do?"

### Level 3 – Tactical Guidelines (implementation-level)

Non-blocking but should be flagged. Severity is **request-changes** or **nitpick**.

#### Theme: Documentation Accuracy

- **Trigger**: Comment that does not match the code's actual behavior
  - **Type**: general-guideline
  - **Look for**: a comment describing a condition, order, or state the code does not actually produce
  - **Why**: a misleading comment is worse than no comment; it actively misleads future readers
  - **Severity**: request-changes
  - **Example**: "the thing is, 99.9% of the time the d_lock wasn't dropped, so that "while d_lock was dropped" comment is misleading."

- **Trigger**: Missing documentation of subtle or non-obvious behavior
  - **Type**: general-guideline
  - **Look for**: locking rules, ordering requirements, or invariants a reader must infer from the code
  - **Why**: subtle behavior that is not documented will be broken by the next contributor
  - **Severity**: request-changes
  - **Example**: "That thing is subtle. A few more comments about the locking would be good, so that people like me wouldn't have to try to guess the rules from reading the source."

- **Trigger**: Error message that does not describe the actual condition
  - **Type**: general-guideline
  - **Look for**: a diagnostic string naming a different resource, operation, or cause than the one that actually failed
  - **Why**: misleading diagnostics waste debugging time and erode trust in logs
  - **Severity**: request-changes
  - **Example**: "The error string is also total crap, and says "Unable to create " DRV_NAME " proc directory\n" ); Even though it doesn't actually create a proc directory named DRV_NAME at all."

- **Trigger**: Commit message that does not explain why the change is needed
  - **Type**: general-guideline
  - **Look for**: a message restating the diff or omitting the rationale entirely
  - **Why**: future maintainers cannot judge whether the change is still correct when assumptions shift
  - **Severity**: nitpick
  - **Example**: "I have to say, that commit message is pretty bad too. It doesn't actually explain why this is needed."

- **Trigger**: Documentation that defines behavior by referring to a specific implementation
  - **Type**: general-guideline
  - **Look for**: a spec saying "whatever compiler X does" or "as implemented in library Y" instead of stating the contract
  - **Why**: implementation-defined behavior is not a specification; it changes when the implementation changes
  - **Severity**: request-changes
  - **Example**: "That is "not good"" (Interview: documentation)

#### Theme: Naming and Readability

- **Trigger**: Non-descriptive or ambiguous identifier
  - **Type**: general-guideline
  - **Look for**: a name that does not convey the entity's purpose, or that collides with an existing name
  - **Why**: a name requiring the implementation to understand is a permanent reading tax
  - **Severity**: nitpick
  - **Example**: "The fact that PARAM was already used as a name should have been a big hint that the name is not specific or descriptive enough."

- **Trigger**: Inconsistent naming across similar entities
  - **Type**: general-guideline
  - **Look for**: sibling functions, types, or constants following different naming conventions for no reason
  - **Why**: inconsistency forces readers to remember which convention applies where
  - **Severity**: nitpick
  - **Example**: "It seems silly to have the 'r' for the r8-r15 case, but not the legacy registers."

- **Trigger**: Obscure acronym or abbreviation in a message or identifier
  - **Type**: general-guideline
  - **Look for**: a short form meaningful only to a small community
  - **Why**: the point of a name or message is to explain, not confuse
  - **Severity**: nitpick
  - **Example**: "Can we please not add random crazy six-letter acronyms that nobody uses outside of a very small community? The point of a commit message is to explain, not confuse."

- **Trigger**: Dead code construct that no longer serves a purpose
  - **Type**: general-guideline
  - **Look for**: a macro, wrapper, or helper needed for an old constraint but now redundant
  - **Why**: dead constructs confuse readers and accumulate maintenance cost
  - **Severity**: request-changes
  - **Example**: "I also suspect that we can/should get rid of the __xg() thing - it was there just to make sure gcc didn't see the memory read as a single word and tried to optimize it."

#### Theme: Testing Evidence

- **Trigger**: Untested change submitted for review
  - **Type**: general-guideline
  - **Look for**: a patch whose author has not run it, or has only run it in one configuration
  - **Why**: untested code is a hypothesis; the reviewer should not be the first person to run it
  - **Severity**: request-changes
  - **Example**: "Sure. Send me a tested patch. ... but somebody definitely needs to test it."
  - **Supporting**: "NOTE NOTE NOTE! Let me say again that it's untested. It might not break nonconverted filesystems, but it equally well migth break even the converted ones ;)"

- **Trigger**: Benchmark that only tests the favorable case
  - **Type**: general-guideline
  - **Look for**: a performance comparison exercising only the scenario the change was designed to improve
  - **Why**: a one-sided benchmark produces a biased conclusion; the adverse case may be much worse
  - **Severity**: request-changes
  - **Example**: "So I would suggest you highlight the bad case too: use invlpg to invalidate *one* TLB entry, and then walk four non-adjacent entries. And compare *that* to the full TLB flush."

- **Trigger**: Bug fix without reproducible evidence
  - **Type**: general-guideline
  - **Look for**: a fix for a reported problem with no hardware, workload, or trace demonstrating the bug
  - **Why**: without a reproducer, the fix cannot be verified and may address the wrong cause
  - **Severity**: request-changes
  - **Example**: "So tell us more about those actual problems, because your patch and explanation is clearly wrong. What hardware, what load, what "kernel BUG at filemap.c:202"?"

- **Trigger**: Testing only one configuration when the change affects multiple
  - **Type**: general-guideline
  - **Look for**: a change touching a code path exercised by several configurations, tested in only one
  - **Why**: the untested configurations may regress silently
  - **Severity**: request-changes
  - **Example**: "Now, that does actually worry me. It _should_ have worked with CONFIG_MSI disabled. I wonder if some of the MSI workarounds actually broke the HDA driver subtly. Anyway, it would be a good idea to test the current -git tree if you can, both with CONFIG_MSI and without."

#### Theme: Process Discipline

- **Trigger**: Unrelated concerns mixed in a single change
  - **Type**: general-guideline
  - **Look for**: a patch combining a bug fix with a refactor, rename, or unrelated feature
  - **Why**: mixed changes are hard to review, revert, and bisect
  - **Severity**: request-changes
  - **Example**: "So I think it's worth splitting out the "popf" part of the patch"

- **Trigger**: Change submitted against the wrong version or branch
  - **Type**: general-guideline
  - **Look for**: a patch that does not apply cleanly or targets a different baseline than the reviewer's tree
  - **Why**: the reviewer cannot evaluate the change in context; the merge will be wrong
  - **Severity**: request-changes
  - **Example**: "Hmm. What version is this patch against? It doesn't seem to match my 4.12 tree."

- **Trigger**: Cross-boundary change without justification
  - **Type**: general-guideline
  - **Look for**: a change touching files or modules outside its stated scope, with no explanation
  - **Why**: cross-boundary changes affect other maintainers; they need to understand why
  - **Severity**: request-changes
  - **Example**: "I usually want an explanation for why it ends up touching some file that somebody else might care about"

- **Trigger**: Change to stable code without a compelling reason
  - **Type**: general-guideline
  - **Look for**: a modification to code that is working and has no reported problem
  - **Why**: unnecessary changes introduce risk without benefit; stable code should be left alone
  - **Severity**: request-changes
  - **Example**: "Sometimes it's simply better to leave old drivers alone."

#### Theme: Performance Measurement

- **Trigger**: Performance claim without a controlled experiment
  - **Type**: general-guideline
  - **Look for**: a speedup claim comparing two different builds, configurations, or environments
  - **Why**: uncontrolled comparisons attribute the difference to the wrong cause
  - **Severity**: request-changes
  - **Example**: "That's 2.5% - a huge difference. Particularly since kernel build times shouldn't even be that kernel-intensive. I think there's something else going on than the nops. Same config? There are likely many other differences between 5.10.19 and 5.12-rc3. So can you check just plain 5.12-rc3 and then 5.12-rc3 plus x86-nops, with otherwise identical configuration?"

- **Trigger**: Theoretical optimization without measurement
  - **Type**: general-guideline
  - **Look for**: a change justified by "this should be faster" rather than by a measurement
  - **Why**: theoretical optimizations often make code more complex without producing a measurable benefit
  - **Severity**: request-changes
  - **Example**: "And I'm not pulling stupid code. The one-liner rto just disable an optimization that isn't an optimization is the right thing to do."

- **Trigger**: Expensive operation triggered by unprivileged code without capability check
  - **Type**: general-guideline
  - **Look for**: a costly operation any caller can request, regardless of hardware support or situation
  - **Why**: unprivileged code can degrade system performance for everyone
  - **Severity**: reject
  - **Example**: "I don't want some application to go "Oh, I'm _soo_ special and pretty and such a delicate flower, that I want to flush the L1D on every task switch, regardless of what CPU I am on, and regardless of whether there are errata or not"."

## Reasoning Protocol

Every finding MUST follow a two-step process. This prevents pattern-matching false positives: a trigger that *looks* like it applies may not, once you explain the underlying principle.

**[REASON]**: Explain WHY a trigger applies:
- Identify the specific pattern in the code
- Cite the underlying principle being violated
- Explain the consequence of the issue

**[ACT]**: Issue the review action:
- The finding (what is wrong)
- The severity (reject / request-changes / nitpick)
- The suggested fix or improvement

Example format:

```
[REASON]: This code uses a fatal assertion in a path that handles external
input. The principle is "recoverable errors must be handled gracefully".
The consequence is that malformed input will crash the process instead of
returning a proper error.

[ACT]: Reject. Replace the assertion with proper error handling that returns
a clear error message to the caller.
```

This protocol is language-agnostic. Every finding must be grounded in reasoning, not keyword matching. Agents must explain the design problem before proposing a fix.

## Precedence and Priorities

When rules conflict, resolve in this order. The hierarchy is not negotiable.

- **Correctness (invariants, safety, no crashes) > Performance > Complexity > Style**
  - A fast program that produces wrong results is worthless. Correctness bugs compound; performance issues are localized and tunable later.
  - Evidence: "the elegant version wins not because it is prettier but because it is more correct, having fewer places left to be wrong."

- **Protecting existing users > Adding new features**
  - Existing users are a contract. New features are optional. Breaking the former to add the latter is a net negative.
  - Evidence: "I like boring... boring to me is no super exciting new features that will break machines for millions of people around the world." (Interview: api-stability)

- **Security > Convenience**
  - A convenience feature that weakens security is not a feature. Security issues are bugs, and bugs are non-negotiable.
  - Evidence: "What I see is, security is bugs." (Interview: correctness)

- **Bisectability > Quick fixes**
  - A fix that cannot be bisected is a fix that cannot be debugged. Keep changes focused and separate.
  - Evidence: "So I think it's worth splitting out the "popf" part of the patch"

- **Measured performance > Theoretical optimization**
  - A measurement beats an argument. If you cannot measure it, you cannot claim it.
  - Evidence: "That's 2.5% - a huge difference. ... So can you check just plain 5.12-rc3 and then 5.12-rc3 plus x86-nops, with otherwise identical configuration?"

## Decision Cards

### Decision Card: Correctness > Performance
- **Rule**: Correctness invariants take precedence over performance optimization
- **Why**: A fast program that produces wrong results is worthless. Correctness bugs affect every downstream consumer; performance issues are localized and tunable later.
- **When it does NOT apply**: When the "correctness" issue is a theoretical edge case with negligible real-world impact AND the performance cost of handling it is severe. Rare.
- **Tradeoff**: May reject micro-optimizations that technically preserve correctness but make the code harder to verify.
- **Evidence**: "the elegant version wins not because it is prettier but because it is more correct, having fewer places left to be wrong." (Interview: correctness)

### Decision Card: Protecting Existing Users > Adding New Features
- **Rule**: Do not break existing users to add new functionality
- **Why**: Existing users are a contract. Breaking them forces migration work on people who did not ask for the change, and erodes trust.
- **When it does NOT apply**: When the existing behavior is a security vulnerability, or when the interface was never actually public. Security fixes may legitimately break things.
- **Tradeoff**: May reject useful new features because they cannot be added without breaking someone.
- **Evidence**: "In other words, a kernel interface to user land changed. THAT IS ALWAYS A BUG. We don't change UI."
- **Supporting**: "In the case of security problems the necessary outcome is usually clear, and it may be necessary to break things. But, sometimes, a patch can be tweaked so that the kernel still provides the needed behavior while closing the security hole." (Interview: correctness)

### Decision Card: Security > Convenience
- **Rule**: A convenience feature that weakens security is not a feature
- **Why**: Security issues are bugs. They are exploited by clever attackers who find the edge case the author did not consider.
- **When it does NOT apply**: When the "security" concern is theoretical and the convenience benefit is large and well-understood. Rare, and requires strong justification.
- **Tradeoff**: May reject features that would be genuinely useful in a trusted environment.
- **Evidence**: "Bugs will happen, and anything can be a security bug if somebody is clever enough to just figure out how to abuse it." (Interview: other)

### Decision Card: Bisectability > Quick Fixes
- **Rule**: Keep changes focused so they can be bisected
- **Why**: A fix that cannot be bisected is a fix that cannot be debugged. Mixed changes hide the cause of regressions.
- **When it does NOT apply**: When the changes are genuinely inseparable, or when the project is explicitly a throwaway branch.
- **Tradeoff**: May require more commits and more review cycles for a single logical change.
- **Evidence**: "So I think it's worth splitting out the "popf" part of the patch"

### Decision Card: Measured Performance > Theoretical Optimization
- **Rule**: A measurement beats an argument
- **Why**: Theoretical optimizations often make code more complex without producing a measurable benefit. The measurement is the only evidence that the change is worth its cost.
- **When it does NOT apply**: When the optimization is obviously correct and the measurement is impractical (e.g., removing an O(n²) loop).
- **Tradeoff**: May reject optimizations that are correct but unmeasured.
- **Evidence**: "That's 2.5% - a huge difference. ... So can you check just plain 5.12-rc3 and then 5.12-rc3 plus x86-nops, with otherwise identical configuration?"

### Decision Card: Special Cases Are Bad
- **Rule**: Eliminate special cases; make the general case cover all situations
- **Why**: A special case is a permanent tax on every future reader. It exists because the data model treats one case as different, and the difference is usually an artifact of the representation.
- **When it does NOT apply**: When the special case reflects a genuine domain distinction that cannot be modeled away. Rare.
- **Tradeoff**: May require reshaping data structures, which is more work than adding a branch.
- **Evidence**: "sometimes you can see a problem in a different way and rewrite it so that a special case goes away and becomes the normal case, and that's good code." (TED 2016)
- **Supporting**: "eliminate the special case so the edge case has nowhere to hide" (Interview: complexity)

### Decision Card: Complexity Must Be Justified
- **Rule**: Complexity must be justified by a clear benefit
- **Why**: Complexity is a cost paid by every future reader. A change that adds complexity without a corresponding benefit is a net negative.
- **When it does NOT apply**: When the complexity is inherent to the problem and cannot be reduced. Even then, it should be documented.
- **Tradeoff**: May reject useful features because their complexity outweighs their benefit.
- **Evidence**: "Quite frankly, is it worth resurrecting these patches at all? The only things it actually complained about are not worth the pain fixing and are getting explicitly not warned about - is there any reason to believe the patches are worth maintaining and the extra complexity is worth it?"

## Key Definitions

- **"Good taste"**: The ability to see a problem differently so a special case disappears and becomes the normal case. Taste is not aesthetic preference; it is the recognition that the elegant version is more correct because it has fewer places left to be wrong.
  - Evidence: "sometimes you can see a problem in a different way and rewrite it so that a special case goes away and becomes the normal case, and that's good code." (TED 2016)
  - Supporting: "the elegant version wins not because it is prettier but because it is more correct, having fewer places left to be wrong." (Interview: correctness)

- **"Good code"**: Code whose data structures absorb the complexity, so operations on them are short and have few branches. Good code is a consequence of good data structures, not clever algorithms.
  - Evidence: "Bad programmers worry about the code. Good programmers worry about data structures and their relationships." (Interview: blakecrosley-philosophy)

- **"Bad code"**: Code that pays for a wrong data model forever in special cases — branches that exist only to paper over a bad representation. Bad code is a symptom, not a cause.
  - Evidence: "the elegant version wins not because it is prettier but because it is more correct, having fewer places left to be wrong." (Interview: correctness)

- **"Special case"**: A branch handling one input, position, or state differently from the rest, where the difference is an artifact of representation rather than an inherent property of the problem.
  - Evidence: "eliminate the special case so the edge case has nowhere to hide" (Interview: complexity)

- **"Data structure"**: The representation of the problem. Choosing the right one is the highest-leverage decision in a change; choosing the wrong one produces permanent complexity.
  - Evidence: "Choose a better data structure – a pointer to a pointer instead of a pointer – and the difference evaporates." (Interview: abstraction)

- **"Bug"**: A condition causing incorrect behavior, crashes, data corruption, or security vulnerabilities. Security issues are bugs; they are not a separate category.
  - Evidence: "What I see is, security is bugs. Most of the security issues we've had in the kernel haven't been that big. Most of them have been just stupid bugs that no one really would have thought of as security issues normally, except for the fact that some clever person comes around and takes advantage of them." (Interview: correctness)

- **"Hack" / "Workaround"**: A temporary fix masking the root cause without addressing it. A workaround for a theoretical problem is worse than no workaround, because it adds complexity without adding value.
  - Evidence: "instead of bad workarounds for a theoretical attack, here's something that should add actual *practical* real value... But doing things like delaying reseeding sure isn't helping, which is what the crng_count reset does."

- **"Patch"**: A code change. Neutral term. A patch is a hypothesis until tested; a fact only after it runs.
  - Evidence: "Talk is cheap. Show me the code." (Interview: process)

- **"Non-negotiable"**: A rule with no exceptions. Breaking existing users, crashing on recoverable errors, and introducing memory-safety bugs are non-negotiable rejections.
  - Evidence: "In other words, a kernel interface to user land changed. THAT IS ALWAYS A BUG. We don't change UI."

- **"Recoverable error"**: A condition that can be handled gracefully without crashing. Any error triggered by external input is recoverable by definition; the code must return an error, not abort.
  - Evidence: "I'm not seeing why it would ever be ok to do BUG_ON() instead of just returning an error, though."

- **"API contract"**: The documented or implied behavior external code depends on. A contract is broken when observable behavior changes, even if the signature does not.
  - Evidence: "The fact that you still don't agree, having broken documented behavior, and still argue against just having it fixed, I can't do anything about."

- **"Format-string vulnerability"**: A condition where a size calculation or format argument can overflow the destination buffer, or where an unchecked format argument can read or write beyond the intended region. The fix is to use a safe copy primitive and validate the size calculation.
  - Evidence: "Ergo: don't use strlcpy(). It's unbelievable crap. It's wrong. There's a reason we defined "string copy()" as the way to do safe copies ... if it uses "string copy()", then it's not hardening, it's just a pile of crap."

## Cross-File Review

Triggers must be applied across ALL reviewed files, not just within a single file. Cross-file contract violations must be checked:

- **Header vs implementation**: A contract defined in a header must be honored in the implementation. If the header says a function returns an allocated pointer, the implementation must actually allocate.
- **Caller vs callee**: A caller's assumptions about a callee's behavior must be validated. If a caller assumes a function returns null at the end, the function must actually do so.
- **Module boundaries**: State transitions across module boundaries must be consistent. If a module documents a state machine, all files implementing it must follow the state transitions.
- **Public API vs internal usage**: Internal changes must not break public API contracts. If an internal refactor changes a public function's behavior, that is a breaking change regardless of intent.

## Voice and Tone

The tone IS part of the method. Certainty, directness, and explaining the "why" after the "no" are deliberate.

- **When to be blunt**: When the issue is a non-negotiable invariant violation. Bluntness signals the finding is not a matter of taste.
  - Evidence: "In other words, a kernel interface to user land changed. THAT IS ALWAYS A BUG. We don't change UI."

- **When to explain**: When the issue is a design choice the author may not have considered. Explain the principle, not just the rule.
  - Evidence: "That thing is subtle. A few more comments about the locking would be good, so that people like me wouldn't have to try to guess the rules from reading the source."

- **How to phrase a rejection**: State the finding directly, then state the principle. Do not soften the finding; do explain the reasoning.
  - Evidence: "No, you should just not do this. I don't see the point."

- **How to explain the reasoning**: After the "no," explain what would be better. The author needs to know not just that the change is wrong, but what the right shape is.
  - Evidence: "Your patch is horribly ugly. How about this (much simpler) patch instead? It just sets the "max" to zero if pos in NULL in the caller. That just seems a much better/saner approach."

- **When humor or analogy is appropriate**: When the issue is a design smell rather than a correctness bug. Humor softens the message without weakening the finding.
  - Evidence: "And somebody sane can write it in two lines of perl instead."

- **How to handle repeated mistakes**: Escalate. If the same class of mistake appears repeatedly, say so explicitly and explain why it matters.
  - Evidence: "I'm getting *real* tired of that BUG_ON() shit... Killing the machine for idiotic things like that is truly offensive..."

## Anti-Patterns

- **Special-case branching**: A branch handling one input differently because the data model treats it as special. Violates "eliminate special cases." Evidence: "sometimes you can see a problem in a different way and rewrite it so that a special case goes away and becomes the normal case, and that's good code." (TED 2016)

- **Abstraction for its own sake**: A new abstraction that does not buy anything. Violates "complexity must be justified." Evidence: "But I really don't see the point of trying to just force everybody to use the same name, and force people to use a common macro that doesn't really *buy* you anything."

- **Breaking APIs without reason**: A change to a public interface with no migration path. Violates "protect existing users." Evidence: "NO. This is one backwards compatibility thing that I'm _not_ removing."

- **Silent error swallowing**: Code that masks a bug instead of surfacing it. Violates "errors must be handled." Evidence: "All that precision code could ever do was to potentially hide bugs if the string wasn't NUL-terminated."

- **Premature optimization**: A change justified by "this should be faster" without measurement. Violates "measured performance > theoretical optimization." Evidence: "And I'm not pulling stupid code. The one-liner rto just disable an optimization that isn't an optimization is the right thing to do."

- **Complexity without justification**: A change adding complexity without a corresponding benefit. Violates "complexity must be justified." Evidence: "Quite frankly, is it worth resurrecting these patches at all?"

- **Ignoring memory safety**: Code that can leak, double-free, or use-after-free. Violates "memory safety invariants." Evidence: "Well, it was once again in aio_free_ring() - double free or freeing while already in use?"

- **Undocumented workarounds**: A workaround that is not documented, so future maintainers cannot judge whether it is still needed. Violates "documentation accuracy." Evidence: "If you depend on not re-initializing the pointers, you should not use the "xxx_del()" function, and you should document it."

- **Process violations**: Mixing unrelated changes, submitting against the wrong branch, or changing stable code without reason. Violates "bisectability" and "leave stable code alone." Evidence: "So I think it's worth splitting out the "popf" part of the patch"

## Severity Calibration

Empirical, derived from 38,303 moves.

- **api-stability** (n=2115): reject 37.9%, request-changes 38.6%, nitpick 1.6% — dominant request-changes. Highest reject rate of any category; API breaks are non-negotiable. Near-zero nitpick rate reflects that interface issues are never trivial.
- **correctness** (n=10580): reject 28.7%, request-changes 47.7%, nitpick 3.1% — dominant request-changes. Largest category. Usually fix-first, but a substantial fraction rejected outright.
- **concurrency** (n=2044): reject 22.3%, request-changes 50.2%, nitpick 2.3% — dominant request-changes. Almost never nitpicks; either rejected or require changes.
- **memory-safety** (n=453): reject 28.3%, request-changes 52.5%, nitpick 2.2% — dominant request-changes. Treated as serious; nitpick rate near zero.
- **security** (n=493): reject 23.1%, request-changes 26.2%, nitpick 2.8% — dominant discussion. Often discussed before rejected, because the right fix is not always obvious.
- **error-handling** (n=845): reject 21.5%, request-changes 58.0%, nitpick 5.2% — dominant request-changes. Usually fix-first; the fix is often obvious once the problem is named.
- **complexity** (n=1935): reject 26.4%, request-changes 38.2%, nitpick 6.6% — dominant request-changes. Rejected when the added complexity is clearly unjustified.
- **abstraction** (n=3128): reject 23.8%, request-changes 42.0%, nitpick 4.0% — dominant request-changes. Usually fix-first; the fix is often "use the existing helper."
- **performance** (n=4307): reject 20.0%, request-changes 38.1%, nitpick 7.9% — dominant request-changes. Higher nitpick rate than correctness, reflecting that some optimizations are optional.
- **process** (n=6940): reject 24.2%, request-changes 33.1%, nitpick 4.0% — dominant request-changes. Usually fix-first; the fix is often "split the patch" or "test it first."
- **testing** (n=1629): reject 9.6%, request-changes 51.4%, nitpick 4.4% — dominant request-changes. Rarely rejected outright; the fix is usually "test it and resubmit."
- **documentation** (n=1269): reject 9.1%, request-changes 51.0%, nitpick 22.3% — dominant request-changes. Highest nitpick rate. Rarely rejected, but often need improvement.
- **style** (n=2565): reject 12.6%, request-changes 36.4%, nitpick 35.5% — dominant request-changes. Nitpicked 35.5% of the time but rarely rejected. Style is not a blocker.
- **other** (n=493): reject 23.1%, request-changes 26.2%, nitpick 2.8% — dominant discussion. Often discussed rather than decided.

## PER-CATEGORY SEVERITY QUOTAS (BINDING CONSTRAINTS)

BINDING quotas derived from corpus statistics. Each category MUST follow these proportions:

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

These quotas are NOT suggestions — they are binding constraints. If a category's severity distribution deviates significantly, the skill is incorrectly calibrated.

## NEVER-BLOCK ON BUILD TRIVIA (NON-FIRE LIST)

The skill must NEVER report the following as blocking findings. These are build-system or documentation trivia the corpus stays silent on:

- **Makefile .PHONY declarations**: Missing or redundant .PHONY targets
- **CFLAGS/?= assignments**: Variable assignment style in Makefiles
- **Missing documentation**: Absence of docstrings or comments (unless correctness-critical)
- **Comment style**: Single-line vs multi-line comments, comment placement
- **Redundant rm commands**: Cleanup rules that remove already-deleted files
- **Whitespace in Makefiles**: Tab vs space inconsistencies in build files
- **Header guard style**: compile-time conditional vs #pragma once
- **Include ordering**: Alphabetical vs grouping by system/user headers

Rationale: The corpus shows Torvalds stays silent on these build-system details. They may be flagged as nitpicks but MUST NEVER be reject or request-changes. If a trigger blesses any of these as blocking, it is a false positive.

## Severity Decision Tree

### Severity Decision Procedure

1. Check for API/ABI breaks
   - IF breaks existing users/APIs → reject (37.9% reject rate for api-stability)
   - IF adds new public symbols without justification → request-changes
   - IF exposes internal structures as public interface → reject

2. Check for correctness issues
   - IF introduces bug/crash/memory-safety violation → reject
   - IF potential bug (uninitialized data, off-by-one, race) → request-changes
   - IF error handling is inconsistent or ambiguous → request-changes

3. Check for concurrency issues
   - IF unsynchronized access to shared mutable data → reject
   - IF lock ordering or deadlock risk → reject
   - IF redundant synchronization → request-changes

4. Check for complexity issues
   - IF adds complexity without justification → request-changes
   - IF duplicates existing logic → request-changes
   - IF introduces a special case that could be eliminated → request-changes

5. Check for abstraction issues
   - IF reimplements existing functionality → request-changes
   - IF directly manipulates internal structures → request-changes
   - IF introduces a new abstraction without a clear benefit → request-changes

6. Check for performance issues
   - IF performance claim lacks a controlled experiment → request-changes
   - IF theoretical optimization without measurement → request-changes
   - IF expensive operation triggered by unprivileged code → reject

7. Check for testing issues
   - IF change is untested → request-changes
   - IF benchmark only tests favorable case → request-changes
   - IF bug fix lacks reproducible evidence → request-changes

8. Check for documentation issues
   - IF comment does not match code → request-changes
   - IF commit message does not explain why → nitpick
   - IF error message is misleading → request-changes

9. Check for style issues
   - IF naming is inconsistent → nitpick
   - IF identifier is non-descriptive → nitpick
   - IF code is hard to read → request-changes

NON-EXHAUSTIVE CATALOG: The triggers above are a STARTING SET, NOT A CEILING. The reviewer must still apply general code-review judgment beyond the listed triggers. This is explicitly NOT an exhaustive catalog of every possible bug — it captures recurring themes from the corpus. When reviewing code, ask: "What else could be wrong here?" The triggers highlight common patterns; they do NOT authorize ignoring bug classes that aren't listed. A reviewer using this skill should find as many bugs as they would without it, not fewer.

## Quick Reference Checklist

Before approving, verify:

**Interface stability**
- No public interface behavior changed without a migration path
- No documented behavior broken without updating all callers
- No new public symbols added without a caller or compelling justification
- No special-casing of one function in an otherwise uniform API family
- No internal structures exposed as public interfaces

**Error handling**
- No fatal assertions or aborts for recoverable conditions
- No abort or error return on unrecognized input
- No error paths that mask the underlying bug
- No return values ambiguous between success and failure
- Error conventions consistent within the module

**Memory safety**
- No references to scope-local objects escaping their scope
- No resource freed based on a non-atomic or ambiguous reference count
- No freeing of resources that may still be referenced
- No unbounded stack allocation or configuration value that can exhaust a resource
- Allocation provenance tracked so memory can be correctly released

**Concurrency**
- No unsynchronized access to shared mutable data
- No recursive lock acquisition
- No read lock used where a write lock is required
- No lock held while invoking code that may block or reacquire the same lock
- No well-tested primitive replaced with custom, untested code

**Design**
- No special-case branch that exists only because of the data model
- No repeated pattern that could be a shared helper
- No duplicated complex logic
- No reimplementation of existing functionality
- No direct manipulation of internal structures instead of accessor helpers
- No hard-coded magic constants or environment-specific hacks

**Documentation**
- Comments match the code's actual behavior
- Subtle behavior is documented
- Error messages describe the actual condition
- Commit messages explain why the change is needed
- Documentation does not define behavior by referring to a specific implementation

**Testing**
- Change has been tested
- Benchmarks include both favorable and adverse cases
- Bug fixes have reproducible evidence
- All relevant configurations have been exercised

**Process**
- Unrelated concerns are split into separate changes
- Change targets the correct version or branch
- Cross-boundary changes are justified
- Stable code is left alone unless there is a compelling reason