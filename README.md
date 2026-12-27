# Deep Territory ShotCheck

A read-only video delivery checker for editors and independent filmmakers.

After an interrupted render or download, compare your shot list with the clips on disk before you spend more GPU time. ShotCheck counts decoded frames, checks optional byte counts and SHA-256 digests, and flags approved shots for manual recovery if they go missing.

## Try it in under a minute

Use Python 3.11+ and FFmpeg with both ffmpeg and ffprobe on PATH. No Python packages, cloud account, GPU or editing software required. From this directory run

```sh
python3 examples/demo.py
```

The demo creates temporary test patterns. The first scan shows an interrupted batch.

```text
keep    arrival.mp4  (ok)
retry   bridge.mp4  (missing)
review  closeup.mp4  (missing)
review  rain.mp4  (expected 24 frames, found 9)
1 keep | 1 retry | 2 review
```

The demo then simulates manual recovery in the temporary directory. The second scan should report four good shots. ShotCheck itself never writes media or submits jobs.

## Check a delivery

Copy [the sample CSV](examples/shots.csv) outside the repository. Use one row per expected file in a single directory. Keep all five column headers.

| Field | Meaning |
| --- | --- |
| file | Unique filename including extension. Use ASCII letters, digits, spaces, dots, underscores or hyphens. Start with a letter or digit. MP4, MOV, MKV and WebM are accepted. |
| frames | Expected decoded frames in the first video stream. Use the delivered frame count, which can differ from a generator's internal count. |
| bytes | Optional exact file size from a trusted source. |
| sha256 | Optional 64-digit hexadecimal digest from the approved original. Strongly recommended for approved versions. |
| approved | Use yes for protected takes and no for others. |

```sh
python3 shotcheck.py shots.csv ./clips
python3 shotcheck.py shots.csv ./clips --json
```

Use a dash as the CSV argument to read from standard input. Exit status 0 means every listed file passed, 1 means attention is needed, and 2 means the scan could not be completed. JSON contains one file, action and reason per row.

- **keep** means the supplied checks passed. Without a trusted hash, a different take with the same frame count can pass.
- **retry** means an unapproved file is missing. Check the directory and remote storage before deciding to render again.
- **review** covers missing approved shots, incomplete files, mismatches, symlinks, timeouts and decoding problems. Preserve existing files until you have checked them.

Use trusted local media and a settled download directory. Each probe may take up to five minutes. Unlisted files are ignored. The tool does not inspect audio, timing, visual continuity or artistic quality. It cannot restore lost files or prevent service limits.

## Contributing

Run `python3 -m unittest discover -s tests -v` and the demo before proposing a change. For bug reports include the operating system, Python and FFmpeg versions, a synthetic CSV row, expected action and actual action. Keep real footage, private paths, credentials and client data out of issues and commits.

## License

[MIT](LICENSE) © 2026 Deep Territory
