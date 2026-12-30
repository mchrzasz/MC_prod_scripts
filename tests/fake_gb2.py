"""
Fake gb2_* commands for the tests of b2dp-mc-collection. Nothing contacts the grid.

install(bin_dir) writes the commands into bin_dir. They keep their state (productions, DSS datasets,
collections) in the JSON file $FAKEGB2_STATE and append every call to $FAKEGB2_LOG.
Output formats follow the gbasf2 documentation and the scripts of the data-production repository.
"""

import fnmatch
import json
import os
import sys
from pathlib import Path

COMMANDS = ["gb2_proxy_info", "gb2_prod_status", "gb2_prod_show_metadata", "gb2_ds_searcher_create",
            "gb2_ds_search", "gb2_ds_collection"]


def install(bin_dir):
    bin_dir = Path(bin_dir)
    bin_dir.mkdir(parents=True, exist_ok=True)
    for name in COMMANDS:
        script = bin_dir / name
        script.write_text(f"#!{sys.executable}\nimport sys\nsys.path.insert(0, {str(Path(__file__).parent)!r})\n"
                          "import fake_gb2\nfake_gb2.main()\n")
        script.chmod(0o755)
    return bin_dir


def production_lpns(prod_id, prod):
    return [f"/belle/MC/release-08-02-06/DB00003456/{prod['campaign']}/prod{int(prod_id):08d}/s00/e{prod['exp']:04d}/"
            f"{prod['energy']}/r00000/{prod['sample']}/{level}" for level in ("mdst", "cdst")]


def opt(args, name):
    return args[args.index(name) + 1] if name in args else None


def gb2_proxy_info(state, args):
    print(f"subject      : /C=JP/O=KEK/CN=someone\nDIRAC group  : {state.get('group', 'belle_dataprod')}\n"
          "timeleft     : 23:59:00")


def gb2_prod_status(state, args):
    ids = []
    for a in args[args.index("-p") + 1:]:
        if not a.isdigit():
            break
        ids.append(a)
    rows = [{"ProductionID": int(i), "ProductionName": p["name"], "Status": p["status"], "Campaign": p["campaign"],
             "MCEventType": p["sample"], "BeamEnergy": p["energy"]}
            for i in ids for p in [state["prods"].get(i)] if p]
    Path(opt(args, "--output_json")).write_text(json.dumps(rows))


def gb2_prod_show_metadata(state, args):
    prod_id = opt(args, "-p")
    rows = [f"{prod_id}|{lpn}" for lpn in production_lpns(prod_id, state["prods"][prod_id])]
    Path(opt(args, "-o")).write_text("productionID|lpn\n" + "\n".join(rows) + "\n")


def gb2_ds_searcher_create(state, args):
    for line in Path(opt(args, "-i")).read_text().splitlines()[1:]:
        state["dss"][line.split("|")[1]] = opt(args, "--bkg_level")
    print("Datasets created in the DSS")


def gb2_ds_search(state, args):
    if args[0] == "dataset":
        prod = f"/prod{int(opt(args, '--production_id')):08d}/"
        found = [lpn for lpn, bkg in state["dss"].items() if prod in lpn
                 and opt(args, "--data_level") in (None, lpn.rsplit("/", 1)[1]) and opt(args, "--bkg_level") in (None, bkg)]
        if found:  # like the real command, no output file without results
            Path(opt(args, "-o")).write_text("\n".join(found))
        print(f"{len(found)} datasets found")
    elif "--list_all_collections" in args:
        print("\n".join(c for c in state["collections"] if fnmatch.fnmatch(c, opt(args, "--list_all_collections"))))
    elif "--get_metadata" in args:
        c = state["collections"][opt(args, "--get_metadata")]
        print("########## Metadata of Collection ###############\ndataLevel: mdst\n"
              f"description: {c['description']}\ndataType: mc\nint_luminosity: {c['int_lum']:.3f} /fb\n"
              "#################################################")
    elif "--list_datasets" in args:
        print("\n".join(state["collections"][opt(args, "--list_datasets")]["datasets"]))


def gb2_ds_collection(state, args):
    action, path = args[0], args[1]
    if path in state["collections"]:
        print(f"ERROR: {path} already exists")
        return 1
    print(f"Do you want to {action} {path}? [y/N]", flush=True)
    if sys.stdin.readline().strip().lower() != "y":
        print("Aborted")
        return 1
    if action == "create":
        state["collections"][path] = {"datasets": Path(opt(args, "-i")).read_text().split(),
                                      "description": opt(args, "--description"), "int_lum": float(opt(args, "--int_lum"))}
    else:
        state["collections"][path] = dict(state["collections"][opt(args, "--source")])
    return 0


def main():
    cmd, args = Path(sys.argv[0]).name, sys.argv[1:]
    state_file = Path(os.environ["FAKEGB2_STATE"])
    state = json.loads(state_file.read_text())
    with open(os.environ["FAKEGB2_LOG"], "a") as log:
        log.write(json.dumps([cmd] + args) + "\n")
    rc = globals()[cmd](state, args) or 0
    state_file.write_text(json.dumps(state, indent=1))
    sys.exit(rc)
