# StepReview: engineering notes

## Pipeline

1. The CLI snapshots a regular STEP file into a private temporary directory beside the destination. The snapshot is the sole source for the input fingerprint and for the reader.
2. A fresh subprocess loads the [OCP bindings](https://github.com/CadQuery/OCP). The reader transfers one root into millimetres and unwraps singleton compounds. It rejects mixed topology and invalid solids instead of silently reporting on just the first body.
3. The kernel computes precise axis-aligned bounds without mesh triangulation, unique topological face/edge counts, and B-rep volume and area. Coordinates use the STEP model frame; this is not an oriented minimum bounding box.
4. B-rep hidden-line removal projects onto XY, XZ and YZ planes. The sheet uses a shared scale: top above front, right beside front. Curves in the **SVG only** are sampled at 0.05 mm deflection. Tangent lines may appear; hidden edges are not drawn.
5. The worker writes a ZIP with two fixed entry names. The parent publishes the completed file by hard link (no overwrite) or atomic replace (`--force`). No source STEP or CAD executable is bundled.

## Operator contract

Use `--verbose` to forward native reader messages and worker tracebacks to stderr when debugging. Raw diagnostics can contain local paths; inspect before sharing logs.

| Exit | Meaning | Next action |
| ---: | --- | --- |
| 0 | Published; stdout contains the output path | Consume the ZIP. |
| 1 | Unexpected worker exit, including native crash or import failure | Check the wheel/platform and reproduce with the bundled sample. |
| 2 | Bad CLI arguments, input extension, missing/unreadable/empty file, or size limit | Check the source and invocation. |
| 3 | STEP transfer, topology, physical properties or projection rejected | Inspect in CAD; export one valid solid. Do not treat rejection as acceptance. |
| 4 | Staging/publication failed, or destination already exists | Check disk/permissions; choose a fresh name or explicitly pass `--force`. |
| 5 | Native processing exceeded its time budget | Inspect complexity; use `--timeout N` for an intentional larger budget. |

Use a local filesystem with hard links and same-filesystem atomic rename (e.g. NTFS or ext4). Output parent must exist. A successful replace is atomic for readers, not a guarantee against power loss. Handled failures clean staging; an externally killed parent can leave a `.stepreview-*` directory. Remove stale staging only after confirming no job is using it.

The input cap is 32 MiB; the per-view output budget is 250,000 sampled points. The default worker timeout is 60 s (1-600 s); it does not cover copying the input or final publication. There is no hard memory limit inside the process. This CLI targets local, trusted files; a subprocess is **not a security sandbox**. Do not expose it directly as an upload service. Deploy untrusted workloads only behind separate OS memory, CPU, filesystem and access controls.

## Data contract and regression checks

The [schema](../src/stepreview/report-v1.schema.json) travels inside the wheel. Bounds and dimensions are XYZ tuples in mm; volume and area have explicit units. Consumers should select schema version 1 and tolerate additive fields. Compare floats with tolerances across platforms; do not use the rendered polyline coordinates as manufacturing measurements. ZIP bytes are regression-tested for repeatability on the same installation, not promised identical across kernels or platforms.

The public test bracket is constructed from fresh primitives. Its material volume is `80*50*8 + 80*8*28 - pi*8*(2*5^2 + 7^2)` mm³. Tests also check the surface area, curved edge presence, view alignment, STEP unit conversion, malformed/multi-body/wire rejection, parallel publication collisions, and timeout/worker crash handling (the last two are injected at the process boundary).

## Dependency changes

The geometry backend is pinned because transfer and HLR behavior can change between kernel releases. Update the pins in `pyproject.toml`, regenerate the hash lock with `uv pip compile pyproject.toml --extra dev --universal --generate-hashes -o ci.lock`, and run the complete CI matrix. Review numeric and visual differences before refreshing `examples/expected/`. The sample STEP writer timestamps its header; regenerating the input changes its fingerprint even when geometry is identical.

Production qualification remains separate: benchmark representative part families and large curved models, record rejection/latency/memory distributions on target machines, and have drawing owners approve the resulting views before adopting them in a release process.
