# MC_prod_scripts

Scripts automating the tasks of the Belle II generic MC production manager
(see the *Generic MC Production Guide*).

| Script | Guide section | Purpose |
| --- | --- | --- |
| [`b2dp-mc-collection`](b2dp-mc-collection) | 6. Create and publish collections | DSS registration, LPN list, luminosity, test collection, publication |

## `b2dp-mc-collection`: create and publish collections

Given the IDs of finished productions, the script runs every step of section 6 of the guide and
checks the result of each one:

| Step | gbasf2 commands | Checks |
| --- | --- | --- |
| Environment | `gb2_proxy_info` | gbasf2 commands available, proxy valid for `belle_dataprod`; shows the server (production/certification) |
| Productions | `gb2_prod_status -l -p <IDs> --output_json` | all `Done`; same `Campaign`, `MCEventType` and `BeamEnergy` |
| Background level | `grid_*.json` requests next to the InfoMC files | taken from their `FabricationType`; productions with different levels, or a contradicting `--bkg-level`, are refused |
| Requests not in `-p` | `grid_*.json` requests next to those of the productions | warns about requests of the same sample whose productions are not in `-p`, e.g. a missing bucket |
| Already published | `gb2_ds_search collection --list_all_collections`, `--list_datasets` | stops, before any change, if a production has datasets in a published version of the collection (`/belle/collection/MC/<name>_v*`); nothing to do if exactly these datasets are published |
| DSS registration | `gb2_prod_show_metadata -p <ID> -o metadata_<ID>.txt`<br>`gb2_ds_searcher_create dataset -i metadata_<ID>.txt --bkg_level <level>` | only for productions not yet in the DSS |
| LPN list | `gb2_ds_search dataset --data_type mc --production_id <ID> --data_level mdst --bkg_level <level>` | every production contributes datasets, no duplicates |
| Luminosity | InfoMC files of `b2dp-prepare-MCrd` | `int_lum` = sum of `luminosityGenerated` (/nb) / 10^6, in /fb |
| Name and version | | next free version of `<campaign>_<ds>_<energy>` |
| Test collection | `gb2_ds_collection create <test> -i <LPN file> --description ... --int_lum ...` | description, `int_luminosity` and dataset list match the request |
| Publication | `gb2_ds_collection publish <MC> --source <test>` | same checks on the published collection |

Each step that changes the grid needs confirmation, unless you pass `--yes`.

### Usage

```bash
source /cvmfs/belle.kek.jp/grid/gbasf2/pro/bashrc -g belle_dataprod

# preview: runs only the read-only queries and prints the commands that would change the grid
./b2dp-mc-collection -p 50001-50012 --info ~/data/mcrd_processing/MC16rd_proc16_Issue-123 \
    --test-prefix JK --dry-run

# create and publish, asking before every change
./b2dp-mc-collection -p 50001-50012 --info ~/data/mcrd_processing/MC16rd_proc16_Issue-123 --test-prefix JK
```

With the productions of `ddbar`, `MC16rd_proc16`, `4S` this creates
`/belle/collection/test/JK_MC16rd_proc16_ddbar_4S_test_v1` and publishes it as
`/belle/collection/MC/MC16rd_proc16_ddbar_4S_v1` (or the next free version), with the description
`Collection MC16rd_proc16 for ddbar - 4S - exp 12,14`.

| Option | Default | Meaning |
| --- | --- | --- |
| `-p, --prod` | required | production IDs: `50001 50002`, `50001-50012`, `50001,50005` |
| `--info` | | InfoMC files, or directories searched recursively (e.g. the campaign directory of `b2dp-prepare-MCrd`) |
| `--lumi` | | integrated luminosity in /fb, instead of the InfoMC files |
| `--bkg-level` | from the requests, else `BGx1` | background level for the DSS registration and query (see below) |
| `--data-level` | `mdst` | data level of the datasets put in the collection |
| `--name` | `{campaign}_{ds}_{energy}` | collection name without `_v<N>`; may contain `{campaign}`, `{ds}`, `{energy}` |
| `--version` | next free | collection version |
| `--test-prefix` | `$MCPROD_TEST_PREFIX` or `MC` | prefix of the test collection, e.g. your initials |
| `--description` | see above | collection description; may contain `{campaign}`, `{ds}`, `{energy}`, `{exp}` |
| `--reference` | latest version of the same name | existing collection shown for comparison |
| `--workdir` | `./collections/<name>` | where the files below are written (with `--per-sample`: `<DIR>/<name>`) |
| `--per-sample` | | productions of several samples: one collection per sample, see below |
| `--no-publish` | | stop after creating and checking the test collection |
| `--allow-incomplete` | | accept productions that are not `Done` |
| `--allow-republished` | | go on although some productions are already in a published version, e.g. for a v2 replacing v1 |
| `--dry-run` | | do not change anything on the grid |
| `-y, --yes` | | no confirmation; the prompts of `gb2_ds_collection` are answered `y`. Answering `a` to a question does the same from then on |

Productions of several samples are refused unless you pass `--per-sample` (one collection per sample, see
below), or a literal `--name` and `--description` to put them all in one mixed collection.

### Several samples at once (`--per-sample`)

A collection holds one sample: one campaign, MC event type and beam energy. With `--per-sample`, the
script splits the productions by sample and creates one collection per sample, one after the other.

- Each sample goes through the same checks and confirmations as a separate run.
- A failing sample doesn't stop the others; a summary table at the end shows the result of each.

```bash
./b2dp-mc-collection -p 55364-55405 --per-sample --test-prefix mchrzasz \
    --info ../MC/MC_prompt_rel9/release-09-00-16/MCrdPromptRel9_Whizard \
    --name '{campaign}_{ds}_Whizard_{energy}' --dry-run
```

- `--name` and `--description` need placeholders, so that each sample gets its own: `{campaign}`, `{ds}`,
  `{energy}`, and `{exp}` in the description. `--lumi` is refused.
- Answer `a` to a question to accept all the following ones, as with `--yes`.
- Add a tag to the name (e.g. `Whizard`) when another production of the same sample and campaign may use
  the default `<campaign>_<ds>_<energy>`. In `MCrdPromptRel9`, for example, `eeee` and `eemumu` exist both
  in the generic and in the Whizard production.

### Requests not in `-p`

For each sample, the script checks the `grid_*.json` requests in the directory that holds the requests of
the given productions (their common directory, e.g. `MCrdPromptRel9_Whizard`). It warns about requests of
the same campaign, MC event type and beam energy whose productions are not in `-p`, typically a missing
bucket. Requests elsewhere under `--info` are not considered.

If they belong in the collection, add their production IDs to `-p`.
`gb2_prod_status -c <campaign> -g <ds> -s all` lists the productions of a sample.

### Luminosity

The integrated luminosity is the sum of `luminosityGenerated` (in /nb) over the productions, divided by
10^6 to give /fb.

`b2dp-prepare-MCrd` writes these values to `exp<NNNN>_<bucket>/InfoMC_*.yaml`. The guide refers to
`Info*.json`; both formats are read, and PyYAML is not required.

An InfoMC entry belongs to a production when it has the same sample and beam energy, and its
`ProductionName` equals the grid name or is a prefix of it. The prefix case covers the suffix added
by `-resub`, e.g. a bucket.

`b2dp-prepare-MCrd` writes the InfoMC file next to the `grid_*.json` request. So when the production's
request is found (same `ProductionName`), only the InfoMC file in that directory is used. This matters
when several buckets of one experiment have InfoMC entries with the same name, as in
`MC_prompt_rel9/.../MCrdPromptRel9_Whizard`. Without requests, the longest matching name is used.

If a production has no entry, the script stops; pass the luminosity yourself with `--lumi`.

### Background level

The background level is taken from the `FabricationType` of each production's grid request. These are
the `grid_*.json` files that `b2dp-prepare-MCrd` writes next to the InfoMC files. The script looks for
them in the `--info` directories, and in the directories of `--info` files. A request belongs to a
production when its `ProductionName` equals the grid name.

| `FabricationType` | Background level |
| --- | --- |
| `MCProduction` | `BGx1` |
| `MCProductionBGx0` | `BGx0` |

- If the productions have different levels, the script stops before changing anything.
- If `--bkg-level` contradicts the requests, the script also stops.
- If a production's request is missing, or its `FabricationType` is unknown, the script warns and uses
  `--bkg-level` (default `BGx1`) unchecked. This happens, for example, when you give `--lumi` without
  `--info`.

### Already published productions, reviewing before publication and resuming

A production counts as published when its ID (`prodNNNNNNNN` in the LPNs) appears in a published
version of the same collection name. If some of the given productions are published:

- exactly the same datasets: the script only checks that collection and exits (nothing to do);
- otherwise: the script lists each production with the collection that contains it, and stops before
  changing anything. To publish a new version that includes them anyway (for example a v2 that adds
  productions to v1), pass `--allow-republished`.

Collections published under another name are not scanned.

Re-running the same command is safe:

- productions already in the DSS are not registered again;
- an existing test collection with the same content is reused.

To have the test collection reviewed first, run with `--no-publish` (or answer `n` at the publication
prompt). Later, run the same command without `--no-publish` to publish it.

### Files written (`--workdir`)

| File | Content |
| --- | --- |
| `metadata_<ID>.txt` | output of `gb2_prod_show_metadata` |
| `dss_<ID>[_<level>].txt` | DSS query results per production |
| `<name>_v<N>_lpns.txt` | LPN list of the collection, one per line |
| `collection_v<N>.json` | record: command, productions, luminosity, description, collection names, timestamps |
| `commands.log` | every gbasf2 command run, with its exit code |

### Notes

- Collections are immutable: to fix a published collection, publish a new version.
- If `gb2_ds_collection` fails because of the Rucio account, run `unset RUCIO_ACCOUNT` before
  running the script again; the collection tools in `data/DSS` do the same.
- The script needs Python >= 3.8 and only the standard library, so the python of the gbasf2
  environment is enough.

### Tests

The tests run the script against fake `gb2_*` commands ([tests/fake_gb2.py](tests/fake_gb2.py)) and
never contact the grid:

```bash
~/.pyenv/versions/Belle2-MCprod/bin/python -m pytest tests
```
