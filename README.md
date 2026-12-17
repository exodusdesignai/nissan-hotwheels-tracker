# Nissan / Datsun Hot Wheels Wiki release tracker

This is a real tracker starter project, not a live hosted service. It records baseline wiki release-table rows, notices added or edited rows in subsequent scans, and publishes a filterable dashboard. Coverage comes from the Wiki's **Nissan Cars, Datsun Cars, Infiniti Cars** categories plus any titles in `extra_pages.txt`. Nismo entries categorized under Nissan are included. Check periodically for missing or incorrectly categorized pages.

## Make it run automatically

1. Create a GitHub account (if you do not have one). Create a new **public** repository called `nissan-hotwheels-tracker`.
2. Extract this ZIP, including the hidden `.github` folder, and upload **its contents** to the root of that repo. The `.github/workflows/monitor.yml` file must stay in that location. For large folder uploads, use GitHub Desktop or Git command line.
3. Open repo **Settings > Pages**, choose **GitHub Actions** as the build/deployment source.
4. In **Actions > Collect Hot Wheels Wiki updates**, click **Run workflow**. Once it succeeds, visit the Pages URL shown in the deployment step or Settings > Pages.
5. The first successful run is the *baseline*; it does not claim every historic entry was just released. Subsequent successful runs create event history.
6. The scheduled scan is configured for daily 7:23 AM Brisbane time. You can click **Run workflow** any time for another check.

**Important:** GitHub may delay or skip scheduled runs; in public repos, schedules may be disabled after inactivity and need re-enabling. GitHub operations, Pages hosting, and the Fandom API are third-party services outside Copilot's control. Check the Actions tab for failures. Updates are wiki edits, **not necessarily confirmed Mattel announcements**.

## Types of findings
- **Possible new release:** a new row appears in an existing release table. Missing details are retained.
- **Release details updated:** existing row appears to have changed (smart row comparison, not guaranteed).
- **Release table changed:** an ambiguous block of rows changed.
- **New casting:** a new page appears in monitored categories after the first baseline.
- **Other page edit:** wiki page changed but release row extraction did not detect a change.
- **Row removed:** a row disappeared or was consolidated.

## Limitations
- Wiki table layouts vary. This is a best-effort wikitext table parser; some tables may not be detected. `release_rows` count on dashboard helps reveal this. Manual verification via links is required.
- Does not crawl uncategorized pages automatically. Add missing casting titles to `extra_pages.txt`. Category membership may lag new pages.
- API access or rate limiting might fail. Failed pages retain previous snapshots and errors are shown.
- This does not send emails or web push; the dashboard shows history. Consider GitHub Actions failure notifications in your account settings.
- The web dashboard uses `fetch()` on locally hosted JSON and is designed to be served with GitHub Pages, not opened directly as a `file://` URL.

## Run locally (optional)
Install Python 3.10 or later. From the project directory: `python tracker.py`. Internet access is required. Preview with `python -m http.server 8000` then visit `http://localhost:8000`.

The data is stored under `data/`. The dashboard is `index.html`. The workflow commits successful scans back to the repository and deploys the website. You own and control it through your GitHub account.
