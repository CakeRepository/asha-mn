# Asha Minnesota

[Open Asha](https://cakerepository.github.io/asha-mn/) · [Source status](https://cakerepository.github.io/asha-mn/#Sources) · [Coverage](COVERAGE.md) · [Counts by type](REPORT.md) · [Methods, dictionary and privacy](METHODS.md) · [Corrections](CORRECTIONS.md)

Independent civic research using public government records. The site is static and requires no credentials or paid backend. Code is MIT licensed. Original documents retain their source terms.

## Run locally

Use Node 22.16 or newer and Python 3.13 in a virtual environment. Run from the repository root.

```sh
python -m pip install -r requirements.txt
npm ci
python collect.py --export
npm run dev
```

The checked-in snapshots work offline after dependency installation. For collection and testing install Chromium for Python and Node separately. Install English Tesseract data and set TESSDATA_PREFIX to its directory for scanned PDFs.

```sh
python -m playwright install chromium
npx playwright install chromium
gh release download records-2026-12-31 --dir archive
python collect.py --city Burnsville
python collect.py --export
python coverage_report.py
python -m unittest
npm run build
npm test
python links.py
```

Use --year with a calendar year for historical backfill. Use --refresh to bypass conditional checks. Default ingestion attempts a 365-day window plus available upcoming dates and specific historical context. Archives and source availability limit backfill. The --local option reuses downloaded responses under .cache named by SHA-256 of URL. The local launch integration suite also checks untracked originals when available. The release test uses two real levy PDFs. Run npm test with SITE set to the live root including its trailing slash for production checks.

## Operations

GitHub Pages uses the Actions source and relative assets. Hash routes work on reload under the repository path. The workflow validates PRs, builds main and runs collection at minute 23 every six hours UTC. In Actions select **Collect, test and publish** and **Run workflow** for a city or historical year. Use main. A shared concurrency group serializes production runs. Inspect the job summary, REPORT.md and the source dashboard. Dependabot checks weekly. The read-only build handles public inputs. A separate writer saves validated history and a Pages job deploys after successful tests. Failed checks before publication leave the previous site up. For a bad live deployment, revert the offending commit and rerun the build from main. Investigate smoke test failures promptly.

The durable record history and source status live in data. Partitioned website JSON is regenerated. Keep published normalized versions indefinitely, subject to privacy corrections. Archive only reviewed originals outside Pages. The two [archived city resolutions](https://github.com/CakeRepository/asha-mn/releases/tag/records-2026-12-31) are allowlisted by exact hash. To approve more, review publication terms and privacy, extend the eligible URL list and archive-permissions.json in a PR, run collection with --refresh --archive and publish the content-addressed files in a new versioned release. Verify release digests. Never overwrite an old release. Do not commit binaries or raw caches.

The hard build limit is 800 MB. At 500 MB move cold partitions and older versions into annual releases with a manifest of original URLs, stable IDs, SHA-256 digests and retrieval dates. Verify links and hash equality before switching the reader. Retain redirects or lookup entries for permanent routes. Track Pages size, Actions usage, source rate limits and repository growth. Expected cost is $0/month within public GitHub allowances.

## Add another jurisdiction

After the initial rollout, follow [CONTRIBUTING.md](CONTRIBUTING.md). Add the jurisdiction to places and the manual workflow options. Add the permitted host and a parser returning record objects, then register the source with sync. The dashboard and routes use exported configuration. Test against downloaded public documents, verify privacy, run the same import twice and update coverage before merging.


## Verify a deployment

After pulling the latest data commit and rebuilding, run `python verify_live.py --strict` to check every published partition against the repository. Run `node tests/audit.mjs` for a narrow-screen accessibility and page-error scan across navigation and one record of each type. These tests supplement manual keyboard, screen reader and content review.
