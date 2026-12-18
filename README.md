# Massimiliano Fantuzzi’s engineering portfolio

[Open the portfolio](https://fantuz.github.io/) to see selected work, engineering achievements and professional experience. Choose an [area of expertise](https://fantuz.github.io/#expertise) to filter the project gallery. The header and contact section offer a [two-page CV](https://fantuz.github.io/Massimiliano-Fantuzzi-CV.pdf).

Use the language selector to switch between [English](https://fantuz.github.io/), [French](https://fantuz.github.io/fr.html) and [Italian](https://fantuz.github.io/it.html). Both CV links on each page download the matching PDF. The English CV keeps its original URL. The [French CV](https://fantuz.github.io/Massimiliano-Fantuzzi-CV-fr.pdf) and [Italian CV](https://fantuz.github.io/Massimiliano-Fantuzzi-CV-it.pdf) also have permanent links.

[ADAM Controller](https://github.com/fantuz/adamaudio-controller) and [WindBridge](https://github.com/fantuz/arduino-boat) link directly to their repositories. WindBridge links to its versioned source until it has a published release. The [technical translations](https://fantuz.github.io/#translations) link to the Italian editions of Daniel Stenberg’s HTTP/2 and HTTP/3 books. The books are separate from the software counters.

Expand the totals under [Repository activity](https://fantuz.github.io/#statistics) for a breakdown by project. Each build and verified suite links to its GitHub Actions run.

**Last commit** shows the age of the newest default-branch tip among the featured repositories. Expand the top row for a direct link to that commit and a UTC date and time for each project. HSYNC uses the most recent of its five repositories.

## GitHub repository traffic

Expand [GitHub traffic](https://fantuz.github.io/#traffic) for each repository’s 14-day report, ordered by page views. These figures measure activity on GitHub. Browser Studio uses no visitor tracking. The clone count includes full clones, which can include automated jobs. Each repository contributes its own period totals for unique visitors and unique cloners. Someone visiting three repositories contributes three to the combined figure. Daily unique counts are never added together.

Each row includes the date of collection and the last day returned by [GitHub’s traffic API](https://docs.github.com/en/rest/metrics/traffic). The dates can differ between repositories. Each of the five HSYNC repositories appears once. A missing report is excluded from the totals and marked unavailable. A measured zero remains zero.

Traffic counts cover a rolling 14-day window, so they can decrease. Release downloads count files downloaded across public releases. The two rows show separate collection dates and UTC times. The file count under **Latest releases** tells you how many files are available for that release.

### Configure scheduled traffic updates

The default [Actions token](https://docs.github.com/en/actions/concepts/security/github_token) is scoped to the portfolio. For the other repositories, create one fine-grained token per owner with **Only select repositories** and **Administration → Read-only**. The account needs write access to the projects. See [GitHub’s traffic permissions](https://docs.github.com/en/rest/metrics/traffic). Store the tokens as [Actions repository secrets](https://github.com/fantuz/fantuz.github.io/settings/secrets/actions) in this portfolio. Only the traffic step receives them.

| Resource owner | Repository secret | Selected repositories |
| --- | --- | --- |
| [fantuz](https://github.com/settings/personal-access-tokens/new?name=Portfolio+traffic+fantuz&target_name=fantuz&administration=read) | `FANTUZ_TRAFFIC_TOKEN` | KORG-VOLCA-revival, entropy-service, OpenTheremin-Bridge, adamaudio-controller, arduino-boat, prolink, rekordbox-migration-helper, rekordbox-beatgrid-reconstruction, rfm12b-calculator, OpenThereminV4, rdrand, recordbox, onetagger, hsync, hsync-desktop, hsync-client, hsync-server, hsync-common, DNSProxy, NSLU2-revival, QR-Rechnung |
| [fantuznet](https://github.com/settings/personal-access-tokens/new?name=Portfolio+traffic+fantuznet&target_name=fantuznet&administration=read) | `FANTUZNET_TRAFFIC_TOKEN` | OpenTheremin_V4_with_MIDI, SDR-revival |

The [Pages workflow](https://github.com/fantuz/fantuz.github.io/actions/workflows/pages.yml) runs four times a day. After adding or renewing secrets, use **Run workflow** on main to refresh immediately. Check the traffic step for 21/21 and 2/2 refreshed reports. Update the repository selections if the gallery changes.

If an individual refresh fails or a token is missing, the workflow warns in the build log and keeps the newest valid aggregate report for each project from the [last deployment](https://fantuz.github.io/traffic.json) and the checked-in `_traffic.json`. The page identifies saved reports and keeps their original collection times. Both files contain only per-repository counts and dates. Never put tokens in either file.

## How the counters work

The gallery links in `index.html` select the projects. Totals always cover the whole gallery, including when a category filter is active. HSYNC has one card for its guide, Desktop, Client, Server and Common repositories. Its badge counts components with matching workflow runs. All five repositories contribute to the totals.

[OpenTheremin V4 MIDI](https://fantuznet.github.io/OpenTheremin_V4_with_MIDI/) opens the existing instrument on the organization's Pages site. The portfolio hosts the [SDR Revival guide](https://fantuz.github.io/SDR-revival/) and its simulated waterfall. Both cards measure the corresponding public repositories under `fantuznet`. The `FANTUZNET` set in [metrics.py](scripts/metrics.py) selects the owner for API requests, source archives, releases, downloads and CI links. Gallery keys must be unique across both accounts.

The links beside Repository activity open three sections below the gallery.

- **Development activity** covers 365 UTC calendar days through the current partial day, using commit dates on each default branch. Select a project or inspect a day with the slider, pointer or keyboard. Each column represents a week starting on Monday. Color levels start at 1, 5, 20 and 60 commits. The compact charts on the cards group 90 days into seven-day periods, with a shorter final period. Bar heights use a square root scale relative to that project.
- **Latest releases** lists the five newest public releases by publication time, including labeled prereleases. Each includes a link to the original release notes and available downloads.
- **Technology stack** uses the same cloc measurements as the headline total. OS icons identify Windows, macOS and Linux packages by name in the latest stable release. They describe published packages. The web demos run separately in the browser. Stars and forks are summed across the repositories.

- **Commits** count the history reachable from each default branch, including merge commits and history inherited from upstream forks. Each repository contributes its own history. These are project sizes, not a count of one person's contributions.
- **Lines of code** use [cloc 2.12](https://github.com/AlDanial/cloc/releases/tag/v2.12) on source files from each measured revision. The counter includes tests, scripts, markup and styles. It ignores blank lines, recognized comments, dependencies, minified assets, known generated HTML copies, data, documentation and lockfiles. Each selected source path counts once. See [the file selection rules](scripts/metrics.py). Documentation projects can contribute zero lines.
- **Releases** count public releases and prereleases, excluding drafts. **Downloads** sum the counters on the assets attached to those releases. They include repeat downloads, checksums and other published assets. Automatic source archives, page visits and package managers' own downloads are outside the count.
- **Build** summarizes push and manually triggered workflows on the default branch. A failed workflow takes precedence over a pending one. Pages publishing, automated security scans, scheduled maintenance and pull requests are excluded. If the latest revision has no matching run, the most recently built revision is labeled **Last CI**. **No build** means there is no matching run in the latest 100 branch runs.
- **Tests** show passed test cases from a named, verified Linux suite. These are examples of work done by CI. The same tests are often repeated on other platforms. A successful suite can coexist with another failed job. The [suite measurements](scripts/suites.json) record the exact commit, run and job for each count. Replacing or rerunning that job automatically retires its old result. For new builds without a verified suite, the page reports completed test steps identified by name or the number of completed CI jobs. A step can execute many test cases. If no build exists the card shows repository commits instead.

## SDR Revival guide

The [guide](https://fantuz.github.io/SDR-revival/#demos) loads one chapter at a time from the [project site](https://fantuznet.github.io/SDR-revival/). The five links in `SDR-revival/index.html` double as direct destinations without JavaScript. With JavaScript, use fragments such as `#demo-tdoa` to share a chapter. The tuner and hardware notes work independently of the project site.

The project owns the demo HTML, scripts, recordings and maps. Pages must serve the HTML and data with cross-origin reads enabled. The guide sets the project URL as the base for relative resources and adds the `embed` template inside a sandboxed frame. Keep the frame isolated from the parent page because the dashboard replaces browser APIs during replay. If the project changes its markup, check the ready selectors in the template along with playback, map controls and gallery expansion. The standalone links remain available if loading fails.

For an optional online check, render the site as described below. In a Python environment with Playwright and Chromium installed, run `python3 scripts/check_sdr_guide.py`. The script exercises all five published demos and the tuner at desktop and phone widths. Pass the deployed guide URL as the first argument to check production. This check stays separate from the offline build.

## Publication

[Browser Studio](.github/workflows/pages.yml) runs on pushes to main, at 03:23, 09:23, 15:23 and 21:23 UTC, and on manual dispatch. The build publishes the homepage, the public CV PDF, the favicon and `SDR-revival/index.html` from `_site`. No credentials or API calls are needed in a visitor's browser. No scheduled commits are made to any repository. If data collection or validation fails, the previous Pages deployment stays available.

The checked-in HTML and `_metrics.json` provide an offline snapshot. The workflow refreshes metadata each time and reuses source line counts only when the revision matches. The latest generated HTML can differ from the snapshot.

## Preview and verify

Python 3.11 or newer renders the snapshot without a network connection.

The renderer builds all three pages in _site from one English template and one snapshot. Update the corresponding English keys and translations in [profile.json](scripts/translations/profile.json) when editing the biography, projects or navigation in index.html. The other two catalogs in that directory cover generated statistics. Keep the named placeholders intact in every language. Edit the source files and rerun the build to preview the changes.

```sh
python3 scripts/render.py
python3 scripts/test_metrics.py
python3 -m http.server --directory _site 8080
```

To collect fresh measurements first, run `python3 scripts/metrics.py` with Perl installed and a GitHub read token in `GH_TOKEN`. It checks the cloc download against the release SHA-256 and inspects source archives without executing project code. To recalculate every line count after changing the selection rules, move the previous snapshot aside before collecting.

To update an individual test result, verify the test runner summary in the linked job, omit skipped or ignored cases and record the new run, job, commit and passed count in `scripts/suites.json`. The scheduled job uses public job metadata and does not require access to other repositories' private logs.
