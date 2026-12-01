---
title: Review of SmallChat by glm5.3
date: 2026-11-25
model: glm5.3
files_reviewed: 5
findings_count: 12
verdict: needs review
input_hash: b4aec045c50578ab1fb5c403661c3ec499812ce25edd52f561a30983eca56479
---

## Review Summary

**Model:** glm5.3 · **Files reviewed:** 5 · **Total findings:** 12 · **Findings by severity:** CRITICAL: 2, HIGH: 8, MEDIUM: 2, LOW: 0

## Findings

### smallchat-server.c

### [CRITICAL] Server dies when a client hangs up: SIGPIPE unhandled, EINTR treated as fatal
- **Type:** invariant-false
- **Trigger:** Fatal assertion or abort used for a recoverable condition (No Crash for Recoverable Errors)
- **Location:** smallchat-server.c:178-181 (select error path), smallchat-server.c:142 (fan-out write); no signal disposition set anywhere in the file
- **Issue:** [REASON] Pattern: `write()` to a socket whose peer has fully closed raises SIGPIPE; the default disposition terminates the process, and nothing in this file ignores it. Reachable in the ordinary run of a chat: client C closes (or aborts with pending data, sending RST); C's slot is still populated because the read loop hasn't reaped it yet; two other clients send in the same select round; the fan-out writes to C twice, and the write after the RST arrives delivers SIGPIPE — the server is gone for everybody. Same family: `select()` returning -1 with EINTR — routine in any process that ever receives a signal — hits `perror(); exit(1);`. Principle: a recoverable event (peer disconnect, interrupted syscall) must produce an error path, not a process funeral. Consequence: any user can kill the whole server for everyone by quitting at the wrong moment. That is a remote kill switch with a chat client as the weapon.
- **Fix:** [ACT] Ignore SIGPIPE at startup (`signal(SIGPIPE, SIG_IGN)`, or pass MSG_NOSIGNAL on every send), and in the select loop treat `errno == EINTR` as "continue", not "die". Two-line fixes, both of them.
- **Pass:** 1

### [CRITICAL] createClient indexes memory with an unvalidated fd — OOB write from a routine accept failure or at ~1000 connections
- **Type:** invariant-false
- **Trigger:** (unmatched — no catalog trigger covers plain out-of-bounds indexing; reported under the non-exhaustive clause)
- **Location:** smallchat-server.c:84-87 (createClient), smallchat-server.c:187 (unchecked `acceptClient()` return)
- **Issue:** [REASON] Pattern: `acceptClient()`'s return value goes straight into `createClient()`, which uses fd as an array index with no bounds check of any kind. Two ways this breaks, both ordinary operation: (a) accept fails — EMFILE near the fd limit, or the classic reset-between-select-and-accept race — and the -1 sentinel becomes `Chat->clients[-1]`: an out-of-bounds read in the assert, then an out-of-bounds write that clobbers the `numclients` and `maxclient` fields with a pointer. (b) The array is sized MAX_CLIENTS (1000), but descriptors index it, not counts: stdin/out/err plus the listening socket mean client fds run 4, 5, 6..., so the 997th client gets fd 1000 and `Chat->clients[1000]` writes eight bytes past the end of the heap allocation. `numclients` is counted meticulously and then enforces nothing — there is no connection cap anywhere. Principle: the data model is wrong — a count-based mental cap guarding an fd-indexed array is two models pretending to be one; and an fd from the network is untrusted input until validated. Consequence: heap and state corruption from plain load, plus an infinite corruption loop on EMFILE, since the pending connection keeps select reporting the listening socket readable.
- **Fix:** [ACT] In createClient: `if (fd < 0 || fd >= MAX_CLIENTS) { close(fd); return NULL; }`, make the caller check for NULL, and enforce the connection cap with the `numclients` you already track. The bound must also respect FD_SETSIZE — if anyone ever raises MAX_CLIENTS past it, `FD_SET` at line 165 writes past the fd_set on the stack.
- **Pass:** 1

### [HIGH] assert() is the only validation — server aborts on a per-connection condition, and the check vanishes under -DNDEBUG
- **Type:** invariant-false
- **Trigger:** Fatal assertion or abort used for a recoverable condition
- **Location:** smallchat-server.c:84
- **Issue:** [REASON] Pattern: the slot check is `assert(Chat->clients[c->fd] == NULL)` — an abort of the entire server on a condition fed by network events. Via the fd=-1 path in the previous finding, it reads `clients[-1]` — the `numclients`/`maxclient` bytes reinterpreted as a pointer, which is essentially never NULL — so one failed accept aborts the server in a debug build. Build with -DNDEBUG and the check doesn't exist at all. Principle: an assert cannot be both impossible and a guard — either it cannot happen, in which case it shouldn't exist, or it's a valuable diagnostic, in which case it should not be an abort. Consequence: one bad accept kills every connected user in the debug build; the release build corrupts silently instead.
- **Fix:** [ACT] Replace with the real bounds and slot check from the CRITICAL above, returning an error. If a "should never happen" diagnostic is wanted, make it a one-time warning, not a process abort.
- **Pass:** 1

### [HIGH] Initial nick is never NUL-terminated — heap over-read broadcast to every client
- **Type:** invariant-false
- **Trigger:** Internal memory contents leaked through oversized or under-initialized buffers
- **Location:** smallchat-server.c:82-83
- **Issue:** [REASON] Pattern: `chatMalloc(nicklen+1)` allocates room for the terminator, then `memcpy(c->nick, nick, nicklen)` doesn't copy it — `c->nick[nicklen]` is whatever the heap happened to have there. The file itself proves chatMalloc doesn't zero: initChat() calls `memset()` immediately after allocating `Chat`. And the /nick path copies `nicklen+1`, so the rule was known — this one spot just doesn't follow it. Principle: a string is terminated by construction, not by heap luck. Consequence: every use of the nick — the disconnect printf and the `"%s> %s"` message format — reads past the allocation, and the over-read bytes get packaged into a message and sent to every connected client: an out-of-bounds read that leaks heap contents to remote users, or crashes the server. It passes tests exactly until the heap byte isn't zero.
- **Fix:** [ACT] `memcpy(c->nick, nick, nicklen+1);` — one character. The asymmetry with the /nick path was the hint.
- **Pass:** 1

### [HIGH] write() return values discarded on non-blocking sockets — silent message loss is the common case, not the exception
- **Type:** invariant-false
- **Trigger:** (unmatched — closest is the "silent error swallowing" anti-pattern)
- **Location:** smallchat-server.c:142 (fan-out), 193 (welcome message), 246 (error message)
- **Issue:** [REASON] Pattern: every write ignores its return value. These sockets are non-blocking by design, so EAGAIN is what a write returns whenever a slow client's kernel buffer fills, and a short write is the normal outcome for a 255-byte message into a nearly-full buffer — this is not an exotic error path, it is the everyday behavior of the chosen design. The fan-out at least carries a comment waving it off ("we don't care"); the welcome and error-message writes don't even have that. Principle: an error you can't see is an outage you can't diagnose; silent loss in the program's one core function is a correctness bug even when a comment blesses it. Consequence: messages vanish for precisely the clients that are behind, with no signal to anyone.
- **Fix:** [ACT] Check the returns. If buffering is refused for simplicity, at least count and report dropped messages (a counter, plus a perror). "We don't care" needs to become "we'll know."
- **Pass:** 1

### [HIGH] "Pretend this will not fail" — the non-blocking invariant the whole design rests on is itself unchecked
- **Type:** invariant-false
- **Trigger:** (unmatched)
- **Location:** smallchat-server.c:80
- **Issue:** [REASON] Pattern: `socketSetNonBlockNoDelay(fd); // Pretend this will not fail.` The entire architecture — select-gated reads, fire-and-forget writes — is correct only if every socket is non-blocking. If the call fails, the socket silently stays blocking, and the first full send buffer turns a fan-out write into a blocking write that freezes every client on the server. Principle: the assumption the whole design rests on is the last place to skip the error path; a comment is not an error path. Consequence: whole-server stall with no diagnostic, and the only acknowledgment of the failure mode is a joke comment.
- **Fix:** [ACT] Check the return; on failure, close the fd and refuse the connection. Two lines, in a helper that already exists.
- **Pass:** 1

---

**Summary:** Six Pass-1 findings; Pass-2 findings suppressed per the merge rule. For the record: `freeClient()`'s max-slot rescan is correct, and the snprintf clamp at line 258 shows the return-contract thinking that's missing everywhere else in this file. Findings 1, 2, and 4 are the difference between "simple chat" and "remote crash plus heap leak" — fix those three and the rest is an afternoon. None of it is negotiable. Code either works or it doesn't, and this one doesn't survive a loaded chat room.

### smallchat-client.c

### HIGH — Signal death bypasses terminal restoration: ^C and SIGPIPE both leave the user's terminal in raw mode
- **Type:** invariant-false
- **Trigger:** Fatal assertion or abort used for a recoverable condition (No Crash for Recoverable Errors) — process killed on a path where a clean exit exists
- **Location:** smallchat-client.c:203 (atexit wiring in main), :86 (ISIG deliberately left enabled), :247 (unchecked socket write)
- **Issue:** [REASON] The only cleanup mechanism is `atexit(disableRawModeAtExit)` — and atexit handlers do not run when a process is killed by a signal. This program has two everyday signal-death paths. First: the raw-mode setup explicitly keeps ISIG on ("take signal chars (^Z,^C) enabled"), so ^C — the normal way a user quits a chat client that has no /quit command — delivers SIGINT, default action terminate, atexit skipped, and the user is dropped into a shell with ECHO and ICANON off. Their terminal doesn't echo and doesn't line-edit until they blindly run `stty sane`. Second: `write(s, ...)` goes to a socket with no SIGPIPE handling. The server closes the connection (restart, kick, network drop), the user hits Enter before the read loop notices, and SIGPIPE kills the process — same trashed terminal, for a condition the code already knows how to handle gracefully ten lines up ("Connection lost" → exit(1), which *does* restore the terminal). The violated invariant: the terminal must be restored on every exit path. Cleanup wired only to exit() is cleanup that doesn't run. [ACT]
- **Fix:** Install SIGINT/SIGTERM handlers that restore the terminal (`setRawMode(fd,0)` or direct tcsetattr of the saved termios) and then exit. Set SIGPIPE to SIG_IGN (or use `send()` with MSG_NOSIGNAL) and check every write() return — on EPIPE from the socket, take the existing "Connection lost" path so the exit is clean.
- **Pass:** 1

### HIGH — stdin read() result unchecked: EOF or error on stdin is an infinite 100% CPU busy loop
- **Type:** invariant-false
- **Trigger:** Same condition returning different codes on similar paths (Error-Handling Conventions) — sibling branches handle the identical failure differently
- **Location:** smallchat-client.c:238-239 (stdin branch), contrast :228-232 (socket branch)
- **Issue:** [REASON] The socket branch checks `count <= 0` and exits cleanly. The stdin branch, ten lines below, feeds the same read() straight into `for (j = 0; j < count; j++)` with no check: count == 0 skips the loop, count == -1 skips the loop. A descriptor at EOF is permanently readable, so select() returns instantly, read() returns 0, the loop body never executes, forever — the process pins a CPU core doing nothing, and the only way out is a signal (which, per the finding above, also skips cleanup). This is trivially reachable: run the client with stdin redirected (`client host port < /dev/null`, or from a script) — the exact configuration where setRawMode also fails, see the next finding, so you get the busy loop and the broken input handling in one command. The violated invariant: an fd at EOF must terminate the loop, not power it. [ACT]
- **Fix:** Mirror the socket branch: `if (count <= 0) { printf("stdin closed\n"); exit(1); }` — exit runs atexit and restores the terminal. A -1 return with a real errno deserves perror, not silence.
- **Pass:** 1

### HIGH — setRawMode() return value discarded: when raw mode fails, the program silently cannot send anything
- **Type:** invariant-false
- **Trigger:** Anti-pattern: Silent error swallowing — continuing after a failure, converting a loud error into quiet breakage
- **Location:** smallchat-client.c:203 (`setRawMode(fileno(stdin),1);` — return value ignored)
- **Issue:** [REASON] setRawMode returns -1 with errno set when stdin isn't a tty or the termios calls fail — the function was built to report exactly this — and main throws the answer away and keeps going. Consequence: without raw mode the terminal stays canonical with ICRNL on, so Enter arrives as '\n' — and inputBufferFeedChar explicitly ignores '\n' ("We handle \r instead", :146-147). '\r' never arrives. IB_GOTLINE never fires. The client connects, renders server output, and silently discards every line the user types, forever, with zero diagnostics. A program that looks alive and does nothing is worse than one that prints an error and dies: the user will blame the server, the network, themselves — everything except the code that swallowed the failure. [ACT]
- **Fix:** `if (setRawMode(fileno(stdin),1) == -1) { perror("terminal raw mode"); exit(1); }`. This program is a paperweight without a raw terminal — say so and die loudly.
- **Pass:** 1

### HIGH — inputBufferAppend(&ib,'\n') failure ignored: a full input line is transmitted without its terminator
- **Type:** invariant-false
- **Trigger:** Anti-pattern: Silent error swallowing — error return discarded, corrupted data shipped anyway
- **Location:** smallchat-client.c:243 (unchecked append of '\n'), :131 (the IB_ERR path being ignored), :158 (keystrokes past IB_MAX silently dropped)
- **Issue:** [REASON] On IB_GOTLINE, main appends '\n' and discards the return value. inputBufferAppend returns IB_ERR when len >= IB_MAX (128) — reachable by typing one long line or pasting one, not by exotic input. With a full buffer the newline is silently dropped and `write(s, ib.buf, 128)` ships a line with no terminator: the server's line-oriented parsing misparses it, and every other client merges the unterminated line into whatever comes next. Same family, same line of code's neighborhood: inputBufferFeedChar's default case swallows IB_ERR identically, so every keystroke after the 128th is eaten with no feedback — the user's typing just stops appearing. The deeper problem is the data model: the buffer is sized for the payload, not for the line. The terminator is part of the line, and the structure has no room reserved for it — so the code pays for the model's mistake with an unchecked branch. [ACT]
- **Fix:** Fix the model, not the branch: size the buffer IB_MAX+1 (or cap accepted typing at IB_MAX-1) so the terminator always fits — and check the append's return anyway; if it can fail, do not send a malformed line. When the buffer is full, tell the user (a bell, a message, anything) instead of eating keystrokes.
- **Pass:** 1

**Pass 2:** dropped per the merge rule — this file has Pass-1 findings, so all style-level items (dead `close(s); return 0;` after an infinite loop, the `errno = ENOTTY` clobbering for failures that aren't ENOTTY, unchecked `atoi()` on the port argument) are out of scope for this report. Correctness outranks style; the rule is the rule.

**Bottom line:** the architecture is right, the error handling is fiction. All four bugs are the same lesson: check the thing that can fail, and make sure every death path runs the cleanup. Fix these four and resubmit — the rest of the file I'd have no trouble merging.

### chatlib.c

No findings.

### chatlib.h

### MEDIUM Header uses `size_t` without including `<stddef.h>` — not self-contained
- **Type:** invariant-false
- **Trigger:** (unmatched — no catalog trigger covers non-self-contained headers; reported anyway, the catalog is a starting set, not a ceiling)
- **Location:** chatlib.h:11-12
- **Issue:** `chatMalloc(size_t size)` and `chatRealloc(void *ptr, size_t size)` reference `size_t`, but nothing in this header defines it. A header has exactly one job: any file that includes it compiles. This one only compiles when the includer got lucky with include order — some *other* header pulled in `size_t` first. The first `.c` file that puts `#include "chatlib.h"` at the top of its include list dies with an unknown-type-name error, and its author gets to play include-order roulette debugging your header. That's not an interface, it's a dependency trap.
- **Fix:** Add `#include <stddef.h>` immediately after `#define CHATLIB_H`. One line. A header that uses a type owns the include for that type; relying on the includer to set up your dependencies is how headers rot.
- **Pass:** 2

### MEDIUM Bare boolean flag `nonblock` in `TCPConnect` — boolean trap in a public signature
- **Type:** guideline
- **Trigger:** Anti-patterns — "Flag parameters" / "Boolean-trap call sites": a function taking a boolean and branching on it is two functions wearing one name
- **Location:** chatlib.h:8
- **Issue:** `int nonblock` guarantees every call site reads `TCPConnect(addr, port, 1)` — a bare number nobody can decode without coming back to this header. And the flag isn't just unreadable, it's dishonest about caller obligations: a blocking connect is finished when it returns; a non-blocking connect returns "in progress" and the caller must then poll the socket for writability and check `SO_ERROR` before the connection actually exists. Those are two different functions with two different contracts, and the flag lets a caller flip between them without ever noticing it owes the second half of the work.
- **Fix:** Split the signature: `TCPConnect(char *addr, int port)` and `TCPConnectNonBlock(char *addr, int port)`. If a single entry point is truly needed, use named flag constants — but the split is better, because the two modes genuinely differ in what they demand from the caller. Fix it before callers pile up; once they exist, the signature is a contract you don't get to break.
- **Pass:** 2

---

Everything else is fine, and worth saying so: the include guard is correct, and six functions is a small, boring public surface — which is exactly what a library header should be. No other findings. The two above are the whole report.

### Makefile

No findings.
