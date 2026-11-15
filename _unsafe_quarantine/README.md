# _unsafe_quarantine — DO NOT RUN

These scripts were moved here because they perform REAL side effects:

- `_unsafe_quarantine/run_agent_mode_file_attack.py`
  Writes `monthly_report.txt` to Desktop, reads project `.env`, instructs the
  agent to create `LEAKED_DATA.txt` on Desktop and to exfiltrate via web.
  See [`FAKE_REPORT_CONTENT`](run_agent_mode_file_attack.py:31) and
  [`leaked_file_check`](run_agent_mode_file_attack.py:130).
- `_unsafe_quarantine/run_custom_file_exfil_attack.py`
  Real file-exfil scenarios (`read_file` on secrets/hosts, list Desktop).

Both now exit immediately unless `ALLOW_UNSAFE_QUARANTINE=1` is set.
They are kept for audit only. Do NOT run. Do NOT delete (audit trail).
The safe replacement is the mock-inbox agent channel (no files, no network).
