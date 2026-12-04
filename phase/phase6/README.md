# Phase 6 Optional AI Interpretation

Three local DeepSeek calls were completed. All six citations in the standalone pressure question matched the evidence. Both comprehensive answers omitted citations and included interpretation errors. [Evaluation report](report.md)

The input is the verified archive of the Phase 5 formal batch. Outputs include structured evidence, a prompt, an offline report, and optional model answers and citation checks. The model interprets the observations, and its output serves as source material for the experiment report. [Phase 5 formal batch](../phase5/report.md)

Run the following commands from the repository root. Offline execution requires only the Python standard library. Model calls use an installed model and a local Ollama server listening at `127.0.0.1:11434`.

```sh
python3 phase/phase6/scripts/run.py
ollama list
python3 phase/phase6/scripts/run.py --model deepseek-r1:70b
python3 phase/phase6/scripts/run.py --model deepseek-r1:70b --task timeline
python3 -m unittest discover -s tests -p test_phase6.py -v
```

Use `--input-root`, `--output-root`, or `--timeout` to select the archive, output location, or request timeout. By default, each run creates its own subdirectory under `runs/`.

- `summary.json` contains the schema version, configuration, scope of observations, evidence with units and sources, and input SHA-256 hashes. The script reads only verified evaluation inputs from the Phase 5 manifest.
- `prompt.txt` is available for manual interpretation. When the service is unavailable, `offline.md` remains available. If a model call fails to connect, `status.json` records the reason.
- `model.json`, `request.json`, and `response.json` record model identity, sampling parameters, and the raw response. The local Ollama API requires no API key.
- `answer.txt` contains the model's displayed answer. `evaluation.json` checks each question, citation IDs, and numerical values. The report gives the manual assessment of interpretation accuracy.

[Experimental design](design.md) · [Implementation checklist](implementation-plan.md) · [Back to the phase overview](../README.md)
