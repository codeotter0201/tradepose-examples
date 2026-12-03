# tradepose-client reference guides

Short reference guides for people who finished the four steps in the
[repository README](../README.md) and want to go further. They apply to
`tradepose-client` 3.27 with `tradepose-models` 2.28.

| Guide | What it covers |
| --- | --- |
| [Strategy authoring](strategy-authoring.md) | How a strategy file is built: Params, sources, the Base opportunity, Policies, sweeps |
| [Python research API](python-api.md) | `ResearchWorkspace`, Experiments, Runs, saving, waiting, resuming and errors |
| [Results and trades columns](results.md) | What `trades()` returns, column groups, cases, zero trades and result errors |
| [Workspace, CLI and configuration](workspace.md) | CLI commands, local state and cleanup, instruments, agent skills, settings |
| [Known limitations and upgrades](limitations.md) | What TradePose does not do today, and how to upgrade between releases |

## Where these guides come from

`tradepose-client` ships its complete documentation inside the package. That packaged
documentation is the authoritative source, including internal contract details that
these guides leave out. After installing the client, find it with:

```python
from importlib.resources import files

docs = files("tradepose_client") / "docs"
print(sorted(path.name for path in docs.iterdir()))
```

These guides are an English summary of the parts a first-time user needs. They are
reviewed in the same change that moves this repository's pinned `tradepose-client`
version to a new release; if a guide and the packaged docs of your installed version
disagree, follow the packaged docs.
