# ChatterBox voice-clone TTS (batch)

Local **voice-cloned** MP3s from a plain-text script, driven by [ComfyUI](https://github.com/comfyanonymous/ComfyUI) + [FL ChatterBox](https://github.com/filliptm/ComfyUI_Fill-ChatterBox) (ResembleAI Chatterbox).

This repo is the **batch driver + workflow + sample voice**. It does **not** vendor ComfyUI or the multi-GB TTS weights — those install once on the machine that runs generation.

Used to build the spoken narration for [3dhermit/webxr](https://github.com/3dhermit/webxr).

## What you get

| Path | Role |
|---|---|
| `generate_tts.py` | Batch driver: one ComfyUI run per `--- header ---` in the script |
| `workflows/chatterbox-voice-clone-slow.json` | The “slower speed” cloning graph (Load Audio → FL Chatterbox TTS → Save Audio MP3) |
| `voices/english_man.mp3` | Sample  reference clip (copy into ComfyUI’s **input** folder) |
| `tts-script.example.txt` | Script format |

Each section header becomes `out/<header>.mp3`. Re-runs skip files that already exist unless you pass `--force`.

## Dependencies

### 1. ComfyUI (the engine)

Install a desktop ComfyUI (this classroom box uses Comfy Desktop under `D:/Comfy-Desktop/ComfyUI-Installs/Comfy_v01/ComfyUI`, server `http://127.0.0.1:8188`).

Any recent ComfyUI that can load custom nodes is fine.

### 2. FL ChatterBox custom node

In the ComfyUI **Manager**, search **FL ChatterBox** and install.

Or manually:

```bash
cd <ComfyUI>/custom_nodes
git clone https://github.com/filliptm/ComfyUI_Fill-ChatterBox.git
cd ComfyUI_Fill-ChatterBox
pip install -r requirements.txt
```

Restart ComfyUI. The first TTS run downloads Chatterbox weights into `ComfyUI/models/chatterbox/` (large; once per machine).

### 3. Voice reference in ComfyUI’s input folder

The workflow’s **Load Audio** node looks for `english_man.mp3` in ComfyUI **input** (or the shared input dir).

```bash
# example on this classroom PC
copy voices\english_man.mp3 D:\Comfy-Desktop\ComfyUI-Shared\input\english_man.mp3
```

Swap in **your own** 5–15 s, clean, single-speaker clip (same filename, or edit the Load Audio widget in the workflow). Noisy or multi-speaker refs clone poorly.

### 4. Python driver (this repo)

Python 3.10+. The driver only talks to ComfyUI; it does not load the TTS model.

```bash
pip install -r requirements.txt
# or:  uv tool install comfy-cli
```

Point `comfy-cli` at the running server (once):

```bash
comfy --skip-prompt --no-enable-telemetry env
# then, if needed:
#   comfy which
```

If `comfy` is not on PATH, set `COMFY_EXE` to the executable, e.g.

`C:/Users/<you>/AppData/Roaming/uv/tools/comfy-cli/Scripts/comfy.exe`

Set `COMFY_OUTPUT_DIR` to the folder SaveAudio writes into. On this classroom PC that is:

`D:/Comfy-Desktop/ComfyUI-Shared/output`

(not the install’s own `output/` if you use a shared output dir).

## Voice-cloning workflow (what the graph does)

1. **Load Audio** — reference clip (`english_man.mp3`).
2. **FL Chatterbox TTS** — `text` is the section body; `audio_prompt` is the loaded clip.
   - This repo’s graph is the **slower / more careful** variant: exaggeration `0.25`, cfg `0.3`, temperature `0.45`.
   - The driver sets `keep_model_loaded = true` for the whole batch so the model is not reloaded every clip (~3× faster).
3. **Save Audio (MP3)** — prefix `tts/<header>`; ComfyUI appends `_NNNNN_.mp3`. The driver finds the newest match and moves it to `out/<header>.mp3`.

You can also open `workflows/chatterbox-voice-clone-slow.json` in the ComfyUI UI and click **Run** on one clip to test cloning before a batch.

### Optional tweaks (in the TTS node)

| Widget | Effect |
|---|---|
| `exaggeration` | Emotion / punch |
| `cfg_weight` | How tightly it follows the ref |
| `temperature` | Variation |
| `use_cpu` | CPU fallback (slow) |

## Script format

```
--- intro_01 ---
Trigger is select or next.
Squeeze to pick up a part.

--- demo.hello_01 ---
Hello. This is a short test of the cloned voice.
```

- Change **only** the words under a header.
- Do not rename the `--- header ---` lines (they become filenames).
- Extra spoken takes: `intro_02`, `intro_03`, …

```bash
copy tts-script.example.txt tts-script.txt
# edit tts-script.txt
python generate_tts.py
python generate_tts.py --force                 # redo everything
python generate_tts.py intro_01 demo.hello_01  # named sections only
```

Clips land in `./out/`.

## Windows / classroom notes

- Pass **Windows** paths (`D:/...`) into `comfy.exe`. MSYS `/d/...` paths fail with `workflow_not_found`.
- SaveAudio names files `<prefix>_NNNNN_.<ext>` — never assume `_00001`; the driver matches prefix and takes the newest.
- Do not pipe the batch through `| head` — SIGPIPE kills the loop mid-run.
- ComfyUI must already be **running** (`:8188`) before `generate_tts.py`.

## Layout

```
.
├── generate_tts.py
├── requirements.txt
├── tts-script.example.txt
├── workflows/chatterbox-voice-clone-slow.json
└── voices/english_man.mp3
```

## License

MIT for the driver, workflow, and docs in this repo.

Chatterbox weights and FL ChatterBox are separate projects with their own licenses — see [filliptm/ComfyUI_Fill-ChatterBox](https://github.com/filliptm/ComfyUI_Fill-ChatterBox) and [resemble-ai/chatterbox](https://github.com/resemble-ai/chatterbox).
