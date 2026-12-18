# Architecture Decision Records

Why Screener is built the way it is. The resulting design is described in [BLUEPRINT.md](BLUEPRINT.md).

**Rules**

- Each decision keeps its number permanently.
- **Proposed** decisions become **Accepted** when the project owner approves them.
- An accepted decision is not rewritten when it changes. A new record replaces it, and the old one is
  marked **Superseded**.

| ADR | Decision | Status |
|---|---|---|
| [001](#adr-001-python-313-managed-by-uv) | Python 3.13 managed by uv | Accepted |
| [002](#adr-002-one-process-with-separated-layers) | One process with separated layers | Accepted |
| [003](#adr-003-screener-takes-its-own-screenshots) | Screener takes its own screenshots | Accepted |
| [004](#adr-004-select-from-a-frozen-image-of-the-screen) | Select from a frozen image of the screen | Accepted |
| [005](#adr-005-registerhotkey-instead-of-pynput) | RegisterHotKey instead of pynput | Accepted |
| [006](#adr-006-one-event-loop-with-qasync) | One event loop with qasync | Accepted |
| [007](#adr-007-sqlite-as-the-job-queue) | SQLite as the job queue | Accepted |
| [008](#adr-008-build-persistence-before-image-intake) | Build persistence before image intake | Accepted |
| [009](#adr-009-interchangeable-providers-gemini-first) | Interchangeable providers, Gemini first | Accepted |
| [010](#adr-010-user-supplied-keys-in-windows-credential-manager) | User-supplied keys in Windows Credential Manager | Accepted |
| [011](#adr-011-ntfysh-with-at-least-once-delivery) | ntfy.sh with at-least-once delivery | Accepted |
| [012](#adr-012-protected-main-with-squash-merges) | Protected main with squash merges | Accepted |
| [013](#adr-013-short-answer-first-then-details) | Short answer first, then details | Accepted |
| [014](#adr-014-named-mutex-and-named-pipe-for-a-single-instance) | Named mutex and named pipe for a single instance | Accepted |
| [015](#adr-015-capture-the-screen-with-qt-instead-of-mss) | Capture the screen with Qt instead of MSS | Accepted |

---

## ADR-001: Python 3.13 managed by uv

**Status:** Accepted, 2026-12-10

**Context.** The system Python is 3.15, but desktop and imaging libraries need dependable prebuilt
packages. Development machines and CI must use the same versions.

**Decision.** Use Python 3.13, with `requires-python = ">=3.13,<3.14"`. uv manages the interpreter,
environment and lockfile. CI installs with `uv sync --locked`.

**Alternatives**

- *System Python 3.15:* newer, but with a higher risk of missing packages.
- *pip and venv:* standard, but without a built-in lockfile or Python version management.
- *Poetry:* capable, but does not cover as much in one tool.

**Consequences.** Environments are reproducible. Moving to Python 3.14 requires a deliberate change.

---

## ADR-002: One process with separated layers

**Status:** Accepted, 2026-12-12

**Context.** Screener is a local application for one user, but its UI, AI providers and storage must be
changeable and testable separately.

**Decision.** Build one process in which the domain layer defines interfaces and the infrastructure
layer implements them. Objects are connected by hand in `main.py`.

**Alternatives**

- *No layers:* quicker at first, but business logic ends up in UI classes and becomes hard to test.
- *A background service plus a UI:* survives UI crashes, but adds communication between processes and a
  more complicated installation.
- *A dependency injection framework:* familiar from Spring, but unnecessary for this number of objects.

**Consequences.** Core logic can be tested without a screen or network. There are a few more files, and
a crash in the UI also stops processing, which job recovery compensates for.

---

## ADR-003: Screener takes its own screenshots

**Status:** Accepted, 2026-12-12. Replaces the original requirement to support the Windows Snipping Tool.

**Context.** The original plan also watched the clipboard and a folder for Snipping Tool captures.
Screener cannot reliably tell those captures from any other copied image, so private images could be
sent to an AI provider. One capture could also arrive twice, through both the clipboard and the folder.

**Decision.** The only way to start a capture is Screener's own hotkey. Nothing is watched.

**Alternatives**

- *Keep watching, but turned off by default:* safer than on by default, but still needs code, settings and
  duplicate detection for something nobody plans to use.
- *Open the Snipping Tool and read its result:* less overlay code, but depends on another application's
  behavior.

**Consequences.** Every image sent is one the user deliberately selected. Watchdog and time-based
duplicate detection are no longer needed. Existing image files cannot be submitted, but an explicit
"Import image" button could be added later through the same intake.

---

## ADR-004: Select from a frozen image of the screen

**Status:** Accepted, 2026-12-12

**Context.** The user needs to select a region without the overlay appearing in the result.

**Decision.** Capture all monitors into memory first, show that image dimmed in one window per monitor,
and crop the selection from it.

**Alternatives**

- *A transparent overlay over the live screen:* shows live content, but the overlay must be hidden before
  capturing, which can leave traces of it or miss the intended moment.

**Consequences.** The result shows exactly what was on screen when the hotkey was pressed, including open
menus. Videos appear paused during selection, and full-screen images briefly use memory.

---

## ADR-005: RegisterHotKey instead of pynput

**Status:** Accepted, 2026-12-12. Replaces pynput from the original technology stack.

**Context.** Screener needs one global hotkey and must avoid conflicts with other programs.

**Decision.** Use the Windows `RegisterHotKey` function through Python's built-in `ctypes`, and receive
its messages in Qt's event loop.

**Alternatives**

- *pynput:* simpler Python code and works on several systems. However, it observes every key pressed on
  the PC, cannot report that another program already owns a shortcut, and may look like a keylogger to
  security software.

**Consequences.** Windows sends Screener only its own hotkey and reports when it is already registered. It
cannot detect shortcuts used inside individual applications. The code is specific to Windows and needs a
small, isolated wrapper.

---

## ADR-006: One event loop with qasync

**Status:** Accepted, 2026-12-12

**Context.** Qt and asyncio each expect to run the main loop, but Screener needs a responsive UI and many
concurrent network operations.

**Decision.** Use qasync to run asyncio on Qt's event loop. Network operations use `async` and `await`.
Image, file and database work runs on worker threads.

**Alternatives**

- *asyncio in a separate thread:* a blocking mistake cannot freeze the UI, but every exchange between
  threads needs care. This is the fallback if qasync causes problems.
- *PySide6's QtAsyncio:* needs no extra dependency, but was introduced as a technical preview.
- *Only Qt threads and signals:* no bridge needed, but AI SDKs are more natural to use with asyncio.

**Consequences.** UI and async code can interact without locks. Any blocking call on this loop freezes the
window, so reviews and tests must watch for it. Milestone 2 tests the approach before other code relies
on it.

---

## ADR-007: SQLite as the job queue

**Status:** Accepted, 2026-12-12

**Context.** Jobs must survive crashes and restarts, and an answer must never be saved without scheduling
its notification.

**Decision.** Store jobs and notifications in SQLite and treat it as the only source of truth. Use
synchronous SQLAlchemy on one dedicated worker thread.

**Alternatives**

- *An in-memory queue:* simple, but loses jobs in a crash.
- *Redis, Kafka or Celery:* built for distributed systems, and would require running another service.
- *Async SQLAlchemy with aiosqlite:* fits asyncio, but adds complexity, and still uses a thread internally.

**Consequences.** Job state and results are saved in one transaction, similar to the outbox pattern. One
thread limits database throughput, which is far above what one user needs.

---

## ADR-008: Build persistence before image intake

**Status:** Accepted, 2026-12-12

**Context.** The original roadmap created persistent jobs in Milestone 4, but added the database in
Milestone 5.

**Decision.** Swap the two milestones.

**Alternatives**

- *Keep the order and use temporary storage:* would mean writing code only to replace it.

**Consequences.** Image intake is built on the real database from the beginning.

---

## ADR-009: Interchangeable providers, Gemini first

**Status:** Accepted, 2026-12-12

**Context.** The project must be free to use now, and adding OpenAI or Claude later must be easy.

**Decision.** The pipeline depends on one small provider interface. Each provider is an adapter that
describes itself, converts its errors to shared categories and passes the same tests. Build Gemini first
and Ollama second, followed by OpenAI and Claude if paid use is wanted.

**Alternatives**

- *Call the Gemini SDK directly:* less code now, but a second provider would require changing the pipeline.
- *A library such as LiteLLM:* supports many providers immediately, but adds a large dependency and hides
  the differences this project aims to teach.
- *Ollama first:* the most private option, but a 6 GB graphics card limits answer quality.

**Consequences.** A new provider needs an adapter and a registry entry. Two very different providers test
the interface early. Features unique to one provider need a deliberate extension. Google may use free-tier
content to improve its products, so setup must say so.

---

## ADR-010: User-supplied keys in Windows Credential Manager

**Status:** Accepted, 2026-12-12

**Context.** Providers need secret keys, and other people may use Screener.

**Decision.** Each user enters their own key during first-run setup. Screener stores it with `keyring` in
Windows Credential Manager and reads it only when needed.

**Alternatives**

- *A `.env` file:* common in development, but stored as plain text, easy to commit by mistake and
  impractical for other users.
- *Encrypt the key in the database:* Screener would then need to protect the encryption key.
- *Include one key in the executable:* anyone could extract it and use its quota.
- *A server that holds the key:* keeps it hidden, but requires hosting, accounts and payment.

**Consequences.** Keys stay out of files, Git and the database. Each user must create a key. Malware
running under the same Windows account could still read it. Tests use a fake credential store.

---

## ADR-011: ntfy.sh with at-least-once delivery

**Status:** Accepted, 2026-12-12

**Context.** Answers must reach an iPhone away from home at no cost, preferably privately.

**Decision.** Start with the public ntfy.sh server and a long random topic. Make the server, topic and
access token configurable. If it is unclear whether a notification was delivered, send it again.

**Alternatives**

- *Self-hosted ntfy:* more private, but must be reachable from the internet, and instant iPhone delivery
  still depends on ntfy.sh.
- *Never resend when unsure:* avoids duplicates, but could lose an answer.

**Consequences.** It works without running a server. Answers pass through ntfy.sh, and anyone who learns
the topic can read them, so the topic is treated as a secret and the answer can be hidden. A crash at the
wrong moment can cause a duplicate notification.

---

## ADR-012: Protected main with squash merges

**Status:** Accepted, 2026-12-12

**Context.** One developer works on the project, but wants to practice a professional workflow.

**Decision.** `main` requires a pull request and passing CI, with no exceptions for the owner. Zero
approvals are required, because GitHub does not let authors approve their own pull requests. Every pull
request is squashed into one commit.

**Alternatives**

- *Push directly to `main`:* faster, but allows unchecked changes.
- *Merge commits or rebasing:* keep every commit, but make the history of small changes harder to read.

**Consequences.** `main` has one commit per change, and each can be reverted on its own. Individual commits
remain visible only in the pull request. Renaming the CI job also requires updating the ruleset.

---

## ADR-013: Short answer first, then details

**Status:** Accepted, 2026-12-12. The order of the two parts must be confirmed by the Milestone 9 accuracy
test.

**Context.** The phone should show only the simplest answer, while the desktop app should also explain it.
Streaming is mainly useful for follow-up questions, where the user watches the response appear.

**Decision.** One request returns the short answer, a line containing only `===DETAILS===`, and then a brief
explanation. The phone receives the short answer after the whole response is complete. First answers and
follow-up questions share the same streaming code, and text is saved only when complete.

**Alternatives**

- *Send the first line to the phone:* simpler, but cuts off answers that need several lines.
- *Ask only for the short answer:* fastest, but gives no way to judge whether it is right.
- *Two requests, one for each part:* uses twice the free quota, and the parts could contradict each other.
- *Structured JSON output:* stricter, but harder to display while streaming, and support differs between
  providers and models.
- *Explanation first:* may be more accurate for some models, and is compared in Milestone 9.
- *Notify as soon as the marker arrives:* slightly faster, but a failed response could be retried with a
  different answer after the phone already showed the first one.

**Consequences.** The phone stays concise and the explanation is always available. A model may forget the
marker, in which case the whole response becomes the answer. Committing to an answer before explaining it
may reduce accuracy, so both orders are tested on questions with known answers, and the more accurate one
is used.

---

## ADR-014: Named mutex and named pipe for a single instance

**Status:** Accepted, 2026-12-12

**Context.** Screener keeps running in the tray, so it is easy to start it again by accident. Two copies would
compete for the same hotkey and database. Starting it again should show the copy that is already running.

**Decision.** The first copy claims a Windows named mutex and listens on a named pipe. A later copy finds the
mutex taken, connects to the pipe, waits for a short reply and exits. The first copy then shows its window.
Both names include the Windows username, and the pipe accepts only the same user.

**Alternatives**

- *Look for a running process by name:* other programs can have the same name, and two copies started
  together could both find nothing.
- *Only a named pipe:* Qt allows two servers to listen on the same name on Windows, so it cannot decide which
  copy is first.
- *A lock file:* stays on disk after a crash and must be recognized as outdated.
- *A localhost port:* may already be in use, and any program on the PC can connect to it.

**Consequences.** Windows releases the mutex even after a crash, so there is nothing to clean up. If the first
copy is frozen, the new one reports it instead of exiting silently. If Windows cannot create the mutex or the
pipe, Screener shows that error and does not start. Windows may refuse to put the window in front and flash
its taskbar button instead. The code is specific to Windows.

---

## ADR-015: Capture the screen with Qt instead of MSS

**Status:** Accepted, 2026-12-17. Replaces MSS from the original technology stack.

**Context.** The selection overlay is drawn by Qt, which measures in scaled coordinates: at 150% scaling,
100 units on screen are 150 pixels. MSS returns images in physical pixels, positioned by Windows. With
monitors at different scaling, Screener would have to convert every selection between the two systems,
which is where shifted or cut-off selections come from.

**Decision.** Capture each monitor with `QScreen.grabWindow(0)`. The image comes with that monitor's
scaling factor, so a selection made on the overlay converts to pixels with one multiplication. A
selection stays on one monitor. Capture sits behind a small interface, so tests can use generated images.

**Alternatives**

- *MSS:* fast and widely used, but adds a dependency and a second coordinate system to convert from.

**Consequences.** No new dependency, and one coordinate system for the overlay and the image. Capture speed
must be measured against the 300 ms target. As with any capture method, protected content such as some
video players appears black. Only one monitor is available for real tests, so two monitors with different
scaling are tested with simulated screens until a second display is available.
