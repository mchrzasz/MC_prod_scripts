# Generic MC Production Guide

This guide summarizes the MC manager's tasks, the usual workflow for generating generic Monte Carlo (MC) samples on the grid, and useful commands for monitoring productions and publishing collections.

## 1. Tasks and responsibilities

- Generate generic MC samples. Most of our work is **run-dependent MC** production.
- Prepare production requests, register and approve them, and coordinate with the production team through the relevant campaign ticket.
- Monitor production progress and investigate problems using production summaries and job logs.
- Create and publish dataset collections after production is complete.
- Share the production status at the Data Production (DP) meeting, using slides or a short oral report.

## 2. Prerequisites and notation

You need grid permissions for production submission and management, including collection creation and publication. These operations require privileges beyond those of a normal grid user; sourcing the environment does not grant those permissions.

In the examples below, replace values such as `<production-id>` and `<campaign>` before running the commands. The shell variable `PROD_ID` refers to the ID returned when a production is registered:

```bash
PROD_ID="<production-id>"
```

## 3. Prepare the grid JSON files

Work in `data/mcrd_processing` and generate the production JSON files using `b2dp-prepare-MCrd`.

Typical example:

```bash
cd data/mcrd_processing

./b2dp-prepare-MCrd \
  -c_g config_dataset_Issue122.yaml \
  -c_d config_generic_Issue122.yaml
```

If a different steering template is needed, an example invocation is:

```bash
./b2dp-prepare-MCrd \
  -c_g config_dataset_proc16_prompt.yaml \
  -c_d config_generic_Issue121.yaml \
  -resub _top_study \
  -tmplt_str steering_mcrd_template_Issue_121.py
```

These filenames are examples from earlier requests. Select the configuration files and template appropriate to the current campaign.

Review each generated JSON file before registration, especially its campaign, production name, description, and run coverage. **Every production name must be unique.**

## 4. Set the environment

For the production grid, load the environment with the `belle_dataprod` group:

```bash
source /cvmfs/belle.kek.jp/grid/gbasf2/pro/bashrc -g belle_dataprod
```

Certification testing is optional. If you want to test a request on the certification server, see [Optional certification testing (link)](#9-optional-certification-testing).

## 5. Register, approve, and coordinate production

### Upload the production files

Upload the generated grid JSON files and any relevant outputs from `b2dp-prepare-MCrd` to the [MC data-production repository (link)](https://gitlab.desy.de/belle2/data-production/mc). Keep the uploaded files consistent with the requests registered on the grid.

### Register the request

For each generated grid JSON file:

```bash
gb2_prod_register grid.json
```

Record the returned production ID and use it in subsequent commands:

```bash
PROD_ID="<production-id>"
```

### Approve the production

```bash
gb2_prod_approve -p "$PROD_ID"
```

### Check the expected output and notify the production team

Get the expected output size:

```bash
gb2_prod_expected -p "$PROD_ID"
```

Notify **Hideki Miyaki-san** in the appropriate campaign ticket. Include the production ID, a short description of the request, the expected output size reported by this command, and a link to the uploaded production files.

Example campaign ticket: [Data production campaign work item 42 (link)](https://gitlab.desy.de/belle2/computing/distributed-computing/operations/data-production-campaigns/-/work_items/42).

### Monitor progress

```bash
gb2_prod_status -p "$PROD_ID"
gb2_prod_summary -p "$PROD_ID"
```

Check the [automated production monitoring page (link)](https://prod-monitoring-891d8a.pages.desy.de/) regularly. For job-level investigation, see [Useful grid commands (link)](#7-useful-grid-commands).

## 6. Create and publish collections

Once the relevant productions are complete, register the dataset metadata, prepare the dataset list and luminosity, and create the collection.

### Export and register dataset metadata

```bash
gb2_prod_show_metadata -p "$PROD_ID" -o "metadata_${PROD_ID}.txt"

gb2_ds_searcher_create dataset \
  -i "metadata_${PROD_ID}.txt" \
  --bkg_level BGx1
```

`BGx1` is the background level used in this example; use the value appropriate to the production. If a collection includes multiple productions, repeat this step for each relevant production ID.

### Prepare the dataset LPN list and luminosity

Prepare a text file containing all dataset logical path names (LPNs) to include in the collection, with one dataset LPN per line. For example, call the file `dataset_lpns.txt`.

Check that the list covers the intended productions and contains no duplicate entries.

Obtain the integrated luminosity from the `luminosityGenerated` field in the relevant `Info*.json` files. This field is in **`/nb`**, while the collection's `--int_lum` value must be in **`/fb`**. Convert it by dividing by **10^6**:

```text
int_lum (/fb) = luminosityGenerated (/nb) / 1,000,000
```

For example, `1,000,000 /nb` corresponds to `1 /fb`; pass `1` to `--int_lum`.

### Choose the collection name and description

Refer to an existing collection from a comparable campaign:

```bash
EXISTING_COLLECTION="/belle/collection/MC/<existing-collection-name>"

gb2_ds_search collection --get_metadata "$EXISTING_COLLECTION"
gb2_ds_search collection --list_datasets "$EXISTING_COLLECTION"
```

Use the existing naming convention and choose the appropriate version. The examples below use these paths:

| Purpose | Collection path |
| --- | --- |
| Test collection | `/belle/collection/test/JK_<campaign>_<ds>_<energy>_test_v<version>` |
| Published MC collection | `/belle/collection/MC/<campaign>_<ds>_<energy>_v<version>` |

Here, `<ds>` identifies the sample or dataset type, such as `ddbar`.

### Create and inspect the test collection

Set the values for the collection being prepared:

```bash
LPN_FILE="dataset_lpns.txt"
TEST_COLLECTION="/belle/collection/test/JK_<campaign>_<ds>_<energy>_test_v<version>"
MC_COLLECTION="/belle/collection/MC/<campaign>_<ds>_<energy>_v<version>"
DESCRIPTION="<collection-description>"
LUMI="<integrated-luminosity-in-/fb>"
```

Create the test collection:

```bash
gb2_ds_collection create "$TEST_COLLECTION" \
  -i "$LPN_FILE" \
  --description "$DESCRIPTION" \
  --int_lum "$LUMI"
```

Inspect its metadata and dataset list before publication:

```bash
gb2_ds_search collection --get_metadata "$TEST_COLLECTION"
gb2_ds_search collection --list_datasets "$TEST_COLLECTION"
```

Check the description, luminosity, dataset coverage, and version against the intended request.

### Publish the MC collection

```bash
gb2_ds_collection publish "$MC_COLLECTION" --source "$TEST_COLLECTION"
```

Check the published collection:

```bash
gb2_ds_search collection --get_metadata "$MC_COLLECTION"
gb2_ds_search collection --list_datasets "$MC_COLLECTION"
```

The [GBasf2 collection documentation (link)](https://gbasf2.belle2.org/collectionSearcher.html) describes collection types, metadata, and dataset-list queries. Published MC collections are under `/belle/collection/MC/`; test collections are not intended for analysis.

## 7. Useful grid commands

### Production status and accounting

```bash
# Overall production status.
gb2_prod_status -p "$PROD_ID"

# Production summary, including transformation IDs for further investigation.
gb2_prod_summary -p "$PROD_ID"

# Production accounting information.
gb2_prod_accounted -p "$PROD_ID"

# Datasets associated with the production.
gb2_prod_dataset -p "$PROD_ID"

# Expected output size.
gb2_prod_expected -p "$PROD_ID"
```

### Investigate individual jobs

Use the eight-digit transformation ID from `gb2_prod_summary` to inspect job status, then use an individual job ID to retrieve its output and logs:

```bash
TRANS_ID="<transformation-id>"
gb2_job_status -p "$TRANS_ID"

JOB_ID="<job-id>"
gb2_job_output -j "$JOB_ID"
```

### Cancel or delete a production

To cancel a production, provide a reason:

```bash
gb2_prod_cancel -p "$PROD_ID" --comment "<reason-for-cancellation>"
```

For production deletion, check the arguments supported by the installed `gb2_prod_delete` command:

```bash
gb2_prod_delete --help
```

### Inspect collections

```bash
COLLECTION="/belle/collection/MC/<collection-name>"

gb2_ds_search collection --get_metadata "$COLLECTION"
gb2_ds_search collection --list_datasets "$COLLECTION"
```

## 8. Monitoring and DP meeting reports

The MC manager usually shares production status at the DP meeting through slides or a short oral report.

A useful update includes:

- Active campaigns, samples, and production IDs.
- Progress and expected output size.
- Failures or delays that need follow-up.
- Completed productions and published collections.
- Next steps and any coordination needed from the production team.

Use the [automated production monitoring page (link)](https://prod-monitoring-891d8a.pages.desy.de/) alongside the grid commands when preparing the update.

The monitoring page's source code is in the [prod_monitoring repository (link)](https://gitlab.desy.de/belle2/data-production/prod_monitoring).

## 9. Optional certification testing

Use the certification server if you want to test a request before production. This test is optional.

Prepare a separate copy of the production JSON file:

1. Keep only **three or four runs** in the test request.
2. Set `Campaign` to `MCValid`.
3. Give the test production a unique name containing `CERT`.
4. Update `Description` to identify the certification test.

Example fields to change in the copied JSON file:

```json
{
  "Campaign": "MCValid",
  "ProductionName": "ddbar_MC16rd_proc16_exp0012_proc16_4Soffres_eph3_CERT_cdst",
  "Description": "Certification test for the ddbar run-dependent MC production."
}
```

This shows only the fields being changed; retain the other required fields in the full request.

Load the certification environment before registering or managing the test production:

```bash
source /cvmfs/belle.kek.jp/grid/gbasf2/certification/bashrc -g belle_dataprod
```

Use the [registration and monitoring commands (link)](#5-register-approve-and-coordinate-production) in this environment to test the request. Keep track of the certification production ID separately from the production-grid ID.

Before proceeding on the production grid, load the production environment again:

```bash
source /cvmfs/belle.kek.jp/grid/gbasf2/pro/bashrc -g belle_dataprod
```


