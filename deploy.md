GitHub Actions: Precompute R PCA Outputs

Overview

This repository includes a GitHub Actions workflow at `.github/workflows/precompute_r.yml` that runs the R PCA pipeline (`scripts/energy_pca_map.R`) on `ubuntu-latest`, installs common system libraries and R packages, and produces the `results/` artifacts (CSV, PNG, HTML).

When it runs

- Triggers on `push` to `main` and on manual dispatch (`Actions` → select the workflow → `Run workflow`).
- You can change triggers to run on a schedule by editing the workflow.

What it does

- Checks out the repo.
- Sets up R using `r-lib/actions/setup-r`.
- Installs a handful of Debian system libraries required by common R packages.
- Installs R packages non-interactively (see the list in the workflow).
- Runs `Rscript scripts/energy_pca_map.R` to generate outputs into `results/`.
- Uploads `results/` as a workflow artifact.
- Attempts to commit `results/` back to the `main` branch (this requires write permissions from the workflow runner).

Notes & next steps

- If your R script requires command-line arguments (e.g., `--year`), update the `Run PCA` step to call `Rscript scripts/energy_pca_map.R --your-arg value` or add a small wrapper Rscript that reads `Sys.getenv()`.

- If your script needs additional system libraries, add them to the `Install system libraries` step.

- If the workflow fails during R package installation with `installer returned a non-zero exit code`, inspect the workflow run logs (Actions → run → "Install R packages" step) and copy the detailed error lines to diagnose missing system libs or compilation failures.

- If committing back to the repo fails with permissions, either:
  - Use a dedicated bot account / personal access token stored as a secret and push using that token; or
  - Skip committing and rely on the uploaded artifact for downstream steps.

Manual testing locally

You can replicate the CI steps locally with Docker (optional), or simply run:

```bash
# Install R and needed system libs locally (Ubuntu/Debian)
sudo apt-get update
sudo apt-get install -y r-base r-base-dev libssl-dev libxml2-dev libcurl4-openssl-dev libfontconfig1-dev libfreetype6-dev libpng-dev libjpeg-dev libblas-dev liblapack-dev libicu-dev

# Run the script
Rscript scripts/energy_pca_map.R
```

If you want, I can:
- Add a wrapper `ci/run_all.R` that runs the script for all years and handles package installation more robustly.
- Add a GitHub Action secret-based push flow if you prefer committing results back into the repository.
