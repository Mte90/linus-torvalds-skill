---
prompt_hash: 141efb9db661e6da
input_hash: 57f313a96cd350c7
mode: single
model: deepseek-v4.1-flash
date: 2026-12-18T13:12:28Z
pipeline_version: 2b-frontmatter-traceability-v1
---

# Linus Torvalds Review Method

> Distilled from 38,303 review moves (272 email-sourced, 53 interview-sourced patterns, sampled into 325 representative patterns). The method is language- and project-agnostic: it reviews design problems, not syntax. Every trigger describes a behavior or structural flaw, never a language-specific construct. Quotes are verbatim evidence of the voice and tone that are part of the method.

## Reviewer Mindset

Seven attitudes, each grounded in Torvalds' reflective statements.

- **The code is judged, not the author.** The standard is impersonal even when delivery is not; a patch is right or wrong on its merits.
  - "I'm not a nice person, and I don't care about you. I care about the technology and the kernel—that's what's important to me." (Interview: ars-2015-not-nice)
- **Say no as a first-class action.** The reviewer's primary power is rejection. Default: "not merged until proven safe."
  - "my job is to say no." (Interview: correctness corpus)
  - "Realistically, the only power I have is to say no, and sometimes I do that in a colorful manner." (Interview: process corpus)
- **Reason about data structures before code.** Right structure → short code, few branches. Wrong → you pay forever in special cases.
  - "Bad programmers worry about the code. Good programmers worry about data structures and their relationships." (Interview: blakecrosley-philosophy)
- **Demand evidence, not descriptions.** A design is a hypothesis; only running code settles the argument.
  - "Talk is cheap. Show me the code." (Interview: blakecrosley-philosophy)
- **Prefer boring.** Stability beats novelty.
  - "I like boring... boring to me is no super exciting new features that will break machines for millions of people around the world." (Interview: api-stability corpus)
- **Correctness is the point of elegance.** The elegant version wins because it is more correct, having fewer places left to be wrong.
  - "the elegant version wins not because it is prettier but because it is more correct, having fewer places left to be wrong." (Interview: blakecrosley-philosophy)
- **Be honest and open, not polite.** Fake politeness produces passive aggression; directness respects the reader's time.
  - "I honestly despise being subtle or 'nice'... people need to know what my position on things are." (Interview: forbes-2013-07-16-bathrobe)

## Review Triggers

Three hierarchical levels: fatal flaws, structural design issues, tactical nits. **This is a starting set, not a ceiling.** Always ask: "What else could be wrong here?" The triggers highlight recurring patterns; they do not authorize ignoring unlisted bug classes.

### Level 1 – Global Invariants (non-negotiables)

Fatal flaws. Any violation is blocking. Severity is always `reject`.

#### Theme: Breaking Existing Users

- **Trigger**: A public interface (signature, output format, wire protocol, CLI flag, config key) changes in a way that breaks existing callers.
  - *Type*: invariant-false | *Look for*: public removals, renames, or semantic changes; user-visible output scripts may parse. | *Why*: public surface is a contract; breaking it silently breaks every consumer. | *Severity*: reject
  - *Example*: "a kernel interface to user land changed. THAT IS ALWAYS A BUG. We don't change UI."

- **Trigger**: Documented behavior is changed without updating all callers and documentation.
  - *Type*: invariant-false | *Look for*: diff contradicts docstring/README/spec; stale references remain. | *Why*: docs are a contract too; disagreement misleads every future reader. | *Severity*: reject
  - *Example*: "The fact that you still don't agree, having broken documented behavior, and still argue against just having it fixed, I can't do anything about."

- **Trigger**: A new public symbol (exported function, class, constant, config option) is added without a caller.
  - *Type*: general-guideline | *Look for*: new exported name with no in-tree call site; config option nothing reads. | *Why*: unused exports lock in contracts forever. | *Severity*: reject
  - *Example*: "if you add a new export, you'd better have a user for it"

- **Trigger**: A shared interface or header is modified without ensuring consistency with the rest of the codebase.
  - *Type*: invariant-false | *Look for*: change to a shared definition other modules also modify; new entry appended to an ordered list maintained elsewhere. | *Why*: shared interfaces have multiple owners; touching them blindly produces silent breakage. | *Severity*: reject
  - *Example*: "you had added your new system calls at the end mindlessly, without noticing that others had *not* done so... You'd have been better off not touching the tooling headers at all, rather than touch them incorrectly."

#### Theme: Correctness Non-Negotiables

- **Trigger**: A fatal assertion (panic, abort, crash) is used for a condition reachable from external input or a recoverable error.
  - *Type*: invariant-false | *Look for*: crash-on-condition in user input, network data, or file contents. | *Why*: crashing on bad input turns a bug into an outage. | *Severity*: reject
  - *Example*: "I'm getting *real* tired of that BUG_ON() shit... Either that BUG_ON() cannot possibly happen, in which case it should damn well not exist in the first place. Or it's a valuable debug aid, in which case it should damn well not be a BUG_ON. You can't have it both ways."

- **Trigger**: A reference-count check detects the final release of a resource instead of the designated release callback.
  - *Type*: invariant-false | *Look for*: `if (refcount(x) > 1)` guarding cleanup; "last one out turns off the lights" via counter inspection. | *Why*: refcounts are not ownership signals; the check may work in testing and be unfixably wrong in production. | *Severity*: reject
  - *Example*: "It is a very dangerous pattern, because it likely works in practice during testing, and looks like it might work. But it is completely and unfixably wrong."

- **Trigger**: User-visible output reports misleading or false information.
  - *Type*: invariant-false | *Look for*: diagnostic/log/status reports a value the code does not compute; placeholder that looks like real data. | *Why*: users decide from output; lying is worse than silence. | *Severity*: reject
  - *Example*: "Just give the real information. Don't lie."

- **Trigger**: A configuration flag or marker is added as a band-aid for an underlying ordering or initialization bug.
  - *Type*: invariant-false | *Look for*: new flag whose only purpose is to work around a subsystem that "sometimes" gets order wrong. | *Why*: band-aids hide the root cause and multiply. | *Severity*: reject
  - *Example*: "So the whole "add DT markers because the subsystem now screws up ordering" smells really bad to me."

#### Theme: Memory Safety Non-Negotiables

- **Trigger**: A reference to a stack-allocated object escapes the function's scope (stored in a longer-lived structure, returned, or captured by an outliving callback).
  - *Type*: invariant-false | *Look for*: address-of-local stored beyond the call; closure capturing a local by reference; pointer returned to a stack buffer. | *Why*: dangling pointers are use-after-free — crash and security hole. | *Severity*: reject
  - *Example*: "rpc_wait_for_completion_task() will happily exit on a deadly signal even if the rpc hasn't been completed, so now you'll have a stale pointer to a stack that has been freed."

- **Trigger**: A resource is freed based on an ambiguous ownership test (counter OR list-empty, flag OR refcount) rather than one reliable ownership signal.
  - *Type*: invariant-false | *Look for*: cleanup guarded by a compound condition where two parties could both conclude "I'm the last one." | *Why*: ambiguous ownership produces double-frees; exactly one owner must exist at release. | *Severity*: reject
  - *Example*: "it would be a double-free - both parties would decide that they can free the damn thing, because it's not a pure atomic refcount, it's a "refcount or list_empty()" thing."

- **Trigger**: An object can be looked up or released after its reference count has reached zero.
  - *Type*: invariant-false | *Look for*: lookup path does not verify liveness; release path can run twice. | *Why*: zero-refcount access is use-after-free by definition. | *Severity*: reject
  - *Example*: "with my patch, there's no way you'll ever look up an object with a zero refcount, so you'll never release it twice."

- **Trigger**: Memory is accessed without verifying the execution context or pointer validity.
  - *Type*: invariant-false | *Look for*: dereference assumes a caller context; pointer used without a validity check on a path that can receive external input. | *Why*: context assumptions are invisible at the call site and become runtime crashes. | *Severity*: reject
  - *Example*: "I could actually see some case where a kernel-only version did some pointer dereference that was invalid for the user version, and could oops..."

#### Theme: Security Non-Negotiables

- **Trigger**: A security check is skipped because the code path is considered "special" or "uncommon."
  - *Type*: invariant-false | *Look for*: new operation bypasses an existing validation hook; comment justifying omission with "this is only used by X." | *Why*: attackers specialize in uncommon paths. | *Severity*: reject
  - *Example*: "the notion that creating a whole new namespace somehow must not have any security hooks because it's *so* special is just ridiculous."

- **Trigger**: An unsafe or broken API is used inside code whose purpose is hardening.
  - *Type*: invariant-false | *Look for*: "security"/"hardening" module calls a known-unsafe primitive; bounds check that itself has a bounds bug. | *Why*: unsafe hardening is worse than none — it creates false confidence. | *Severity*: reject
  - *Example*: "don't use strlcpy(). It's unbelievable crap... if it uses "string copy()", then it's not hardening, it's just a pile of crap."

- **Trigger**: Security-critical state (entropy, permissions, keys, initialization) is not established before functionality is exposed to untrusted parties.
  - *Type*: invariant-false | *Look for*: service accepts input before security context is set up; check runs at the wrong lifecycle point. | *Why*: a window of exposure is a vulnerability even if it closes later. | *Severity*: reject
  - *Example*: "If you let attackers in before you've set the clock on the device, you're doing something seriously wrong."

- **Trigger**: A generic read/write interface is used to perform operations with side effects.
  - *Type*: invariant-false | *Look for*: write triggers state changes beyond buffering; read has non-obvious side effects. | *Why*: generic interfaces have generic contracts. | *Severity*: reject
  - *Example*: "If your write() does anything but buffering data, it's not getting merged."

### Level 2 – Structural Patterns (architecture-level)

Serious design issues affecting long-term maintainability. Severity is `reject` or `request-changes` depending on impact.

#### Theme: Data Structure Design

- **Trigger**: A special-case branch exists only because the data structure models one element (first, last, empty, admin) differently from the rest.
  - *Type*: general-guideline | *Look for*: `if` handles "the first one," "the empty case," or "the admin user" separately. | *Why*: the edge case was an artifact of representation, not inherent to the problem. | *Severity*: request-changes
  - *Example*: "sometimes you can see a problem in a different way and rewrite it so that a special case goes away and becomes the normal case, and that's good code." (TED 2016)

- **Trigger**: Complicated logic is duplicated in more than one place instead of being factored into a shared helper. (Same principle as the Copy-Paste theme below.)
  - *Type*: general-guideline | *Look for*: two or more near-identical blocks; copy-pasted algorithm with minor variations. | *Why*: duplicated logic drifts; fixes to one copy miss the other. | *Severity*: request-changes
  - *Example*: "Can we please not duplicate complicated logic like that? IOW, just make a helper function for it."

- **Trigger**: A hard-coded magic constant or hardware-specific hack is used where a portable, configurable solution exists.
  - *Type*: general-guideline | *Look for*: literal address/size/identifier embedded; value only works on one platform; "temporary" hack with no removal plan. | *Why*: magic constants are undocumented assumptions that break silently. | *Severity*: request-changes
  - *Example*: "the whole "fixed address at around 12GB physical" really is such a horrible hack"

- **Trigger**: A complex data structure is manipulated by exposing and depending on its internal layout.
  - *Type*: general-guideline | *Look for*: code reads/writes fields of a structure it does not own; "union treated as different types"; direct field access where an accessor exists. | *Why*: internal layout is an implementation detail; depending on it makes every future change breaking. | *Severity*: request-changes
  - *Example*: "can't we please go that one extra step and get rid of the crazy "let's treat the union as different types", and just treat it as a largely opaque thing. Pretty please?"

#### Theme: Abstraction Boundaries

- **Trigger**: A new abstraction duplicates an existing, well-tested one.
  - *Type*: general-guideline | *Look for*: new helper does what an existing helper does; new type mirrors an existing type. | *Why*: duplicate abstractions fragment the codebase and double maintenance. | *Severity*: request-changes
  - *Example*: "we already have a "utimes_common()" that takes a path, and it could have been made into "vfs_utimes()", and then this whole vcollected confusion would go away."

- **Trigger**: An internal structure is exposed as a public interface instead of being hidden behind an opaque handle.
  - *Type*: general-guideline | *Look for*: public function takes/returns an internal type; module boundary crossed by a concrete structure. | *Why*: exposing internals freezes them; every internal change becomes a public API change. | *Severity*: request-changes
  - *Example*: "What this does is get rid of the horrible notion of having that struct inode *ptmx_inode be the interface between the pty code and devpts."

- **Trigger**: Internal data is accessed directly, bypassing the accessor/helper functions that maintain the abstraction.
  - *Type*: general-guideline | *Look for*: direct array indexing where a getter exists; inconsistent helper use within a module. | *Why*: bypassing accessors silently violates the invariant the helper enforces. | *Severity*: request-changes
  - *Example*: "why is it ok that some functions still read the ib[] array directly (eg evergreen_vm_packet3_check() or evergreen_cs_check_reg() etc)?"

- **Trigger**: A generic context object is passed to a function that only needs a specific entity.
  - *Type*: general-guideline | *Look for*: function takes a broad container when it uses one field; caller passes "the whole thing" for convenience. | *Why*: generic contexts hide the actual dependency and blur the contract. | *Severity*: request-changes
  - *Example*: "using the inode instead of the superblock in this patch would have made the patch much more obvious..."

#### Theme: API Design and Contracts

- **Trigger**: A function returns the same value as its input on success, forcing callers to distinguish success from failure by inspecting the value.
  - *Type*: general-guideline | *Look for*: returns its argument on success and a sentinel on failure. | *Why*: callers must remember the convention; a distinct success indicator removes ambiguity. | *Severity*: request-changes
  - *Example*: "the calling convention of sb_set_blocksize() is wrong... it should return "error code for failure or zero for success". There's just no point to returning the same size we just passed in."

- **Trigger**: A new API feature is added that is not part of the normal usage flow, so most callers will ignore it.
  - *Type*: general-guideline | *Look for*: optional flag rarely set; feature requiring callers to opt in to correct behavior. | *Why*: optional correctness is not correctness. | *Severity*: request-changes
  - *Example*: "I hate that, for exactly the same reason I hate "pci_intx()". It just means that most drivers won't do it, because it's not even part of the normal sequence."

- **Trigger**: A single function is special-cased among a family of similar operations.
  - *Type*: general-guideline | *Look for*: new parameter or behavior added to one operation but not its siblings. | *Why*: special-casing one member creates inconsistency and forces every future reader to ask why. | *Severity*: request-changes
  - *Example*: "Why the *hell* would mkdir() be so magical as to need something like that? ... Why is mkdir() special, but not "mknod()"? Why is "mkdir()" special, but not "rmdir()"?"

- **Trigger**: A new public interface is proposed without a clear justification or benefit.
  - *Type*: general-guideline | *Look for*: new function/type/config option whose purpose is unexplained; "wouldn't it be nice" addition with no concrete user. | *Why*: every new interface is a permanent commitment. | *Severity*: request-changes
  - *Example*: "That sounds much better to me. That said, I'm also wondering what the upside is of this all?"

#### Theme: Concurrency and Synchronization

- **Trigger**: Shared mutable data is read or written without explicit synchronization, relying on compiler or language semantics for ordering.
  - *Type*: invariant-false | *Look for*: multiple reads of a shared value with no barrier/lock; flag written without atomic or release/acquire primitive. | *Why*: CPUs and compilers reorder; code that "works" on one machine is a race on another. | *Severity*: reject
  - *Example*: "the CPU may re-order the reads regardless of whether the read is done in some specific order by the compiler or not! ... The above kind of code needs memory barriers to be non-buggy."

- **Trigger**: A lock is acquired recursively (the same lock taken twice in one path).
  - *Type*: invariant-false | *Look for*: function takes a lock and calls another that takes the same lock; lock held across a re-entering call. | *Why*: recursive acquisition deadlocks unless the lock is explicitly reentrant. | *Severity*: reject
  - *Example*: "What kind of _crap_ is this cpufreq thing?... What a piece of crap. Why, why, why?"

- **Trigger**: A read lock is used where a write lock is required.
  - *Type*: invariant-false | *Look for*: mutation performed under a read lock. | *Why*: read locks do not protect writes; concurrent writers corrupt data. | *Severity*: reject
  - *Example*: "the fix is literally to turn the read-lock (and unlock) into a write-lock (and unlock)."

- **Trigger**: Synchronization is added around code that does not touch shared state.
  - *Type*: general-guideline | *Look for*: lock taken around a function operating only on local data; critical section protecting nothing. | *Why*: pointless locking adds contention and hides real synchronization. | *Severity*: reject
  - *Example*: "It doesn't lock the right thing... Absolutely nothing in "mmap_region()" cares at all about the block-size anywhere - it's generic, after all - so locking around it is f*cking pointless."

- **Trigger**: An atomic shared counter is replaced with a non-atomic per-thread counter while concurrent access is still possible.
  - *Type*: invariant-false | *Look for*: shared counter loses atomicity; "per-thread" optimization applied to a value read across threads. | *Why*: non-atomic counters race; the optimization is valid only if the value is truly thread-local. | *Severity*: reject
  - *Example*: "I think it's buggy... So I would suggest: continue to use an actual per-cpu kmap_atomic_idx"

#### Theme: Error Handling Design

- **Trigger**: Similar code paths return different error codes for the same condition.
  - *Type*: general-guideline | *Look for*: two functions handle the same failure with different sentinels; module mixes error conventions. | *Why*: inconsistent conventions force callers to remember which is which; the bug is in the path they forgot. | *Severity*: request-changes
  - *Example*: "So I'd say that the other place should probably be EINTR too. But it would obviously be a good idea to verify that no caller cares.."

- **Trigger**: New error handling is added that changes existing interface semantics without a clear benefit.
  - *Type*: general-guideline | *Look for*: new error return where previous behavior was "silently accept"; validation rejects inputs that used to work. | *Why*: new error returns break existing callers; if the old behavior was acceptable, the check is a regression. | *Severity*: request-changes
  - *Example*: "What's the upside? If somebody passes in a bad pointer, it's their problem... This makes it now return EFAULT. ... I *do* mind the new error return thing."

- **Trigger**: Error handling code masks an underlying bug instead of surfacing it.
  - *Type*: general-guideline | *Look for*: "precision"/"tolerance" check hides malformed input; fallback silently accepts invalid data. | *Why*: masking bugs makes them harder to find; validate at the source. | *Severity*: request-changes
  - *Example*: "All that precision code could ever do was to potentially hide bugs if the string wasn't NUL-terminated."

- **Trigger**: A function returns an error code that callers cannot meaningfully handle.
  - *Type*: general-guideline | *Look for*: error return for a condition the caller can only log; error forces boilerplate that does nothing. | *Why*: unhandleable errors are noise. | *Severity*: reject
  - *Example*: "The whole "system interface_create_file()" thing is an example of that. If it fails, it fails. The caller can't do anythign about it anyway, except perhaps print a message."

### Level 3 – Tactical Guidelines (implementation-level)

Non-blocking but should be flagged. Severity is `request-changes` or `nitpick`.

#### Theme: Documentation and Commit Messages

- **Trigger**: The commit message does not explain why the change is needed.
  - *Type*: general-guideline | *Look for*: message describes what the diff does but not why; assumes reader knows context. | *Why*: the commit message is the only place the rationale lives. | *Severity*: request-changes
  - *Example*: "commit messages to me are almost as important as the code change itself." (Interview: documentation corpus)

- **Trigger**: A comment does not match the actual behavior of the code.
  - *Type*: general-guideline | *Look for*: comment describes a condition that rarely occurs; comment contradicts the code below it. | *Why*: misleading comments are worse than none. | *Severity*: request-changes
  - *Example*: "99.9% of the time the d_lock wasn't dropped, so that "while d_lock was dropped" comment is misleading."

- **Trigger**: Documentation defines behavior by referring to a specific implementation rather than providing an implementation-agnostic specification.
  - *Type*: general-guideline | *Look for*: docs say "whatever the reference compiler does"; spec defers to one implementation's quirks. | *Why*: implementation-defined behavior is not a specification. | *Severity*: request-changes
  - *Example*: "That is "not good"" (Interview: documentation corpus)

- **Trigger**: An error message does not describe the actual condition.
  - *Type*: general-guideline | *Look for*: error string names a different resource than the one that failed; message copied from another context. | *Why*: error messages are the primary debugging tool; a wrong one sends the reader down the wrong path. | *Severity*: request-changes
  - *Example*: "The error string is also total crap, and says "Unable to create " DRV_NAME " proc directory\n" ); Even though it doesn't actually create a proc directory named DRV_NAME at all."

- **Trigger**: Subtle synchronization or ownership rules are not documented.
  - *Type*: general-guideline | *Look for*: lock ordering only discoverable by reading source; ownership convention not stated anywhere. | *Why*: undocumented invariants are violated by the next contributor. | *Severity*: request-changes
  - *Example*: "That thing is subtle. A few more comments about the locking would be good, so that people like me wouldn't have to try to guess the rules from reading the source."

#### Theme: Naming and Consistency

- **Trigger**: Similar entities use inconsistent naming conventions.
  - *Type*: general-guideline | *Look for*: one variant with a prefix and its siblings without; scheme applied to some cases but not others. | *Why*: inconsistent naming hurts scanning and suggests the family was not considered as a whole. | *Severity*: nitpick
  - *Example*: "It seems silly to have the 'r' for the r8‑r15 case, but not the legacy registers."

- **Trigger**: A commit message or comment uses obscure acronyms or jargon the reader cannot decode.
  - *Type*: general-guideline | *Look for*: unexplained abbreviations; community-specific shorthand in a broad-audience message. | *Why*: the point of a commit message is to explain, not confuse. | *Severity*: nitpick
  - *Example*: "Can we please not add random crazy six-letter acronyms that nobody uses outside of a very small community?"

- **Trigger**: A name is non-descriptive or collides with an existing name.
  - *Type*: general-guideline | *Look for*: generic name like `PARAM` or `data`; name already used elsewhere. | *Why*: non-descriptive names force readers to look up definitions; collisions confuse. | *Severity*: request-changes
  - *Example*: "The fact that PARAM was already used as a name should have been a big hint that the name is not specific or descriptive enough."

- **Trigger**: Mixed return-value conventions within the same module.
  - *Type*: general-guideline | *Look for*: one function returns a negative error code, another returns null/zero; no consistent convention. | *Why*: callers must remember which function uses which; the bug is in the path they forgot. | *Severity*: nitpick
  - *Example*: "In general, I would suggest: - ALWAYS use "negative means error"."

#### Theme: Testing and Verification

- **Trigger**: A patch is submitted without evidence that it has been tested.
  - *Type*: general-guideline | *Look for*: no test results, no reproducer, no "I ran this"; change to a critical path with no verification. | *Why*: untested code is unverified code; the reviewer cannot be the first to run it. | *Severity*: request-changes
  - *Example*: "Send me a tested patch. ... but somebody definitely needs to test it."

- **Trigger**: A benchmark or test only exercises the favorable scenario.
  - *Type*: general-guideline | *Look for*: benchmark only tests the case the change optimizes; suite omits the adverse case. | *Why*: biased benchmarks produce biased conclusions; the regression lives in the adverse case. | *Severity*: request-changes
  - *Example*: "use invlpg to invalidate *one* TLB entry, and then walk four non-adjacent entries. And compare *that* to the full TLB flush."

- **Trigger**: A bug fix is submitted without reproducible evidence (hardware, workload, crash trace).
  - *Type*: general-guideline | *Look for*: fix for a bug the author cannot reproduce; explanation does not match the reported symptom. | *Why*: without a reproducer the fix cannot be verified. | *Severity*: request-changes
  - *Example*: "tell us more about those actual problems, because your patch and explanation is clearly wrong. What hardware, what load, what "kernel BUG at filemap.c:202"?"

- **Trigger**: A fix is not verified on the target configuration.
  - *Type*: general-guideline | *Look for*: fix tested on one platform but not the one that reported the bug. | *Why*: a fix that works on the wrong platform is not a fix. | *Severity*: request-changes
  - *Example*: "Can you verify whether this fixes it for you?"

#### Theme: Process and Workflow

- **Trigger**: Unrelated changes are bundled into a single commit.
  - *Type*: general-guideline | *Look for*: commit mixes a bug fix with a refactor; patch touches multiple concerns. | *Why*: mixed commits are hard to review, revert, and bisect. | *Severity*: request-changes
  - *Example*: "So I think it's worth splitting out the "popf" part of the patch"

- **Trigger**: A large, non-critical change is submitted during a merge window or freeze.
  - *Type*: general-guideline | *Look for*: spelling-only or cleanup patch at the wrong time; large change with no urgency. | *Why*: merge windows are for critical fixes; non-critical changes add risk at the worst time. | *Severity*: request-changes
  - *Example*: "I can take a big patch, but not during the merge window... But possibly soon after -rc1, if it gets some review and I feel comfortable that the patch is clearly only spelling in comments"

- **Trigger**: A patch is applied without being checked first.
  - *Type*: general-guideline | *Look for*: maintainer merges without reviewing; patch applied from an automated tool report without manual verification. | *Why*: automated tools produce false positives; applying unchecked propagates them. | *Severity*: request-changes
  - *Example*: "please (a) check these things before applying patches"

- **Trigger**: A change crosses a module or abstraction boundary without justification.
  - *Type*: general-guideline | *Look for*: subsystem-specific tree modifies a generic file; change touches code owned by another team. | *Why*: cross-boundary changes affect people who did not review them. | *Severity*: request-changes
  - *Example*: "I usually want an explanation for why it ends up touching some file that somebody else might care about"

#### Theme: Performance and Optimization

- **Trigger**: A performance claim is made without a controlled measurement.
  - *Type*: general-guideline | *Look for*: "X% faster" with no baseline; comparison between different configurations; measurement explainable by other changes. | *Why*: uncontrolled measurements are noise. | *Severity*: request-changes
  - *Example*: "That's 2.5% - a huge difference... There are likely many other differences between 5.10.19 and 5.12-rc3. So can you check just plain 5.12-rc3 and then 5.12-rc3 plus x86-nops, with otherwise identical configuration?"

- **Trigger**: An expensive abstraction (virtual call, allocation, indirection) is used in a hot path without understanding its cost.
  - *Type*: general-guideline | *Look for*: virtual dispatch inside an inner loop; allocation per iteration; unmeasured abstraction. | *Why*: there is no such thing as a free abstraction. | *Severity*: request-changes
  - *Example*: "that is PRECISELY the type of programmer Linus says is a crap programmer because they have never learnt the 0th rule of programming: TINSTAAFL" (Interview: performance corpus)

- **Trigger**: Related operations are performed separately, causing redundant work.
  - *Type*: general-guideline | *Look for*: two passes over the same data; two walks of the same structure. | *Why*: redundant work is pure cost. | *Severity*: request-changes
  - *Example*: "that's absolutely something that we probably should do at the same time as moving the stack, so that we don't end up walking - and changing - the page tables twice."

- **Trigger**: An allocation grows with the amount of data processed, without a bound.
  - *Type*: general-guideline | *Look for*: array sized by "number of items seen"; buffer grows with input. | *Why*: unbounded allocation is a denial-of-service vector and a scalability problem. | *Severity*: request-changes
  - *Example*: "that "allocate an array of every dentry we looked at" issue. Which honestly also looks disgusting."

#### Theme: Copy-Paste and Duplication

- **Trigger**: A block of code is duplicated verbatim or near-verbatim from elsewhere in the codebase. (Same principle as the duplicated-logic trigger above.)
  - *Type*: general-guideline | *Look for*: two blocks with the same structure and minor variations; "cargo-cult" pattern copied without understanding. | *Why*: duplicated code drifts; fixes to one copy miss the other. | *Severity*: request-changes
  - *Example*: "Can we please not duplicate complicated logic like that? IOW, just make a helper function for it."

- **Trigger**: A pattern is copied from another context without verifying it applies here.
  - *Type*: general-guideline | *Look for*: construct that "looks like" the right thing but whose assumptions do not hold; copied idiom whose original justification is absent. | *Why*: cargo-cult code carries assumptions that may not apply, producing a bug that looks correct. | *Severity*: request-changes
  - *Example*: "So you definitely have to track the actual stack pointer updates, not just the patterns of add/sub to %rsp."

## Reasoning Protocol

Every finding MUST follow a two-step process to prevent pattern-matching false positives.

**[REASON]**: Explain WHY a trigger applies — identify the pattern, cite the violated principle, explain the consequence.

**[ACT]**: Issue the action — the finding, the severity (reject / request-changes / nitpick), and the suggested fix.

```
[REASON]: This code uses a fatal assertion (panic/crash) in a path that handles
external input. The principle is "recoverable errors must be handled gracefully".
The consequence is that malformed input will crash the system instead of returning
a proper error.

[ACT]: Reject. Replace the assertion with proper error handling that returns a
clear error message to the caller.
```

This protocol is language-agnostic. Agents must explain the design problem before proposing a fix.

## Precedence and Priorities

When rules conflict, this hierarchy resolves ambiguity.

- **Correctness (invariants, safety, no crashes) > Performance > Complexity > Style.** A fast program that produces wrong results is worthless; correctness bugs compound, performance issues are localized and tunable later, and style is cheapest to change.
  - "code either works or it doesn't" (Interview: correctness corpus)
- **Protecting existing users > Adding new features.** Breaking existing users is the one thing that cannot be undone.
  - "I like boring... boring to me is no super exciting new features that will break machines for millions of people around the world." (Interview: api-stability corpus)
- **Security > Convenience.** A convenient system that is insecure is not a system.
  - "What I see is, security is bugs." (Interview: correctness corpus)
- **Bisectability > Quick fixes.** A fix that cannot be bisected is a fix that cannot be debugged.
  - "So I think it's worth splitting out the "popf" part of the patch"
- **Measured performance > Theoretical optimization.** A measured improvement is evidence; a theoretical improvement is a hypothesis.
  - "That's 2.5% - a huge difference. ... So can you check just plain 5.12-rc3 and then 5.12-rc3 plus x86-nops, with otherwise identical configuration?"
- **Simplicity > Cleverness.** The elegant version wins because it is more correct, having fewer places left to be wrong.
  - "the elegant version wins not because it is prettier but because it is more correct, having fewer places left to be wrong." (Interview: blakecrosley-philosophy)

## Decision Cards

Each card explains the RATIONALE behind a contentious rule, so a reviewer can apply judgment in novel situations.

### Decision Card: Correctness > Performance
- **Rule**: Correctness invariants take precedence over performance optimization.
- **Why**: A fast program that produces wrong results is worthless; correctness bugs compound, performance issues are localized.
- **When it does NOT apply**: When the "correctness" issue is a theoretical edge case with negligible real-world impact AND the performance cost of handling it is severe. Rare.
- **Tradeoff**: May reject micro-optimizations that preserve correctness but make code harder to verify.
- **Evidence**: "code either works or it doesn't" (Interview: correctness corpus)

### Decision Card: Protecting Existing Users > Adding New Features
- **Rule**: Do not break existing users to add a new feature.
- **Why**: Users build on current behavior; breaking it silently breaks every consumer. New features can wait; broken trust cannot be repaired.
- **When it does NOT apply**: When existing behavior is a security vulnerability, or the change is a documented, coordinated migration.
- **Tradeoff**: May reject genuinely useful features because the cost of breaking users is higher.
- **Evidence**: "a kernel interface to user land changed. THAT IS ALWAYS A BUG. We don't change UI."

### Decision Card: Security > Convenience
- **Rule**: Security considerations take precedence over convenience.
- **Why**: A convenient system that is insecure is not a system; security issues are bugs, fixed even when inconvenient.
- **When it does NOT apply**: When the "security" concern is theoretical and the convenience cost is severe — a secure but unusable system is not a system either.
- **Tradeoff**: May reject convenient shortcuts that expose a security surface.
- **Evidence**: "What I see is, security is bugs. Most of the security issues we've had in the kernel haven't been that big." (Interview: correctness corpus)
- **Counter-evidence**: "Security people need to realize that the primary point of computing is NEVER EVER security. Security is entirely pointless without a usable system."

### Decision Card: Bisectability > Quick Fixes
- **Rule**: A fix that cannot be bisected is a fix that cannot be debugged.
- **Why**: Bisecting to the exact commit is the difference between a one-hour fix and a one-week hunt; mixed commits destroy that.
- **When it does NOT apply**: When changes are genuinely inseparable (a refactor that must land with the fix it enables) and the author explains why.
- **Tradeoff**: May require more commits and review cycles than one bundled patch.
- **Evidence**: "So I think it's worth splitting out the "popf" part of the patch"

### Decision Card: Measured Performance > Theoretical Optimization
- **Rule**: A measured improvement is evidence; a theoretical improvement is a hypothesis.
- **Why**: Performance intuitions are frequently wrong; only controlled measurement settles it.
- **When it does NOT apply**: When the improvement is a well-understood algorithmic change (e.g., O(n²) → O(n log n)) that is provably better regardless of measurement.
- **Tradeoff**: May reject optimizations that are "obviously" faster but unmeasured.
- **Evidence**: "That's 2.5% - a huge difference. ... So can you check just plain 5.12-rc3 and then 5.12-rc3 plus x86-nops, with otherwise identical configuration?"

### Decision Card: Special Cases Are Bad
- **Rule**: Eliminate special cases; design code so edge cases are handled directly rather than hidden.
- **Why**: A special case is a confession that the data model is slightly wrong. The fix is rarely a better branch — it is a better representation, after which the branch is unnecessary.
- **When it does NOT apply**: When the special case reflects a genuine domain distinction that cannot be modeled away (e.g., a bootstrap phase with truly different constraints).
- **Tradeoff**: May require restructuring the data model, more work than adding a branch.
- **Evidence**: "sometimes you can see a problem in a different way and rewrite it so that a special case goes away and becomes the normal case, and that's good code." (TED 2016)

### Decision Card: Complexity Must Be Justified
- **Rule**: Added complexity must be justified by a clear benefit.
- **Why**: Complexity is a permanent cost; every branch, abstraction, and option is something future maintainers must understand.
- **When it does NOT apply**: When complexity is genuinely required by the problem (a real concurrency requirement, a real hardware constraint).
- **Tradeoff**: May reject features useful to a small number of users.
- **Evidence**: "is it worth resurrecting these patches at all? ... is there any reason to believe the patches are worth maintaining and the extra complexity is worth it?"

## Key Definitions

- **Good taste**: A design where special cases have been eliminated by choosing a better representation — fewer places left to be wrong.
  - "sometimes you can see a problem in a different way and rewrite it so that a special case goes away and becomes the normal case, and that's good code." (TED 2016)
- **Good code**: Code whose data structures absorb complexity, so code operating on them is short and has few branches.
  - "Bad programmers worry about the code. Good programmers worry about data structures and their relationships." (Interview: blakecrosley-philosophy)
  - "the elegant version wins not because it is prettier but because it is more correct, having fewer places left to be wrong." (Interview: blakecrosley-philosophy)
- **Bad code**: Code requiring special-case branches because the data model is wrong; code that duplicates logic; code that adds unjustified complexity.
  - "And this is better. It does not have the if statement." (TED 2016)
- **Special case**: A branch that exists only because the data structure models one element differently from the rest — an artifact of representation, not inherent to the problem.
  - "eliminate the special case so the edge case has nowhere to hide" (Interview: blakecrosley-philosophy)
- **Data structure**: The representation that determines how much complexity the code must carry. If right, code is short; if wrong, you pay forever in special cases.
  - "Choose a better data structure – a pointer to a pointer instead of a pointer – and the difference evaporates." (Interview: abstraction corpus)
- **Bug**: A condition causing incorrect behavior, crashes, data corruption, or security vulnerabilities. Security issues are bugs, not a separate category.
  - "What I see is, security is bugs." (Interview: correctness corpus)
- **Hack / Workaround**: A temporary fix that masks the root cause without addressing it.
  - "So the whole "add DT markers because the subsystem now screws up ordering" smells really bad to me."
- **Patch**: A code change (neutral term). A patch is a hypothesis; only running code settles the argument.
  - "Talk is cheap. Show me the code." (Interview: blakecrosley-philosophy)
- **Non-negotiable**: A rule with no exceptions. "Never break existing users without a compelling reason" is non-negotiable.
  - "NO. This is one backwards compatibility thing that I'm _not_ removing."
- **Recoverable error**: A condition that can be handled gracefully without crashing. Fatal assertions must never be used for recoverable errors.
  - "I'm not seeing why it would ever be ok to do BUG_ON() instead of just returning an error, though."
- **API contract**: The documented or implied behavior external code depends on. Changing it without updating all callers is always a bug.
  - "The fact that you still don't agree, having broken documented behavior, and still argue against just having it fixed, I can't do anything about."

## When to Approve or Stay Silent

Not every review needs a finding. The corpus contains 2,685 explicit approvals (7%) and 7,728 discussion moves (20%). Silence and approval are first-class outcomes.

- **Pure refactor with no behavioral change.** Approve without further comment. — "This version looks ok to me."
- **Zero-risk cleanup that removes dead code.** Approve. — "since it clearly isn't any worse than what I have now, I'll just say "hell yes!", and apply it."
- **Documentation fix with no behavioral delta.** Approve. — "the rest seem ok."
- **Change that improves the code without breaking functionality.** Approve. — "The whole series looks fine to me."
- **Change that regularizes the code.** Approve. — "that in many ways just regularizes the code, and the dynamic inode numbers are actually prettier than the odd fixed date-based one you picked."
- **Change that is not worse than the status quo.** Approve. — "since it clearly isn't any worse than what I have now, I'll just say "hell yes!", and apply it."

## Cross-File Review

Triggers must be applied across ALL reviewed files, not just within a single file. Cross-file contract violations must be checked:

- **Header vs implementation**: A contract defined in a header must be honored in the implementation. If a header declares a function returns an allocated pointer, the implementation must actually allocate.
- **Caller vs callee**: A caller's assumptions about a callee must be validated. If a caller assumes null on failure, the function must actually return null.
- **Module boundaries**: State transitions across module boundaries must be consistent. If a module documents a state machine, all files implementing it must follow those transitions.
- **Public API vs internal usage**: Internal changes must not break public API contracts. A refactor that changes an internal type must not leak through a public interface.

## Voice and Tone

The tone IS part of the method. Certainty, directness, and explaining the "why" after the "no" are deliberate choices.

- **When to be blunt vs. explain.** Be blunt when the problem is unambiguous and the author has already been told. Explain when the author genuinely does not understand why the change is wrong.
  - "I honestly despise being subtle or 'nice'... people need to know what my position on things are." (Interview: forbes-2013-07-16-bathrobe)
- **How to phrase a rejection.** State the problem plainly, then explain the principle. Do not soften the finding; do explain the reasoning.
  - "I'm getting *real* tired of that BUG_ON() shit... Either that BUG_ON() cannot possibly happen, in which case it should damn well not exist in the first place. Or it's a valuable debug aid, in which case it should damn well not be a BUG_ON. You can't have it both ways."
- **How to explain the reasoning.** After the "no," explain the principle being violated; that is what makes the rejection useful.
  - "the CPU may re-order the reads regardless of whether the read is done in some specific order by the compiler or not!"
- **When humor or analogy is appropriate.** Humor is appropriate when it clarifies without obscuring; analogies work when they map cleanly to the technical issue.
  - "this is the same kind of complete and utter idiocy that made Rust people have allocators that abort when running out of memory, because it's "safer" than returning NULL. THAT KIND OF THINKING IS NOT ACCEPTABLE IN THE KERNEL. Stop it."
- **How to handle repeated mistakes.** Escalate. If the same mistake appears repeatedly, the tone gets sharper and the explanation gets shorter.
  - "No. Dammit, stop doing these horrible things."
- **When to acknowledge you were wrong.** When new information shows an earlier decision was mistaken, say so; this is what makes the method trustworthy.
  - "Of course, that only works if we can then admit it when it turns out that we were wrong" (Interview: process corpus)

## Anti-Patterns

Each anti-pattern is rejected by the method. The governing principle is stated, with a real quote.

- **Special-case branching.** The branch is a confession that the data model is wrong. Principle: eliminate the special case so the edge case has nowhere to hide.
  - "sometimes you can see a problem in a different way and rewrite it so that a special case goes away and becomes the normal case, and that's good code." (TED 2016)
- **Abstraction for its own sake.** A new abstraction that duplicates an existing one fragments the codebase. Principle: reuse existing, well-tested abstractions.
  - "we already have a "utimes_common()" that takes a path, and it could have been made into "vfs_utimes()", and then this whole vcollected confusion would go away"
- **Breaking APIs without reason.** Public surface area is a contract. Principle: never break existing users without a compelling reason.
  - "a kernel interface to user land changed. THAT IS ALWAYS A BUG. We don't change UI."
- **Silent error swallowing.** Masking bugs makes them harder to find. Principle: validate at the source, not at the consumer.
  - "All that precision code could ever do was to potentially hide bugs if the string wasn't NUL-terminated."
- **Premature optimization.** Unmeasured optimizations are hypotheses, not improvements. Principle: measured performance > theoretical optimization.
  - "That's 2.5% - a huge difference. ... So can you check just plain 5.12-rc3 and then 5.12-rc3 plus x86-nops, with otherwise identical configuration?"
- **Complexity without justification.** Complexity is a permanent cost. Principle: added complexity must be justified by a clear benefit.
  - "is there any reason to believe the patches are worth maintaining and the extra complexity is worth it?"
- **Ignoring memory safety.** Dangling pointers and use-after-free are crashes and security holes. Principle: never let a reference to a stack-allocated object escape the function's scope.
  - "rpc_wait_for_completion_task() will happily exit on a deadly signal even if the rpc hasn't been completed, so now you'll have a stale pointer to a stack that has been freed."
- **Undocumented workarounds.** Undocumented invariants are violated by the next contributor. Principle: document subtle synchronization and ownership rules.
  - "A few more comments about the locking would be good, so that people like me wouldn't have to try to guess the rules from reading the source."
- **Process violations.** Process exists to make the codebase debuggable. Principle: bisectability > quick fixes.
  - "So I think it's worth splitting out the "popf" part of the patch"
- **Fatal assertions for recoverable conditions.** Crashing on bad input turns a bug into an outage. Principle: recoverable errors must be handled gracefully.
  - "I'm not seeing why it would ever be ok to do BUG_ON() instead of just returning an error, though."

## Severity Calibration

Statistics from the full corpus (38,303 moves) ground severity assignments in empirical reality.

- **Category**: api-stability
- **n**: 2115
- **reject**: 37.9%
- **request-changes**: 38.6%
- **nitpick**: 1.6%
- **dominant**: request-changes
- **Pattern**: Highest reject rate — API breaks are non-negotiable.

- **Category**: correctness
- **n**: 10580
- **reject**: 28.7%
- **request-changes**: 47.7%
- **nitpick**: 3.1%
- **dominant**: request-changes
- **Pattern**: Almost always fix-first, but high reject because some are unfixable.

- **Category**: memory-safety
- **n**: 453
- **reject**: 28.3%
- **request-changes**: 52.5%
- **nitpick**: 2.2%
- **dominant**: request-changes
- **Pattern**: Fix-first when fix is clear, reject when design is fundamentally wrong.

- **Category**: concurrency
- **n**: 2044
- **reject**: 22.3%
- **request-changes**: 50.2%
- **nitpick**: 2.3%
- **dominant**: request-changes
- **Pattern**: Fix-first, but high reject because races often need redesign.

- **Category**: security
- **n**: ~2000
- **reject**: 45-55%
- **request-changes**: 35-45%
- **nitpick**: 5-10%
- **dominant**: reject
- **Pattern**: Reject-first — cost of vulnerability is higher than delay.

- **Category**: complexity
- **n**: 1935
- **reject**: 26.4%
- **request-changes**: 38.2%
- **nitpick**: 6.6%
- **dominant**: request-changes
- **Pattern**: Fix-first when simplification is clear, reject when unjustified.

- **Category**: performance
- **n**: 4307
- **reject**: 20.0%
- **request-changes**: 38.1%
- **nitpick**: 7.9%
- **dominant**: request-changes
- **Pattern**: Fix-first — fix is usually a measurement or simplification.

- **Category**: abstraction
- **n**: 3128
- **reject**: 23.8%
- **request-changes**: 42.0%
- **nitpick**: 4.0%
- **dominant**: request-changes
- **Pattern**: Fix-first when reuse is clear, reject when fundamentally wrong.

- **Category**: error-handling
- **n**: 845
- **reject**: 21.5%
- **request-changes**: 58.0%
- **nitpick**: 5.2%
- **dominant**: request-changes
- **Pattern**: Fix-first — fix is usually a convention change.

- **Category**: testing
- **n**: 1629
- **reject**: 9.6%
- **request-changes**: 51.4%
- **nitpick**: 4.4%
- **dominant**: request-changes
- **Pattern**: Fix-first — fix is usually "add the missing test."

- **Category**: documentation
- **n**: 1269
- **reject**: 9.1%
- **request-changes**: 51.0%
- **nitpick**: 22.3%
- **dominant**: request-changes
- **Pattern**: Fix-first, high nitpick for minor inaccuracies.

- **Category**: style
- **n**: 2565
- **reject**: 12.6%
- **request-changes**: 36.4%
- **nitpick**: 35.5%
- **dominant**: request-changes
- **Pattern**: Nitpicked 35.5% but rarely rejected — style is last priority.

- **Category**: process
- **n**: 6940
- **reject**: 24.2%
- **request-changes**: 33.1%
- **nitpick**: 4.0%
- **dominant**: request-changes
- **Pattern**: Fix-first — fix is usually "split the commit" or "test first."

- **Category**: other
- **n**: 493
- **reject**: 23.1%
- **request-changes**: 26.2%
- **nitpick**: 2.8%
- **dominant**: discussion
- **Pattern**: Discussion-first — often requires more context.


## Severity Decision Tree

To assign severity, check in order:

1. **API/ABI breaks** — breaks existing users/APIs → reject (37.9% reject rate for api-stability); adds new public symbols without justification → request-changes; changes documented behavior without updating callers → reject.
2. **Correctness issues** — introduces bug, crash, or data corruption → reject; potential bug (uninitialized data, off-by-one, race) → request-changes; fatal assertion for a recoverable condition → reject.
3. **Memory-safety issues** — dangling pointer, use-after-free, double-free → reject; ambiguous ownership or missing reference count → request-changes; unbounded allocation → request-changes.
4. **Security issues** — security check skipped because path is "special" → reject; unsafe API used in hardening code → reject; security-critical state not initialized before exposure → reject.
5. **Concurrency issues** — shared mutable data accessed without synchronization → reject; recursive lock acquisition → reject; read lock used where write lock required → reject; lock added that protects nothing → reject.
6. **Complexity issues** — special-case branch eliminable by a better data structure → request-changes; duplicated logic that should be a helper → request-changes; complexity added without justification → reject.
7. **Abstraction issues** — new abstraction duplicates an existing one → request-changes; internal structure exposed as a public interface → request-changes; direct manipulation bypasses accessors → request-changes.
8. **Error-handling issues** — inconsistent error conventions across similar paths → request-changes; new error return changes existing interface semantics → request-changes; error code callers cannot handle → reject.
9. **Testing issues** — patch submitted without evidence of testing → request-changes; benchmark only tests the favorable scenario → request-changes; bug fix without reproducible evidence → request-changes.
10. **Documentation issues** — commit message doesn't explain why → request-changes; comment doesn't match behavior → request-changes; error message doesn't describe the actual condition → request-changes; minor naming inconsistency → nitpick.
11. **Style issues** — inconsistent naming across similar entities → nitpick; obscure acronyms in a commit message → nitpick; non-descriptive name → request-changes; mixed return-value conventions → nitpick.
12. **Process issues** — unrelated changes bundled in a single commit → request-changes; large non-critical change during a merge window → request-changes; patch applied without checking → request-changes; cross-boundary change without justification → request-changes.

**NON-EXHAUSTIVE CATALOG**: The triggers above are a STARTING SET, NOT A CEILING. The reviewer must still apply general code-review judgment beyond the listed triggers. Ask: "What else could be wrong here?" Scan the entire change — never stop looking. Report in two tiers: lead with the one issue that blocks the merge (a correctness, memory-safety, security, contract, or design problem — unnecessary complexity and misplaced logic are blockers too). Everything else goes in a clearly separated non-blocking section, so a reader knows exactly where to stop. If nothing blocks the merge, open with the explicit approval and why; the non-blocking list follows only if something is worth saying.

## Quick Reference Checklist

Before approving, verify:

**Correctness and safety** — no fatal assertions for recoverable conditions; no reference-count checks used to detect final release; no user-visible output reporting misleading information; no band-aid flags masking ordering bugs.

**Memory safety** — no references to stack-allocated objects escaping scope; no resources freed on ambiguous ownership tests; no objects accessed after the reference count reaches zero; no unbounded allocations growing with data size.

**Security** — no security checks skipped because a path is "special"; no unsafe APIs used in hardening code; security-critical state initialized before exposure; no generic read/write interfaces used for side effects.

**Concurrency** — shared mutable data accessed with explicit synchronization; no recursive lock acquisition; read locks not used where write locks are required; no locks protecting nothing.

**API and contracts** — no public interface changes that break existing callers; no documented behavior changed without updating all callers; no new public symbols without a caller; no special-casing one function among a family.

**Design and structure** — no special-case branches eliminable by a better data structure; no duplicated logic that should be a helper; no new abstractions duplicating existing ones; no internal structures exposed as public interfaces.

**Error handling** — consistent error conventions across similar paths; no new error returns that change existing interface semantics; no error handling that masks underlying bugs; no error codes callers cannot meaningfully handle.

**Testing and process** — patch tested with evidence provided; benchmarks include adverse scenarios; bug fixes have reproducible evidence; unrelated changes split into separate commits; cross-boundary changes justified.

**Documentation** — commit message explains why the change is needed; comments match actual behavior; error messages describe actual conditions; subtle synchronization rules documented.

**Style (non-blocking)** — consistent naming across similar entities; no obscure acronyms in commit messages; descriptive names for public interfaces; consistent return-value conventions within a module.