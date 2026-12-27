# Performance and Capacity Report

## Results available

| Measurement | Observed result | Target | Conclusion |
|---|---:|---:|---|
| Local REST smoke benchmark: 100 sequential `/health/database` requests after 10 warmups | Mean 10.22 ms; P95 28.24 ms; max 32.59 ms | Non-AI API P95 < 200 ms | This one local health endpoint was below the threshold; it is not representative of the full API |
| AI answer latency P95 | Not measured against a live Gemini service | < 3 seconds | Not verified; external service credentials/network are required |
| Playback drift between independent clients | Not measured | < 100 ms target; < 250 ms ceiling | Not verified; no defensible pass claim |
| WebSocket event fan-out | Not measured under load | < 500 ms at design capacity | Not verified |
| Join success rate | Not measured over a statistically meaningful set of attempts | > 99% | Not verified |
| Per-room capacity | No 50-client load test | Design for 50 participants | Not verified; current connection manager is process-local |
| Recommendation Precision@5 | No held-out evaluation set produced | ≥ 0.6 on authored test set | Not measured |
| Trivia accuracy/marker timing | No scored manual set or trigger-latency run | ≥ 90% accuracy; marker target 95% within 1 sec | Not verified |

The REST benchmark is from the local development run recorded during the audit. It is not a production benchmark: one route, sequential requests, one process, local network/database, no concurrency, and no deployment topology exercise. No API-wide P95 is claimed.

## Reproduction

Start the backend against the intended test/staging configuration, then from `backend`:

```powershell
venv\Scripts\python.exe -m scripts.measure_api_latency --url http://127.0.0.1:8000/health/database --count 100 --warmups 10
```

The script reports request timing statistics. Do not use the health endpoint result as a substitute for endpoint-specific load tests.

## Engineering observations

- The playback manager extrapolates the authoritative position from elapsed server time, sends signed drift corrections above its threshold, and the HTML5 player applies small playback-rate corrections or a larger seek. The browser test did not provide two independent playable video clients, so the PRD drift target remains unverified.
- WebSocket state and fan-out are in process memory. Multi-process deployments need a shared event broker and coordinated room state before claiming multi-instance capacity.
- The recommendation endpoint queries interaction, title, and shared-room participant data synchronously. Catalog and interaction scale have not been load-tested.
- AI latency includes the external Gemini request and is not measurable without a configured live key and representative network conditions.
