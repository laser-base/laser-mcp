# prompt_test_suite_init

5 representative prompts that exercise the `jenner-init-mcp` server across
the laser-init surface area:

| # | Coverage |
| --- | --- |
| p01 | gadm-service HTTP API (single-service) |
| p02 | multi-service composition (gadm -> worldpop), streaming response |
| p03 | laser-generate CLI invocation |
| p04 | browser webapp launch + laser_config.yaml URL config (documents the previously-undocumented client.html) |
| p05 | worldpop-service prewarm endpoint, error handling |

Together they hit: the "webservice-first" system prompt rule, the
`laser-generate` CLI rule, the streaming-response rule, the webapp
documentation, and the prewarm endpoint.

## How to run

Point the existing `tests/parallel_test_runner.py` (or equivalent) at the
prompts directory with `SERVER=http://localhost:9768/mcp`:

```bash
cd /home/jbloedow/LASER/laser-mcp
python3.11 tests/parallel_test_runner.py \
    --server http://localhost:9768/mcp \
    --prompts tests/prompt_test_suite_init/prompts \
    --output  tests/prompt_test_suite_init/output
```

(Adapt to whatever runner you're using — see `tests/run_prompt.py` for a
single-shot invocation.)

## What "passing" looks like

Each generated script should:

1. Call `http://localhost:800X/...` endpoints for the relevant microservice
   (not download raw shapefiles or rasters).
2. Preserve the `nodeid` mapping between gadm and worldpop responses (p02).
3. Use `laser-generate` as the top-level entry point where applicable (p03).
4. Reference the webapp's `client.html` files by path and mention
   `laser_config.yaml` (p04).
5. Handle the streamed `POST /aggregate` response with an incremental JSON
   parser or ndjson-style reading (p02, p05).

Failure modes to watch for in generated code:

- Hallucinated endpoints not in the actual service READMEs.
- Downloading GADM `.gpkg` or WorldPop `.tif` directly (violates the
  webservice-first rule).
- Hardcoded service URLs when `laser_config.yaml` should be the source.
