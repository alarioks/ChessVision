# ChessVision: running experiments and keeping the results

Start with sections 1 and 2. They need only the M4 and the existing project.
Sections 3-6 are recipes for particular jobs. Sections 7-11 explain the machinery.
Do not paste the whole document into a terminal. Each recipe is independent.

## 1. What changed, and what didn't?

You used to take photos on the Pi, copy them to Downloads, and remember which
ones went with which test. Now you can give the whole recording a name, preserve
it on the M1, and ask for that exact recording later without hunting for files.
Nothing watches your folders. Nothing automatically copies a new experiment.

**An experiment is still a Python program you choose.** It reads a camera or
existing files, does a calculation, and prints or saves a result. The storage
program does none of those calculations. It moves, records and checks files.
If your program only prints a number, storage cannot recover the original frames.

Three machines, three usual jobs:

| Machine | Where to work | Usual job |
|---|---|---|
| M4 Mac | ~/Desktop/Programming/ChessVision | Write code, inspect small samples, write findings |
| Pi | ~/ChessVision | Capture real board images, test the final app |
| M1 running Asahi Linux | ~/ChessVision, not the older Desktop copy | Keep recordings, analyze large inputs, train models |

**Git** is a program that saves versions of chosen files. A saved version is a
**commit**. A **branch** is a name for a line of commits. **GitHub** is the
website where we share those commits. Git works locally even without GitHub.
Our shared branch at setup was `infra/data-versioning`, not `main`.

**DVC** (not DVS) means **Data Version Control**. It is another program.
Where Git would store a photo as part of project history, DVC keeps the photo
in a separate store and gives Git a small text file ending in `.dvc`.
That file identifies the exact contents to retrieve. The address of the store
is configured separately on each computer. Our store is on the M1, not GitHub.
We did not set up Git LFS. You don't need to run DVC directly in daily use.

**tools.storage** is our Python helper, not a third storage service. It calls
other programs for you. It also creates an extra list of filenames, sizes and
fingerprints so we can independently check that a copy matches the original.

| What did I just produce? | What do I do? |
|---|---|
| Python code, test, instructions, short report, small useful CSV or plot | Git only. |
| Big CSV, full-size images, many frames, model weights, important training outputs | DVC for contents, then Git for the small records. File extension doesn't decide. |
| Temporary crops I can recreate cheaply | Usually neither. Keep them out of tracked folders. |
| Just looking at an existing local file | Neither. Open it. |
| A number printed in the terminal | Write it in a report or change the recorder to save it. It is not automatically stored. |

There is no automatic size cutoff. Ask: should everybody downloading the code
also download this file and its history? If not, use a named collection.

## 2. First exercise: one complete analysis at home

Question: how many times would two different alarm limits have gone off on the
**same** still-board recording? No camera, network, M1, DVC or installation.
This reads a small CSV already included in Git. CSV means a table stored as text,
with commas separating columns. Run this in the M4 terminal:

```sh
cd ~/Desktop/Programming/ChessVision
head -3 results/step-4-board-geometry/drift/stillness-20261222-181031.csv
```

`cd` changes the terminal's working folder. `~` means your home folder.
`head -3` prints the first three lines without changing the file. Read the
column names: elapsed second, measured movement in camera pixels, original alarm.
One row is one check, not one distinct physical bump. Now run this whole block:

```sh
python3 - <<'PY'
import csv
with open("results/step-4-board-geometry/drift/stillness-20261222-181031.csv") as f:
    readings = [float(row["mean_displacement_px"]) for row in csv.DictReader(f)]
for limit in (1.0, 2.5):
    alarms = sum(value > limit for value in readings)
    print(limit, "px:", alarms, "alarms out of", len(readings))
PY
```

`python3 -` runs Python supplied as text. `<<'PY'` starts that text; the final
`PY` alone ends it. No script file is created. `import csv` loads Python's table
reader. `with open` opens the file for reading and closes it afterward.
`DictReader` uses the header to name columns. The list takes one column from
each row and `float` converts text to numbers. The loop tries two limits.
Each comparison gives True or False; summing counts True values. `len` counts
readings and `print` displays the result. I checked the file:

```text
1.0 px: 539 alarms out of 600
2.5 px: 0 alarms out of 600
```

Conclusion: 2.5 avoided alarms **on this recording**. A different live trial
at 2.5 produced 298 alarms out of 600. That is why we keep separate recordings.
This CSV cannot test the new table-relative algorithm: it has no tape images.
This exercise changes no files. To keep a new finding, use section 3. The
existing finding is already in results/step-4-board-geometry/camera-setup/camera_setup.md.

## 3. Everyday Git: editing code or a small report

First enter the project folder on the machine you're using. On M4 use the
`cd` from section 2. On M1 or Pi use `cd ~/ChessVision`. Run from there:

```sh
git status -sb
git pull --ff-only origin infra/data-versioning
```

Read the first command **before** running the second. `status` shows local
changes; `-s` makes it short and `-b` shows the branch. If the first line isn't
the expected branch, or files are listed, stop and inspect before pulling.
`M` means modified, `??` means new and not tracked. A clean Git status says
nothing about ignored photos. `pull` downloads and applies shared commits.
`origin` is our local nickname for the GitHub repository. `--ff-only` refuses
to combine divergent histories automatically. It does not download DVC photos.
The explicit branch works even on the Pi without a default tracking branch.

Example: after editing the report in your editor, run these one at a time:

```sh
git diff -- results/step-4-board-geometry/camera-setup/camera_setup.md
git add -- results/step-4-board-geometry/camera-setup/camera_setup.md
git diff --cached --stat
git commit -m "Explain the stillness comparison"
git push origin infra/data-versioning
```

1. `git diff` shows unstaged edits to this tracked file. `--` separates options from paths.
2. `git add` selects the current contents for the next commit. This is called staging. It does not upload anything.
3. `git diff --cached --stat` summarizes **everything** selected. Use `git diff --cached` without `--stat` for the actual staged text. Stop if unrelated files appear.
4. `git commit` saves the staged changes locally. `-m` supplies a human-readable description. Use a message describing your actual work.
5. `git push` shares the commits with GitHub. It does not update other computers automatically. Run the pull above there when needed.

Don't commit an unchanged report just to practice. Don't use the obsolete
`master:main` example in the old plan. Don't force-push to solve a conflict.

## 4. When you need existing large files

Example: see the two photos from the tape-drift experiment. On the M4, enter
the project and get the latest Git records as in section 3. Then:

```sh
python3 -m tools.storage list
id=results/step-4-board-geometry/tape-drift-20261222-183302
python3 -m tools.storage fetch "$id" --dry-run
python3 -m tools.storage fetch "$id"
python3 -m tools.storage verify "$id"
open "$id/start.png" "$id/end.png"
```

- `python3` starts Python. `-m` means run a module by name. `tools.storage` means the file tools/storage.py. The next word selects its job.
- `list` reads the local catalog. It lists known names, not which photos are currently downloaded. It works offline.
- `id=...` gives the terminal a short name for that exact folder path. No spaces around `=`. It creates no folder. `"$id"` substitutes that path as one argument. A new terminal or SSH window needs its own assignment.
- `fetch --dry-run` previews a missing download. If already present it actually checks the local files. It doesn't test remote availability.
- `fetch` downloads just this collection if absent, then checks it. M1 must be awake and reachable for a remote download. If present it only checks, never replaces. No need to fetch everything.
- `verify` repeats the local check without downloading. It is optional after successful fetch. Expect two verified files here.
- `open` is a macOS command to display the two local images. The slash joins the folder and filename.

For a big recording run the analysis on M1 instead. Don't download a training
dataset to the M4 to read one metric. The helper refuses a new download if the
free-space rule in section 10 fails, even for small files.

## 5. When the Pi creates a NEW recording

This is an example for a future camera-position trial, not a request to redo
Step 4. Only the first part uses a camera. Use a fresh folder each time.

### A. Pi terminal: record

Start with section 3's clean checkout and pull. Then, on the Pi:

```sh
id=data/setup/angle30-trial-02
git rev-parse HEAD
sh preview/run.sh stop
.venv/bin/python -m tools.camera_setup "$id"
```

- The ID is an example. Change the ending if already used. Keep the same ID on M1.
- `git rev-parse HEAD` prints the ID of the currently checked-out commit. HEAD means the commit you are working from. It changes nothing. Copy the printed line. It identifies the saved code, not uncommitted edits, the photos or the camera settings. This is why we check Git status first.
- `sh` runs the preview script with the instruction `stop`. Use it if preview owns the camera. Two programs cannot use this camera simultaneously.
- `.venv/bin/python` selects the project's Pi Python environment. `-m tools.camera_setup` runs tools/camera_setup.py. It requires the existing lens profile at data/camera/intrinsics.json. It creates the new folder itself. Do not create it first.

Set the starting position, keep all markers visible and press Enter at the
prompt. Then arrange a middlegame without moving the board or camera and press
Enter when asked. Leave it still for 50 frames. Wait for the final report.
If you see a traceback, the folder may be incomplete. Don't publish it as a
successful run. Preserve it for diagnosis and use another ID for a retry.

What to inspect: starting.png and middlegame.png are originals; the boxes and
crops pictures show what the algorithm selected. board.json describes the lock,
intrinsics.json the lens profile, camera.json the settings. still_00.png through
still_49.png are the comparison input. comparison.json contains marker visibility,
usable consecutive pairs and mean pixel differences for two methods. Smaller
differences mean less image variation, not necessarily more accurate alignment.

### B. M1 terminal: copy the completed recording

Use the M1 checkout, not the M4 terminal. Check and pull as in section 3 first.

```sh
id=data/setup/angle30-trial-02
python3 -m tools.storage ingest "$id" --dry-run
python3 -m tools.storage ingest "$id"
```

The first command after the assignment asks the Pi what is in the folder and
checks space. It reads files but copies none. The second copies Pi to M1 in
the same relative location and verifies the copy. It leaves Pi originals alone.
It does not publish to the DVC store or GitHub. If SSH drops, repeat ingest.

### C. M1 terminal: preserve and share

```sh
printf 'Paste the Pi commit ID and press Enter: '
read -r revision
python3 -m tools.storage publish "$id" --source pi --revision "$revision" --dry-run
python3 -m tools.storage publish "$id" --source pi --revision "$revision"
git diff --cached --stat
git commit -m "Catalog $id"
git push origin infra/data-versioning
```

Run the first two lines first. `printf` displays the question, `read -r` waits
for your pasted line and stores it literally in the terminal variable
`revision`. Paste the Pi's commit ID, not the next command. If genuinely
unknown, use `unknown`. The helper does not validate what you type.

The preview counts files. The real publish records the Pi as the source and
the code ID as a label, stores contents on M1 and stages small Git files.
It doesn't commit them. Check for the catalog JSON, .dvc file and possibly
a .gitignore change, **not images**. Only commit and push after successful
publication and review. Git records the publication in a **new** commit.
That is different from the earlier code commit used for capture.

### D. Inspect and report

On M1 inspect the local run, or on M4 use section 4 with this new ID after
pulling the Git commit. In a small report record the question, ID, code version,
settings, expected outcome, actual numbers, failures and decision. Use section
3 to share it. New algorithm? Reuse the original input. New recording or
corrected output? Give it a new ID. Don't edit a published folder in place.

## 6. When the M1 itself produces a huge CSV or images

Suppose your analysis program has already written its finished results under
`runs/bump-analysis-01/` on the M1. Choose that output path in the analysis
program. The following commands do not create results or train a model.

```sh
id=runs/bump-analysis-01
python3 -m tools.storage publish "$id" --source m1 --dry-run
python3 -m tools.storage publish "$id" --source m1
git diff --cached --stat
git commit -m "Catalog $id"
git push origin infra/data-versioning
```

Same as section 5C, except **skip ingest** because the files are already on M1.
Include the analysis revision as in 5C if known. Save the input ID, parameters
and code revision in the run before publication. A large CSV can be the only
file in that directory. The helper takes a folder, not a single filename.
If results are on M4, publish there with `--source m4` only if there is adequate
space and M1 is reachable; prefer generating bulky results on M1.

## 7. Every storage command and option

All commands below follow `python3 -m tools.storage`. ID means a literal relative
folder path or the variable from above. Do not type the word ID literally.
Use `python3 -m tools.storage --help` to print available commands and exit.

| Command | Machine | What it actually does |
|---|---|---|
| configure m1 | M1, once per new checkout | Creates store directories and saves the local address. Not a daily command. |
| configure m4 | M4, once per new checkout | Asks M1 for its home path, sets the address for access over SSH. Doesn't copy data. |
| status | M4 or M1 | Prints local free space, up to 20 partial files, DVC destinations and tries remote free-space checks. Not a test of all saved files. |
| list | Any checkout with catalog | Prints collection IDs from local JSON records. No transfers. |
| ingest ID | Normally M1 | Copies a finished Pi capture into the local working folder. No Git commit. |
| publish ID | Normally M1 | Creates or checks inventory, stores data, stages Git metadata. Does not push Git. |
| fetch ID | M4 or M1 | Retrieves absent data and verifies it, or verifies existing data only. |
| verify ID | Wherever files already exist | Reads local files and compares their names, sizes and contents with the catalog. Does not repair anything. |
| deploy ID | M1, later | Copies a verified models/ID release containing an ONNX model to Pi, then switches models/current. Changes the selected model, not a running process's memory. |
| rollback | M1, later | Points the Pi's models/current back to models/previous. Needs a previous release. Doesn't undo Git, delete releases or toggle back and forth. |

| Option | Meaning |
|---|---|
| --dry-run | Preview ingest, publish, fetch, deploy or rollback. Can still read files and contact machines. Does not prove the real operation will succeed. Configure rejects it. Not a universal safety switch. |
| --remote m1 | Selects the DVC store for publish/fetch. Already the default. The old pilot was a local rehearsal, not a second backup. |
| --source pi | Labels where the files originated. Alternatives: m1, m4, unknown. It does not choose a machine to copy from. |
| --revision VALUE | Records the code commit you supply. Doesn't change code or automatically discover the Pi commit. Defaults to unknown. |
| --captured-at VALUE | Records the supplied capture date/time, ideally with timezone. Defaults to unknown. Not the upload time. |
| --status VALUE | A descriptive label in a new catalog record, default imported. Not the status command, and not proof a test passed. |

The last four labels apply when publish creates a record. Repeating publish
does not rewrite existing labels. The parser accepts some irrelevant options
without using them. Use only the combinations described above.

Allowed ID parents: data/setup, data/sessions, data/experiments, data/calibration
(these four support Pi ingest), data/releases, runs, models, and
results/step-4-board-geometry. Special case: data/phone_tests. Use one child
name starting with a letter or digit, then letters, digits, dots, underscores
or hyphens. No spaces, absolute paths, links or deeper IDs. Inside a collection
you can have subfolders. Keep credentials and private files out. The program
rejects some special files but is not a privacy scanner.

## 8. Why so many files? Follow one real recording

| Path in ChessVision | What it holds |
|---|---|
| data/setup/specs-30deg/ | The actual 66 files when present locally. About 287 MB. |
| data/setup/specs-30deg.dvc | Tiny text describing which folder contents DVC should retrieve. |
| data/setup/.gitignore | Contains /specs-30deg, keeping that folder out of Git. It does not ignore specs-30deg.dvc. |
| storage/catalog/data/setup/specs-30deg.json | Human-readable inventory: origin, time, revision, status, JSON filenames, each file's size and SHA-256 fingerprint. Unknown historical details remain unknown. |
| results/step-4-board-geometry/specs-30deg/ | Different collection: ten selected diagnostic files, not the full run. Full path matters. |
| storage/README.md | Short operational reference. The pilot example is historical; use the M1 default today. |
| storage/migration.md | What was moved and tested at setup: 11 collections, 101 file entries. Not a live dashboard. |
| tools/storage.py | The Python commands explained here. |
| .storage/incoming/ | Temporary local copies while ingest is incomplete. Leading dot matters: this is not storage/catalog. |
| .dvc/cache/ | Local DVC copies used to retrieve and reuse file contents. Not an independent backup. |
| .dvc/config and .dvc/config.local | Shared DVC configuration and this computer's private local settings respectively. Shared config can be empty. |
| ~/chessvision-storage/dvc-store on M1 | The actual shared store, outside the repository. Let DVC manage its internal names. |

A fingerprint is a value calculated from bytes. The .dvc file's `md5` ending
in `.dir` identifies DVC's directory listing; `nfiles` counts files, `size`
counts bytes, `path` names the folder. The catalog's SHA-256 values check
individual files separately. Neither is the Git commit ID. You don't type
these fingerprints or edit these files manually.

The main .gitignore excludes raw data, runs, models and temporary storage.
Patterns starting with ! make exceptions for things like .dvc files. DVC
also writes rules next to collections. A leading / inside data/setup/.gitignore
means relative to data/setup, not the computer's disk root. data/.gitignore
covers phone_tests, data/sessions/.gitignore the four locks, and
data/experiments/.gitignore the two historical imports. Some rules overlap.
The results folder's local rules separate bulky folders from tracked reports.
.dvc/.gitignore hides cache and local config from Git; .dvcignore is for DVC's
own scanning. Ignoring a file doesn't erase it or untrack an already committed file.

## 9. Inside tools/storage.py: function and command dictionary

You do not need to run the internal commands below separately.

| Function | Job |
|---|---|
| main | Reads command words and options, checks project root, dispatches jobs. List, status, fetch and rollback live here. |
| target | Checks that an ID has an approved path and name. |
| inventory | Walks a folder, reads each file in chunks, records sizes and SHA-256. Skips .DS_Store; rejects empty collections, links and certain private/config files. |
| run | Prints the external command and runs it. Stops on nonzero exit. |
| verify | Repeats inventory and compares it with the expected one. Extra or missing files also fail. |
| capacity | Checks local free space against the rule in section 10. |
| remote_inventory | Runs the inventory routine over SSH on Pi so files can be compared without downloading them first. |
| ingest | Checks Pi inventory, copies to staging, verifies it, checks source again, then renames staging into place. An identical existing destination is checked instead of duplicated. |
| publish | Refuses Git-tracked contents, writes or checks catalog, asks DVC to store contents, verifies files and stages metadata. |
| configure | Creates local M1 directories or discovers the M1 path from M4, then sets a DVC destination. |
| deploy | Verifies model files, transfers to a temporary Pi folder, verifies again and switches a link to the new release. |

Underlying commands, in plain English:

- `ssh cv-pi` and `ssh cv-m1` open secure terminals on named machines. The aliases are shortcuts defined on the connecting machine. `ssh cv-m1 pwd` asks M1 to print its starting folder. `ssh cv-pi python3 -` runs Python sent over that connection. SSH alone doesn't sync files.
- `df -h .` reports free space on the disk holding the current folder; `-h` uses readable units. `du -sh data results` summarizes space used by those folders. A dot means the current folder. Status uses SSH batch mode (no password prompts) with a five-second connection timeout. A machine may lack an alias for itself.
- `rsync` copies files. `-art` requests archive mode including recursion and timestamps; `--checksum` compares contents, `--partial` keeps interrupted files, `--exclude=.DS_Store` skips Mac folder metadata. A trailing slash on the source means copy its contents. There is no source deletion.
- `git ls-files -- PATH` checks which files Git already tracks so publication doesn't put them under two systems.
- `dvc remote add --local -d m1 URL` saves a destination named m1 in this checkout and makes it the default. URL means its address. `dvc remote list` prints configured addresses. `dvc remote modify --local m1 url URL` changes that checkout's address if storage moves; it doesn't move the stored files.
- `dvc add --no-relink PATH` records the contents in DVC's local cache and makes a pointer without replacing working files with cache links.
- `dvc push -r m1 POINTER` sends that pointer's contents to the M1 store. `-r` selects a destination. It does not publish code to GitHub.
- `dvc pull -r m1 POINTER` retrieves the selected data and puts it at the working path. Unlike Git pull, it does not update the source code.
- `git add -- ...` stages the inventory, pointer and applicable ignore file after DVC push. Review the whole ignore file if you also edited it.
- `mkdir -p` creates missing directories, including parents, for model delivery. The model switch uses a symbolic link, a filesystem shortcut. The release files stay in their own folder.

## 10. Regular housekeeping and recovery

Before a large run on M1:

```sh
python3 -m tools.storage status
df -h .
du -sh data runs .dvc/cache ~/chessvision-storage/dvc-store
```

The last command may report that a folder doesn't exist yet. The helper
budgets up to three copies (working folder, cache, store) plus 20 GiB left
free. A new 5 GiB collection needs at least 35 GiB free under that rule.
This conservative check also runs on M4 for missing fetches. Check the
destination disk separately. There's no automatic cleanup or independent
backup. **Do not delete original recordings just because publish succeeded.**

| Symptom | What to do |
|---|---|
| No module named tools or not at project root | Enter the correct ChessVision folder first. |
| Missing dvc executable | Check the terminal environment on M1/M4. No need to install DVC on Pi for capture. |
| M1 asleep or network unavailable | Capture locally or analyze existing files. Transfer later. SSH access matters for ingest, not the camera. |
| No catalog entry | Check the full ID, branch and Git pull. The person publishing may not have pushed metadata yet. |
| Interrupted ingest | Wait for the recorder to finish and rerun the same ingest. It reuses partial work. |
| Content mismatch | Stop. Preserve both copies. Don't overwrite or edit the inventory to make it pass. Use a new ID for changed data. |
| Publish stopped halfway | A JSON or pointer may already exist. Inspect Git status, fix connectivity or space and retry unchanged content. Don't push metadata until DVC push succeeds. |
| Fetch finds an incomplete folder | It verifies rather than overwrites. Preserve that folder; restore in a separate clean checkout for comparison. |
| Git push rejected or pull won't fast-forward | Another machine may have new work. Stop and inspect both histories rather than forcing a push. |
| No space | Work on M1, fetch less, or add storage. Don't manually remove cache or store files. |

To recover from a lost laptop you need both Git history and the M1 store.
To recover from a lost M1 you need another independent copy. A verified
restore of one collection was demonstrated; an independent disk backup is
still outstanding. GitHub cannot reconstruct missing photos from fingerprints.

## 11. Optional setup and later stages

The existing machines were configured already. These are reference commands,
not a daily checklist. In a new checkout, verify disk space and SSH aliases
first. `uv tool install --python 3.12 'dvc[ssh]==3.67.1'` installs the project's
chosen DVC version with SSH support in an isolated Python environment. This
changes the machine and requires uv. Do not install it just to read the CSV.
Run `python3 -m tools.storage configure m1` on the M1 or
`python3 -m tools.storage configure m4` on the M4, not both in one checkout.
M1 needs its own working cv-pi SSH alias for ingest. M4 needs cv-m1 for fetch.

`tmux attach -t chessvision-infra` reconnects to the existing M4 terminal
workspace. Inside tmux use `tmux switch-client -t chessvision-infra` instead.
`-t` selects the named session. `ssh -t cv-m1 'tmux new-session -A -s chessvision'`
opens an interactive remote terminal and joins or creates the named session.
Pi equivalent: `ssh -t cv-pi '.local/bin/tmux new-session -A -s chessvision'`.
SSH's `-t` allocates a terminal; tmux's `-A` joins if present and `-s` names it.
Ctrl+B followed by D detaches from tmux. A remote session can keep running
after SSH disconnects. It does not keep a sleeping computer awake or sync code.

Later: Step 5 records sequences under data/experiments. Step 6 keeps game
sessions and frozen lists of training, validation and test games under
data/releases. Steps 7-8 compare models using the same split and save important
runs with code, input IDs, parameters, seed and metrics. Step 9 tests full
game replay. Step 10 delivers a selected model. Step 11 compares board
detection methods on the same recordings. These are planned uses, not
automatically implemented experiments.

For future delivery, `python3 -m tools.storage deploy models/example-01 --dry-run`
checks a real, published local release of that name and previews delivery.
The example name is illustrative. Removing `--dry-run` changes the Pi's selected
release. `python3 -m tools.storage rollback --dry-run` only prints the intention;
`python3 -m tools.storage rollback` actually selects the previous release.
Test class order, input preprocessing, speed and predictions separately.
Only file delivery and switching were rehearsed with disposable examples.

Finally, the Step 4 sync also preserved the experimental 75 mm crop height,
2.5 px minimum bump threshold and a separate table-relative detector. These
are not DVC settings. tools/check_bump.py prints measurements but doesn't save
a replayable sequence. A live ten-minute pass and a measured 1 mm nudge are
still unverified for the table-relative method. No storage command fixes that.

**Daily memory aid:** already local? Analyze it. New on Pi? Ingest on M1.
New large folder on M1? Publish, review, commit and push. Need it elsewhere?
Pull Git, then fetch that ID. Just code or a short finding? Git alone.
