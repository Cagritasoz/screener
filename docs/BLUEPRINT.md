# Screener Blueprint

The authoritative description of what Screener does and how it is built. The reasoning behind each
choice is in [DECISIONS.md](DECISIONS.md), referenced here as ADR-001, ADR-002 and so on.

**Status:** approved on 2026-12-12. Milestone 2 (desktop foundation) is complete, and Milestone 3
(screenshot capture) is next.

**How to read the labels**

| Label | Meaning |
|---|---|
| **Confirmed** | Required or explicitly agreed by the project owner |
| **Proposed** | A suggested change that still needs approval |
| **Open** | Not decided yet, with the milestone that must decide it |

---

## 1. Objectives, scope and non-goals

**Objective (Confirmed):** press a hotkey, select part of the screen, and receive a short, direct
answer about it as a notification on your phone.

**In scope**

- A Windows desktop application with a dark interface that runs in the system tray.
- Its own screenshot capture, started by a global hotkey.
- Interchangeable AI providers, starting with Google Gemini and then Ollama.
- Phone notifications through ntfy.
- A searchable local history, with follow-up questions on each screenshot.

**Non-goals**

- Watching the clipboard or folders, or integrating with the Windows Snipping Tool (ADR-003).
- Capturing anything the user did not select.
- macOS, Linux or mobile versions.
- User accounts, cloud sync, or a Screener server.
- Microservices, message brokers or other distributed infrastructure.

---

## 2. Functional requirements

| ID | Requirement | Status |
|---|---|---|
| F1 | A configurable global hotkey starts a capture while Screener is running | Confirmed |
| F2 | The user selects a rectangle with the mouse, and only that region is kept | Confirmed |
| F3 | Pressing Esc, or selecting nothing, cancels the capture without saving or sending anything | Confirmed |
| F4 | Each capture is saved locally and becomes a persistent job automatically | Confirmed |
| F5 | The job is sent to the selected provider and model, and the streamed response is recorded | Confirmed |
| F6 | Each first answer has a short answer and a brief explanation. Both keep important qualifications and uncertainty | Confirmed |
| F7 | Only the short answer is sent to the phone, with retries separate from AI processing | Confirmed |
| F8 | Notifications can hide the answer and only announce that it is ready | Confirmed |
| F9 | Provider, model, API key, hotkey and notifications are configured in the interface | Confirmed |
| F10 | First launch guides the user through setup, and later launches do not ask again | Confirmed |
| F11 | History shows each screenshot, its answer, status, provider and errors | Confirmed |
| F12 | Each screenshot has its own conversation for follow-up questions | Confirmed |
| F13 | Unfinished jobs resume after a restart | Confirmed |
| F14 | The user can delete screenshots and configure how long they are kept | Confirmed |

---

## 3. Non-functional requirements

| Quality | Target |
|---|---|
| Responsiveness | The interface never waits for network, disk or image work. No UI-thread task exceeds about 50 ms |
| Capture speed | The selection overlay appears within about 300 ms of the hotkey |
| Durability | Once a capture is accepted, a crash or restart does not lose it |
| Privacy | Screenshots leave the PC only for the selected provider, and never appear in logs |
| Extensibility | Adding an AI provider requires no changes to the pipeline, database schema or settings window |
| Testability | All core logic runs in tests without a screen, network access or an API key |
| Cost | Every default works without payment |

The time targets are goals to measure in Milestones 3 and 12, not verified results.

---

## 4. Technology stack

| Responsibility | Technology | Why |
|---|---|---|
| Language | Python 3.13 | Mature library support (ADR-001) |
| Dependencies | uv | One tool for Python versions, environments and locking (ADR-001) |
| Desktop UI, tray, overlay | PySide6 | Official Qt bindings covering all three needs |
| Async integration | asyncio + qasync | Lets UI and network code share one event loop (ADR-006) |
| Screen capture | Qt (`QScreen.grabWindow`) | Same coordinates and scaling as the overlay (ADR-015) |
| Global hotkey | Windows `RegisterHotKey` | Reports conflicts and does not monitor typing (ADR-005) |
| Image processing | Pillow | Validation, resizing and encoding |
| Persistence | SQLite, SQLAlchemy, Alembic | Local, transactional and no server to run (ADR-007) |
| Validation and settings | Pydantic | Typed settings, checked when read, with clear errors |
| HTTP | httpx | Async client for ntfy, and for Ollama if no SDK is needed |
| AI providers | Google GenAI SDK first | Free tier with image input (ADR-009) |
| Credentials | keyring | Uses Windows Credential Manager (ADR-010) |
| Notifications | ntfy | Simple HTTP API and an iPhone app (ADR-011) |
| Logging | Python's built-in `logging` | No extra dependency, and libraries already use it |
| Quality | pytest, Ruff, mypy | Already enforced in CI |
| Packaging | PyInstaller | Produces a Windows executable |

Each dependency is added in the milestone that first needs it.

**Changes from the original stack:** Watchdog is removed because no folder is watched (ADR-003),
`RegisterHotKey` replaces pynput (ADR-005), and Qt's own capture replaces MSS (ADR-015).

---

## 5. Architecture and component responsibilities

Screener is a **single process** divided into layers (ADR-002). Dependencies point inward: core logic
defines the interfaces it needs, and outer layers implement them. This is the same idea as Spring
services depending on repository interfaces.

Only one copy of Screener runs at a time. Starting it again shows the window of the running copy (ADR-014).

```mermaid
flowchart TB
    UI["UI<br/>tray, overlay, settings, history"]
    APP["Application services<br/>capture intake, job worker, notifier"]
    DOMAIN["Domain<br/>jobs, states, retry rules, interfaces"]
    INFRA["Infrastructure<br/>SQLite, files, AI providers, ntfy, Windows APIs"]

    UI --> APP
    APP --> DOMAIN
    INFRA -. implements interfaces .-> DOMAIN
```

| Component | Responsible for | Must not |
|---|---|---|
| **UI** | Showing state and collecting input | Contain business rules, or access the database or network |
| **Capture** | Hotkey, screen image and region selection | Know about AI providers or jobs |
| **Intake** | Validating and saving an image, then creating its job | Wait for AI processing |
| **Job worker** | Running jobs, limiting concurrency, retrying | Know which provider it is calling |
| **Providers** | Translating between Screener and one provider's API | Decide when to retry |
| **Answer formatting** | The prompt, and separating the short answer from the explanation | Remove important qualifications |
| **Notifier** | Delivering notifications and retrying them | Re-run AI processing |
| **Composition root** | Creating the concrete objects and connecting them at startup | Contain business rules |

Packages are created when a milestone needs them. The expected shape is:

```text
src/screener/
├── domain/          jobs, states, errors, interfaces
├── application/     intake, worker, notifier
├── infrastructure/  database, files, providers/, ntfy, credentials, windows
├── ui/              tray, overlay, settings, history
└── main.py          composition root
```

---

## 6. End-to-end flow

```mermaid
sequenceDiagram
    actor User
    participant Capture
    participant Intake
    participant DB as SQLite and files
    participant Worker
    participant AI as AI provider
    participant Notifier
    participant Phone

    User->>Capture: Hotkey, then select a region
    Capture->>Intake: Cropped image in memory
    Intake->>DB: Save PNG, then create job (QUEUED)
    Intake-->>Worker: Wake up
    Worker->>DB: Claim job (RUNNING)
    Worker->>AI: Image and prompt
    AI-->>Worker: Streamed text
    Worker->>DB: Save short answer, details, SUCCEEDED and pending notification
    Worker-->>Notifier: Wake up
    Notifier->>Phone: Short answer through ntfy
    Notifier->>DB: SENT
```

The wake-up signals only make processing start sooner. The database is the source of truth, so a lost
signal or a restart never loses work.

---

## 7. User interface

The approved design is in [design/](design/): an interactive mockup and a picture of each view. Its content is
invented. The Qt version follows it closely, but fonts and edges may differ slightly.

![Main window](design/chat.png)

**Main window**

- **Sidebar:** a search field and every screenshot, newest first, grouped by day. Screenshots are named
  `screenshot-1`, `screenshot-2` and so on. Numbers are never reused, so deleting one does not rename others.
- **Deleting:** a delete button appears when pointing at a screenshot. After confirmation it removes the
  screenshot and its conversation.
- **Bottom of the sidebar:** a Settings button with a gear icon, and how many requests were sent today.
  Screener counts these itself, because providers offer no reliable way to ask how much free quota is left.
- **Conversation:** a small picture of the screenshot, which opens full size when clicked. Below it are the
  short answer in large text, the explanation, whether it reached the phone, and any follow-up questions.
- **Message box:** follow-up questions, with menus for the model and effort below it. They apply only to the
  open conversation. The default for new screenshots is set in Settings. The effort menu is hidden if the
  model has no effort levels.
- **Before the first screenshot**, the window explains how to take one.
- **Settings** replace the conversation, with pages for General, AI, Notifications, Storage and Advanced. Each
  setting appears in the milestone that makes it work.
- **Capture hotkey** (Settings, General): click the button and press the new keys. Screener registers them
  at once. If another program owns them, a message says so and the old hotkey stays.

**Look**

- Dark only. There is no light theme.
- Segoe UI, the Windows font, with plain white text in the sidebar.
- Behind the conversation, a soft gradient of blue, violet and a little rose on the dark background, inspired
  by Gemini. It is painted in code, because Qt style sheets cannot draw it.
- Thin, dark scrollbars without a light background.
- Only effects Qt can draw: flat colors, borders, rounded corners, gradients and hover colors. No shadows
  or blur. The only animation is the on/off switch, whose knob slides in 150 ms like the switches in
  Windows.
- Built with Qt's Fusion style, a dark palette and the style sheet `ui/theme.qss`, applied in that order by
  `ui/theme.py`. The default Windows 11 style is not used, because it ignores some style sheet colors.

**Window and tray**

- The normal Windows title bar in dark mode, with minimize, maximize and close.
- Close hides Screener in the tray. Quitting is done from the tray menu.
- The window opens with the size, position and maximized state it had when it was last closed. If that
  screen is gone, it opens on a screen that exists.
- The icon is four selection corners around a camera, with a blue to violet gradient. Small sizes, such as
  the tray, use a simpler version with thicker lines.
- Screener sets its own Windows app ID, so the taskbar shows its icon even when it runs as `python.exe`.

**Screen selection**

- Every monitor shows its frozen image, dimmed, with a crosshair cursor.
- The part being selected is shown undimmed, with a thin border and its size in pixels.
- Until Milestone 5 saves screenshots, the selected image is only shown in the window (section 8).

---

## 8. Screenshot capture

Screener takes the screenshot itself. It does not use the Snipping Tool, the clipboard or a watched
folder (ADR-003).

1. While Screener runs, Windows notifies it when the hotkey is pressed. When Screener exits, the
   hotkey is released.
2. Screener immediately captures every monitor **into memory**, using Qt (ADR-015).
3. It shows that frozen image full-screen and dimmed, so the overlay itself can never appear in the
   screenshot (ADR-004).
4. The user drags a rectangle. It stays on the monitor where the drag starts. A click without dragging
   is ignored. Esc or a right-click cancels.
5. The selection is cropped from the frozen image, and the rest is discarded.
6. The cropped image is passed directly to intake, which saves it and creates the job.

Until intake exists (Milestone 5), the cropped image is only shown in the window. It is never written to
disk or the log, and it is gone after the next capture or when Screener quits.

Pressing the hotkey while the overlay is already open does nothing.

**Where files are stored**

```text
%LOCALAPPDATA%\Screener\
├── screener.db
├── settings.json
├── logs\
└── screenshots\2026\12\<screenshot-id>.png
```

This is normally `C:\Users\<name>\AppData\Local\Screener`, outside the source repository.

**Cases to handle**

- Monitors with different scaling, or positioned left of or above the main one.
- A monitor being connected or removed while Screener runs.
- The chosen hotkey already being used by another program.
- Protected content, such as some video players, which Windows captures as black.

**Image intake**

- Reject empty or unreasonably small selections.
- Save the original selection as PNG. If a provider needs a smaller image, create it when sending.
- Write to a temporary file and then rename it, so a crash never leaves a half-written screenshot.
- Store a SHA-256 hash of the saved file to detect damage and identical images.
- Every completed selection creates one job, even if it looks the same as an earlier one, because
  capturing again is a deliberate action.

**Hotkey**

- The default is `Win+Shift+Q`, with Q for question. Microsoft reserves Windows key shortcuts for Windows
  itself but does not block them, so a future update could claim this one. The risk is accepted because
  normal apps rarely use these combinations, and the hotkey can be changed.
- A hotkey needs at least two of Ctrl, Alt, Shift and Win. With only one, a choice such as `Ctrl+C` would
  stop copying in every app. Print Screen is the exception and needs only Ctrl, Alt or Win.
- Ctrl and Alt may not be combined, because AltGr produces the same combination, which is how Turkish
  keyboards type characters such as `@`.
- The key itself can be a letter from A to Z, a digit, F1 to F24, Print Screen, Space, Insert, Home, End,
  Page Up or Page Down. F12 is not allowed, because Windows reserves it for debuggers.
- If Windows or another program already owns the hotkey, Screener says so and keeps running, and another
  one can be chosen in Settings.
- In Settings, the button records the pressed key's Windows key code, which is what hotkeys are made of,
  not the letter Qt reports for it. The hotkey then reacts to exactly the key that was pressed. On a Turkish
  keyboard, for example, the `ı` key is I for Windows, and the `i` key has a code hotkeys can't use, even
  though both letters become I in upper case. Keys on the number pad can't be used. Esc, a second click
  or switching windows cancels, and pressing the current hotkey keeps it.
- Holding the keys down starts only one capture.
- A press while a Screener window is being moved or resized is lost, because Windows handles messages
  itself during that time. Pressing again works.

---

## 9. Job lifecycle

```mermaid
stateDiagram-v2
    [*] --> QUEUED
    QUEUED --> RUNNING: worker claims it
    RUNNING --> SUCCEEDED: answer saved
    RUNNING --> RETRY_WAIT: temporary error
    RETRY_WAIT --> QUEUED: delay passed
    RUNNING --> BLOCKED: key missing or rejected
    BLOCKED --> QUEUED: settings fixed
    RUNNING --> FAILED: permanent error or no retries left
    FAILED --> QUEUED: user retries
    RUNNING --> QUEUED: interrupted by shutdown or crash
    QUEUED --> CANCELLED: user cancels
    SUCCEEDED --> [*]
    CANCELLED --> [*]
```

- Transitions are defined in one place, and any other transition is an error.
- Claiming a job is a single conditional update, so it cannot be claimed twice.
- The default concurrency limit is 2, and it is configurable.
- The answer, `SUCCEEDED` and the pending notification are saved in **one transaction**. An answer can
  therefore never exist without its notification being scheduled.
- On startup, every `RUNNING` job returns to `QUEUED`, because no worker can still be running it.

**Limitation:** if Screener crashes after the provider answers but before the answer is saved, the
request is sent again. This costs one extra request but never loses a job.

---

## 10. Data model and persistence

```mermaid
erDiagram
    SCREENSHOT ||--o{ MESSAGE : "has conversation"
    SCREENSHOT ||--o{ JOB : "is processed by"
    JOB ||--o| MESSAGE : "produces answer"
    JOB ||--o| NOTIFICATION : "may trigger"
```

| Entity | Main fields |
|---|---|
| **Screenshot** | id, relative file path, sha256, width, height, created time |
| **Job** | id, screenshot, kind (initial or follow-up), state, provider, model, attempts, next attempt time, error code, error message, timestamps |
| **Message** | id, screenshot, job, role (user or assistant), text, details, token usage, created time |
| **Notification** | id, job, state, attempts, next attempt time, error, sent time |

- For a first answer, `text` is the short answer and `details` is the explanation. Other messages use only
  `text`.
- Times are stored in UTC and displayed in local time.
- File paths are relative to the data folder, so the folder can be moved.
- Provider and model are copied onto each job, so changing settings never rewrites history.
- API keys are never stored in the database or in `settings.json`.
- Database calls run on one dedicated worker thread, away from the UI (ADR-007).
- Alembic migrations run at startup, after copying the database file as a backup.
- If a file is saved but its job is not created because of a crash, startup creates the missing job.
- Deleting a screenshot removes its file, jobs, messages and notifications.

Screenshots are kept until deleted unless the user sets a retention period.

---

## 11. AI provider abstraction

The pipeline only knows this interface (ADR-009). Names may change slightly during implementation.

```python
class VisionProvider(Protocol):
    info: ProviderInfo

    async def list_models(self) -> Sequence[ModelInfo]: ...

    async def check_connection(self) -> None: ...

    def stream_answer(self, request: AnswerRequest) -> AsyncIterator[StreamEvent]: ...
```

- **`Protocol`** is Python's equivalent of a Go interface: a class satisfies it by having the right
  methods, without declaring that it implements it.
- **`ProviderInfo`** describes the provider: id, display name, whether it needs a key, the link to its
  key page, its settings and its privacy notice. The setup and settings windows are built from this.
- **`AnswerRequest`** contains the image, instructions, conversation so far and model.
- **`StreamEvent`** is either a piece of text or a completion with the finish reason and token usage.

### Adding a provider

1. Write one adapter in `infrastructure/providers/`.
2. Add it to the provider registry.
3. Add its SDK with `uv add`, if it needs one.
4. Pass the shared provider test suite.

The job worker, database, notifier and settings window do not change. The same test suite runs
against every adapter, including a fake one used in all other tests.

### Planned providers

| Provider | When | Key | Cost | Where the image goes |
|---|---|---|---|---|
| **Google Gemini** | Milestone 7 | Yes | Free tier | Google, which may use free-tier content to improve its products |
| **Ollama** | Milestone 8 | No | Free | Stays on the PC |
| **OpenAI** | Later | Yes | Paid | OpenAI |
| **Anthropic Claude** | Later | Yes | Paid | Anthropic |

Providers differ in image limits, streaming, token reporting and error formats. Each adapter handles
its own differences, and reports a missing value as unknown instead of guessing.

**Open (Milestone 7):** the default Gemini model, chosen by testing the free models on real screenshots.

---

## 12. Streaming, answers and notifications

**First answer.** One request returns two parts, separated by a marker line (ADR-013):

```text
B
===DETAILS===
TCP guarantees ordered delivery by numbering each segment.
UDP has no such mechanism, so option B is the only correct one.
```

- The short answer is the shortest complete answer, such as `B`, `x = 5` or a few lines of code. It has no
  introduction or conclusion, and goes to the phone.
- The details are a brief explanation shown only in the desktop app.
- If the model is unsure or cannot read the image, the **short answer** must say so, because it may be the
  only part the user sees.
- If the marker is missing, the whole response is treated as the short answer, so nothing is lost.
- Screener never cuts an answer to make it shorter.

**Follow-up questions.** These are a normal conversation without the two-part format. Each request includes
the screenshot and that screenshot's earlier messages.

**Streaming.** Both kinds of request use the same streaming code. Text is kept in memory and shown live if
the window is open, then saved once when the response is complete. A failed attempt starts again from the
beginning, so partial text is never saved or sent to the phone. Streaming also reveals a stalled request
early.

**Accuracy.** Correct answers matter more than fast or short ones. Writing the answer before the explanation
may make some models less accurate, so Milestone 9 measures it. The order is defined only by the prompt and
the code that separates the two parts, so it can be changed without affecting anything else.

**Notifications.** Delivery has its own states and retries:

```mermaid
stateDiagram-v2
    [*] --> PENDING
    PENDING --> SENDING
    SENDING --> SENT
    SENDING --> RETRY_WAIT: temporary error
    RETRY_WAIT --> PENDING: delay passed
    SENDING --> FAILED: permanent error or no retries left
    SENDING --> PENDING: interrupted
```

- The title is always "Screener".
- If an answer exceeds ntfy's message limit, the notification says that the full answer is in Screener.
- A privacy option sends "Your answer is ready" instead of the answer (F8).
- Follow-up answers do not send a notification by default, because the user is already at the PC.
- The server address, topic and access token are configurable, which allows self-hosting later.

**Limitation:** if Screener crashes after ntfy accepts a message but before recording it, that
notification is sent twice. A rare duplicate is preferred over a missing answer (ADR-011).

---

## 13. Errors, retries and recovery

Adapters translate every provider error into one of these categories:

| Category | Example | Response |
|---|---|---|
| **Temporary** | Network failure, timeout, server error | Retry with increasing, slightly randomized delays, up to 5 attempts |
| **Rate limited** | Too many requests per minute | Wait as long as the provider asks, and pause that provider's other jobs |
| **Quota exhausted** | Daily free limit reached | Wait until the limit resets if known, and tell the user |
| **Authentication** | Missing or rejected key | Move the job to `BLOCKED` and show "Setup needed", without retrying |
| **Rejected content** | Provider's safety filter | Fail with a clear explanation |
| **Invalid request** | Unsupported model or image | Fail and show the details |

- SDK retries are disabled so that only the job worker retries.
- Requests have separate limits for connecting, for silence between fragments, and for the total time.
- On exit, Screener stops accepting captures, gives running work a few seconds, then returns it to the
  queue.
- Only one copy of Screener can run. Starting it again shows the existing window.
- Errors that nothing else handles are written to `logs\screener.log`, whether they come from Qt, asyncio or
  another thread. A new file starts at 1 MB, and the last 5 are kept.

---

## 14. Security and privacy

### What leaves the PC

| Destination | Data sent |
|---|---|
| The selected AI provider | The selected region, the instructions, and that screenshot's conversation |
| The ntfy server | The title and the answer, or only "ready" with the privacy option |

Nothing else is sent. Screener has no analytics or telemetry.

### Rules

- **API keys** are stored in Windows Credential Manager and entered in a masked field. They can be
  replaced or removed, but are never displayed, logged or written to a file (ADR-010).
- **Every user supplies their own key.** No key is ever included in the source code or executable.
- **The ntfy topic works like a password**, so it is generated randomly. The topic and access token are
  stored in Credential Manager too.
- **Logs** contain IDs, states and error categories. They never contain screenshots, answers or keys.
  Libraries may only log warnings and errors, because some log private data at lower levels. For example,
  httpx logs every URL, which includes the ntfy topic.
- **Setup shows the provider's privacy notice** before the first screenshot is sent.
- **Text inside screenshots is untrusted.** It could try to instruct the model, but the model has no
  tools or access to the PC, so the worst result is a wrong answer.

### Known limits

- Malware running under the same Windows account could read the stored keys and screenshots.
- Screenshots and the database are protected by Windows account permissions, but are not encrypted by
  Screener.
- Google's terms require its paid tier for applications offered to users in the EEA, Switzerland and the
  United Kingdom. This must be addressed before Screener is distributed publicly.

---

## 15. Testing strategy

| Level | Covers | Runs in CI |
|---|---|---|
| **Unit** | State transitions, retry rules, formatting, crop calculations | Yes |
| **Integration** | Real temporary SQLite database, migrations, files, worker with a fake provider | Yes |
| **Provider contract** | The same behavior expected from every adapter, using simulated HTTP responses | Yes |
| **UI** | Settings and history behavior | Yes, without a visible window |
| **Windows** | Hotkey registration, capture on a real desktop, tray | Where the runner allows it, otherwise a manual checklist |
| **Live** | Real Gemini, Ollama and ntfy | No. Run manually, and never with a key in CI |
| **Accuracy** | Sample questions with known answers, scored for each model and prompt | No. Run manually, because it uses real models |

- Time and randomness are passed in as dependencies, so retry tests run instantly.
- Recovery is tested by stopping the worker at each step and restarting it.
- Every bug fix includes a test that fails without the fix.
- No real screenshots are used as test data.

---

## 16. Git workflow, CI and releases

- All changes reach `main` through a squash-merged pull request (ADR-012).
- Branch names start with `feat/`, `fix/`, `docs/`, `refactor/`, `test/`, `ci/` or `chore/`.
- Commit and pull request titles follow Conventional Commits.
- CI runs Ruff, mypy and pytest on Windows, and must pass before merging.
- CI never uses real API keys.
- Versions follow Semantic Versioning. A version tag builds the executable and creates a GitHub Release.

---

## 17. Roadmap and acceptance criteria

A milestone is complete only when its criteria are met, CI passes and these documents are up to date.
The order differs from the original plan where noted.

| # | Milestone | Acceptance criteria |
|---|---|---|
| **0** | **Environment and repository** (complete) | CI passes on GitHub, and `main` rejects direct pushes |
| **1** | **Architecture documentation** (complete) | Both documents are reviewed, approved and merged |
| **2** | **Desktop foundation** (complete) | The app runs from the tray, opens a window and exits cleanly. A second launch shows the first instance. Settings survive a restart. Logs are written to the data folder. An async task runs without freezing the window |
| **3** | **Screenshot capture** | The hotkey opens the overlay, and only the selected region is produced. Esc cancels. It is correct on one monitor at 100%, 125% and 150% scaling, and on two simulated monitors with different scaling in tests. A hotkey conflict shows a clear message |
| **4** | **Persistence** (was 5) | Migrations create the schema in an empty folder and upgrade an existing database. Invalid state transitions are rejected. No database call runs on the UI thread |
| **5** | **Image intake** (was 4) | Every completed selection produces one file and one `QUEUED` job. A simulated crash at any step leaves no damaged file and loses no saved screenshot |
| **6** | **Job processing** | With a fake provider, 20 rapid jobs all finish within the concurrency limit. Jobs resume after a forced stop. Each error category behaves as in section 13 |
| **7** | **Provider abstraction and Gemini** (combines 7 and 8) | First-run setup stores and tests a key. A real screenshot gets an answer from the free tier. The key appears in no file or log. The contract tests pass |
| **8** | **Ollama** (was 13) | A local model answers with the internet disconnected. A missing Ollama installation or model gives a helpful message. The pipeline and settings window needed no provider-specific changes |
| **9** | **Answer formatting** | On at least 30 sample questions with known answers, answer-first and explanation-first prompts are compared, and the more accurate one is used. Short answers are concise. An unreadable image produces an honest "cannot tell". A missing marker loses no text |
| **10** | **Phone notifications** | The short answer arrives on the iPhone, without the details. With the network off, it arrives after reconnecting, without repeating the AI request. The privacy option hides the answer |
| **11** | **History and conversations** | Past screenshots can be browsed, searched and deleted. Follow-up questions use that screenshot's conversation only |
| **12** | **Reliability and quality** | The recovery tests cover every state. Section 3 targets are measured. A security review is complete. Retention works |
| **13** | **Windows packaging** (was 14) | The executable runs on a Windows PC without Python. Starting with Windows is optional |
| **14** | **Releases** (was 15) | Pushing a version tag creates a GitHub Release with the executable, notes and instructions |
| **Later** | **OpenAI and Claude** | Each passes the contract tests by following the four steps in section 11 |

Screener becomes useful day to day after Milestone 10.

---

## 18. Risks and open questions

| Risk or question | Plan | Milestone |
|---|---|---|
| qasync is a third-party project connecting Qt and asyncio | Test shutdown, cancellation and errors early. Only startup code refers to it, so it can be replaced | 2 |
| Different monitor scaling may shift the selected region | Capture with Qt in the overlay's coordinates (ADR-015). Test one monitor at 100%, 125% and 150%, and two simulated monitors. **Open:** a real check on two monitors with different scaling, once a second display is available | 3 |
| Default hotkey | **Resolved:** `Win+Shift+Q`, which can be changed in Settings (section 8) | 3 |
| Default Gemini model, and whether the free limits are enough | Compare free models on real screenshots | 7 |
| Answering before explaining may reduce accuracy | Compare both orders on questions with known answers, for each default model (ADR-013) | 9 |
| A 6 GB graphics card limits local model quality | Treat Ollama as the private option, and measure before recommending a model | 8 |
| Free-tier limits and terms can change | Show clear quota messages, and recheck the terms before each release | 7, 14 |
| Unsigned executables may trigger Windows SmartScreen warnings | Document it, and evaluate code signing | 13 |
