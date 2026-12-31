"""
Tests of b2dp-mc-collection against the fake gb2_* commands of fake_gb2.py.

Run them with the Belle2-MCprod pyenv (pytest + PyYAML):
    ~/.pyenv/versions/Belle2-MCprod/bin/python -m pytest tests
"""

import importlib.machinery
import importlib.util
import json
import os
import re
import sys
from pathlib import Path

import pytest
import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent))
import fake_gb2  # noqa: E402

SCRIPT = Path(__file__).resolve().parents[1] / "b2dp-mc-collection"
_loader = importlib.machinery.SourceFileLoader("b2dp_mc_collection", str(SCRIPT))
mc = importlib.util.module_from_spec(importlib.util.spec_from_loader(_loader.name, _loader))
_loader.exec_module(mc)

CAMPAIGN = "MC16rd_proc16"
TEST = "/belle/collection/test/MCH_MC16rd_proc16_ddbar_4S_test_v1"
MC = "/belle/collection/MC/MC16rd_proc16_ddbar_4S_v1"
DESCRIPTION = "Collection MC16rd_proc16 for ddbar - 4S - exp 12,14"
PRODS = {  # 50002 was resubmitted with 'b2dp-prepare-MCrd -resub _resub1': its InfoMC name has no suffix
    "50001": {"name": "ddbar_MC16rd_proc16_exp0012_proc16_eph3_4S", "sample": "ddbar", "exp": 12},
    "50002": {"name": "ddbar_MC16rd_proc16_exp0014_proc16_eph3_4S_resub1", "sample": "ddbar", "exp": 14},
    "50003": {"name": "uubar_MC16rd_proc16_exp0012_proc16_eph3_4S", "sample": "uubar", "exp": 12},
    "50004": {"name": "ddbar_MC16rd_proc16_exp0016_proc16_eph3_4S", "sample": "ddbar", "exp": 16, "status": "Running"},
}
LUMI_NB = {12: 2100123.4, 14: 512345.6, 16: 1000000.0}


class FakeGrid:
    def __init__(self, root):
        self.root = root

    def state(self):
        return json.loads((self.root / "state.json").read_text())

    def calls(self, *names):
        log = self.root / "calls.log"
        rows = [json.loads(line) for line in log.read_text().splitlines()] if log.exists() else []
        return [r for r in rows if not names or r[0] in names]

    def changes(self):
        return self.calls("gb2_prod_show_metadata", "gb2_ds_searcher_create", "gb2_ds_collection")

    def add_collection(self, path, datasets):
        state = self.state()
        state["collections"][path] = {"datasets": datasets, "description": "older", "int_lum": 1.0}
        (self.root / "state.json").write_text(json.dumps(state))

    def mdst(self, *prod_ids):
        prods = self.state()["prods"]
        return sorted(lpn for p in prod_ids for lpn in fake_gb2.production_lpns(p, prods[p]) if lpn.endswith("/mdst"))


@pytest.fixture
def grid(tmp_path, monkeypatch):
    bin_dir = fake_gb2.install(tmp_path / "bin")
    prods = {pid: dict({"status": "Done", "campaign": CAMPAIGN, "energy": "4S"}, **p) for pid, p in PRODS.items()}
    (tmp_path / "state.json").write_text(json.dumps({"prods": prods, "dss": {}, "collections": {}}))
    monkeypatch.setenv("PATH", f"{bin_dir}{os.pathsep}{os.environ['PATH']}")
    monkeypatch.setenv("FAKEGB2_STATE", str(tmp_path / "state.json"))
    monkeypatch.setenv("FAKEGB2_LOG", str(tmp_path / "calls.log"))
    monkeypatch.setenv("DIRAC", "/cvmfs/belle.kek.jp/grid/setup/Belle-KEK/6.2.0/Linux-x86_64")
    monkeypatch.delenv("MCPROD_TEST_PREFIX", raising=False)
    monkeypatch.chdir(tmp_path)
    return FakeGrid(tmp_path)


def info_yaml(exp, samples):
    """InfoMC file as written by b2dp-prepare-MCrd (yaml.dump of the bucket summary)."""
    summary = {"campaign": CAMPAIGN, "gitlab": "Issue-123", "phase": "eph3", "LumiDataset": 525000.0,
               "Experiment": exp, "datasets": {}}
    for sample in samples:
        summary["datasets"][sample] = {
            "xsec": 0.401, "eventsize": [8.0, 1.5], "SystematicsCombinedHadronic": True, "beamEnergy": "4S",
            "luminosityGenerated": LUMI_NB[exp], "NumEventsRun": {1: 4010, 2: 3890}, "NumEvents_dataset": 7900,
            "description": f"{CAMPAIGN} (GitLab: Issue-123) - Phase: eph3 {sample} (Run Dependent BG) long enough "
                           "to be wrapped by yaml.dump: onto a second line",
            "ProductionName": f"{sample}_{CAMPAIGN}_exp{exp:04d}_proc16_eph3_4S"}
    return yaml.dump(summary, default_flow_style=False, sort_keys=False)


@pytest.fixture
def campaign(tmp_path):
    """Campaign directory written by b2dp-prepare-MCrd: exp<NNNN>_<bucket>/InfoMC_*.yaml and grid_*.json"""
    cdir = tmp_path / f"{CAMPAIGN}_Issue-123"
    for exp, samples in ((12, ["ddbar", "uubar"]), (14, ["ddbar"]), (16, ["ddbar"])):
        exp_dir = cdir / f"exp{exp:04d}_proc16"
        exp_dir.mkdir(parents=True)
        (exp_dir / f"InfoMC_exp{exp:04d}_proc16_{CAMPAIGN}.yaml").write_text(info_yaml(exp, samples))
    for p in PRODS.values():  # the file name has no -resub suffix, the ProductionName has it
        request = {"ProductionName": p["name"], "Campaign": CAMPAIGN, "MCEventType": p["sample"], "BeamEnergy": "4S",
                   "FabricationType": "MCProduction"}
        (cdir / f"exp{p['exp']:04d}_proc16" / f"grid_{p['sample']}_{CAMPAIGN}_exp{p['exp']:04d}_proc16_eph3_4S.json"
         ).write_text(json.dumps(request, indent=4))
    return cdir


def set_fabrication_type(campaign, prod_id, fabrication_type):
    for path in campaign.rglob("grid_*.json"):
        request = json.loads(path.read_text())
        if request["ProductionName"] == PRODS[prod_id]["name"]:
            path.write_text(json.dumps(dict(request, FabricationType=fabrication_type)))


def run(*argv):
    return mc.main([str(a) for a in argv])


def test_create_and_publish(grid, campaign, tmp_path):
    args = ["-p", "50001-50002", "--info", campaign, "--test-prefix", "MCH", "--yes"]
    assert run(*args) == 0

    lpns = grid.mdst("50001", "50002")
    assert [c[0] for c in grid.changes()] == ["gb2_prod_show_metadata", "gb2_ds_searcher_create"] * 2 + \
        ["gb2_ds_collection"] * 2
    for path in (TEST, MC):  # mdst only, luminosity (2100123.4 + 512345.6) /nb in /fb
        assert grid.state()["collections"][path] == {"datasets": lpns, "description": DESCRIPTION, "int_lum": 2.612469}
    workdir = tmp_path / "collections" / "MC16rd_proc16_ddbar_4S"
    assert (workdir / "MC16rd_proc16_ddbar_4S_v1_lpns.txt").read_text().split() == lpns
    record = json.loads((workdir / "collection_v1.json").read_text())
    assert record["mc_collection"] == MC and record["published_at"]

    n_changes = len(grid.changes())
    assert run(*args) == 0  # already published: nothing to do
    assert len(grid.changes()) == n_changes


def test_stop_before_publication_and_resume(grid, campaign):
    args = ["-p", "50001", "50002", "--info", campaign, "--test-prefix", "MCH", "--yes"]
    assert run(*args, "--no-publish") == 0
    assert TEST in grid.state()["collections"] and MC not in grid.state()["collections"]

    assert run(*args) == 0  # re-uses the test collection
    assert [c[1] for c in grid.calls("gb2_ds_collection")] == ["create", "publish"]
    assert grid.state()["collections"][MC]["datasets"] == grid.mdst("50001", "50002")


def test_next_free_version(grid, campaign):
    grid.add_collection(MC, ["/belle/MC/release-08-01-00/DB00001234/MC16rd_proc16/prod00040000/s00/e0012/4S/r00000/"
                             "ddbar/mdst"])
    assert run("-p", "50001-50002", "--info", campaign, "--yes") == 0
    collections = grid.state()["collections"]
    assert collections["/belle/collection/MC/MC16rd_proc16_ddbar_4S_v2"]["datasets"] == grid.mdst("50001", "50002")
    assert "/belle/collection/test/MC_MC16rd_proc16_ddbar_4S_test_v2" in collections  # default --test-prefix


def test_stops_if_productions_are_already_published(grid, campaign, capsys):
    assert run("-p", "50001", "--info", campaign, "--yes") == 0  # v1 with 50001 only
    n_changes = len(grid.changes())
    capsys.readouterr()

    args = ["-p", "50001-50002", "--info", campaign, "--yes"]
    assert run(*args) == 1
    out = capsys.readouterr().out
    assert any("50001" in line and line.rstrip().endswith(MC) for line in out.splitlines())
    assert "--allow-republished" in out
    assert len(grid.changes()) == n_changes  # 50002 not even registered in the DSS

    assert run(*args, "--allow-republished") == 0
    v2 = grid.state()["collections"]["/belle/collection/MC/MC16rd_proc16_ddbar_4S_v2"]
    assert v2["datasets"] == grid.mdst("50001", "50002")


def test_background_level_from_the_requests(grid, campaign, capsys):
    args = ["-p", "50001-50002", "--info", campaign, "--yes"]
    set_fabrication_type(campaign, "50001", "MCProductionBGx0")
    assert run(*args) == 1
    assert "different background levels" in capsys.readouterr().out

    set_fabrication_type(campaign, "50002", "MCProductionBGx0")
    assert run(*args, "--bkg-level", "BGx1") == 1
    assert "--bkg-level BGx1 does not match the requests" in capsys.readouterr().out
    assert grid.changes() == []

    assert run(*args) == 0
    assert [c[c.index("--bkg_level") + 1] for c in grid.calls("gb2_ds_searcher_create")] == ["BGx0", "BGx0"]


def test_background_level_unchecked_without_requests(grid, capsys):
    assert run("-p", "50001", "--lumi", "2.1", "--yes") == 0
    assert "Background level BGx1 not checked" in capsys.readouterr().out
    assert [c[c.index("--bkg_level") + 1] for c in grid.calls("gb2_ds_searcher_create")] == ["BGx1"]


def test_infomc_from_the_request_directory(grid, tmp_path):
    """Buckets b44 and b45 of one experiment (e.g. MCrdPromptRel9_Whizard): the grid names end with the bucket,
    both InfoMC files have the same ProductionName but different luminosities."""
    state = grid.state()
    name = f"ddbar_{CAMPAIGN}_exp0012_proc16_eph3_4S"
    for (prod_id, bucket), lumi_nb in zip((("50001", "b44"), ("50002", "b45")), (1.0e6, 0.25e6)):
        state["prods"][prod_id].update(name=f"{name}_{bucket}", exp=12)
        exp_dir = tmp_path / "Whizard" / bucket / "exp0012_proc16"
        exp_dir.mkdir(parents=True)
        (exp_dir / f"InfoMC_exp0012_proc16_{CAMPAIGN}.yaml").write_text(yaml.dump(
            {"datasets": {"ddbar": {"beamEnergy": "4S", "luminosityGenerated": lumi_nb, "ProductionName": name}}}))
        (exp_dir / f"grid_{name}.json").write_text(json.dumps({"ProductionName": f"{name}_{bucket}",
                                                              "FabricationType": "MCProduction"}))
    (tmp_path / "state.json").write_text(json.dumps(state))
    assert run("-p", "50001-50002", "--info", tmp_path / "Whizard", "--yes") == 0
    assert grid.state()["collections"][MC]["int_lum"] == 1.25


def test_infomc_matched_by_name_without_requests():
    def entry(name):
        return mc.InfoEntry(Path(f"{name}/InfoMC.yaml"), "ddbar", {"ProductionName": name, "beamEnergy": "4S",
                                                                   "luminosityGenerated": len(name)})
    prod = mc.Production({"ProductionID": 1, "ProductionName": "ddbar_X_exp0012_proc16_eph3_4S_resub1",
                          "MCEventType": "ddbar", "BeamEnergy": "4S"})
    best = entry("ddbar_X_exp0012_proc16_eph3_4S")
    assert mc.match_info(prod, [entry("ddbar_X_exp0012_proc16"), best, entry("ddbar_X_exp0014")], {}) is best


def test_per_sample_one_collection_per_sample(grid, campaign, capsys):
    """ddbar (50001, 50002) is published; uubar (50003) is already in another collection and fails."""
    grid.add_collection("/belle/collection/MC/MC16rd_proc16_uubar_W_4S_v1", grid.mdst("50003") + ["/belle/MC/x/mdst"])
    assert run("-p", "50001-50003", "--info", campaign, "--per-sample", "--name", "{campaign}_{ds}_W_{energy}",
               "--yes") == 1
    collections = grid.state()["collections"]
    assert collections["/belle/collection/MC/MC16rd_proc16_ddbar_W_4S_v1"]["datasets"] == grid.mdst("50001", "50002")
    assert "/belle/collection/MC/MC16rd_proc16_uubar_W_4S_v2" not in collections
    out = capsys.readouterr().out
    summary = out[out.rindex("Summary"):]  # ddbar: request of 50004 (exp 16) not in -p
    assert re.search(r"ddbar\s+4S\s+2\s+1\s+/belle/collection/MC/MC16rd_proc16_ddbar_W_4S_v1\s+published", summary)
    assert re.search(r"uubar\s+4S\s+1\s+0\s+MC16rd_proc16_uubar_W_4S\s+FAILED", summary)


def test_warns_about_requests_not_in_p(grid, campaign, tmp_path, capsys):
    other = tmp_path / "other_production" / "exp0012_proc16"  # same sample, outside the directory of the requests
    other.mkdir(parents=True)
    (other / "grid_x.json").write_text(json.dumps({"ProductionName": "ddbar_other", "Campaign": CAMPAIGN,
                                                   "MCEventType": "ddbar", "BeamEnergy": "4S"}))
    assert run("-p", "50001-50002", "--info", tmp_path, "--dry-run") == 0
    out = capsys.readouterr().out
    assert "1 request(s) of this sample" in out and PRODS["50004"]["name"] in out and "ddbar_other" not in out


@pytest.mark.parametrize("argv, message", [
    (["-p", "50001", "50004", "--info", "{campaign}"], r"Productions not Done"),
    (["-p", "50001", "50003", "--info", "{campaign}"], r"2 different samples(.|\n)+uubar\s+4S\s+1\s+50003\n"),
    (["-p", "50001", "--info", "{campaign}/exp0014_proc16"], r"50001 ddbar_MC16rd_proc16_exp0012_proc16_eph3_4S: "
                                                              r"no InfoMC entry"),
    (["-p", "50001"], r"The integrated luminosity is needed"),
    (["-p", "50001", "50003", "--per-sample", "--lumi", "1"], r"--lumi is the luminosity of one collection"),
    (["-p", "50001", "50003", "--info", "{campaign}", "--per-sample", "--name", "fixed"],
     r"--name 'fixed' would be the same for all 2 samples"),
])
def test_refuses_before_changing_the_grid(grid, campaign, capsys, argv, message):
    assert run(*[a.format(campaign=campaign) for a in argv], "--yes") == 1
    assert re.search(message, capsys.readouterr().out)
    assert grid.changes() == []


def test_dry_run_changes_nothing(grid, campaign, capsys):
    assert run("-p", "50001-50002", "--info", campaign, "--dry-run") == 0
    out = capsys.readouterr().out
    assert grid.changes() == []
    assert out.count("gb2_ds_searcher_create dataset") == 2
    assert "gb2_ds_collection create /belle/collection/test/MC_MC16rd_proc16_ddbar_4S_test_v1" in out
    assert f"gb2_ds_collection publish {MC}" in out


def test_info_files_are_read_without_pyyaml(campaign, monkeypatch):
    text = (campaign / "exp0012_proc16" / f"InfoMC_exp0012_proc16_{CAMPAIGN}.yaml").read_text()
    expected = yaml.safe_load(text)
    monkeypatch.setitem(sys.modules, "yaml", None)  # 'import yaml' fails, as in a python without PyYAML
    parsed = mc.load_yaml(text)
    for sample, data in expected["datasets"].items():
        for key in ("ProductionName", "luminosityGenerated", "beamEnergy"):
            assert parsed["datasets"][sample][key] == data[key]


def test_header_lists_every_option():
    block = mc.OPTIONS_BLOCK_RX.search(mc.__doc__).group()
    options = {o for action in mc.build_parser()._actions for o in action.option_strings}
    assert {o for o in options if not re.search(rf"(?<![\w-]){re.escape(o)}(?![\w-])", block)} == set()
    assert "Options (only" not in mc.build_parser().format_help()  # --help prints argparse's own list
